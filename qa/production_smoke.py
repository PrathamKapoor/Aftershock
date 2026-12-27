"""External publication smoke test using two organizer/guest browser pairs."""

import argparse
import os
from datetime import UTC, datetime, time, timedelta
from urllib.parse import parse_qs, quote, urljoin, urlsplit
from zoneinfo import ZoneInfo

from icalendar import Calendar
from playwright.sync_api import expect, sync_playwright


def response_json(response):
    if response.status != 200:
        raise AssertionError(f"Unexpected HTTP {response.status} from schedule API")
    return response.json()


def approve(state, wanted, key, pause=False):
    plan = next(p for p in state["plans"] if p["id"] == wanted)
    return dict(
        revision=state["revision"],
        plan_id=wanted,
        digest=plan["digest"],
        key=key,
        effects=["redirect", "reserve", "publish", "outbox"],
        pause=pause,
    )


def inspect_public(guest, origin, state, expected_rooms):
    public = origin + "/api/v1/public/" + quote(state["token"], safe="")
    response = guest.request.get(public + "/schedule")
    published = response_json(response)
    assert "no-store" in response.headers.get("cache-control", "")
    expected = state["event"]
    assert (published["date"], published["revision"]) == (
        expected["date"],
        expected["revision"],
    )
    rows = {row["id"]: row for row in published["sessions"]}
    assert {
        row["id"]: (row["room"], row["start"]) for row in rows.values()
    } == expected_rooms
    for session in expected["sessions"]:
        assert rows[session["id"]] == {
            key: session[key] for key in ("id", "name", "room", "start", "duration")
        }
    calendar = guest.request.get(public + "/calendar.ics")
    assert (
        calendar.status == 200 and "text/calendar" in calendar.headers["content-type"]
    )
    assert "no-store" in calendar.headers.get("cache-control", "")
    entries = Calendar.from_ical(calendar.body()).walk("VEVENT")
    assert len(entries) == len(rows)
    start_of_day = datetime.combine(
        datetime.fromisoformat(expected["date"]).date(),
        time.min,
        ZoneInfo(expected["zone"]),
    )
    seen = set()
    for entry in entries:
        uid, suffix = str(entry["UID"]), f"@{state['id']}.aftershock"
        assert uid.endswith(suffix)
        session_id = uid[: -len(suffix)]
        assert session_id in rows and session_id not in seen
        seen.add(session_id)
        session = rows[session_id]
        assert str(entry["SUMMARY"]) == session["name"]
        assert str(entry["LOCATION"]) == session["room"]
        assert int(entry["SEQUENCE"]) == expected["revision"]
        starts = start_of_day + timedelta(minutes=session["start"])
        assert entry.decoded("DTSTART").astimezone(UTC) == starts.astimezone(UTC)
        assert entry.decoded("DTEND").astimezone(UTC) == (
            starts + timedelta(minutes=session["duration"])
        ).astimezone(UTC)
    return published


