import json
from copy import deepcopy
from pathlib import Path

import pytest

import engine


@pytest.fixture
def event():
    fixture = Path(__file__).resolve().parents[1] / "contracts" / "event.json"
    return json.loads(fixture.read_text(encoding="utf-8"))


def closure(room, start=600, end=840):
    return {"room": room, "start": start, "end": end}


def sessions(plan):
    return {row["id"]: row for row in plan["sessions"]}


def test_f1_full_day_a_closure_ranks_distinct_keynote_placements(event):
    result = engine.solve(event, [closure("A")])

    assert result["status"] == "ready"
    assert [plan["id"] for plan in result["plans"]] == ["B11", "D11", "B10"]
    by_id = {plan["id"]: plan for plan in result["plans"]}
    assert by_id["B11"]["score"] == by_id["D11"]["score"] == [1, 120, 60, 0]
    assert by_id["B10"]["score"] == [2, 160, 0, 0]
    assert by_id["D11"]["changes"] == ["K"]
    assert by_id["B10"]["changes"] == ["K", "W"]
    assert sessions(by_id["B10"])["W"]["room"] == "C"
    assert ["A", "K", "W"] in result["paths"]
    assert any("closed" in reason for reason in result["reasons"])
    assert all(sessions(plan)["L"] == event["sessions"][2] for plan in result["plans"])
    assert all(
        sessions(plan)[session_id]["room"] in {"B", "C", "D"}
        for plan in result["plans"]
        for session_id in ("K", "W")
    )


def test_f2_d_only_and_d_plus_b_closures_replan_differently(event):
    first_closure = closure("A")
    d_fault = closure("D", 660, 720)
    b_fault = closure("B", 660, 720)
    d_only = engine.solve(event, [first_closure, d_fault])
    both = engine.solve(event, [first_closure, d_fault, b_fault])

    assert d_only["status"] == both["status"] == "ready"
    assert [plan["id"] for plan in d_only["plans"]] == ["B11", "B10"]
    assert [plan["id"] for plan in both["plans"]] == ["B10"]
    assert sessions(both["plans"][0])["K"]["start"] == 600
    assert sessions(both["plans"][0])["W"]["room"] == "C"


def test_f3_infeasible_has_no_mutations_and_names_consent(event):
    closures = [closure(room) for room in ("A", "B", "D")]
    before = deepcopy((event, closures))

    result = engine.solve(event, closures)

    assert result["status"] == "infeasible"
    assert result["plans"] == []
    assert ["A", "K"] in result["paths"]
    assert ["B", "W"] in result["paths"]
    assert any(
        "Reopening room A from 10:00 to 11:00" in reason
        and "requires organizer consent" in reason
        for reason in result["reasons"]
    )
    assert (event, closures) == before


def test_f5_flexible_session_moves_to_leave_sole_av_room(event):
    event["sessions"].append(
        {
            "id": "F",
            "name": "Flexible studio",
            "room": "D",
            "start": 660,
            "duration": 60,
            "people": 20,
            "need": "projector",
            "speaker": "s3",
            "cohort": "studio",
            "until": 720,
            "pinned": False,
        }
    )

    result = engine.solve(event, [closure("A"), closure("B")])

    assert result["status"] == "ready"
    assert [plan["id"] for plan in result["plans"]] == ["D11"]
    placed = sessions(result["plans"][0])
    assert (placed["K"]["room"], placed["K"]["start"]) == ("D", 660)
    assert (placed["W"]["room"], placed["W"]["start"]) == ("C", 600)
    assert (placed["F"]["room"], placed["F"]["start"]) == ("C", 660)
    assert ["A", "K", "F"] in result["paths"]


@pytest.mark.parametrize("field", ["speaker", "cohort"])
def test_shared_people_need_travel_time_between_rooms(event, field):
    event["sessions"][1][field] = event["sessions"][0][field]
    event["buffer"] = 1

    result = engine.solve(event, [closure("A")])

    assert result["status"] == "ready"
    assert [plan["id"] for plan in result["plans"]] == ["B11", "B10"]
    assert any("D11" in reason and "travel" in reason for reason in result["reasons"])
    assert sessions(result["plans"][1])["W"]["start"] == 660


def test_room_cost_breaks_score_tie_before_id_and_budget_is_enforced(event):
    event["rooms"][1]["cost"] = 9
    event["rooms"][3]["cost"] = 1
    event["budget"] = 20

    result = engine.solve(event, [closure("A")])

    assert [plan["id"] for plan in result["plans"]] == ["D11", "B11", "B10"]
    assert [plan["score"][-1] for plan in result["plans"]] == [10, 18, 9]

    event["budget"] = 0
    result = engine.solve(event, [closure("A")])

    assert result["status"] == "infeasible"
    assert any("budget" in reason for reason in result["reasons"])


def test_a_closed_pinned_session_cannot_move(event):
    result = engine.solve(event, [closure("L")])

    assert result["status"] == "infeasible"
    assert result["plans"] == []
    assert any("L (locked)" in reason for reason in result["reasons"])


def test_invalid_room_references_and_incomplete_search_fail_closed(event, monkeypatch):
    result = engine.solve(event, [closure("unlisted")])
    assert result["status"] == "unknown"
    assert result["plans"] == []
    assert "unknown room" in result["reasons"][0]

    monkeypatch.setattr(engine, "_MAX_WORK", 30)
    result = engine.solve(event, [closure("A")])
    assert result["status"] == "unknown"
    assert result["plans"] == []
    assert "Search limit" in result["reasons"][0]


def test_plan_limit_applies_after_complete_ranking(event):
    for room_id in ("E", "F"):
        event["rooms"].append({**event["rooms"][1], "id": room_id})

    result = engine.solve(event, [closure("A")])

    assert result["status"] == "ready"
    assert [plan["id"] for plan in result["plans"]] == ["E10", "F10", "B11"]
