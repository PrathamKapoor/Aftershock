import copy
import sys
import types

import pytest

from service import Error, Store


@pytest.fixture
def setup(tmp_path, monkeypatch):
    def solve(event, closures):
        if len(closures) > 2:
            return {
                "status": "infeasible",
                "plans": [],
                "reasons": ["blocked"],
                "paths": [],
            }
        sessions = copy.deepcopy(event["sessions"])
        sessions[0]["room"] = "D"
        sessions[0]["start"] = 660
        if any(c["room"] == "D" for c in closures):
            sessions[0]["room"] = "B"
            sessions[1]["room"] = "C"
        return {
            "status": "ready",
            "plans": [
                {"id": "D11", "sessions": sessions, "score": [1], "changes": ["K"]}
            ],
            "reasons": [],
            "paths": [],
        }

    monkeypatch.setitem(sys.modules, "engine", types.SimpleNamespace(solve=solve))
    path = tmp_path / "db.sqlite"
    return Store(path), path


def approval(state, key="k", pause=False):
    plan = state["plans"][0]
    return {
        "revision": state["revision"],
        "plan_id": plan["id"],
        "digest": plan["digest"],
        "effects": ["redirect", "reserve", "publish", "outbox"],
        "key": key,
        "pause": pause,
    }


def test_pause_resume_restart_and_verify(setup):
    s, path = setup
    state = s.create("owner")
    id = state["id"]
    token = state["token"]
    state = s.incident(
        "owner", id, [{"room": "A", "start": 600, "end": 840}], state["revision"]
    )
    request = approval(state, pause=True)
    state = s.approve("owner", id, request)
    assert state["status"] == "paused" and len(state["receipts"]) == 1
    assert s.approve("owner", id, request) == state
    s.db.close()
    s = Store(path)
    request["revision"] = state["revision"]
    request["pause"] = False
    state = s.approve("owner", id, request)
    assert len(state["receipts"]) == 4 and s.public(token)["sessions"][0]["room"] == "D"
    assert s.approve("owner", id, request) == state
    state = s.verify("owner", id, state["revision"])
    assert state["status"] == "verified", state["checks"]
    assert all(c["ok"] for c in state["checks"])
    assert b"BEGIN:VEVENT" in s.calendar(token)
    with pytest.raises(Error) as e:
        s.read("other", id)
    assert e.value.status == 404


def test_replan_cancels_approval_and_corruption(setup):
    s, path = setup
    state = s.create("o")
    id = state["id"]
    state = s.incident("o", id, [{"room": "A", "start": 600, "end": 840}], 1)
    old = approval(state, pause=True)
    state = s.approve("o", id, old)
    state = s.faults(
        "o",
        id,
        {
            "revision": state["revision"],
            "closures": [{"room": "D", "start": 660, "end": 720}],
        },
    )
    old.update(revision=state["revision"], pause=False)
    with pytest.raises(Error) as e:
        s.approve("o", id, old)
    assert e.value.status == 409 and len(state["receipts"]) == 1
    state = s.approve("o", id, approval(state, "new"))
    assert state["event"]["sessions"][0]["room"] == "B"
    s.db.execute("UPDATE projections SET calendar=? WHERE run_id=?", (b"corrupt", id))
    state = s.verify("o", id, state["revision"])
    assert (
        state["status"] == "failed"
        and not next(c for c in state["checks"] if c["name"] == "calendar")["ok"]
    )
    assert len(state["receipts"]) == 4
    assert s.db.execute("SELECT count(*) FROM volunteer_roster").fetchone()[0] == 1
    assert (
        s.db.execute(
            "SELECT count(*) FROM receipts WHERE key=?", ("redirect",)
        ).fetchone()[0]
        == 1
    )


def test_stale_reset_and_events(setup):
    s, _ = setup
    state = s.create("o")
    id = state["id"]
    state = s.incident("o", id, [], 1)
    with pytest.raises(Error) as e:
        s.reset("o", id, 1)
    assert e.value.status == 409
    state = s.reset("o", id, state["revision"])
    assert state["status"] == "initial" and state["closures"] == []
    events = s.events("o", id, 0)["events"]
    assert len(events) == 3 and s.events("o", id, events[-1]["seq"]) == {"events": []}


def test_new_key_after_success_does_not_duplicate_and_reset_clears(setup):
    s, _ = setup
    state = s.create("o")
    id = state["id"]
    state = s.incident("o", id, [], state["revision"])
    state = s.approve("o", id, approval(state, "first"))
    retry = approval(state, "another")
    assert s.approve("o", id, retry) == state
    assert s.db.execute("SELECT count(*) FROM approvals").fetchone()[0] == 1
    count = s.db.execute("SELECT count(*) FROM outbox").fetchone()[0]
    assert count == len(
        {x["cohort"] for x in state["event"]["sessions"] if x.get("cohort")}
    )
    state = s.reset("o", id, state["revision"])
    assert not state["receipts"]
    for table in ("approvals", "receipts", "outbox", "volunteer_roster"):
        assert s.db.execute("SELECT count(*) FROM " + table).fetchone()[0] == 0


def test_paused_cannot_verify_successfully(setup):
    s, _ = setup
    state = s.create("o")
    id = state["id"]
    state = s.incident(
        "o", id, [{"room": "A", "start": 600, "end": 840}], state["revision"]
    )
    state = s.approve("o", id, approval(state, pause=True))
    state = s.verify("o", id, state["revision"])
    assert state["status"] == "failed"
    assert not next(c for c in state["checks"] if c["name"] == "outbox")["ok"]
