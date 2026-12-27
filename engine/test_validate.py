import json
from copy import deepcopy
from pathlib import Path

import pytest

from engine import solve
from engine.validate import validate


@pytest.fixture
def event():
    path = Path(__file__).resolve().parents[1] / "contracts" / "event.json"
    return json.loads(path.read_text(encoding="utf-8"))


def closure(room, start=600, end=840):
    return {"room": room, "start": start, "end": end}


def plan_for(event, plan_id):
    plans = solve(event, [closure("A")])["plans"]
    return next(plan for plan in plans if plan["id"] == plan_id)


def row(plan, name):
    return next(row for row in plan["sessions"] if row["id"] == name)


@pytest.mark.parametrize(
    "closures",
    [
        [closure("A")],
        [closure("A"), closure("D", 660, 720)],
        [closure("A"), closure("D", 660, 720), closure("B", 660, 720)],
    ],
)
def test_solver_fixture_plans_pass_independent_validation(event, closures):
    plans = solve(event, closures)["plans"]
    assert plans
    for plan in plans:
        before = deepcopy((event, closures, plan))
        assert validate(event, closures, plan) == []
        assert (event, closures, plan) == before


def test_pinned_lunch_cannot_be_removed_moved_or_unlocked(event):
    plan = plan_for(event, "D11")
    row(plan, "L").update(start=660, pinned=False)
    reasons = validate(event, [closure("A")], plan)
    assert "Session L changed immutable fields." in reasons
    assert "Pinned session L must keep its original room and time." in reasons

    plan["sessions"].remove(row(plan, "L"))
    assert "Plan is missing original session L." in validate(
        event, [closure("A")], plan
    )


def test_immutable_changes_to_equipment_speaker_and_headcount_are_rejected(event):
    plan = plan_for(event, "D11")
    row(plan, "K").update(room="C", people=50, need="projector", speaker="s2")

    reasons = validate(event, [closure("A")], plan)

    assert "Session K changed immutable fields." in reasons
    assert "Room C lacks capacity for session K." in reasons
    assert "Room C lacks av for session K." in reasons


def test_plan_rows_must_be_unique_and_original(event):
    plan = plan_for(event, "D11")
    plan["sessions"].append(deepcopy(row(plan, "W")))
    assert validate(event, [closure("A")], plan) == ["Duplicate ID W in plan sessions."]
    plan["sessions"][-1]["id"] = "X"
    assert "Plan adds unknown session X." in validate(event, [closure("A")], plan)


def test_half_open_closure_accepts_adjacent_session_and_rejects_overlap(event):
    plan = plan_for(event, "D11")
    assert validate(event, [closure("A"), closure("D", 600, 660)], plan) == []
    reasons = validate(event, [closure("A"), closure("D", 600, 661)], plan)
    assert "Session K intersects a closure in room D." in reasons


def test_solver_plan_is_invalid_after_f3_all_av_rooms_close(event):
    plan = plan_for(event, "D11")
    reasons = validate(event, [closure("A"), closure("B"), closure("D")], plan)

    assert "Session K intersects a closure in room D." in reasons
    assert "Session W intersects a closure in room B." in reasons


def test_rooms_and_start_times_must_be_allowed(event):
    plan = plan_for(event, "D11")
    row(plan, "K").update(room="L", start=630)
    reasons = validate(event, [closure("A")], plan)

    assert "Session K moved to an unlisted start time." in reasons
    assert "Room L is reserved for lunch and cannot host session K." in reasons
    assert "Session K runs outside its scheduled availability in room L." in reasons
    row(plan, "K")["room"] = "Z"
    assert "Session K uses an unknown room." in validate(event, [closure("A")], plan)


def test_av_normalizes_to_projector(event):
    plan = plan_for(event, "D11")
    event["rooms"][1]["projector"] = False
    assert validate(event, [closure("A")], plan) == []

    event["rooms"][1]["av"] = False
    assert "Room B lacks projector for session W." in validate(
        event, [closure("A")], plan
    )


def test_room_speaker_and_cohort_overlaps(event):
    plan = plan_for(event, "D11")
    event["sessions"][1].update(speaker="s1", cohort="all")
    row(plan, "W").update(room="D", start=660, speaker="s1", cohort="all")
    reasons = validate(event, [closure("A")], plan)

    assert "Sessions K and W overlap in room D." in reasons
    assert "Sessions K and W overlap for shared speaker s1." in reasons
    assert "Sessions K and W overlap for shared attendee cohorts." in reasons


def test_shared_speaker_and_cohort_require_travel_buffer(event):
    plan = plan_for(event, "D11")
    event["buffer"] = 10
    event["sessions"][1].update(speaker="s1", cohort="all")
    row(plan, "W").update(speaker="s1", cohort="all")

    reasons = validate(event, [closure("A")], plan)

    assert (
        "Sessions W and K leave too little travel time for shared speaker s1."
        in reasons
    )
    assert (
        "Sessions W and K leave too little travel time for shared attendee cohorts."
        in reasons
    )


def test_changed_ids_score_and_cost_are_recalculated(event):
    plan = plan_for(event, "D11")
    plan["changes"] = ["K", "K"]
    plan["score"] = [1, 120, 0, 0]
    event["rooms"][3]["cost"] = 15
    reasons = validate(event, [closure("A")], plan)

    assert "Room cost 15 paise exceeds the 0-paise budget." in reasons
    assert "Plan changes must list exactly the moved sessions once each." in reasons
    assert "Plan score must equal the recalculated score [1, 120, 60, 15]." in reasons


def test_invalid_reference_inputs_fail_closed(event):
    plan = plan_for(event, "D11")
    assert validate(event, [closure("Z")], plan) == [
        "A closure refers to an unknown room."
    ]
    assert validate(event, [closure("D", 660, 660)], plan) == [
        "Closure for room D has an invalid interval."
    ]
