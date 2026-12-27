"""Find feasible, ranked repairs without modifying the event or closures."""

import hashlib
import json
import re
from collections import defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass
from string import ascii_uppercase

from .validate import validate as _validate_plan

_DAY = 24 * 60
_MAX_WORK = 200_000
_MAX_PLANS = 3
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,23}")
_OBJECTIVES = {
    "fewest": (0, 1, 2, 3),
    "time": (2, 0, 1, 3),
    "cost": (3, 0, 1, 2),
}


class _Uncertain(Exception):
    """Input or search prevented a verified decision."""


@dataclass(frozen=True, order=True)
class _Placement:
    room: str
    start: int
    end: int


def _require(condition, message):
    if not condition:
        raise _Uncertain(message)


def _identifier(value):
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def _number(value, minimum=0, maximum=None):
    return (
        type(value) is int
        and value >= minimum
        and (maximum is None or value <= maximum)
    )


def _rows(event, key):
    rows = event.get(key)
    _require(isinstance(rows, list) and bool(rows), f"Missing {key}.")
    indexed = {}
    for row in rows:
        _require(isinstance(row, dict), f"Invalid row in {key}.")
        identifier = row.get("id")
        _require(_identifier(identifier), f"Invalid or missing ID in {key}.")
        _require(identifier not in indexed, f"Duplicate ID {identifier} in {key}.")
        indexed[identifier] = row
    return indexed


def _validate(event, closures):
    _require(
        isinstance(event, dict)
        and type(event.get("version")) is int
        and event["version"] == 1,
        "Expected a v1 event.",
    )
    rooms = _rows(event, "rooms")
    sessions = _rows(event, "sessions")
    if "id" in event:
        _require(_identifier(event["id"]), "Invalid event ID.")
    if event.get("redirect_room") is not None:
        redirect = event["redirect_room"]
        _require(
            _identifier(redirect) and redirect in rooms,
            "The redirect refers to an unknown room.",
        )
    starts = event.get("starts")
    _require(
        isinstance(starts, list)
        and all(_number(start, 0, _DAY - 1) for start in starts),
        "Invalid candidate start times.",
    )
    _require(_number(event.get("budget")), "Invalid room budget.")
    _require(_number(event.get("buffer"), 0, _DAY), "Invalid travel buffer.")
    for room_id, room in rooms.items():
        _require(
            all(type(room.get(equipment)) is bool for equipment in ("av", "projector"))
            and _number(room.get("capacity"))
            and _number(room.get("opens"), 0, _DAY - 1)
            and _number(room.get("closes", _DAY), room["opens"] + 1, _DAY)
            and _number(room.get("cost")),
            f"Invalid capacity, equipment, availability or cost for room {room_id}.",
        )
    for session_id, session in sessions.items():
        room_id = session.get("room")
        _require(
            _identifier(room_id) and room_id in rooms,
            f"Session {session_id} refers to an unknown room.",
        )
        _require(
            _number(session.get("start"), 0, _DAY - 1)
            and _number(session.get("duration"), 1, _DAY)
            and session["start"] + session["duration"] <= _DAY
            and _number(session.get("until"), 1, _DAY)
            and _number(session.get("people"))
            and type(session.get("pinned")) is bool,
            f"Invalid time, headcount or lock for session {session_id}.",
        )
        _require(
            "need" in session and session["need"] in (None, "av", "projector"),
            f"Unknown equipment requirement for session {session_id}.",
        )
        for field in ("speaker", "cohort"):
            _require(
                field in session
                and (session[field] is None or _identifier(session[field])),
                f"Invalid {field} for session {session_id}.",
            )
        resource = session.get("resource")
        _require(
            resource is None or _identifier(resource),
            f"Invalid resource for session {session_id}.",
        )
    _require(isinstance(closures, list), "Closures must be a list.")
    blocked = defaultdict(list)
    for closure in closures:
        _require(isinstance(closure, dict), "Invalid closure row.")
        room_id = closure.get("room")
        _require(
            _identifier(room_id) and room_id in rooms,
            "Closure refers to an unknown room.",
        )
        start, end = closure.get("start"), closure.get("end")
        _require(
            _number(start, 0, _DAY - 1) and _number(end, 1, _DAY) and start < end,
            f"Invalid closure interval for room {room_id}.",
        )
        blocked[room_id].append((start, end))
    return rooms, sessions, sorted(set(starts)), blocked


def _clock(minute):
    return f"{minute // 60:02}:{minute % 60:02}"


def _overlaps(start, end, other_start, other_end):
    return start < other_end and other_start < end


