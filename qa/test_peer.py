"""Independent HTTP acceptance of the Phase 2 recovery workflow."""

import copy
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from icalendar import Calendar

from app import create_app

API = "/api/v1"
EFFECTS = ["redirect", "reserve", "publish", "outbox"]


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "peer.sqlite")
    with TestClient(app) as c:
        yield c
    app.state.store.db.close()


def post(c, path, body, status=200):
    r = c.post(API + path, json=body)
    assert r.status_code == status, (path, r.status_code, r.text)
    return r.json()


def get(c, path):
    r = c.get(API + path)
    assert r.status_code == 200, (path, r.status_code, r.text)
    return r.json()


def imported(c, owner_state, event):
    root = "/runs/" + owner_state["id"]
    preview = post(
        c,
        root + "/import-preview",
        {"revision": owner_state["revision"], "event": event},
    )
    result = post(c, root + "/import", {"revision": owner_state["revision"], **preview})
    assert result["id"] != owner_state["id"] and result["token"] != owner_state["token"]
    return result


def close(c, state, rows, objective="fewest"):
    return post(
        c,
        "/runs/" + state["id"] + "/incidents",
        {"revision": state["revision"], "closures": rows, "objective": objective},
    )


def approve(c, state, plan, key, pause=False):
    return post(
        c,
        "/runs/" + state["id"] + "/approve",
        {
            "revision": state["revision"],
            "plan_id": plan["id"],
            "digest": plan["digest"],
            "effects": EFFECTS,
            "key": key,
            "pause": pause,
        },
    )


def assert_calendar(c, state):
    url = API + "/public/" + state["token"]
    schedule = c.get(url + "/schedule").json()
    response = c.get(url + "/calendar.ics")
    assert response.status_code == 200 and response.headers["content-type"].startswith(
        "text/calendar"
    )
    cal = Calendar.from_ical(response.content)
    items = cal.walk("VEVENT")
    sessions = {s["id"]: s for s in state["event"]["sessions"]}
    assert len(items) == len(sessions) == len(schedule["sessions"])
    assert (
        schedule["date"] == state["event"]["date"]
        and schedule["revision"] == state["event"]["revision"]
    )
    assert (
        schedule["city"] == state["event"]["city"]
        and schedule["zone"] == state["event"]["zone"]
    )
    seen = set()
    base = datetime.fromisoformat(state["event"]["date"]).replace(
        tzinfo=ZoneInfo(state["event"]["zone"])
    )
    for item in items:
        suffix = "@" + state["id"] + ".aftershock"
        uid = str(item["UID"])
        assert uid.endswith(suffix)
        sid = uid[: -len(suffix)]
        assert sid in sessions and sid not in seen
        seen.add(sid)
        row = sessions[sid]
        start = item.decoded("DTSTART")
        end = item.decoded("DTEND")
        assert start.utcoffset() is not None and end.utcoffset() is not None
        assert start == base + timedelta(minutes=row["start"])
        assert end == start + timedelta(minutes=row["duration"])
        assert int(item["SEQUENCE"]) == state["event"]["revision"]
        assert (
            str(item["SUMMARY"]) == row["name"] and str(item["LOCATION"]) == row["room"]
        )
    assert seen == set(sessions)


def test_two_isolated_dates_second_disruption_and_reset(client):
    root = post(client, "/runs", {})
    harbour = get(client, "/examples/harbour")
    harbour["date"] = "2027-02-18"
    tidal = get(client, "/examples/tidal")
    tidal["date"] = "2027-03-09"
    a = imported(client, root, harbour)
    b = imported(client, root, tidal)
    original_a = copy.deepcopy(a["event"])
    assert get(client, "/runs/" + root["id"]) == root
    assert_calendar(client, a)
    assert_calendar(client, b)
    a = close(client, a, [{"room": "A", "start": 600, "end": 840}])
    assert a["status"] == "ready"
    d = next(p for p in a["plans"] if p["id"] == "D11")
    a = approve(client, a, d, "harbour-pause", True)
    assert a["status"] == "paused"
    before_b = get(client, "/runs/" + b["id"])
    a = post(
        client,
        "/runs/" + a["id"] + "/faults",
        {
            "revision": a["revision"],
            "closures": [
                {"room": "D", "start": 660, "end": 720},
                {"room": "B", "start": 660, "end": 720},
            ],
        },
    )
    assert (
        a["status"] == "ready"
        and len([r for r in a["receipts"] if r["key"] == "redirect"]) == 1
    )
    plan = a["plans"][0]
    a = approve(client, a, plan, "harbour-repair")
    assert (
        a["status"] == "verified"
        and len(a["checks"]) == 7
        and all(x["ok"] for x in a["checks"])
    )
    assert_calendar(client, a)
    assert get(client, "/runs/" + b["id"]) == before_b
    b = close(client, b, [{"room": "Pier", "start": 555, "end": 690}])
    assert b["status"] == "ready"
    plan = b["plans"][0]
    b = approve(client, b, plan, "tidal-pause", True)
    assert b["status"] == "paused"
    b = post(
        client,
        "/runs/" + b["id"] + "/faults",
        {
            "revision": b["revision"],
            "closures": [{"room": "Deck", "start": 615, "end": 660}],
        },
    )
    assert b["status"] == "ready"
    b = approve(client, b, b["plans"][0], "tidal-repair")
    assert b["status"] == "verified"
    assert_calendar(client, b)
    assert_calendar(client, a)
    a = post(client, "/runs/" + a["id"] + "/reset", {"revision": a["revision"]})
    assert (
        a["event"]["date"] == "2027-02-18"
        and a["event"]["sessions"] == original_a["sessions"]
    )
    assert get(client, "/runs/" + a["id"] + "/export")["date"] == "2027-02-18"
    assert_calendar(client, a)
    assert_calendar(client, b)


def test_invalid_and_stale_imports_preserve_source(client):
    root = post(client, "/runs", {})
    path = "/runs/" + root["id"]
    event = get(client, "/examples/tidal")
    preview = post(
        client, path + "/import-preview", {"revision": root["revision"], "event": event}
    )
    broken = copy.deepcopy(event)
    broken["rooms"][0]["capacity"] = -1
    post(
        client,
        path + "/import-preview",
        {"revision": root["revision"], "event": broken},
        422,
    )
    changed = copy.deepcopy(preview["event"])
    changed["date"] = "2028-01-02"
    post(
        client,
        path + "/import",
        {"revision": root["revision"], "event": changed, "digest": preview["digest"]},
        409,
    )
    assert get(client, path) == root
    newer = close(client, root, [{"room": "A", "start": 600, "end": 840}])
    post(client, path + "/import", {"revision": root["revision"], **preview}, 409)
    assert get(client, path) == newer


def test_owner_isolation_for_import_export_and_mutations(tmp_path):
    app = create_app(tmp_path / "owners.sqlite")
    with TestClient(app) as alice, TestClient(app) as bob:
        a = post(alice, "/runs", {})
        b = post(bob, "/runs", {})
        path = "/runs/" + a["id"]
        for suffix in ("", "/export", "/events"):
            assert bob.get(API + path + suffix).status_code == 404
        post(bob, path + "/reset", {"revision": a["revision"]}, 404)
        event = get(alice, "/examples/tidal")
        post(
            bob,
            path + "/import-preview",
            {"revision": a["revision"], "event": event},
            404,
        )
        assert get(alice, path) == a and get(bob, "/runs/" + b["id"]) == b
        assert bob.get(API + "/public/" + a["token"] + "/schedule").status_code == 200
    app.state.store.db.close()
