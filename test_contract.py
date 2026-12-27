import json
from pathlib import Path

from engine import solve


def test_three():
    e = json.loads(Path("contracts/event.json").read_text())
    result = solve(e, [dict(room="A", start=600, end=840)])

    def at(plan, id):
        return next(s for s in plan["sessions"] if s["id"] == id)

    assert {(at(p, "K")["room"], at(p, "K")["start"]) for p in result["plans"]} == {
        ("B", 600),
        ("B", 660),
        ("D", 660),
    }
    assert all(at(p, "L") == e["sessions"][2] for p in result["plans"])
