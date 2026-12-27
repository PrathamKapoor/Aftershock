"""Check published HTTP artifacts against the approved plan, independently of the store."""

from datetime import UTC, datetime, time, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

from icalendar import Calendar


def _expected(state, plan):
    event = state["event"]
    sessions = plan["sessions"]
    expected = {
        s["id"]: {k: s[k] for k in ("id", "name", "room", "start", "duration")}
        for s in sessions
    }
    if len(expected) != len(sessions):
        raise ValueError("duplicate planned session")
    return event, expected


def _schedule_ok(payload, state, plan):
    event, expected = _expected(state, plan)
    fields = {"name", "date", "revision", "sessions"}
    if state.get("event_version") is not None:
        fields |= {"city", "zone", "rooms"}
    if not isinstance(payload, dict) or set(payload) != fields:
        return False
    if state.get("event_version") is not None:
        if (
            payload["city"] != event["city"]
            or payload["zone"] != event["zone"]
            or payload["rooms"]
            != [{"id": r["id"], "name": r["name"]} for r in event["rooms"]]
        ):
            return False
    if (
        payload["name"] != event["name"]
        or payload["date"] != event["date"]
        or type(payload["revision"]) is not int
        or payload["revision"] != event["revision"]
    ):
        return False
    rows = payload["sessions"]
    if not isinstance(rows, list) or len(rows) != len(expected):
        return False
    observed = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "id",
            "name",
            "room",
            "start",
            "duration",
        }:
            return False
        if (
            type(row["start"]) is not int
            or type(row["duration"]) is not int
            or row["id"] in observed
        ):
            return False
        observed[row["id"]] = row
    return observed == expected


def _calendar_ok(data, state, plan):
    event, expected = _expected(state, plan)
    calendar = Calendar.from_ical(data)
    if calendar.name != "VCALENDAR":
        return False
    components = calendar.walk("VEVENT")
    if len(components) != len(expected):
        return False
    zone = ZoneInfo(event["zone"])
    local_date = datetime.strptime(event["date"], "%Y-%m-%d").date()
    midnight = datetime.combine(local_date, time.min, tzinfo=zone)
    found = set()
    for item in components:
        uid = str(item["UID"])
        suffix = "@" + state["id"] + ".aftershock"
        if not uid.endswith(suffix):
            return False
        id = uid[: -len(suffix)]
        if id not in expected or id in found:
            return False
        found.add(id)
        row = expected[id]
        if (
            int(item["SEQUENCE"]) != event["revision"]
            or str(item["SUMMARY"]) != row["name"]
            or str(item["LOCATION"]) != row["room"]
        ):
            return False
        start, end = item.decoded("DTSTART"), item.decoded("DTEND")
        if (
            not isinstance(start, datetime)
            or not isinstance(end, datetime)
            or start.utcoffset() is None
            or end.utcoffset() is None
        ):
            return False
        expected_start = midnight + timedelta(minutes=row["start"])
        expected_end = expected_start + timedelta(minutes=row["duration"])
        if start.astimezone(UTC) != expected_start.astimezone(UTC) or end.astimezone(
            UTC
        ) != expected_end.astimezone(UTC):
            return False
    return found == set(expected)


async def check(client, state, plan):
    """Read both public endpoints; return two independent, fail-closed checks."""
    checks = []
    token = quote(str(state.get("token", "")), safe="")
    base = "/api/v1/public/" + token
    for name, path, validator in [
        ("attendee page", "/schedule", _schedule_ok),
        ("calendar download", "/calendar.ics", _calendar_ok),
    ]:
        ok = False
        try:
            response = await client.get(base + path)
            response.raise_for_status()
            artifact = response.json() if name == "attendee page" else response.content
            ok = bool(validator(artifact, state, plan))
        except Exception:
            ok = False
        checks.append({"name": name, "ok": ok, "at": datetime.now(UTC).isoformat()})
    return checks
