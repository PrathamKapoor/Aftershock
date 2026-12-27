"""Synthetic provider messages. No external model or token required."""

import json

import pytest
from fastapi.testclient import TestClient

from app import create_app
from service import intake


def tool(action, **args):
    if action in ("lookup_schedule", "inspect_commitments") and not args:
        args = {"scope": "current_event"}
    return {
        "tool_calls": [
            dict(
                id=action,
                type="function",
                function=dict(name=action, arguments=json.dumps(args)),
            )
        ]
    }


def answer(**obj):
    return {"content": json.dumps(obj)}


def script(objective, plan, room="A", interval="10:00–14:00"):
    return [
        tool("lookup_schedule"),
        answer(
            closures=[
                dict(
                    room="A",
                    start=600,
                    end=840,
                    room_evidence=room,
                    time_evidence=interval,
                )
            ]
        ),
        tool("simulate", objective=objective),
        answer(objective=objective, recommended=plan),
    ]


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setattr(intake, "configured", lambda: True)
    client = TestClient(create_app(tmp_path / "db"))
    state = client.post("/api/v1/runs", json={}).json()
    return client, "/api/v1/runs/" + state["id"]


@pytest.mark.parametrize(
    "note,obj,choice,room,interval",
    [
        (
            "A closes 10:00–14:00. Keep the keynote at ten if possible",
            "time",
            "B10",
            "A",
            "10:00–14:00",
        ),
        (
            "Auditorium A is closed from 10 to 2. Disturb the fewest sessions",
            "fewest",
            "B11",
            "Auditorium A",
            "10 to 2",
        ),
    ],
)
def test_scripted_choices(run, monkeypatch, note, obj, choice, room, interval):
    client, url = run
    messages = script(obj, choice, room, interval)

    def reply(p, r):
        assert not client.app.state.store.db.in_transaction
        if not len(messages) == 4:
            assert any(
                e["action"] == "investigate"
                for e in client.get(url + "/events").json()["events"]
            )
        return {"choices": [{"message": messages.pop(0)}]}

    monkeypatch.setattr(intake, "_post", reply)
    res = client.post(url + "/incidents", json=dict(revision=1, text=note))
    assert res.status_code == 200, res.text
    state = res.json()
    assert (
        state["recommended"] == choice
        and state["objective"] == obj
        and not state["receipts"]
    )
    assert [o["tool"] for o in state["agent"]["observations"]] == [
        "lookup_schedule",
        "simulate",
    ]
    assert state["agent"]["next_action"] == "review and approve"


def test_clarification_and_confirmed_changes(run, monkeypatch):
    client, url = run
    before = client.get(url + "/events").json()
    note = "A closes 10:00–14:00. The keynote speaker leaves at 11:30. Budget 50 INR."
    for text in (
        "Move it later",
        "A closes 10:00–14:00. Cancel lunch.",
        note,
        "A closes 10:00–14:00. Speaker deadline tomorrow.",
    ):
        res = client.post(url + "/incidents", json=dict(revision=1, text=text))
        assert res.status_code == 422
        if text == note:
            assert res.json()["detail"].startswith("Confirm changes:")
    assert client.get(url + "/events").json() == before
    messages = script("fewest", "B10")
    monkeypatch.setattr(
        intake, "_post", lambda p, r: {"choices": [{"message": messages.pop(0)}]}
    )
    state = client.post(
        url + "/incidents", json=dict(revision=1, text=note, confirm_constraints=True)
    ).json()
    assert (
        state["event"]["budget"] == 5000
        and state["event"]["sessions"][0]["until"] == 690
    )
    assert (
        state["recommended"] == "B10"
        and len(state["plans"]) == 1
        and state["event_version"] == 2
    )
    assert client.get(url + "/export").json()["budget"] == 0


@pytest.mark.parametrize(
    "variant,status",
    [
        ("late", 409),
        ("timeout", 503),
        ("invented", 422),
        ("unranked", 422),
        ("invalid", 503),
    ],
)
def test_no_bad_mutations(run, monkeypatch, variant, status):
    client, url = run
    before = client.get(url).json()
    messages = script(
        "time", {"invented": "F20", "unranked": "D11"}.get(variant, "B10")
    )

    def reply(p, r):
        if variant == "timeout":
            raise RuntimeError("timeout")
        if variant == "invalid":
            return (
                {"choices": [{"message": {"content": "{"}}]}
                if len(messages) < 4
                else {"choices": [{"message": messages.pop(0)}]}
            )
        if variant == "late" and len(messages) == 1:
            assert client.post(url + "/reset", json={"revision": 1}).status_code == 200
        return {"choices": [{"message": messages.pop(0)}]}

    monkeypatch.setattr(intake, "_post", reply)
    res = client.post(
        url + "/incidents",
        json=dict(
            revision=1, text="A closes 10:00–14:00. Keep the keynote at ten if possible"
        ),
    )
    assert res.status_code == status, res.text
    after = client.get(url).json()
    assert (
        after == before
        if variant != "late"
        else after["revision"] == 2 and after["status"] == "initial"
    )


@pytest.mark.parametrize(
    "instruction,obj,choice",
    [
        ("Keep the keynote at 10 AM if possible.", "time", "B10"),
        ("Minimize the number of sessions that need to change.", "fewest", "B11"),
    ],
)
def test_unspecified_window_needs_consent(run, monkeypatch, instruction, obj, choice):
    c, url = run
    note = "Auditorium A is unavailable. " + instruction
    messages = script(obj, choice)
    monkeypatch.setattr(
        intake, "_post", lambda p, r: {"choices": [{"message": messages.pop(0)}]}
    )
    r = c.post(url + "/incidents", json=dict(text=note, revision=1))
    assert (
        r.status_code == 422
        and "10:00–14:00" in r.json()["detail"]
        and len(messages) == 4
    )
    state = c.post(
        url + "/incidents", json=dict(text=note, revision=1, confirm_constraints=True)
    ).json()
    assert state["recommended"] == choice and not state["receipts"]


def test_health_and_readiness(run):
    c, _ = run
    assert c.get("/healthz").json() == {"ok": True}
    assert c.get("/readyz").json()["ready"]
    c.app.state.store.db.close()
    assert c.get("/readyz").status_code == 503
