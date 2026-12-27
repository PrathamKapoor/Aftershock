"""Exercise alternate organizer decisions against the production export."""

import os

from playwright.sync_api import expect, sync_playwright


def exercise(browser):
    p = browser.new_page(viewport={"width": 1366, "height": 768})
    p.set_default_timeout(6500)
    p.goto(os.getenv("DEMO_URL", "http://127.0.0.1:8765").rstrip("/") + "/workbench/")

    def click(name):
        p.get_by_role("button", name=name, exact=True).click()

    def select(field, option):
        p.get_by_role("combobox", name=field).click()
        p.get_by_role("option", name=option, exact=True).click()

    def reset():
        click("Reset")
        confirm = p.get_by_role("alertdialog", name="Reset this run?")
        with p.expect_response(
            lambda response: response.url.endswith("/reset")
        ) as reply:
            confirm.get_by_role("button", name="Reset run", exact=True).click()
        assert reply.value.ok
        expect(
            p.get_by_role("heading", name="Recovery workspace", exact=True)
        ).to_be_visible()

    select("Closed room", "Studio B")
    click("Find repairs")
    click("Move workshop to C · 10:00")
    expect(p.get_by_text("Internal schedule checks passed", exact=True)).to_be_visible()
    reset()
    for choice in ["D", "DB"]:
        click("Find repairs")
        p.get_by_role("button", name="Hall D · 11:00").click()
        p.get_by_role("checkbox").check()
        click("Approve & pause")
        select(
            "Additional closures",
            "Hall D only" if choice == "D" else "Hall D + Studio B",
        )
        click("Replan with closures")
        expect(p.get_by_text("A new approval is needed")).to_be_visible()
        p.reload()
        with p.expect_response(lambda r: r.url.endswith("/incidents")) as res:
            click("Recalculate")
        data = res.value.json()
        assert {c["room"] for c in data["closures"]} == set("A" + choice)
        assert {q["id"] for q in data["plans"]} == (
            {"B10"} if choice == "DB" else {"B10", "B11"}
        )
        assert sum(r["key"] == "redirect" for r in data["receipts"]) == 1
        reset()
    select("Closed room", "Seminar C")
    with p.expect_response(
        lambda response: response.url.endswith("/incidents")
    ) as reply:
        click("Find repairs")
    assert reply.value.status == 422
    expect(p.get_by_text("No published session", exact=False)).to_be_visible()
    print("PASS workshop only, D, DB, recalculation after reload, no impact")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        exercise(b)
        b.close()
