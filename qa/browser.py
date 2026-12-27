"""Exercise the production build against a separate, unauthenticated attendee context."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("DEMO_URL", "http://127.0.0.1:8765")
OUT = Path(os.getenv("CAPTURES", "output"))
OUT.mkdir(parents=True, exist_ok=True)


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
    page.goto(BASE)

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def snap(name):
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(150)
        page.screenshot(path=OUT / f"{width}-{name}.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), name

    expect(
        page.get_by_role("heading", name="Keep the event moving when the plan changes.")
    ).to_be_visible()
    page.keyboard.press("Tab")
    assert page.evaluate('document.activeElement.matches(":focus-visible")')
    snap("normal")
    link = page.get_by_role("link", name="Attendee view").get_attribute("href")
    guest = browser.new_page(viewport=dict(width=width, height=height))
    guest.goto(BASE + link)
    expect(guest.get_by_text("Auditorium A", exact=False)).to_be_visible()
    button("Find repairs").click()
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
    page.get_by_label("Additional closures").select_option("DB")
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
    page.once("dialog", lambda d: d.accept())
    button("Reset").click()
    expect(
        page.get_by_role("heading", name="Keep the event moving when the plan changes.")
    ).to_be_visible()
    assert not errors, errors
    print(width, "pass", flush=True)
    page.context.close()
    guest.context.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for width, height in [(1440, 900), (390, 844), (768, 1024), (1366, 768)]:
            run(browser, width, height)
        browser.close()
