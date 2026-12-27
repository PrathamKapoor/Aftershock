"""Exercise the production build against a separate, unauthenticated attendee context."""

import os
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("DEMO_URL", "http://127.0.0.1:8765")
OUT = Path(os.getenv("CAPTURES", "output"))
OUT.mkdir(parents=True, exist_ok=True)

VIEWPORTS = (
    (320, 720),
    (360, 800),
    (390, 844),
    (430, 932),
    (768, 1024),
    (1024, 768),
    (1280, 720),
    (1366, 768),
    (1440, 900),
    (1920, 1080),
)


def landing(browser):
    page = browser.new_page(
        viewport={"width": 1440, "height": 900}, reduced_motion="reduce"
    )
    mutations = []
    errors = []
    page.on(
        "request",
        lambda request: (
            mutations.append(request.method) if "/api/v1/runs" in request.url else None
        ),
    )
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(BASE + "/")
    expect(
        page.get_by_role(
            "heading", name="Recover an event when the schedule breaks.", exact=True
        )
    ).to_be_visible()
    canvas = page.locator("canvas").first
    expect(canvas).to_be_visible()
    expect(
        page.get_by_text("Updated schedule published", exact=True).first
    ).to_be_visible()
    assert canvas.evaluate("node => node.width > 0 && node.height > 0")
    first_frame = canvas.evaluate("node => node.toDataURL()")
    page.wait_for_timeout(350)
    assert canvas.evaluate("node => node.toDataURL()") == first_frame
    for width, height in VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            "landing",
            width,
        )
    assert not mutations and not errors, (mutations, errors)
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("link", name="Run the recovery demo").first.click()
    expect(page).to_have_url(re.compile(r"/workbench/\?demo=1$"))
    expect(
        page.get_by_role("heading", name="Recovery workspace", exact=True)
    ).to_be_visible()
    page.reload()
    expect(
        page.get_by_role("heading", name="Recovery workspace", exact=True)
    ).to_be_visible()
    for width, height in VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            "workbench",
            width,
        )
    print(
        "PASS landing, reduced motion, demo navigation, route refresh and ten layout widths",
        flush=True,
    )
    page.context.close()


def controls(page):
    room = page.get_by_role("combobox", name="Closed room")
    choices = page.get_by_role("listbox")
    expect(room).to_contain_text("Auditorium A")
    room.focus()
    room.press("ArrowDown")
    expect(choices).to_be_visible()
    page.keyboard.press("Escape")
    expect(choices).not_to_be_visible()
    expect(room).to_be_focused()
    for key, option in (("End", "Courtyard"), ("Home", "Auditorium A")):
        room.press("Enter")
        expect(choices).to_be_visible()
        selected = choices.get_by_role("option", selected=True)
        expect(selected).to_have_attribute("tabindex", "0")
        expect(selected).to_be_focused()
        selected.press(key)
        target = choices.get_by_role("option", name=option, exact=True)
        expect(target).to_have_attribute("tabindex", "0")
        expect(target).to_be_focused()
        target.press("Enter")
        expect(choices).not_to_be_visible()
        expect(room).to_contain_text(option)
    time = page.get_by_role("button", name="From time", exact=True)
    time.click()
    field = page.get_by_role("textbox", name="Enter from time")
    field.fill("25:30")
    field.press("Enter")
    expect(page.get_by_text("Enter a 24-hour time", exact=False)).to_be_visible()
    field.fill("10:07")
    field.press("Enter")
    expect(time).to_contain_text("10:07")
    time.click()
    field.fill("10:00")
    field.press("Enter")
    expect(time).to_contain_text("10:00")


def run(browser, width, height):
    page = browser.new_page(
        viewport=dict(width=width, height=height), reduced_motion="reduce"
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response", lambda r: errors.append(str(r.status)) if r.status >= 400 else None
    )
    page.on(
        "requestfailed",
        lambda r: errors.append((str(r.failure), r.url.split("?")[0].split("/")[-1])),
    )
    page.on(
        "console", lambda m: errors.append(m.text[:160]) if m.type == "error" else None
    )
    page.set_default_timeout(8000)
    page.goto(BASE + "/workbench/")

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def snap(name):
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(150)
        page.screenshot(path=OUT / f"{width}-{name}.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), name

    expect(
        page.get_by_role("heading", name="Recovery workspace", exact=True)
    ).to_be_visible()
    page.keyboard.press("Tab")
    assert page.evaluate('document.activeElement.matches(":focus-visible")')
    snap("normal")
    if width == 1440:
        controls(page)
    link = page.get_by_role("link", name="Attendee view").get_attribute("href")
    guest = browser.new_page(viewport=dict(width=width, height=height))
    guest.goto(BASE + link)
    expect(guest.get_by_text("Auditorium A", exact=False)).to_be_visible()
    button("Find repairs").click()
    expect(page.locator("#workbench-decision")).to_be_focused()
    if width == 390:
        expect(page.get_by_text("Repair options", exact=True)).to_be_in_viewport()
    page.get_by_role("button", name="Hall D · 11:00").click()
    button("before").click()
    button("proposed").click()
    page.get_by_role("checkbox").check()
    snap("compare")
    button("Approve & pause").click()
    expect(page.get_by_text("Reservation on hold")).to_be_visible()
    expect(
        page.locator(".journal").get_by_text(
            "Approval paused after redirect", exact=False
        )
    ).to_be_visible()
    page.reload()
    expect(page.get_by_text("Reservation on hold")).to_be_visible()
    snap("paused")
    page.get_by_role("combobox", name="Additional closures").click()
    page.get_by_role("option", name="Hall D + Studio B", exact=True).click()
    button("Replan with closures").click()
    expect(page.get_by_text("A new approval is needed")).to_be_visible()
    expect(page.get_by_text("Redirect saved", exact=False)).to_be_visible()
    snap("replacement")
    button("Move keynote to B · 10:00").click()
    expect(
        page.get_by_text("Internal schedule checks passed", exact=True)
    ).to_be_visible()
    expect(page.get_by_text("Passed", exact=True)).to_have_count(7)
    snap("verified")
    expect(guest.get_by_text("Seminar C", exact=False)).to_be_visible(timeout=9000)
    expect(guest.get_by_text("Room changed", exact=True)).to_have_count(2)
    expect(guest.get_by_text("Hall D", exact=False)).to_have_count(0)
    assert guest.evaluate("document.documentElement.scrollWidth<=innerWidth")
    guest.screenshot(path=OUT / f"{width}-guest.png", full_page=True)
    button("Close all AV rooms").click()
    expect(page.get_by_text("No feasible room", exact=True)).to_be_visible()
    snap("blocked")
    button("Reset").click()
    confirm = page.get_by_role("alertdialog", name="Reset this run?")
    expect(confirm).to_be_visible()
    if width == 1440:
        page.keyboard.press("Escape")
        expect(confirm).not_to_be_visible()
        expect(button("Reset")).to_be_focused()
        button("Reset").click()
    confirm.get_by_role("button", name="Reset run", exact=True).click()
    expect(
        page.get_by_role("heading", name="Recovery workspace", exact=True)
    ).to_be_visible()
    assert not errors, errors
    print(width, "pass", flush=True)
    page.context.close()
    guest.context.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        landing(browser)
        for width, height in [(1440, 900), (390, 844), (768, 1024), (1366, 768)]:
            run(browser, width, height)
        browser.close()