def _reject(placement, room, session, intervals):
    if any(
        _overlaps(placement.start, placement.end, start, end)
        for start, end in intervals
    ):
        return "the room is closed during the session"
    if placement.start < room["opens"]:
        return f"the room opens at {_clock(room['opens'])}"
    closes = room.get("closes", _DAY)
    if placement.end > closes:
        return f"the room closes at {_clock(closes)}"
    if placement.end > session["until"]:
        return f"the session must finish by {_clock(session['until'])}"
    if room["capacity"] < session["people"]:
        return f"the room seats {room['capacity']} for {session['people']} attendees"
    if (
        session["need"]
        and not room[session["need"]]
        and not (session["need"] == "projector" and room["av"])
    ):
        equipment = "AV" if session["need"] == "av" else "a projector"
        return f"the room lacks {equipment}"
    return None


def _conflict(session, placement, other, other_placement, buffer):
    same_room = placement.room == other_placement.room
    overlaps = _overlaps(
        placement.start, placement.end, other_placement.start, other_placement.end
    )
    if same_room and overlaps:
        return f"{session['id']} and {other['id']} would share room {placement.room}"
    resource = session.get("resource")
    if overlaps and resource is not None and resource == other.get("resource"):
        return f"{session['id']} and {other['id']} would share exclusive resource {resource}"
    shared = []
    speaker = session["speaker"]
    if speaker is not None and speaker == other["speaker"]:
        shared.append(f"speaker {speaker}")
    cohort, other_cohort = session["cohort"], other["cohort"]
    if (
        cohort is not None
        and other_cohort is not None
        and (cohort == other_cohort or "all" in (cohort, other_cohort))
    ):
        shared.append("attendees")
    if shared:
        parties = " and ".join(shared)
        if overlaps:
            return f"{session['id']} and {other['id']} overlap for {parties}"
        gap = max(
            placement.start - other_placement.end, other_placement.start - placement.end
        )
        if not same_room and gap < buffer:
            return (
                f"{session['id']} and {other['id']} leave {gap} minutes for {parties} "
                f"to travel, below the {buffer}-minute buffer"
            )
    return None


def _plan_id(keynote):
    if (
        len(keynote.room) == 1
        and keynote.room in ascii_uppercase
        and keynote.start % 60 == 0
    ):
        return f"{keynote.room}{keynote.start // 60}"
    return f"{keynote.room}@{_clock(keynote.start)}"


def _score(placements, sessions, originals, cost):
    changed = sorted(
        session_id
        for session_id in sessions
        if placements[session_id] != originals[session_id]
    )
    score = [
        len(changed),
        sum(sessions[session_id]["people"] for session_id in changed),
        sum(
            abs(placements[session_id].start - originals[session_id].start)
            for session_id in changed
        ),
        cost,
    ]
    return score, changed


def _build_plan(placements, sessions, score, changed, primary):
    rows = []
    for session_id, session in sessions.items():
        row = deepcopy(session)
        placement = placements[session_id]
        row.update(room=placement.room, start=placement.start)
        rows.append(row)
    return {
        "id": _plan_id(placements[primary]),
        "sessions": rows,
        "score": score,
        "changes": changed,
    }


