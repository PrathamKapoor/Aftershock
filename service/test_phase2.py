import copy
import json
from pathlib import Path

import pytest

import engine
from service import EFFECTS, Error, Store, agent, intake

TIDAL = json.loads(
    (Path(__file__).parent.parent / "contracts" / "tidal.json").read_text(
        encoding="utf-8"
    )
)


def solver(event, closures):
    rows = copy.deepcopy(event["sessions"])
    rows[0]["room"] = "Reef" if any(c["room"] == "Deck" for c in closures) else "Deck"
    return {
        "status": "ready",
        "plans": [
            {
                "id": rows[0]["room"],
                "sessions": rows,
                "score": [1, 2, 3, 4],
                "changes": [rows[0]["id"]],
            }
        ],
        "reasons": [],
        "paths": [],
        "graph": [
            {"source": "Pier", "target": "Opening", "kind": "direct", "label": "closed"}
        ],
        "witnesses": [],
        "recommended": rows[0]["room"],
    }


def test_tidal_restart_pause_replan_reset_and_override(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "solve", solver)
    path = tmp_path / "db"
    store = Store(path)
    initial = copy.deepcopy(TIDAL)
    state = store.create("o", TIDAL)
    id = state["id"]
    TIDAL["name"] = "mutated after create"
    assert store.original("o", id) == initial
    c = {"room": "Pier", "start": 555, "end": 690}
    state = store.incident("o", id, [c], 1)
    assert state["recommended"] == "Deck" and state["graph"]
    plan = state["plans"][0]

    def body(state, plan, key, pause):
        return {
            "revision": state["revision"],
            "plan_id": plan["id"],
            "digest": plan["digest"],
            "effects": EFFECTS,
            "key": key,
            "pause": pause,
        }

    state = store.approve("o", id, body(state, plan, "one", True))
    assert state["status"] == "paused" and len(state["receipts"]) == 1
    store.db.close()
    store = Store(path)
    state = store.faults(
        "o",
        id,
        {
            "revision": state["revision"],
            "closures": [{"room": "Deck", "start": 615, "end": 660}],
        },
    )
    assert state["agent"]["previous_plan"] == "Deck"
    plan = state["plans"][0]
    state = store.approve("o", id, body(state, plan, "two", False))
    assert (
        store.public(state["token"])["city"] == "Kochi"
        and store.public(state["token"])["rooms"][0]["id"] == "Pier"
    )
    state = store.verify(
        "o",
        id,
        state["revision"],
        [
            {"name": "attendee page", "ok": True, "at": "test"},
            {"name": "calendar download", "ok": True, "at": "test"},
        ],
    )
    assert state["status"] == "verified" and len(state["checks"]) == 7
    assert len([r for r in state["receipts"] if r["key"] == "redirect"]) == 1
    state = store.reset("o", id, state["revision"])
    assert (
        state["event"]["name"] == initial["name"] and store.original("o", id) == initial
    )
    changed = copy.deepcopy(initial)
    changed["budget"] = 100
    state = store.incident("o", id, [c], state["revision"], event_override=changed)
    assert (
        state["event"]["budget"] == 100
        and store.original("o", id)["budget"] == initial["budget"]
    )
    state = store.reset("o", id, state["revision"])
    assert state["event"]["budget"] == initial["budget"]
    assert all(
        set(x)
        == {"seq", "revision", "at", "source", "action", "status", "detail", "reason"}
        for x in store.events("o", id, 0)["events"]
    )
    TIDAL["name"] = initial["name"]


def test_observe_revision_and_readback_v2(tmp_path):
    from service.readback import _schedule_ok

    store = Store(tmp_path / "db")
    state = store.create("o")
    store.observe(
        "o",
        state["id"],
        1,
        "agent",
        "simulate",
        "ready",
        "Found plans",
        "constraints checked",
    )
    obs = store.events("o", state["id"], 0)["events"][-1]
    assert obs["revision"] == 1 and obs["source"] == "agent"
    with pytest.raises(Error) as exc:
        store.observe("o", state["id"], 0, "a", "b", "c", "d", "e")
    assert exc.value.status == 409
    plan = {"sessions": state["event"]["sessions"]}
    public = store.public(state["token"])
    assert _schedule_ok(public, state, plan)
    del public["city"]
    assert not _schedule_ok(public, state, plan)


