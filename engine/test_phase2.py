import json
from copy import deepcopy
from graphlib import TopologicalSorter
from pathlib import Path

import pytest

import engine
from engine.closures import parse_csv
from engine.validate import validate

_CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"


def fixture(name):
    return json.loads((_CONTRACTS / f"{name}.json").read_text(encoding="utf-8"))


def closure(room, start, end):
    return {"room": room, "start": start, "end": end}


def row(plan, session):
    return next(item for item in plan["sessions"] if item["id"] == session)


@pytest.mark.parametrize(
    ("objective", "first"),
    [("fewest", "B11"), ("time", "B10"), ("cost", "B11")],
)
def test_harbour_objectives_and_second_disruption(objective, first):
    event = fixture("event")
    initial = [closure("A", 600, 840)]
    original = engine.solve(event, initial, objective)
    assert original["recommended"] == first
    assert {plan["id"] for plan in original["plans"]} == {"B10", "B11", "D11"}

    d_fault = [*initial, closure("D", 660, 720)]
    after_d = engine.solve(event, d_fault, objective)
    assert {plan["id"] for plan in after_d["plans"]} == {"B10", "B11"}

    both = [*d_fault, closure("B", 660, 720)]
    after_both = engine.solve(event, both, objective)
    assert after_both["recommended"] == "B10"
    assert [plan["id"] for plan in after_both["plans"]] == ["B10"]
    assert row(after_both["plans"][0], "W")["room"] == "C"
    assert all(validate(event, both, plan) == [] for plan in after_both["plans"])


@pytest.mark.parametrize(
    ("objective", "first", "rank_order"),
    [
        ("fewest", "Reef@10:15", (0, 1, 2, 3)),
        ("time", "Reef@09:15", (2, 0, 1, 3)),
        ("cost", "Deck@10:15", (3, 0, 1, 2)),
    ],
)
def test_tidal_objectives_rank_primary_placements(objective, first, rank_order):
    event = fixture("tidal")
    closures = [closure("Pier", 555, 690)]
    result = engine.solve(event, closures, objective)
    plans = result["plans"]
    assert result["recommended"] == plans[0]["id"]
    assert plans[0]["id"].rsplit("-", 1)[0] == first
    assert len(plans[0]["id"].rsplit("-", 1)[1]) == 16
    assert len(plans) == 3
    assert len(
        {
            (row(plan, "Opening")["room"], row(plan, "Opening")["start"])
            for plan in plans
        }
    ) == len(plans)
    assert all(validate(event, closures, plan) == [] for plan in plans)
    ranks = [tuple(plan["score"][index] for index in rank_order) for plan in plans]
    assert ranks == sorted(ranks)
    if objective == "cost":
        assert plans[0]["score"][3] == 0


@pytest.mark.parametrize("objective", ["fewest", "time", "cost"])
def test_tidal_deck_reef_and_combined_faults(objective):
    event = fixture("tidal")
    pier = closure("Pier", 555, 690)
    deck = closure("Deck", 615, 660)
    reef = closure("Reef", 615, 660)
    for faults, expected in (
        ([deck], {"Reef@09:15", "Reef@10:15"}),
        ([reef], {"Reef@09:15", "Deck@10:15"}),
        ([deck, reef], {"Reef@09:15"}),
    ):
        closures = [pier, *faults]
        result = engine.solve(event, closures, objective)
        assert {plan["id"].rsplit("-", 1)[0] for plan in result["plans"]} == expected
        assert all(validate(event, closures, plan) == [] for plan in result["plans"])


def test_graph_contains_explicit_acyclic_displacement_and_public_artifacts():
    result = engine.solve(fixture("tidal"), [closure("Pier", 555, 690)])
    graph = result["graph"]
    sorter = TopologicalSorter()
    for edge in graph:
        assert set(edge) == {"source", "target", "kind", "label"}
        sorter.add(edge["target"], edge["source"])
    assert set(sorter.static_order()) == {
        end for edge in graph for end in (edge["source"], edge["target"])
    }
    assert {edge["kind"] for edge in graph} == {
        "direct",
        "indirect",
        "locked",
        "artifact",
        "people",
        "retained",
        "corrected",
    }
    assert any(
        edge["kind"] == "direct"
        and edge["target"] == "Opening"
        and "09:15" in edge["label"]
        for edge in graph
    )
    assert any(
        edge["source"] == "Opening"
        and edge["target"] == "Forum"
        and "exclusive resource stream" in edge["label"]
        for edge in graph
    )
    assert any(
        edge["target"] == "Attendee calendar" and edge["kind"] == "artifact"
        for edge in graph
    )


