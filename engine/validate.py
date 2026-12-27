"""Validate a single v1 repair directly against the event and closures."""

import re
from dataclasses import dataclass
from itertools import combinations

_MINUTES_PER_DAY = 1440
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,23}")


@dataclass(frozen=True)
class _Visit:
    session: str
    room: str
    start: int
    end: int
    speaker: str | None
    cohort: str | None
    resource: str | None


def _identifier(value):
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def _integer(value, lower=0, upper=None):
    return type(value) is int and value >= lower and (upper is None or value <= upper)


def _index(rows, label):
    if not isinstance(rows, list):
        raise ValueError(f"{label} must be a list.")
    by_id = {}
    for row in rows:
        if not isinstance(row, dict) or not _identifier(row.get("id")):
            raise ValueError(f"Every row in {label} needs a valid ID.")
        key = row["id"]
        if key in by_id:
            raise ValueError(f"Duplicate ID {key} in {label}.")
        by_id[key] = row
    return by_id


def _reference(event, closures):
    if not isinstance(event, dict) or not _integer(event.get("version"), 1, 1):
        raise ValueError("Expected a v1 event.")
    rooms = _index(event.get("rooms"), "event rooms")
    originals = _index(event.get("sessions"), "original sessions")
    if not rooms or not originals:
        raise ValueError("The event needs rooms and original sessions.")
    if "id" in event and not _identifier(event["id"]):
        raise ValueError("The event has an invalid ID.")
    if event.get("redirect_room") is not None:
        redirect = event["redirect_room"]
        if not _identifier(redirect) or redirect not in rooms:
            raise ValueError("The redirect refers to an unknown room.")

    starts = event.get("starts")
    if not isinstance(starts, list) or not all(
        _integer(start, 0, _MINUTES_PER_DAY - 1) for start in starts
    ):
        raise ValueError("The event has invalid allowed starts.")
    if not _integer(event.get("budget")):
        raise ValueError("The event has an invalid room budget.")
    if not _integer(event.get("buffer"), 0, _MINUTES_PER_DAY):
        raise ValueError("The event has an invalid travel buffer.")

    for room_id, room in rooms.items():
        if not (
            _integer(room.get("opens"), 0, _MINUTES_PER_DAY - 1)
            and _integer(
                room.get("closes", _MINUTES_PER_DAY),
                room["opens"] + 1,
                _MINUTES_PER_DAY,
            )
            and _integer(room.get("capacity"))
            and _integer(room.get("cost"))
            and type(room.get("av")) is bool
            and type(room.get("projector")) is bool
        ):
            raise ValueError(
                f"Room {room_id} has invalid availability, capacity, cost, or equipment."
            )
    for session_id, original in originals.items():
        original_room = original.get("room")
        if not _identifier(original_room) or original_room not in rooms:
            raise ValueError(
                f"Original session {session_id} refers to an unknown room."
            )
        if not (
            _integer(original.get("start"), 0, _MINUTES_PER_DAY - 1)
            and _integer(original.get("duration"), 1, _MINUTES_PER_DAY)
            and original["start"] + original["duration"] <= _MINUTES_PER_DAY
            and _integer(original.get("until"), 1, _MINUTES_PER_DAY)
            and _integer(original.get("people"))
            and type(original.get("pinned")) is bool
        ):
            raise ValueError(
                f"Original session {session_id} has invalid time, headcount, or lock."
            )
        if "need" not in original or original["need"] not in (None, "av", "projector"):
            raise ValueError(
                f"Original session {session_id} has an unknown equipment requirement."
            )
        for key in ("speaker", "cohort"):
            if key not in original or (
                original[key] is not None and not _identifier(original[key])
            ):
                raise ValueError(f"Original session {session_id} has an invalid {key}.")
        resource = original.get("resource")
        if resource is not None and not _identifier(resource):
            raise ValueError(f"Original session {session_id} has an invalid resource.")

    if not isinstance(closures, list):
        raise ValueError("The closures must be a list.")
    closed = {}
    for closure in closures:
        if not isinstance(closure, dict):
            raise ValueError("A closure is missing its room or interval.")
        room, start, end = (closure.get(key) for key in ("room", "start", "end"))
        if not _identifier(room) or room not in rooms:
            raise ValueError("A closure refers to an unknown room.")
        if not (
            _integer(start, 0, _MINUTES_PER_DAY - 1)
            and _integer(end, 1, _MINUTES_PER_DAY)
            and start < end
        ):
            raise ValueError(f"Closure for room {room} has an invalid interval.")
        closed.setdefault(room, []).append((start, end))
    return rooms, originals, set(starts), closed


def _overlap(start, end, other_start, other_end):
    return max(start, other_start) < min(end, other_end)


