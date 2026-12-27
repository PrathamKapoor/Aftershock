"""Drive a changed, imported event through the real HTTP server and export."""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from icalendar import Calendar
from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("DEMO_URL", "http://127.0.0.1:8766")
OUT = Path(os.getenv("CAPTURES", "output"))
OUT.mkdir(exist_ok=True)


def exercise(browser, width):
    ctx = browser.new_context(
        viewport={"width": width, "height": 844}, reduced_motion="reduce"
    )
    page = ctx.new_page()
    page.set_default_timeout(7000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console", lambda m: errors.append(m.text[:100]) if m.type == "error" else None
    )

    def btn(label):
        return page.get_by_role("button", name=label, exact=True)

    def select(field, option):
        page.get_by_role("combobox", name=field).click()
        page.get_by_role("option", name=option, exact=True).click()

    def snap(name):
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=OUT / f"{width}-{name}.png", full_page=True)
        overflow = page.evaluate(
            """() => [innerWidth,document.documentElement.scrollWidth, ...Array.from(document.querySelectorAll("body *")).filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,5).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right])]"""
        )
        assert overflow[1] <= overflow[0], (name, overflow)

    def act(name, endpoint):
        with page.expect_response(lambda r: r.url.endswith("/" + endpoint)) as response:
            btn(name).click()
        assert response.value.ok, response.value.status
        return response.value.json()

    page.goto(BASE + "/workbench/")
    expect(btn("Find repairs")).to_be_visible()
    session = "aftershock-run-id"
    source = page.evaluate("(k)=>sessionStorage.getItem(k)", session)
    page.locator("summary").filter(has_text="Event editor").click()
    btn("Load Tidal example").click()
    field = page.locator("#event-json")
    expect(field).to_have_value(re.compile("Pier"))
    event = json.loads(field.input_value())
    event.update(name="Shoreline Forum", date="2027-02-14", id="shoreline")
    event["rooms"][1]["name"] = "North terrace"
    field.fill(json.dumps(event))
    preview = act("Preview JSON", "import-preview")
    assert preview["event"]["date"] == "2027-02-14"
    state = act("Confirm and create new run", "import")
    root = BASE + "/api/v1/runs/" + state["id"]
    expect(page.get_by_role("combobox", name="Closed room")).to_contain_text(
        "Pier theatre"
    )
    assert (
        ctx.request.get(BASE + "/api/v1/runs/" + source).json()["event"]["id"]
        == "harbour"
    )
    original = ctx.request.get(root + "/export").json()
    assert state["event"] == original
    link = BASE + page.get_by_role("link", name="Attendee view").get_attribute("href")
    guest = browser.new_page(viewport={"width": width, "height": 844})
    guest.goto(link)
    expect(guest.get_by_text("Ocean futures", exact=True)).to_be_visible()
    assert guest.request.get(root).status == 404
    for objective, room, minute in [
        ("Keep start times", "Reef", 555),
        ("Lowest extra cost", "Deck", 615),
        ("Fewest moves", "Reef", 615),
    ]:
        select("Planning objective", objective)
        trial = act("Simulate only", "simulate")
        assert trial["plans"][0]["sessions"][0]["room"] == room
        assert trial["plans"][0]["sessions"][0]["start"] == minute
        assert ctx.request.get(root).json() == state
        expect(btn("Apply preview before approval")).to_be_visible()
        if objective != "Fewest moves":
            btn("Undo simulation").click()
    applied = act("Apply preview before approval", "incidents")
    assert applied["recommended"] == trial["recommended"]
    snap("custom")
    node = (
        page.locator("#session-Opening, #agenda-session-Opening")
        .filter(visible=True)
        .first
    )
    node.focus()
    node.press("Enter")
    expect(page.locator("#connections")).to_have_attribute("open", "")
    expect(page.locator("#connections")).to_contain_text("stream")
    page.locator("#connections summary").click()
    page.get_by_role("checkbox").check()
    paused = act("Approve & pause", "approve")
    assert paused["status"] == "paused" and len(paused["receipts"]) == 1
    page.reload()
    select("Additional closures", "North terrace + Upper deck")
    fresh = act("Replan with closures", "faults")
    assert fresh["plans"][0]["sessions"][0]["start"] == 555 and not fresh["published"]
    assert fresh["receipts"] == paused["receipts"]
    confirm = page.locator(".confirm")
    expect(confirm).to_contain_text("Keep redirect")
    confirm.scroll_into_view_if_needed()
    assert confirm.bounding_box()["height"] < page.viewport_size["height"]
    done = act("Move Ocean futures to Reef · 09:15", "approve")
    assert done["status"] == "verified" and len(done["checks"]) == 7
    assert link.endswith(done["token"])
    guest.reload()
    expect(guest.get_by_text("North terrace", exact=False).first).to_be_visible()
    expect(guest.get_by_text("2027-02-14", exact=False)).to_be_visible()
    guest.screenshot(path=OUT / f"{width}-custom-guest.png", full_page=True)
    download = guest.get_by_role("link", name="ADD TO CALENDAR", exact=False)
    data = guest.request.get(BASE + download.get_attribute("href"))
    assert data.ok
    entries = Calendar.from_ical(data.body()).walk("VEVENT")
    assert len(entries) == len(event["sessions"])
    for s in fresh["plans"][0]["sessions"]:
        item = next(
            x
            for x in entries
            if str(x["UID"]) == s["id"] + "@" + done["id"] + ".aftershock"
        )
        assert str(item["LOCATION"]) == s["room"] and str(item["SUMMARY"]) == s["name"]
        instant = datetime(
            2027, 2, 14, tzinfo=timezone(timedelta(hours=5, minutes=30))
        ) + timedelta(minutes=s["start"])
        assert item.decoded("DTSTART") == instant and item.decoded(
            "DTEND"
        ) == instant + timedelta(minutes=s["duration"])
        assert int(item["SEQUENCE"]) == done["event"]["revision"]
    guest.close()
    btn("Reset").click()
    with page.expect_response(
        lambda response: response.url.endswith("/reset")
    ) as reply:
        page.get_by_role("alertdialog", name="Reset this run?").get_by_role(
            "button", name="Reset run", exact=True
        ).click()
    assert reply.value.ok
    reset = reply.value.json()
    assert reset["event"]["sessions"] == original["sessions"]
    assert not errors, errors
    if width > 1000:
        page.evaluate("document.documentElement.style.zoom='1.5'")
        snap("zoom")
        expect(page.locator("#agenda-session-Opening")).to_be_visible()
        other = ctx.request.post(root + "/reset", data={"revision": reset["revision"]})
        assert other.ok
        btn("Find repairs").click()
        expect(page.get_by_text("Schedule changed", exact=False)).to_be_visible()
        assert ctx.request.get(root).json() == other.json()
        ctx.set_offline(True)
        expect(page.locator(".journal-state")).to_contain_text("RECONNECTING")
        ctx.set_offline(False)
        expect(page.locator(".journal-state")).to_contain_text(
            "CONNECTED", timeout=12000
        )
        created = []
        page.on(
            "request",
            lambda r: (
                created.append(True)
                if r.url.endswith("/runs") and r.method == "POST"
                else None
            ),
        )
        page.route(
            "**/api/v1/runs/*",
            lambda r: r.fulfill(status=503, json={"detail": "Temporary outage"}),
        )
        page.reload()
        expect(btn("Reconnect")).to_be_visible()
        assert (
            not created
            and page.evaluate("(k)=>sessionStorage.getItem(k)", session) == state["id"]
        )
    print(width, "custom recovery, calendar and isolation pass", flush=True)
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as api:
        b = api.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for width in (1366, 390):
            exercise(b, width)
        b.close()
