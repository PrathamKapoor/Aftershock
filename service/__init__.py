import copy
import hashlib
import json
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .storage import Postgres

FIXTURE = Path(__file__).resolve().parent.parent / "contracts" / "event.json"
EFFECTS = ["redirect", "reserve", "publish", "outbox"]


class Error(Exception):
    def __init__(self, status, detail):
        self.status, self.detail = status, detail
        super().__init__(detail)


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _digest(value):
    return hashlib.sha256(_json(value).encode()).hexdigest()


def _now():
    return datetime.now(UTC).isoformat()


def _projection(event, revision, sessions):
    return {
        "name": event["name"],
        "date": event["date"],
        "city": event["city"],
        "zone": event["zone"],
        "rooms": [{"id": r["id"], "name": r["name"]} for r in event["rooms"]],
        "revision": revision,
        "sessions": [
            {k: s[k] for k in ("id", "name", "room", "start", "duration")}
            for s in sessions
        ],
    }


def _escape(s):
    return (
        str(s)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _calendar(projection, run_id):
    date = datetime.strptime(projection["date"], "%Y-%m-%d")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Aftershock//Event Repair//EN",
        "CALSCALE:GREGORIAN",
        "BEGIN:VTIMEZONE",
        "TZID:Asia/Kolkata",
        "BEGIN:STANDARD",
        "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0530",
        "TZOFFSETTO:+0530",
        "TZNAME:IST",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]
    for s in projection["sessions"]:
        start = date + timedelta(minutes=s["start"])
        end = start + timedelta(minutes=s["duration"])
        lines += [
            "BEGIN:VEVENT",
            "UID:" + _escape(s["id"]) + "@" + run_id + ".aftershock",
            "SEQUENCE:" + str(projection["revision"]),
            "DTSTAMP:" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ"),
            "DTSTART;TZID=Asia/Kolkata:" + start.strftime("%Y%m%dT%H%M%S"),
            "DTEND;TZID=Asia/Kolkata:" + end.strftime("%Y%m%dT%H%M%S"),
            "SUMMARY:" + _escape(s["name"]),
            "LOCATION:" + _escape(s["room"]),
            "END:VEVENT",
        ]
    lines += ["END:VCALENDAR", ""]
    return "\r\n".join(lines).encode("utf-8")


def _parse_calendar(data, date, run_id, revision):
    from zoneinfo import ZoneInfo

    from icalendar import Calendar

    calendar = Calendar.from_ical(bytes(data))
    if calendar.name != "VCALENDAR":
        raise ValueError("invalid calendar")
    events = []
    for item in calendar.walk("VEVENT"):
        uid = str(item["UID"])
        suffix = "@" + run_id + ".aftershock"
        if (
            not uid.endswith(suffix)
            or int(item["SEQUENCE"]) != revision
            or not item.get("DTSTAMP")
        ):
            raise ValueError("invalid event metadata")
        start = item.decoded("DTSTART").astimezone(ZoneInfo("Asia/Kolkata"))
        end = item.decoded("DTEND").astimezone(ZoneInfo("Asia/Kolkata"))
        if start.strftime("%Y-%m-%d") != date:
            raise ValueError("invalid date")
        events.append(
            {
                "id": uid[: -len(suffix)],
                "name": str(item["SUMMARY"]),
                "room": str(item["LOCATION"]),
                "start": start.hour * 60 + start.minute,
                "duration": int((end - start).total_seconds() / 60),
            }
        )
    return events


def _recipients(sessions):
    return sorted(
        {
            str(s["cohort"]) if s.get("cohort") else "session:" + s["id"]
            for s in sessions
        }
    )