def _collisions(visits, buffer):
    reasons = []
    for first, second in combinations(sorted(visits, key=lambda visit: visit.start), 2):
        overlapping = _overlap(first.start, first.end, second.start, second.end)
        pair = f"Sessions {first.session} and {second.session}"
        if overlapping and first.room == second.room:
            reasons.append(f"{pair} overlap in room {first.room}.")
        if (
            overlapping
            and first.resource is not None
            and first.resource == second.resource
        ):
            reasons.append(f"{pair} overlap for exclusive resource {first.resource}.")

        shared = []
        if first.speaker is not None and first.speaker == second.speaker:
            shared.append(f"speaker {first.speaker}")
        if (
            first.cohort is not None
            and second.cohort is not None
            and (
                first.cohort == second.cohort or "all" in (first.cohort, second.cohort)
            )
        ):
            shared.append("attendee cohorts")
        for resource in shared:
            if overlapping:
                reasons.append(f"{pair} overlap for shared {resource}.")
            elif first.room != second.room and second.start - first.end < buffer:
                reasons.append(
                    f"{pair} leave too little travel time for shared {resource}."
                )
    return reasons


def validate(event, closures, plan) -> list[str]:
    """Return violations for one complete repair. An empty list means valid."""
    try:
        rooms, originals, starts, closed = _reference(event, closures)
        if (
            not isinstance(plan, dict)
            or not isinstance(plan.get("id"), str)
            or not plan["id"].strip()
        ):
            raise ValueError("The plan needs a valid ID.")
        rows = _index(plan.get("sessions"), "plan sessions")
    except ValueError as error:
        return [str(error)]

    missing = sorted(originals.keys() - rows.keys())
    extra = sorted(rows.keys() - originals.keys())
    reasons = [f"Plan is missing original session {name}." for name in missing]
    reasons.extend(f"Plan adds unknown session {name}." for name in extra)
    changed = set()
    visits = []
    cost = 0
    for key, original in originals.items():
        if key not in rows:
            continue
        revised = rows[key]
        fixed_before = {
            field: value
            for field, value in original.items()
            if field not in {"room", "start"}
        }
        fixed_after = {
            field: value
            for field, value in revised.items()
            if field not in {"room", "start"}
        }
        if fixed_before.keys() != fixed_after.keys() or any(
            type(fixed_after[field]) is not type(value) or fixed_after[field] != value
            for field, value in fixed_before.items()
        ):
            reasons.append(f"Session {key} changed immutable fields.")

        room_id, start = revised.get("room"), revised.get("start")
        if not _identifier(room_id) or room_id not in rooms:
            reasons.append(f"Session {key} uses an unknown room.")
            continue
        if not _integer(start, 0, _MINUTES_PER_DAY - 1):
            reasons.append(f"Session {key} needs an integer start on the event day.")
            continue
        if (room_id, start) != (original["room"], original["start"]):
            changed.add(key)
            if original["pinned"]:
                reasons.append(
                    f"Pinned session {key} must keep its original room and time."
                )
            if start not in starts:
                reasons.append(f"Session {key} moved to an unlisted start time.")

        reserved = rooms[room_id].get("reserved_for")
        if reserved and reserved != key:
            use = next(
                (s["name"].lower() for s in event["sessions"] if s["id"] == reserved),
                reserved,
            )
            reasons.append(
                f"Room {room_id} is reserved for {use} and cannot host session {key}."
            )
        room = rooms[room_id]
        end = start + original["duration"]
        if start < room["opens"] or end > min(
            original["until"], room.get("closes", _MINUTES_PER_DAY)
        ):
            reasons.append(
                f"Session {key} runs outside its scheduled availability in room {room_id}."
            )
        if any(
            _overlap(start, end, left, right) for left, right in closed.get(room_id, ())
        ):
            reasons.append(f"Session {key} intersects a closure in room {room_id}.")
        if original["people"] > room["capacity"]:
            reasons.append(f"Room {room_id} lacks capacity for session {key}.")
        equipment = {"av": room["av"], "projector": room["projector"] or room["av"]}
        need = original["need"]
        if need is not None and not equipment[need]:
            reasons.append(f"Room {room_id} lacks {need} for session {key}.")
        visits.append(
            _Visit(
                key,
                room_id,
                start,
                end,
                original["speaker"],
                original["cohort"],
                original.get("resource"),
            )
        )
        cost += room["cost"]

    reasons.extend(_collisions(visits, event["buffer"]))
    if cost > event["budget"]:
        reasons.append(
            f"Room cost {cost} paise exceeds the {event['budget']}-paise budget."
        )
    if len(visits) == len(originals) and not extra:
        changes = plan.get("changes")
        if not (
            isinstance(changes, list)
            and all(_identifier(key) for key in changes)
            and len(changes) == len(changed)
            and set(changes) == changed
        ):
            reasons.append(
                "Plan changes must list exactly the moved sessions once each."
            )
        score = [
            len(changed),
            sum(originals[key]["people"] for key in changed),
            sum(abs(rows[key]["start"] - originals[key]["start"]) for key in changed),
            cost,
        ]
        offered = plan.get("score")
        if (
            not isinstance(offered, list)
            or not all(type(value) is int for value in offered)
            or offered != score
        ):
            reasons.append(f"Plan score must equal the recalculated score {score}.")
    return reasons