def test_graph_suppresses_reverse_displacement_across_alternatives():
    event = fixture("event")
    event["id"] = "cycle"
    event["redirect_room"] = "Center"
    event["rooms"] = [
        {**event["rooms"][0], "id": room} for room in ("East", "West", "Center")
    ]
    event["sessions"] = [
        {
            **event["sessions"][0],
            "id": key,
            "room": room,
            "speaker": None,
            "cohort": None,
        }
        for key, room in (("Talk", "Center"), ("Studio", "East"), ("Lab", "West"))
    ]
    closed = [closure("Center", 600, 660)]
    schedules = [
        {"Talk": ("East", 600), "Studio": ("West", 600), "Lab": ("East", 660)},
        {"Talk": ("West", 600), "Studio": ("West", 660), "Lab": ("East", 600)},
    ]
    sessions = {item["id"]: item for item in event["sessions"]}
    originals = {
        key: engine._Placement(item["room"], 600, 660) for key, item in sessions.items()
    }
    plans = []
    for label, schedule in zip(("East10", "West10"), schedules, strict=True):
        plan = {
            "id": label,
            "changes": list(sessions),
            "score": [3, 360, 60, 0],
            "sessions": [
                {**item, "room": schedule[key][0], "start": schedule[key][1]}
                for key, item in sessions.items()
            ],
        }
        assert validate(event, closed, plan) == []
        plans.append(plan)

    paths, graph = engine._impact(
        {"Center": [(600, 660)]}, originals, sessions, plans, 0, lambda: None
    )
    assert ["Center", "Talk", "Studio", "Lab"] in paths
    assert ["Center", "Talk", "Lab", "Studio"] in paths
    dependencies = {
        (edge["source"], edge["target"]) for edge in graph if edge["kind"] == "indirect"
    }
    assert ("Studio", "Lab") in dependencies
    assert ("Lab", "Studio") not in dependencies


@pytest.mark.parametrize(
    ("name", "closed"),
    [
        ("event", [closure(room, 600, 840) for room in ("A", "B", "D")]),
        (
            "tidal",
            [
                closure("Pier", 555, 690),
                closure("Deck", 615, 660),
                closure("Reef", 555, 690),
            ],
        ),
    ],
)
def test_infeasible_witnesses_each_verify_one_removed_closure(name, closed):
    event = fixture(name)
    before = deepcopy((event, closed))
    result = engine.solve(event, closed)
    assert (event, closed) == before
    assert result["status"] == "infeasible"
    assert result["recommended"] is None
    assert result["plans"] == []
    assert result["witnesses"]
    for witness in result["witnesses"]:
        amended = witness["closures"]
        assert amended in [
            closed[:index] + closed[index + 1 :] for index in range(len(closed))
        ]
        assert "organizer consent" in witness["reason"]
        assert validate(event, amended, witness["plan"]) == []
        assert validate(event, closed, witness["plan"])


def test_no_witness_when_two_independent_locks_must_change():
    event = fixture("tidal")
    event["sessions"][0]["pinned"] = True
    closed = [closure("Pier", 555, 690), closure("Lobby", 750, 810)]
    result = engine.solve(event, closed)
    assert result["status"] == "infeasible"
    assert result["witnesses"] == []


def test_tidal_room_closing_and_resource_conflict_are_independently_checked():
    event = fixture("tidal")
    closed = [closure("Pier", 555, 690)]
    result = engine.solve(event, closed)
    plan = next(
        plan for plan in result["plans"] if plan["id"].rsplit("-", 1)[0] == "Reef@10:15"
    )
    row(plan, "Forum").update(room="Bay", start=615)
    event["rooms"][1]["closes"] = 659
    reasons = validate(event, closed, plan)
    assert any("availability in room Reef" in reason for reason in reasons)
    assert any("exclusive resource stream" in reason for reason in reasons)
    revised = engine.solve(event, closed)
    assert "Reef@10:15" not in {
        item["id"].rsplit("-", 1)[0] for item in revised["plans"]
    }


def test_arbitrary_primary_room_and_session_identifiers():
    event = fixture("tidal")
    event["id"] = "another_event"
    event["rooms"][0]["id"] = event["redirect_room"] = "First_stage-2"
    event["sessions"][0].update(id="Host_2", room="First_stage-2")
    closures = [closure("First_stage-2", 555, 690)]
    result = engine.solve(event, closures)

    assert result["status"] == "ready"
    assert any(edge["target"] == "Host_2" for edge in result["graph"])
    assert all(validate(event, closures, plan) == [] for plan in result["plans"])


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda event: event["rooms"][0].update(closes=530), "availability"),
        (lambda event: event["rooms"][0].update(id="1Pier"), "ID"),
        (lambda event: event["sessions"][0].update(resource=[]), "resource"),
        (lambda event: event.update(budget=True), "budget"),
        (lambda event: event.update(redirect_room="Unlisted"), "redirect"),
    ],
)
def test_malformed_inputs_fail_closed(change, reason):
    event = fixture("tidal")
    change(event)
    result = engine.solve(event, [closure("Pier", 555, 690)])
    assert result["status"] == "unknown"
    assert result["plans"] == result["graph"] == result["witnesses"] == []
    assert result["recommended"] is None
    assert reason in result["reasons"][0]


def test_objective_and_search_budget_fail_closed(monkeypatch):
    event = fixture("tidal")
    closures = [closure("Pier", 555, 690)]
    assert engine.solve(event, closures, [])["status"] == "unknown"
    monkeypatch.setattr(engine, "_MAX_WORK", 35)
    result = engine.solve(event, closures, "cost")
    assert result["status"] == "unknown"
    assert result["plans"] == result["witnesses"] == []
    assert result["recommended"] is None


def test_closure_csv_accepts_only_configured_room_ids():
    text = "room,start,end\nPier,09:15,11:30\nReef,10:15,11:00\n"
    event = fixture("tidal")
    allowed = (room["id"] for room in event["rooms"])
    assert parse_csv(text, allowed) == [
        closure("Pier", 555, 690),
        closure("Reef", 615, 660),
    ]
    with pytest.raises(ValueError, match="configured room ID in row 3"):
        parse_csv(text, ["Pier"])
    with pytest.raises(ValueError, match="invalid room ID"):
        parse_csv(text, ["Pier", "1Reef"])