_SCHEMA = """
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, owner TEXT NOT NULL, token TEXT UNIQUE NOT NULL, state TEXT NOT NULL, expires TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS originals(run_id TEXT PRIMARY KEY, event TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS receipts(run_id TEXT NOT NULL, key TEXT NOT NULL, detail TEXT NOT NULL, PRIMARY KEY(run_id,key));
        CREATE TABLE IF NOT EXISTS approvals(run_id TEXT NOT NULL, key TEXT NOT NULL, signature TEXT NOT NULL, plan TEXT NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(run_id,key));
        CREATE TABLE IF NOT EXISTS projections(run_id TEXT PRIMARY KEY, schedule TEXT NOT NULL, calendar BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS reservations(run_id TEXT PRIMARY KEY, target TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS volunteer_roster(run_id TEXT PRIMARY KEY, volunteer TEXT NOT NULL, assignment TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS outbox(run_id TEXT NOT NULL, approval_key TEXT NOT NULL, recipient TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(run_id,approval_key,recipient));
        """
_EVENT_COLUMNS = (
    ("revision", "INTEGER"),
    ("at", "TEXT"),
    ("source", "TEXT"),
    ("action", "TEXT"),
    ("status", "TEXT"),
    ("reason", "TEXT"),
)


class Store:
    def __init__(self, path=None, *, database_url=None):
        self.path = str(path)
        self._lock = threading.RLock()
        self.shared = database_url is not None
        if self.shared:
            self.db = Postgres(database_url, _SCHEMA, _EVENT_COLUMNS)
            return
        self.db = sqlite3.connect(
            self.path, timeout=30, check_same_thread=False, isolation_level=None
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA busy_timeout=30000")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(_SCHEMA)
        columns = {row["name"] for row in self.db.execute("PRAGMA table_info(events)")}
        for name, declaration in _EVENT_COLUMNS:
            if name not in columns:
                self.db.execute(f"ALTER TABLE events ADD COLUMN {name} {declaration}")

    @contextmanager
    def _scope(self):
        with self._lock:
            if self.shared:
                with self.db.scope():
                    yield
            else:
                yield

    def ready(self):
        with self._scope():
            self.db.execute("SELECT 1 FROM runs LIMIT 1").fetchone()

    def _begin(self):
        self.db.execute("BEGIN IMMEDIATE")

    def _get(self, owner, id):
        row = self.db.execute(
            "SELECT * FROM runs WHERE id=? AND owner=?", (id, owner)
        ).fetchone()
        if row is None or row["expires"] <= _now():
            raise Error(404, "Run not found")
        return json.loads(row["state"])

    def _revision(self, state, revision):
        if revision != state["revision"]:
            raise Error(409, "Stale revision")

    def _event(
        self,
        id,
        detail,
        *,
        revision=None,
        source="store",
        action="transition",
        status="ok",
        reason="",
    ):
        if revision is None:
            row = self.db.execute("SELECT state FROM runs WHERE id=?", (id,)).fetchone()
            revision = json.loads(row["state"])["revision"] + 1 if row else 1
        self.db.execute(
            "INSERT INTO events(run_id,detail,revision,at,source,action,status,reason) VALUES(?,?,?,?,?,?,?,?)",
            (
                id,
                str(detail)[:1000],
                revision,
                _now(),
                str(source)[:80],
                str(action)[:80],
                str(status)[:80],
                str(reason)[:1000],
            ),
        )

    def _save(self, state):
        state["receipts"] = [
            dict(r)
            for r in self.db.execute(
                "SELECT key,detail FROM receipts WHERE run_id=? ORDER BY rowid",
                (state["id"],),
            )
        ]
        if isinstance(state.get("agent"), dict):
            state["agent"]["receipts"] = copy.deepcopy(state["receipts"])
        self.db.execute(
            "UPDATE runs SET state=? WHERE id=?", (_json(state), state["id"])
        )

    def _receipt(self, id, key, detail):
        cur = self.db.execute(
            "INSERT OR IGNORE INTO receipts(run_id,key,detail) VALUES(?,?,?)",
            (id, key, detail),
        )
        if cur.rowcount:
            self._event(id, detail, action=key.split(":")[-1], status="completed")

    def _transaction(self, fn):
        with self._scope():
            if self.shared:
                with self.db.transaction():
                    return fn()
            self._begin()
            try:
                result = fn()
                self.db.execute("COMMIT")
                return result
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def create(self, owner, event=None, source=None):
        def op():
            if source:
                self._revision(self._get(owner, source[0]), source[1])
            seed = (
                copy.deepcopy(event)
                if event is not None
                else json.loads(FIXTURE.read_text(encoding="utf-8"))
            )
            id, token = secrets.token_urlsafe(18), secrets.token_urlsafe(24)
            state = {
                "id": id,
                "token": token,
                "revision": 1,
                "event": copy.deepcopy(seed),
                "event_version": 1,
                "objective": "fewest",
                "graph": [],
                "witnesses": [],
                "recommended": None,
                "agent": {
                    "incident": None,
                    "observations": [],
                    "next_action": None,
                    "budget": None,
                    "reason": "",
                },
                "closures": [],
                "status": "initial",
                "plans": [],
                "reasons": [],
                "paths": [],
                "receipts": [],
                "checks": [],
                "trace": [],
                "mode": "manual",
            }
            self.db.execute(
                "INSERT INTO runs VALUES(?,?,?,?,?)",
                (
                    id,
                    owner,
                    token,
                    _json(state),
                    (datetime.now(UTC) + timedelta(days=7)).isoformat(),
                ),
            )
            self.db.execute(
                "INSERT INTO originals(run_id,event) VALUES(?,?)", (id, _json(seed))
            )
            p = _projection(seed, seed.get("revision", 1), seed["sessions"])
            self.db.execute(
                "INSERT INTO projections VALUES(?,?,?)",
                (id, _json(p), _calendar(p, id)),
            )
            self._event(id, "Run created", revision=1, action="create")
            return state

        return self._transaction(op)

    def read(self, owner, id):
        with self._scope():
            return self._get(owner, id)

    def _replan(self, state, closures, trace, mode, objective="fewest", agent=None):
        import engine

        if objective not in ("fewest", "time", "cost"):
            raise Error(422, "Unknown objective")
        if objective == "fewest":
            result = engine.solve(
                copy.deepcopy(state["event"]), copy.deepcopy(closures)
            )
        else:
            result = engine.solve(
                copy.deepcopy(state["event"]),
                copy.deepcopy(closures),
                objective=objective,
            )
        if result.get("status") not in ("ready", "infeasible", "unknown"):
            raise Error(500, "Invalid solver response")
        prior_plan = state.get("selected") or state.get("agent", {}).get(
            "previous_plan"
        )
        agent_state = (
            copy.deepcopy(agent)
            if agent is not None
            else copy.deepcopy(state.get("agent", {}))
        )
        agent_state.setdefault("incident", None)
        agent_state.setdefault("observations", [])
        agent_state.setdefault("budget", None)
        agent_state.setdefault("reason", "")
        agent_state["previous_plan"] = prior_plan
        agent_state["next_action"] = (
            "review and approve"
            if result["status"] == "ready"
            else "review constraints"
        )
        agent_state["receipts"] = copy.deepcopy(state.get("receipts", []))
        plans = copy.deepcopy(result.get("plans", []))
        for p in plans:
            p["digest"] = _digest({k: v for k, v in p.items() if k != "digest"})
        recommended = result.get("recommended")
        if agent is not None and agent.get("recommended") is not None:
            matching_plan = next(
                (p for p in plans if p["id"] == agent["recommended"]), None
            )
            if (
                agent.get("objective", objective) != objective
                or matching_plan is None
                or ("closures" in agent and agent["closures"] != closures)
                or (
                    agent.get("recommended_digest") is not None
                    and agent["recommended_digest"] != matching_plan["digest"]
                )
            ):
                raise Error(
                    409,
                    "The recommended plan is no longer available; investigate again.",
                )
            recommended = agent["recommended"]
        agent_state["recommended"] = recommended
        agent_state["objective"] = objective
        state.update(
            published=False,
            selected=None,
            closures=copy.deepcopy(closures),
            status=result["status"],
            plans=plans,
            reasons=result.get("reasons", []),
            paths=result.get("paths", []),
            objective=objective,
            graph=copy.deepcopy(result.get("graph", [])),
            witnesses=copy.deepcopy(result.get("witnesses", [])),
            recommended=recommended,
            agent=agent_state,
            checks=[],
            trace=list(trace or []),
            mode=mode,
        )
        state["revision"] += 1
        self.db.execute(
            "UPDATE approvals SET cancelled=1 WHERE run_id=?", (state["id"],)
        )
        self._event(
            state["id"],
            "Replanned: " + state["status"],
            source="solver",
            action="replan",
            status=state["status"],
            reason=f"{len(plans)} validated options ranked for {objective}",
        )
        if prior_plan and any(r["key"] == "redirect" for r in state["receipts"]):
            self._event(
                state["id"],
                "Retained receipt · redirect",
                source="store",
                action="recover",
                status="retained",
                reason="Existing assignment read back. No second redirect required.",
            )
            state["graph"].append(
                {
                    "kind": "retained",
                    "source": "Volunteer",
                    "target": "Redirect",
                    "label": "Completed receipt retained. Public schedule unchanged.",
                }
            )
            agent_state["reason"] = (
                "Checked existing assignment and recalculated with the new closures."
            )
            agent_state.pop("recommended_digest", None)
        if state["reasons"]:
            self._event(
                state["id"],
                state["reasons"][0],
                source="solver",
                action="exclude",
                status="rejected",
                reason="Failed a hard constraint",
            )
        self._save(state)
        return state

    def incident(
        self,
        owner,
        id,
        closures,
        revision,
        trace=None,
        mode="manual",
        objective="fewest",
        agent=None,
        event_override=None,
    ):
        def op():
            state = self._get(owner, id)
            self._revision(state, revision)
            if event_override is not None:
                state["event"] = copy.deepcopy(event_override)
                state["event_version"] = state.get("event_version", 1) + 1
            return self._replan(state, closures, trace, mode, objective, agent)

        return self._transaction(op)

    def faults(self, owner, id, body):
        def op():
            state = self._get(owner, id)
            self._revision(state, body.get("revision"))
            if state["status"] != "paused":
                raise Error(409, "A second disruption requires a paused approval.")
            added = body.get("closures", [])
            if len(state["closures"]) + len(added) > 24:
                raise Error(422, "Reset before adding more closures.")
            self._event(
                id,
                "Approval invalidated before reservation",
                source="solver",
                action="reserve",
                status="blocked",
                reason="New closures require a fresh comparison. Public artifacts unchanged.",
            )
            trace = (
                state["trace"]
                + ["Approval stopped. The volunteer stays assigned."]
                + [
                    f"{x['room']} closed {x['start'] // 60:02d}:{x['start'] % 60:02d}–{x['end'] // 60:02d}:{x['end'] % 60:02d}"
                    for x in added
                ]
            )
            return self._replan(
                state,
                state["closures"] + added,
                trace,
                state["mode"],
                state.get("objective", "fewest"),
            )

        return self._transaction(op)

    def approve(self, owner, id, body):
        def op():
            state = self._get(owner, id)
            key = body.get("key")
            effects = body.get("effects")
            if not isinstance(key, str) or not key or effects != EFFECTS:
                raise Error(400, "Invalid approval key or effects")
            plan = next(
                (
                    p
                    for p in state["plans"]
                    if p["id"] == body.get("plan_id")
                    and p["digest"] == body.get("digest")
                ),
                None,
            )
            signature = _digest(
                {
                    "plan_id": body.get("plan_id"),
                    "digest": body.get("digest"),
                    "effects": effects,
                }
            )
            existing = self.db.execute(
                "SELECT * FROM approvals WHERE run_id=? AND key=?", (id, key)
            ).fetchone()
            if existing and (
                existing["signature"] != signature or existing["cancelled"]
            ):
                raise Error(409, "Approval key is stale or already used")
            completed = (
                existing
                and self.db.execute(
                    "SELECT 1 FROM receipts WHERE run_id=? AND key=?",
                    (id, key + ":outbox"),
                ).fetchone()
            )
            paused = (
                existing and state["status"] == "paused" and body.get("pause", False)
            )
            if completed or paused:
                return state
            self._revision(state, body.get("revision"))
            if plan is None:
                raise Error(409, "Plan is stale or unavailable")
            prior = self.db.execute(
                "SELECT a.signature FROM approvals a JOIN receipts r ON r.run_id=a.run_id AND r.key=a.key||':outbox' WHERE a.run_id=? AND a.cancelled=0 AND a.signature=?",
                (id, signature),
            ).fetchone()
            if prior:
                return state
            if state.get("published") or state["status"] not in ("ready", "paused"):
                raise Error(
                    409, "That comparison has closed. Replan before another approval."
                )
            if state["status"] == "paused" and state.get("selected") != plan["id"]:
                raise Error(409, "Replan before changing a paused approval.")
            self._event(
                id,
                "Organizer approved " + plan["id"],
                source="organizer",
                action="approve",
                status="accepted",
                reason="Revision, plan digest and effect scope matched",
            )
            state["selected"] = plan["id"]
            if not existing:
                self.db.execute(
                    "INSERT INTO approvals(run_id,key,signature,plan) VALUES(?,?,?,?)",
                    (id, key, signature, _json(plan)),
                )
            p = _projection(state["event"], state["revision"] + 1, plan["sessions"])
            redirect_room = state["event"].get("redirect_room")
            redirect = bool(
                redirect_room
                and any(c["room"] == redirect_room for c in state["closures"])
            )
            if not redirect and body.get("pause"):
                raise Error(409, "No configured room redirect to pause.")
            if (
                redirect
                and not self.db.execute(
                    "SELECT 1 FROM volunteer_roster WHERE run_id=?", (id,)
                ).fetchone()
            ):
                self.db.execute(
                    "INSERT OR IGNORE INTO volunteer_roster VALUES(?,?,?)",
                    (id, state["event"]["volunteer"], "incident support"),
                )
                self._receipt(
                    id,
                    "redirect",
                    "Volunteer assigned to redirect arrivals at " + redirect_room,
                )
            if redirect:
                receipt = self.db.execute(
                    "SELECT detail FROM receipts WHERE run_id=? AND key='redirect'",
                    (id,),
                ).fetchone()
                if not receipt:
                    raise Error(409, "Redirect is missing. Review the roster.")
            if body.get("pause", False):
                state["status"] = "paused"
                state.setdefault("agent", {})["next_action"] = (
                    "resume approval or report a second disruption"
                )
                self._event(
                    id,
                    "Approval paused after redirect",
                    action="approve",
                    status="paused",
                )
            else:
                self.db.execute(
                    "INSERT INTO reservations VALUES(?,?) ON CONFLICT(run_id) DO UPDATE SET target=excluded.target",
                    (id, _json(plan["sessions"])),
                )
                self._receipt(id, key + ":reserve", "Rooms reserved for approved plan")
                self.db.execute(
                    "INSERT INTO projections VALUES(?,?,?) ON CONFLICT(run_id) DO UPDATE SET schedule=excluded.schedule,calendar=excluded.calendar",
                    (id, _json(p), _calendar(p, id)),
                )
                state["event"]["sessions"] = copy.deepcopy(plan["sessions"])
                state["event"]["revision"] = p["revision"]
                self._receipt(id, key + ":publish", "Approved schedule published")
                for recipient in _recipients(plan["sessions"]):
                    self.db.execute(
                        "INSERT OR IGNORE INTO outbox VALUES(?,?,?,?)",
                        (id, key, recipient, _json(p)),
                    )
                self._receipt(id, key + ":outbox", "Attendee notification queued")
                state["published"] = True
                state["status"] = "ready"
                state.setdefault("agent", {})["next_action"] = "verify public artifacts"
                self._event(
                    id, "Approved plan published", action="approve", status="published"
                )
            state["revision"] += 1
            self._save(state)
            return state

        return self._transaction(op)

    def verify(self, owner, id, revision, artifact_checks=()):
        def op():
            state = self._get(owner, id)
            self._revision(state, revision)
            approval = self.db.execute(
                "SELECT * FROM approvals WHERE run_id=? AND cancelled=0 ORDER BY rowid DESC LIMIT 1",
                (id,),
            ).fetchone()
            if not approval:
                raise Error(409, "No current approval")
            plan = json.loads(approval["plan"])
            key = approval["key"]
            row = self.db.execute(
                "SELECT * FROM projections WHERE run_id=?", (id,)
            ).fetchone()
            reservation = self.db.execute(
                "SELECT target FROM reservations WHERE run_id=?", (id,)
            ).fetchone()
            expected = _projection(
                state["event"], state["event"]["revision"], plan["sessions"]
            )
            try:
                actual = json.loads(row["schedule"])
                calendar = _parse_calendar(
                    row["calendar"], expected["date"], id, expected["revision"]
                )
                public_ok = actual == expected
                calendar_ok = calendar == expected["sessions"]
            except (ValueError, KeyError, TypeError, UnicodeError):
                public_ok = calendar_ok = False
            names = [
                (
                    "redirect",
                    bool(
                        self.db.execute(
                            "SELECT 1 FROM volunteer_roster WHERE run_id=? AND volunteer=? AND assignment=?",
                            (id, state["event"]["volunteer"], "incident support"),
                        ).fetchone()
                    ),
                ),
                (
                    "reserve",
                    bool(
                        reservation
                        and json.loads(reservation["target"]) == plan["sessions"]
                    ),
                ),
                ("publish", public_ok),
                ("calendar", calendar_ok),
                (
                    "outbox",
                    {
                        r["recipient"]
                        for r in self.db.execute(
                            "SELECT recipient FROM outbox WHERE run_id=? AND approval_key=?",
                            (id, key),
                        )
                    }
                    == set(_recipients(plan["sessions"]))
                    and bool(_recipients(plan["sessions"])),
                ),
            ]
            if not any(
                c["room"] == state["event"].get("redirect_room")
                for c in state["closures"]
            ):
                names = names[1:]
            state["checks"] = [
                {"name": name, "ok": ok, "at": _now(), "scope": "database"}
                for name, ok in names
            ]
            state["checks"].extend(artifact_checks)
            state["status"] = (
                "verified" if all(c["ok"] for c in state["checks"]) else "failed"
            )
            state.setdefault("agent", {})["next_action"] = (
                "complete" if state["status"] == "verified" else "review failed checks"
            )
            state["revision"] += 1
            self._event(
                id,
                "Verification " + state["status"],
                source="verifier",
                action="verify",
                status=state["status"],
                reason="Compared reservations, public schedule, calendar and queued updates with approval",
            )
            self._save(state)
            return state

        return self._transaction(op)

    def reissue(self, owner, id, revision, digest):
        def op():
            state = self._get(owner, id)
            self._revision(state, revision)
            row = self.db.execute(
                "SELECT plan FROM approvals WHERE run_id=? AND cancelled=0 ORDER BY rowid DESC LIMIT 1",
                (id,),
            ).fetchone()
            if not row or not state.get("published") or state["status"] != "failed":
                raise Error(409, "Only a failed published calendar can be reissued.")
            plan = json.loads(row["plan"])
            if plan["digest"] != digest or not any(
                not c["ok"] and c["name"] in ("calendar", "calendar download")
                for c in state["checks"]
            ):
                raise Error(409, "The approval or failure changed. Verify again.")
            expected = _projection(
                state["event"], state["event"]["revision"], plan["sessions"]
            )
            if self.public(state["token"]) != expected:
                raise Error(
                    409, "The schedule also differs. Review the schedule first."
                )
            self.db.execute(
                "UPDATE projections SET calendar=? WHERE run_id=?",
                (_calendar(expected, id), id),
            )
            self._event(id, "Calendar reissued from the approved schedule")
            state["revision"] += 1
            self._save(state)
            return state

        return self._transaction(op)

    def reset(self, owner, id, revision):
        def op():
            state = self._get(owner, id)
            self._revision(state, revision)
            row = self.db.execute(
                "SELECT event FROM originals WHERE run_id=?", (id,)
            ).fetchone()
            event = (
                json.loads(row["event"])
                if row
                else json.loads(FIXTURE.read_text(encoding="utf-8"))
            )
            n = state["revision"] + 1
            event["revision"] = n
            state.update(
                published=False,
                selected=None,
                revision=n,
                event=event,
                closures=[],
                status="initial",
                plans=[],
                reasons=[],
                paths=[],
                checks=[],
                trace=[],
                mode="manual",
                objective="fewest",
                graph=[],
                witnesses=[],
                recommended=None,
                agent={
                    "incident": None,
                    "observations": [],
                    "next_action": None,
                    "budget": None,
                    "reason": "",
                },
                event_version=state.get("event_version", 1) + 1,
            )
            for table in (
                "approvals",
                "receipts",
                "outbox",
                "volunteer_roster",
                "reservations",
            ):
                self.db.execute("DELETE FROM " + table + " WHERE run_id=?", (id,))
            p = _projection(event, n, event["sessions"])
            self.db.execute(
                "UPDATE projections SET schedule=?,calendar=? WHERE run_id=?",
                (_json(p), _calendar(p, id), id),
            )
            self._event(id, "Run reset", action="reset", status="initial")
            self._save(state)
            return state

        return self._transaction(op)

    def events(self, owner, id, after):
        with self._scope():
            self._get(owner, id)
            return {
                "events": [
                    dict(r)
                    for r in self.db.execute(
                        "SELECT seq,revision,at,source,action,status,detail,reason FROM events WHERE run_id=? AND seq>? ORDER BY seq",
                        (id, after),
                    )
                ]
            }

    def original(self, owner, id):
        with self._scope():
            self._get(owner, id)
            row = self.db.execute(
                "SELECT event FROM originals WHERE run_id=?", (id,)
            ).fetchone()
            if row is None:
                raise Error(404, "Original event unavailable")
            return json.loads(row["event"])

    def observe(self, owner, id, revision, source, action, status, detail, reason):
        def op():
            state = self._get(owner, id)
            self._revision(state, revision)
            if not all(
                isinstance(x, str) for x in (source, action, status, detail, reason)
            ):
                raise Error(422, "Invalid observation")
            self._event(
                id,
                detail,
                revision=revision,
                source=source,
                action=action,
                status=status,
                reason=reason,
            )
            return state

        return self._transaction(op)

    def _publicrow(self, token):
        row = self.db.execute(
            "SELECT p.* FROM projections p JOIN runs r ON r.id=p.run_id WHERE r.token=? AND r.expires>?",
            (token, _now()),
        ).fetchone()
        if row is None:
            raise Error(404, "Run not found")
        return row

    def public(self, token):
        with self._scope():
            return json.loads(self._publicrow(token)["schedule"])

    def calendar(self, token):
        with self._scope():
            return bytes(self._publicrow(token)["calendar"])
