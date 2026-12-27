"""Registered small-domain comparison. No service, model, database or network."""

import json
import math
import random
import statistics
import time
from collections import Counter
from itertools import product
from unittest.mock import patch

import engine
from engine.validate import validate

ORDERS = {"fewest": (0, 1, 2, 3), "time": (2, 0, 1, 3), "cost": (3, 0, 1, 2)}
SEEDS = (27, 1227, 2026)


def inputs(seed):
    rng = random.Random(seed)
    for index in range(40):

        def venue(name, seats, av, opens, cost):
            return dict(
                id=name,
                name=name,
                capacity=seats,
                av=av,
                projector=True,
                opens=opens,
                closes=690,
                cost=cost,
            )

        rooms = [
            venue("Origin", 120, True, 540, 0),
            venue("East", rng.choice([40, 90]), rng.choice([True, False]), 540, 0),
            venue(
                "West",
                rng.choice([40, 90, 120]),
                rng.choice([True, True, False]),
                rng.choice([540, 615]),
                rng.choice([0, 50]),
            ),
        ]
        shared = rng.choice([None, "Stream"])
        sessions = [
            dict(
                id=sid,
                name=sid,
                room=room,
                start=start,
                duration=45,
                people=people,
                need=need,
                until=until,
                pinned=False,
                speaker=None,
                cohort=None,
                resource=shared,
            )
            for sid, room, start, people, need, until in [
                (
                    "Opening",
                    "Origin",
                    555,
                    rng.choice([35, 85]),
                    "av",
                    rng.choice([600, 660]),
                ),
                ("Workshop", "East", 615, 30, "projector", 660),
            ]
        ]
        budget = rng.choice([0, 50, 100])
        if index in (0, 1, 2):
            # Hand cases: no AV, one free replacement at 09:15, then a greedy trap.
            rooms[1:] = [
                venue("East", 90, index > 0, 540, 0),
                venue("West", 90, index == 2, 540, 0),
            ]
            sessions[0].update(until=600, resource=None)
            if index == 2:
                sessions[1].update(start=555, pinned=True, resource=None)
        yield (
            dict(
                version=1,
                id="trial",
                sessions=sessions,
                rooms=rooms,
                buffer=0,
                budget=budget,
                starts=[555, 615],
            ),
            list(ORDERS)[index % 3],
            (index % 10 == 9),
        )


def compare(event, objective):
    # Origin is closed over both starts. Enumerate the other two rooms at both times.
    rooms = event["rooms"][1:]
    choices = list(product(range(2), event["starts"]))
    first, other = event["sessions"]

    def valid(s, p):
        room = rooms[p[0]]
        return (
            room["opens"] <= p[1]
            and p[1] + 45 <= min(room["closes"], s["until"])
            and room["capacity"] >= s["people"]
            and room[s["need"]]
            and (not s["pinned"] or (room["id"], p[1]) == (s["room"], s["start"]))
        )

    def score(a, b):
        if not valid(first, a) or not valid(other, b):
            return None
        if a == b or (first["resource"] and a[1] == b[1]):
            return None
        cost = rooms[a[0]]["cost"] + rooms[b[0]]["cost"]
        if cost > event["budget"]:
            return None
        moves = int(b != (0, other["start"]))
        return [
            1 + moves,
            first["people"] + moves * 30,
            abs(a[1] - 555) + abs(b[1] - other["start"]),
            cost,
        ]

    def rank(pair):
        return tuple(score(*pair)[i] for i in ORDERS[objective]), pair

    feasible = [pair for pair in product(choices, repeat=2) if score(*pair)]
    best = {}
    for pair in sorted(feasible, key=rank):
        best.setdefault(pair[0], pair)
    greedy = next(
        (
            a
            for a in choices
            if valid(first, a) and rooms[a[0]]["cost"] <= event["budget"]
        ),
        None,
    )
    greedy_pair = next(
        (
            (greedy, b)
            for b in [(0, other["start"]), *choices]
            if greedy and score(greedy, b)
        ),
        None,
    )
    return list(best.values())[:3], greedy_pair, score


def run():
    records = []
    for seed in SEEDS:
        for i, (event, objective, timeout) in enumerate(inputs(seed)):
            expected, greedy, score = compare(event, objective)
            if i < 3:
                assert (bool(expected), bool(greedy)) == [
                    (False, False),
                    (True, True),
                    (True, False),
                ][i]
            closures = [{"room": "Origin", "start": 540, "end": 690}]
            with patch.object(engine, "_MAX_WORK", 1 if timeout else 200000):
                start = time.perf_counter_ns()
                result = engine.solve(event, closures, objective)
                latency = (time.perf_counter_ns() - start) / 1e6
            status = "unknown" if timeout else "ready" if expected else "infeasible"
            assert result["status"] == status, (seed, i, result["status"], status)
            returned = []
            for plan in result["plans"]:
                assert validate(event, closures, plan) == []
                assignment = tuple(
                    (["East", "West"].index(s["room"]), s["start"])
                    for s in sorted(plan["sessions"], key=lambda s: s["id"])
                )
                metrics = score(*assignment)
                assert (
                    metrics
                    and plan["score"] == metrics
                    and plan["changes"] == ["Opening", "Workshop"][: metrics[0]]
                )
                returned.append(assignment)
            assert returned == ([] if timeout else expected), (
                seed,
                i,
                returned,
                expected,
            )
            for w in result["witnesses"]:
                assert not validate(event, w["closures"], w["plan"])
            records.append(
                dict(
                    seed=seed,
                    index=i,
                    holdout=i >= 32,
                    objective=objective,
                    oracle=bool(expected),
                    greedy=bool(greedy),
                    status=status,
                    ms=round(latency, 5),
                    plans=len(returned),
                    moves=score(*returned[0])[0] if returned else None,
                    oracle_best=score(*expected[0]) if expected else None,
                    greedy_score=score(*greedy) if greedy else None,
                )
            )

    def summary(rows):
        latency = sorted(x["ms"] for x in rows)
        known = [x for x in rows if x["status"] != "unknown"]
        return dict(
            n=len(rows),
            statuses=dict(Counter(x["status"] for x in rows)),
            oracle_feasible=sum(x["oracle"] for x in rows),
            matched=len(known),
            matched_feasible=sum(x["oracle"] for x in known),
            matched_greedy=sum(x["greedy"] for x in known),
            plans_checked=sum(x["plans"] for x in rows),
            hard_violations=0,
            omitted=0,
            changed_sessions=sum(x["moves"] or 0 for x in rows),
            p50_ms=round(statistics.median(latency), 4),
            p95_ms=round(latency[math.ceil(0.95 * len(rows)) - 1], 4),
        )

    return dict(
        all=summary(records),
        held_out=summary([r for r in records if r["holdout"]]),
        records=records,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
