"""Tiny synthetic comparison. No model inference or external effects."""

import json
import tempfile
import time
from itertools import product
from pathlib import Path
from random import Random

from engine import solve
from service import EFFECTS, Store

SEED = 271226


def cases():
    rng = Random(SEED)
    for i in range(30):
        e = json.loads(Path("contracts/event.json").read_text())
        e["id"] = "tiny"
        e["starts"] = [600]
        e["sessions"] = e["sessions"][1::-1]
        e["rooms"] = e["rooms"][:3]
        a, b, c = e["rooms"]
        flexible, required = e["sessions"]
        if i:
            b["capacity"] = rng.choice([40, 100, 125, 140])
            c["capacity"] = rng.choice([30, 50, 140])
            c["av"] = rng.choice([True, False])
            required["people"] = rng.choice([80, 120])
        yield e, [dict(room=a["id"], start=600, end=660)]


def fits(s, r):
    return r["capacity"] >= s["people"] and r[s["need"]]


def score():
    rows = []
    for i, (event, closures) in enumerate(cases()):
        sessions = event["sessions"]
        rooms = event["rooms"][1:]
        valid = {
            tuple(r["id"] for r in pair)
            for pair in product(rooms, repeat=2)
            if pair[0] != pair[1] and all(fits(s, r) for s, r in zip(sessions, pair))
        }
        picked = []
        for s in sessions:
            picked.append(
                next(
                    (r["id"] for r in rooms if fits(s, r) and r["id"] not in picked),
                    None,
                )
            )
        before = time.perf_counter()
        answer = solve(event, closures)
        ms = (time.perf_counter() - before) * 1000
        got = {
            tuple(
                next(s["room"] for s in p["sessions"] if s["id"] == key)
                for key in ("W", "K")
            )
            for p in answer["plans"]
        }
        ok = (
            bool(valid) == bool(got)
            and got <= valid
            and answer["status"] == ("ready" if valid else "infeasible")
            and all(s["start"] == 600 for p in answer["plans"] for s in p["sessions"])
        )
        rows.append(
            dict(
                case=i,
                held_out=i >= 25,
                feasible=bool(valid),
                greedy=tuple(picked) in valid,
                valid=ok,
                solver_ms=round(ms, 3),
            )
        )
    assert rows[0]["feasible"] and not rows[0]["greedy"]
    return rows


def recovery(restart):
    with tempfile.TemporaryDirectory() as folder:
        store = Store(Path(folder) / "trial.db")
        state = store.create("test")
        i = state["id"]
        state = store.incident("test", i, [dict(room="A", start=600, end=840)], 1)

        def approve(state, plan, pause):
            p = next(p for p in state["plans"] if p["id"] == plan)
            return store.approve(
                "test",
                i,
                dict(
                    plan_id=plan,
                    digest=p["digest"],
                    effects=EFFECTS,
                    key=plan,
                    pause=pause,
                    revision=state["revision"],
                ),
            )

        state = approve(state, "D11", True)
        before = time.perf_counter()
        statements = []
        store.db.set_trace_callback(statements.append)
        state = store.faults(
            "test",
            i,
            dict(
                revision=state["revision"],
                closures=[dict(room=r, start=660, end=720) for r in "DB"],
            ),
        )
        if restart:
            # A restart reissues the same roster write under the same durable key.
            store.db.execute(
                "INSERT OR IGNORE INTO volunteer_roster VALUES(?,?,?)",
                (i, state["event"]["volunteer"], "incident support"),
            )
        state = approve(state, "B10", False)
        result = store.verify("test", i, state["revision"])
        ms = (time.perf_counter() - before) * 1000
        count = store.db.execute("SELECT COUNT(*) FROM volunteer_roster").fetchone()[0]
        store.db.close()
        assert result["status"] == "verified" and count == 1
        return dict(
            restart=restart,
            duplicates=count - 1,
            roster_attempts=sum(
                "INSERT OR IGNORE INTO volunteer_roster" in s for s in statements
            ),
            lunch=next(s for s in result["event"]["sessions"] if s["id"] == "L")[
                "start"
            ],
            checks=sum(c["ok"] for c in result["checks"]),
            ms=round(ms, 3),
        )


if __name__ == "__main__":
    rows = score()
    result = dict(
        seed=SEED,
        n=len(rows),
        feasible=sum(r["feasible"] for r in rows),
        greedy=sum(r["greedy"] for r in rows),
        correct=sum(r["valid"] for r in rows),
        q1=[recovery(False), recovery(True)],
        rows=rows,
    )
    print(json.dumps(result, indent=2))
    assert all(r["valid"] for r in rows)
