from fastapi.testclient import TestClient
from icalendar import Calendar

from app import create_app


def test_recovery(tmp_path):
    path = tmp_path / "test.sqlite"
    client = TestClient(create_app(path))
    seed = client.post("/api/v1/runs", json={}).json()
    url = "/api/v1/runs/" + seed["id"]
    public = "/api/v1/public/" + seed["token"]

    def post(kind, **data):
        r = client.post(url + "/" + kind, json=data)
        assert r.status_code == 200, r.text
        return r.json()

    a = dict(room="A", start=600, end=840)
    first = post("incidents", revision=1, closures=[a])

    def approval(state, room, key, pause):
        p = next(p for p in state["plans"] if p["id"] == room)
        return dict(
            revision=state["revision"],
            plan_id=p["id"],
            digest=p["digest"],
            effects=["redirect", "reserve", "publish", "outbox"],
            key=key,
            pause=pause,
        )

    old = approval(first, "D11", "old", True)
    paused = post("approve", **old)
    assert paused["status"] == "paused" and len(paused["receipts"]) == 1
    new = TestClient(create_app(path))
    assert new.get(url).status_code == 404
    assert new.get(public + "/schedule").json()["revision"] == 1
    new.cookies.update(client.cookies)
    client = new
    state = post(
        "faults",
        revision=paused["revision"],
        closures=[dict(room=r, start=660, end=720) for r in "DB"],
    )
    assert client.post(url + "/approve", json=old).status_code == 409
    assert len(state["plans"]) == 1
    body = approval(state, "B10", "replacement", False)
    done = post("approve", **body)
    assert done["status"] == "verified" and len(done["checks"]) == 7
    assert post("approve", **body) == done
    assert [r["key"] for r in done["receipts"]].count("redirect") == 1
    pub = client.get(public + "/schedule").json()
    assert {s["id"]: s["room"] for s in pub["sessions"]} == {
        "K": "B",
        "W": "C",
        "L": "L",
    }
    items = Calendar.from_ical(client.get(public + "/calendar.ics").content).walk(
        "VEVENT"
    )
    assert len(items) == 3 and all(int(e["sequence"]) == pub["revision"] for e in items)
    assert {str(e["location"]) for e in items} == {"B", "C", "L"}
    failed = post(
        "incidents",
        revision=done["revision"],
        closures=[dict(a, room=r) for r in "ABD"],
    )
    assert failed["status"] == "infeasible" and failed["receipts"] == done["receipts"]
    assert client.get(public + "/schedule").json() == pub
    assert post("reset", revision=failed["revision"])["receipts"] == []
