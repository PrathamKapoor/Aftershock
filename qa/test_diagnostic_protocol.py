import json

from qa import diagnose_nvidia
from service import agent, intake


def test_diagnostic_falls_back_and_labels_json_simulation(monkeypatch, capsys):
    monkeypatch.setenv("AFTERSHOCK_PROTOCOL", "native")
    monkeypatch.setattr(intake, "_calls", 0)
    seen = []

    def provider(payload, remaining):
        seen.append(payload)
        messages = payload["messages"]
        json_mode = payload.get("response_format") == {"type": "json_object"}
        system = " ".join(
            m.get("content") or "" for m in messages if m["role"] == "system"
        )
        if any(m.get("content") == "Reply with READY." for m in messages):
            content = "READY"
        elif len(messages) == 1 and json_mode:
            content = '{"ready":true}'
        elif not json_mode:
            content = "no tool call"
        elif agent._SYSTEM in system:
            content = '{"tool":"simulate","arguments":{"objective":"time"}}'
        elif any(m.get("role") == "assistant" for m in messages):
            content = '{"final":{"room":"Reef"}}'
        else:
            content = '{"tool":"lookup_schedule","arguments":{"scope":"current_event"}}'
        data = {
            "model": intake._MODEL,
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        }
        activity = intake.active.get()
        activity.reached = activity.identity = True
        activity.observe(payload, data, 200, 0.01, None)
        return data

    def investigation(note, state, emit, meter):
        payload = {
            "model": intake._MODEL,
            "messages": [{"role": "system", "content": agent._SYSTEM}],
            "tools": [agent._TOOL],
            "tool_choice": "required",
            **intake.request_options(),
        }
        intake.protocol_post(payload, 1)
        return {
            "closures": [{"room": "A", "start": 600, "end": 840}],
            "objective": "time",
            "recommended": "B10",
            "observations": [{"tool": "simulate"}],
        }

    monkeypatch.setattr(intake, "_post", provider)
    monkeypatch.setattr(agent, "investigate", investigation)
    assert diagnose_nvidia.run("synthetic", "F", "required", None) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert any(row.get("fallback") == "json" for row in rows)
    assert any(row.get("stage") == "D" for row in rows)
    assert any(row.get("stage") == "F" for row in rows)
    assert len(seen) <= 11
    assert intake.protocol_override.get() is None
    assert __import__("os").environ["AFTERSHOCK_PROTOCOL"] == "native"


def test_outgoing_identity_gate_never_dispatches(monkeypatch):
    monkeypatch.setenv("AFTERSHOCK_MODEL", "other/model")

    def forbidden(*args, **kwargs):
        raise AssertionError("unexpected dispatch")

    monkeypatch.setattr(intake.httpx.Client, "post", forbidden)
    assert diagnose_nvidia.run("synthetic", "A", "required", None) == 1


def test_live_cases_use_changed_event_and_require_identity(monkeypatch, capsys):
    import sys

    from qa import live_cases

    monkeypatch.setattr(sys, "argv", ["live_cases", "--send"])
    monkeypatch.setattr(intake, "configured", lambda: True)

    def investigate(note, state, emit, meter):
        if "might close" in note:
            raise ValueError("ambiguous")
        meter.reached = meter.identity = True
        if "Coral" in note:
            assert any(
                r["id"] == "Reef" and r["name"] == "Coral room"
                for r in state["event"]["rooms"]
            )
            return {"closures": [{"room": "Reef", "start": 660, "end": 780}]}
        return {"closures": [{"room": "A", "start": 600, "end": 840}]}

    monkeypatch.setattr(agent, "investigate", investigate)
    assert live_cases.main() == 1
    reports = json.loads(capsys.readouterr().out)["cases"]
    assert [r["passed"] for r in reports] == [True, True, False]


def test_json_protocol_runs_grounded_investigation_offline(monkeypatch):
    import httpx

    from event_io import example

    monkeypatch.setenv("AFTERSHOCK_LIVE", "1")
    monkeypatch.setenv("AFTERSHOCK_API_KEY", "synthetic")
    monkeypatch.setenv("AFTERSHOCK_PROTOCOL", "json")
    monkeypatch.delenv("AFTERSHOCK_MODEL", raising=False)
    monkeypatch.setattr(intake, "_calls", 0)
    envelopes = iter(
        [
            {"tool": "lookup_schedule", "arguments": {"scope": "current_event"}},
            {
                "final": {
                    "closures": [
                        {
                            "room": "A",
                            "start": 600,
                            "end": 840,
                            "room_evidence": "A",
                            "time_evidence": "10:00–14:00",
                        }
                    ]
                }
            },
            {"tool": "simulate", "arguments": {"objective": "time"}},
            {"final": {"objective": "time", "recommended": "B10"}},
        ]
    )
    requests = []

    def post(self, url, **kwargs):
        payload = kwargs["json"]
        requests.append(payload)
        assert payload["model"] == intake._MODEL
        assert payload["response_format"] == {"type": "json_object"}
        assert "tools" not in payload
        return httpx.Response(
            200,
            json={
                "model": intake._MODEL,
                "choices": [{"message": {"content": json.dumps(next(envelopes))}}],
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.Client, "post", post)
    result = agent.investigate(
        "A closes 10:00–14:00. Keep the keynote at ten if possible",
        {"event": example("harbour")},
        lambda *_: None,
    )
    assert result["recommended"] == "B10"
    assert result["closures"] == [{"room": "A", "start": 600, "end": 840}]
    assert result["budget"]["requests"] == 4
    assert len(requests) == 4