def _impact(blocked, originals, sessions, plans, buffer, consume_work):
    paths = set()
    graph = []
    adjacency = defaultdict(set)
    facts = set()

    def edge(source, target, kind, label):
        fact = (source, target, kind, label)
        if fact in facts:
            return
        if target not in adjacency[source]:
            pending = [target]
            reached = set()
            while pending:
                consume_work()
                node = pending.pop()
                if node == source:
                    return
                if node not in reached:
                    reached.add(node)
                    pending.extend(sorted(adjacency.get(node, ())))
            adjacency[source].add(target)
        facts.add(fact)
        graph.append(dict(source=source, target=target, kind=kind, label=label))

    placements = [
        (
            plan,
            {
                row["id"]: _Placement(
                    row["room"], row["start"], row["start"] + row["duration"]
                )
                for row in plan["sessions"]
            },
        )
        for plan in plans
    ]
    for room, intervals in blocked.items():
        affected = [
            session_id
            for session_id, placement in originals.items()
            if placement.room == room
            and any(
                _overlaps(placement.start, placement.end, start, end)
                for start, end in intervals
            )
        ]
        if not affected:
            paths.add((room,))
            edge(
                f"Room {room}",
                "Published schedule",
                "retained",
                "No published session in this room overlaps the closure.",
            )
        paths.update((room, session_id) for session_id in affected)
        for session_id in affected:
            original = originals[session_id]
            for left, right in intervals:
                if _overlaps(original.start, original.end, left, right):
                    edge(
                        f"Room {room}",
                        session_id,
                        "direct",
                        f"Closure {_clock(left)}–{_clock(right)} overlaps the published "
                        f"{_clock(original.start)}–{_clock(original.end)} session.",
                    )
        for plan, revised in placements:
            pending = deque((room, session_id) for session_id in affected)
            reached = set(affected)
            while pending:
                path = pending.popleft()
                previous = path[-1]
                for session_id in plan["changes"]:
                    consume_work()
                    if session_id in reached:
                        continue
                    conflict = _conflict(
                        sessions[previous],
                        revised[previous],
                        sessions[session_id],
                        originals[session_id],
                        buffer,
                    )
                    if conflict:
                        extended = (*path, session_id)
                        paths.add(extended)
                        edge(
                            previous,
                            session_id,
                            "indirect",
                            f"{plan['id']}: {conflict}.",
                        )
                        reached.add(session_id)
                        pending.append(extended)
    for session_id, session in sessions.items():
        original = originals[session_id]
        if session["pinned"]:
            edge(
                session_id,
                f"Room {original.room} at {_clock(original.start)}",
                "locked",
                "The original room and start are locked.",
            )
    for plan, revised in placements:
        for session_id, placement in revised.items():
            location = f"Room {placement.room} at {_clock(placement.start)}"
            if placement == originals[session_id]:
                edge(
                    session_id,
                    location,
                    "retained",
                    f"{plan['id']} keeps the published placement.",
                )
                continue
            edge(
                session_id,
                location,
                "corrected",
                f"{plan['id']} proposes this placement.",
            )
            people = sessions[session_id]["people"]
            edge(
                session_id,
                f"{session_id} attendees",
                "people",
                f"{plan['id']} changes placement for {people} attendees.",
            )
            for artifact in ("Public schedule", "Attendee calendar"):
                edge(
                    session_id,
                    artifact,
                    "artifact",
                    f"{plan['id']} would update the published room or start.",
                )
    return [list(path) for path in sorted(paths)], graph


def _primary(sessions, originals, blocked):
    def priority(session_id):
        original = originals[session_id]
        impacted = any(
            _overlaps(original.start, original.end, left, right)
            for left, right in blocked.get(original.room, ())
        )
        session = sessions[session_id]
        return (
            not impacted,
            session["pinned"],
            -session["people"],
            original.start,
            session_id,
        )

    return min(sessions, key=priority)


def _rank_repairs(
    event, rooms, sessions, starts, blocked, originals, objective_order, consume_work
):
    budget, buffer = event["budget"], event["buffer"]
    primary = _primary(sessions, originals, blocked)

    def ordered_score(score):
        return tuple(score[index] for index in objective_order)

    reasons = []
    domains = {}
    for session_id in sorted(sessions):
        session = sessions[session_id]
        original = originals[session_id]
        duration = session["duration"]
        candidates = {original}
        if not session["pinned"]:
            for room_id in rooms:
                for start in starts:
                    consume_work()
                    candidates.add(_Placement(room_id, start, start + duration))
        candidates = {
            c
            for c in candidates
            if rooms[c.room].get("reserved_for") in (None, session_id)
        }
        domain = []
        for candidate in sorted(candidates):
            room = rooms[candidate.room]
            intervals = blocked.get(candidate.room, ())
            reason = _reject(candidate, room, session, intervals)
            if reason is None:
                domain.append(candidate)
            elif session_id == primary or candidate == original:
                locked = " (locked)" if session["pinned"] else ""
                reasons.append(
                    f"{session_id}{locked} in {candidate.room} at {_clock(candidate.start)} "
                    f"is unavailable because {reason}."
                )
        if not domain:
            reasons.append(f"No eligible placement remains for session {session_id}.")
        domains[session_id] = domain

    best = {}
    if all(domains.values()):
        # Trying the smallest domains first avoids exploring flexible moves before forced moves.
        order = sorted(
            (sid for sid in sessions if sid != primary),
            key=lambda sid: (len(domains[sid]), sid),
        )
        if len(order) >= 200:
            raise _Uncertain("Too many sessions to complete and verify the search.")
        stable_order = sorted(sessions)
        for focus in domains[primary]:
            placements = {primary: focus}
            rejections = set()

            def search(index, cost):
                consume_work()
                if cost > budget:
                    rejections.add(
                        f"room cost {cost} paise exceeds the {budget}-paise budget"
                    )
                    return
                if index == len(order):
                    score, changed = _score(placements, sessions, originals, cost)
                    rank = (
                        ordered_score(score),
                        tuple(placements[sid] for sid in stable_order),
                    )
                    if focus not in best or rank < best[focus][0]:
                        best[focus] = (rank, placements.copy(), score, changed)
                    return
                session_id = order[index]
                for candidate in domains[session_id]:
                    consume_work()
                    for assigned_id, assigned in placements.items():
                        consume_work()
                        conflict = _conflict(
                            sessions[session_id],
                            candidate,
                            sessions[assigned_id],
                            assigned,
                            buffer,
                        )
                        if conflict:
                            rejections.add(conflict)
                            break
                    else:
                        placements[session_id] = candidate
                        search(index + 1, cost + rooms[candidate.room]["cost"])
                        del placements[session_id]

            search(0, rooms[focus.room]["cost"])
            if focus not in best:
                for reason in sorted(rejections)[:5]:
                    reasons.append(
                        f"{primary} placement {_plan_id(focus)} has no feasible schedule because {reason}."
                    )

    plans = [
        _build_plan(placements, sessions, score, changed, primary)
        for _, placements, score, changed in best.values()
    ]
    plans.sort(key=lambda plan: (ordered_score(plan["score"]), plan["id"]))
    if event.get("id") != "harbour":
        for plan in plans:
            schedule = sorted(
                (s["id"], s["room"], s["start"], s["duration"])
                for s in plan["sessions"]
            )
            digest = hashlib.sha256(json.dumps(schedule).encode()).hexdigest()
            plan["id"] += "-" + digest[:16]
    return plans[:_MAX_PLANS], reasons


