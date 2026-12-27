import asyncio
import copy
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from icalendar import Calendar, Event

from service.readback import check

FIXTURE = json.loads(
    (Path(__file__).parent.parent / "contracts" / "event.json").read_text(
        encoding="utf-8"
    )
)


def artifacts():
    event = copy.deepcopy(FIXTURE)
    event["revision"] = 3
    state = {"id": "run-123", "token": "token123", "event": event}
    plan = {"id": "p", "sessions": copy.deepcopy(event["sessions"])}
    plan["sessions"][0]["room"] = "D"
    plan["sessions"][0]["start"] = 660
    rows = [
        {k: s[k] for k in ("id", "name", "room", "start", "duration")}
        for s in plan["sessions"]
    ]
    schedule = {
        "name": event["name"],
        "date": event["date"],
        "revision": 3,
        "sessions": rows,
    }
    calendar = Calendar()
    calendar.add("prodid", "-//independent test//")
    calendar.add("version", "2.0")
    for row in rows:
        item = Event()
        start = datetime.fromisoformat(event["date"]).replace(
            tzinfo=ZoneInfo(event["zone"])
        ) + timedelta(minutes=row["start"])
        for key, value in [
            ("uid", row["id"] + "@run-123.aftershock"),
            ("sequence", 3),
            ("summary", row["name"]),
            ("location", row["room"]),
            ("dtstart", start),
            ("dtend", start + timedelta(minutes=row["duration"])),
        ]:
            item.add(key, value)
        calendar.add_component(item)
    return state, plan, schedule, calendar


def run(state, plan, schedule, calendar, status=200):
    seen = []

    def handle(request):
        seen.append(request.url.path)
        if request.url.path.endswith("/schedule"):
            return httpx.Response(status, json=schedule)
        if request.url.path.endswith("/calendar.ics"):
            return httpx.Response(
                status,
                content=calendar if isinstance(calendar, bytes) else calendar.to_ical(),
            )
        raise AssertionError("unexpected path")

    async def execute():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handle), base_url="http://test"
        ) as client:
            return await check(client, state, plan)

    result = asyncio.run(execute())
    assert seen == [
        "/api/v1/public/token123/schedule",
        "/api/v1/public/token123/calendar.ics",
    ]
    assert [x["name"] for x in result] == ["attendee page", "calendar download"]
    for x in result:
        assert datetime.fromisoformat(x["at"]).utcoffset() is not None
    return [x["ok"] for x in result]


def test_valid():
    state, plan, schedule, calendar = artifacts()
    assert run(state, plan, schedule, calendar) == [True, True]


def test_corrupt_calendar_and_http_error():
    state, plan, schedule, calendar = artifacts()
    assert run(state, plan, schedule, b"broken") == [True, False]
    assert run(state, plan, schedule, calendar, 503) == [False, False]


def test_wrong_revision_and_missing_rows():
    state, plan, schedule, calendar = artifacts()
    schedule["revision"] = 2
    assert run(state, plan, schedule, calendar) == [False, True]
    schedule["revision"] = 3
    schedule["sessions"].pop()
    calendar.subcomponents.pop()
    assert run(state, plan, schedule, calendar) == [False, False]


def test_wrong_uid_sequence_room_and_naive_time():
    for field, value in [
        ("uid", "K@other.aftershock"),
        ("sequence", 2),
        ("location", "B"),
        ("dtstart", datetime(2026, 12, 27, 11, 0)),
    ]:
        state, plan, schedule, calendar = artifacts()
        calendar.walk("VEVENT")[0][field] = value
        assert run(state, plan, schedule, calendar) == [True, False], field