def test_agent_changing_observations_and_no_writes(monkeypatch):
    monkeypatch.setattr(intake, "configured", lambda: True)
    monkeypatch.setattr(
        intake,
        "interpret",
        lambda text, event: (
            [{"room": "Pier", "start": 555, "end": 690}],
            ["grounded"],
        ),
    )
    seen = []

    def simulate(event, closures, objective="fewest"):
        seen.append((copy.deepcopy(event), copy.deepcopy(closures), objective))
        return {
            "status": "ready",
            "plans": [
                {
                    "id": objective + "-plan",
                    "score": [len(seen)],
                    "changes": ["Opening"],
                }
            ],
            "reasons": [],
        }

    monkeypatch.setattr(engine, "solve", simulate)

    def call(id, obj):
        return {
            "id": id,
            "type": "function",
            "function": {
                "name": "simulate",
                "arguments": json.dumps({"objective": obj}),
            },
        }

    messages = [
        {"tool_calls": [call("1", "cost")]},
        {"tool_calls": [call("2", "fewest")]},
        {"content": json.dumps({"objective": "fewest", "recommended": "fewest-plan"})},
    ]
    captured = []

    def post(payload, remaining):
        captured.append(copy.deepcopy(payload))
        return {"choices": [{"message": messages.pop(0)}]}

    monkeypatch.setattr(intake, "_post", post)
    state = {
        "event": copy.deepcopy(TIDAL),
        "selected": "old",
        "receipts": [{"key": "redirect", "detail": "done"}],
    }
    before = copy.deepcopy(state)
    emitted = []
    result = agent.investigate(
        "Pier theatre is closed from 9:15 to 11:30", state, lambda *x: emitted.append(x)
    )
    assert (
        state == before
        and result["recommended"] == "fewest-plan"
        and len(result["observations"]) == 2
    )
    assert seen[0][2] == "cost" and seen[1][2] == "fewest"
    assert (
        "cost-plan" in captured[1]["messages"][-1]["content"]
        and "fewest-plan" in captured[2]["messages"][-1]["content"]
    )
    assert (
        result["previous_plan"] == "old"
        and result["receipts"] == state["receipts"]
        and len(emitted) == 3
    )


def test_agent_duplicate_tool_and_ungrounded_selection(monkeypatch):
    monkeypatch.setattr(intake, "configured", lambda: True)
    monkeypatch.setattr(intake, "interpret", lambda text, event: ([], []))
    monkeypatch.setattr(engine, "solve", solver)
    call = {
        "id": "1",
        "type": "function",
        "function": {"name": "simulate", "arguments": '{"objective":"fewest"}'},
    }
    responses = [{"tool_calls": [call]}, {"tool_calls": [call]}]
    monkeypatch.setattr(
        intake, "_post", lambda p, r: {"choices": [{"message": responses.pop(0)}]}
    )
    with pytest.raises(ValueError, match="twice"):
        agent.investigate("incident", {"event": TIDAL}, lambda *args: None)
    responses[:] = [
        {"tool_calls": [call]},
        {"content": '{"objective":"fewest","recommended":"invented"}'},
    ]
    with pytest.raises(ValueError, match="verified"):
        agent.investigate("incident", {"event": TIDAL}, lambda *args: None)


def test_exact_incident_and_generic_room_with_date():
    harbour = json.loads(
        (Path(__file__).parent.parent / "contracts" / "event.json").read_text(
            encoding="utf-8"
        )
    )
    text = "A closes 10:00\u201314:00. Keep the keynote at ten if possible."
    obj = {
        "closures": [
            {
                "room": "A",
                "start": 600,
                "end": 840,
                "room_evidence": "A",
                "time_evidence": "10:00\u201314:00",
            }
        ]
    }
    assert intake._validated(text, harbour, obj) == [
        {"room": "A", "start": 600, "end": 840}
    ]
    assert agent._objective(text) == "time"
    obj = {
        "closures": [
            {
                "room": "Pier",
                "start": 555,
                "end": 690,
                "room_evidence": "Pier",
                "time_evidence": "09:15\u201311:30",
            }
        ]
    }
    assert intake._validated(
        "Pier closes 09:15\u201311:30 on 2026-12-27.", TIDAL, obj
    ) == [{"room": "Pier", "start": 555, "end": 690}]
    with pytest.raises(ValueError, match="event date"):
        intake._validated("Pier closes 09:15\u201311:30 on 2026-12-28.", TIDAL, obj)


def test_store_uses_only_current_verified_agent_recommendation(tmp_path, monkeypatch):
    def multi(event, closures):
        x = solver(event, closures)
        y = copy.deepcopy(x["plans"][0])
        y["id"] = "other"
        x["plans"].append(y)
        return x

    monkeypatch.setattr(engine, "solve", multi)
    s = Store(tmp_path / "db")
    state = s.create("o", TIDAL)
    meta = {
        "recommended": "other",
        "objective": "fewest",
        "observations": [{"id": "obs-1", "tool": "simulate", "summary": "2"}],
    }
    state = s.incident("o", state["id"], [], 1, agent=meta)
    assert (
        state["recommended"] == "other"
        and state["agent"]["observations"][0]["id"] == "obs-1"
    )
    meta["recommended"] = "fabricated"
    with pytest.raises(Error) as exc:
        s.incident("o", state["id"], [], state["revision"], agent=meta)
    assert (
        exc.value.status == 409
        and s.read("o", state["id"])["revision"] == state["revision"]
    )


def test_agent_recommendation_is_bound_to_observed_plan_and_closures(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(engine, "solve", solver)
    from service import _digest

    store = Store(tmp_path / "db")
    state = store.create("o", TIDAL)
    closure = {"room": "Pier", "start": 555, "end": 690}
    plan = solver(state["event"], [closure])["plans"][0]
    agent_result = {
        "objective": "fewest",
        "recommended": plan["id"],
        "recommended_digest": _digest(plan),
        "closures": [closure],
    }
    wrong = copy.deepcopy(agent_result)
    wrong["recommended_digest"] = "not-the-observed-plan"
    with pytest.raises(Error):
        store.incident("o", state["id"], [closure], 1, agent=wrong)
    wrong = copy.deepcopy(agent_result)
    wrong["closures"] = []
    with pytest.raises(Error):
        store.incident("o", state["id"], [closure], 1, agent=wrong)
    state = store.incident("o", state["id"], [closure], 1, agent=agent_result)
    assert state["recommended"] == plan["id"]