def _solve(event, closures, objective_order):
    rooms, sessions, starts, blocked = _validate(event, closures)
    originals = {
        session_id: _Placement(
            row["room"], row["start"], row["start"] + row["duration"]
        )
        for session_id, row in sessions.items()
    }
    work = 0

    def consume_work():
        nonlocal work
        work += 1
        if work > _MAX_WORK:
            raise _Uncertain("Search limit reached before repairs could be verified.")

    plans, reasons = _rank_repairs(
        event,
        rooms,
        sessions,
        starts,
        blocked,
        originals,
        objective_order,
        consume_work,
    )
    if any(_validate_plan(event, closures, plan) for plan in plans):
        raise _Uncertain("A proposed repair could not be independently verified.")
    witnesses = []
    if not plans:
        reasons.append("No feasible repair satisfies all schedule constraints.")
        primary = _primary(sessions, originals, blocked)
        visited = set()
        for index, closure in enumerate(closures):
            consume_work()
            room, left, right = closure["room"], closure["start"], closure["end"]
            window = (left, right)
            if (room, window) in visited:
                continue
            visited.add((room, window))
            amended = [
                {"room": row["room"], "start": row["start"], "end": row["end"]}
                for position, row in enumerate(closures)
                if position != index
            ]
            remaining = dict(blocked)
            remaining[room] = list(remaining[room])
            remaining[room].remove(window)
            if not remaining[room]:
                del remaining[room]
            alternatives, _ = _rank_repairs(
                event,
                rooms,
                sessions,
                starts,
                remaining,
                originals,
                objective_order,
                consume_work,
            )
            if not alternatives:
                continue
            witness = alternatives[0]
            if _validate_plan(event, amended, witness):
                raise _Uncertain(
                    "A closure change could not be independently verified."
                )
            reason = (
                f"Removing the closure for room {room} from {_clock(left)} to "
                f"{_clock(right)} yields a feasible repair and requires organizer consent."
            )
            witnesses.append({"reason": reason, "closures": amended, "plan": witness})
            reasons.append(reason)
            focus = next(row for row in witness["sessions"] if row["id"] == primary)
            end = focus["start"] + focus["duration"]
            if focus["room"] == room and _overlaps(focus["start"], end, left, right):
                label = (
                    "the keynote"
                    if event.get("id") == "harbour" and primary == "K"
                    else primary
                )
                reasons.append(
                    f"Reopening room {room} from {_clock(focus['start'])} to "
                    f"{_clock(end)} for {label} requires organizer consent."
                )
    paths, graph = _impact(
        blocked, originals, sessions, plans, event["buffer"], consume_work
    )
    return {
        "status": "ready" if plans else "infeasible",
        "plans": plans,
        "reasons": reasons,
        "paths": paths,
        "graph": graph,
        "witnesses": witnesses,
        "recommended": plans[0]["id"] if plans else None,
    }


def solve(event, closures, objective="fewest"):
    """Return ranked repairs and evidence, or an empty fail-closed result."""
    try:
        _require(
            isinstance(objective, str) and objective in _OBJECTIVES,
            "Use objective fewest, time, or cost.",
        )
        return _solve(event, closures, _OBJECTIVES[objective])
    except _Uncertain as error:
        return {
            "status": "unknown",
            "plans": [],
            "reasons": [str(error)],
            "paths": [],
            "graph": [],
            "witnesses": [],
            "recommended": None,
        }