def production_origin(value, allow_local):
    parsed = urlsplit(value)
    if (
        parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise ValueError("Use a plain application origin")
    if parsed.scheme == "https" and parsed.hostname:
        return value.rstrip("/")
    if (
        allow_local
        and parsed.scheme == "http"
        and parsed.hostname in ("localhost", "127.0.0.1")
    ):
        return value.rstrip("/")
    raise ValueError("Use an HTTPS origin or pass --allow-local for loopback")


def exercise(browser, origin, reader, pause_seconds, require_shared):
    organizer_a, organizer_b, guest_a, guest_b = [
        browser.new_context() for _ in range(4)
    ]
    contexts = (organizer_a, organizer_b, guest_a, guest_b)
    try:
        ready = response_json(guest_a.request.get(origin + "/readyz"))
        assert ready["ready"]
        if require_shared:
            assert ready["storage"] == "postgresql"
        if reader != origin:
            assert (
                response_json(guest_a.request.get(reader + "/readyz"))["storage"]
                == "postgresql"
            )
        seeds = [
            response_json(ctx.request.post(origin + "/api/v1/runs", data={}))
            for ctx in (organizer_a, organizer_b)
        ]
        first, second = seeds
        assert first["token"] != second["token"] and first["id"] != second["id"]
        base = origin + "/api/v1/runs/" + first["id"]
        assert organizer_b.request.get(base).status == 404
        assert guest_a.request.get(base).status == 404

        def post(action, data):
            return response_json(
                organizer_a.request.post(base + "/" + action, data=data)
            )

        planned = post(
            "incidents",
            dict(
                revision=first["revision"],
                closures=[dict(room="A", start=600, end=840)],
            ),
        )
        assert {p["id"] for p in planned["plans"]} == {"B10", "B11", "D11"}
        old = approve(planned, "D11", "smoke-first", True)
        paused = post("approve", old)
        assert paused["status"] == "paused"
        assert [r["key"] for r in paused["receipts"]] == ["redirect"]
        replanned = post(
            "faults",
            dict(
                revision=paused["revision"],
                closures=[dict(room=room, start=660, end=720) for room in ("D", "B")],
            ),
        )
        assert organizer_a.request.post(base + "/approve", data=old).status == 409
        payload = approve(replanned, "B10", "smoke-second")
        done = post("approve", payload)
        assert done["status"] == "verified"
        assert [r["key"] for r in done["receipts"]].count("redirect") == 1
        assert post("approve", payload) == done
        assert {c["scope"] for c in done["checks"]} == {"database", "in_process_http"}
        page = organizer_a.new_page()
        page.add_init_script(
            "sessionStorage.setItem('aftershock-run-id'," + repr(done["id"]) + ")"
        )
        page.goto(origin + "/workbench/")
        link = page.get_by_role("link", name="Attendee view")
        expect(link).to_be_visible()
        attendee_url = urljoin(origin, link.get_attribute("href"))
        assert parse_qs(urlsplit(attendee_url).query).get("token") == [first["token"]]
        assert urlsplit(attendee_url).path.rstrip("/") == "/attendee"

        published_rooms = {"K": ("B", 600), "W": ("C", 600), "L": ("L", 780)}
        seed_rooms = {"K": ("A", 600), "W": ("B", 600), "L": ("L", 780)}
        public_page = guest_a.new_page()
        public_page.goto(attendee_url)
        expect(public_page.get_by_text("Seminar C", exact=False)).to_be_visible()
        expect(public_page.get_by_text("Studio B", exact=False)).to_be_visible()
        expect(
            public_page.get_by_text(done["event"]["date"], exact=False)
        ).to_be_visible()
        public_page.reload()
        expect(public_page.get_by_text("Seminar C", exact=False)).to_be_visible()
        for i in range(5):
            inspect_public((guest_a, guest_b)[i % 2], reader, done, published_rooms)
            if i == 1:
                # Leave enough time for later requests to use another worker.
                public_page.wait_for_timeout(pause_seconds * 1000)
        with public_page.expect_download() as download:
            public_page.get_by_role("link", name="ADD TO CALENDAR", exact=False).click()
        assert Calendar.from_ical(download.value.path().read_bytes()).walk("VEVENT")
        inspect_public(guest_b, reader, second, seed_rooms)
        assert not guest_a.cookies() and not guest_b.cookies()
        print(
            "PASS External HTTP 5/5, separate attendee browser, reload, downloaded calendar and isolated organizer sessions."
        )
        if reader != origin:
            print(
                "PASS Public schedule and calendar were also read from the second deployment."
            )
    finally:
        for ctx in contexts:
            ctx.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Deployed HTTPS origin")
    parser.add_argument(
        "--reader-url", help="Optional second deployment on the same shared database"
    )
    parser.add_argument(
        "--delay", type=int, default=12, help="Delay between public reads"
    )
    parser.add_argument("--allow-local", action="store_true")
    args = parser.parse_args()
    try:
        origin = production_origin(args.origin, args.allow_local)
        reader = (
            production_origin(args.reader_url, args.allow_local)
            if args.reader_url
            else origin
        )
    except ValueError as error:
        parser.error(str(error))
    if not 0 <= args.delay <= 900:
        parser.error("Delay must be between 0 and 900 seconds")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            exercise(browser, origin, reader, args.delay, not args.allow_local)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
