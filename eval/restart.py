"""Compare recovery and idempotent replay after a committed process interruption."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from service import EFFECTS, Error, Store

_OWNER = "restart-evaluation"
_PAUSED_KEY = "first-approval"
_FRESH_KEY = "replacement-approval"
_INTERRUPTED = 73
_ROOT = Path(__file__).resolve().parents[1]


def _say(result):
    print(json.dumps(result, separators=(",", ":")), flush=True)


def _approval(state, plan_id, key, pause=False):
    plan = next(plan for plan in state["plans"] if plan["id"] == plan_id)
    return {
        "revision": state["revision"],
        "plan_id": plan_id,
        "digest": plan["digest"],
        "effects": EFFECTS,
        "key": key,
        "pause": pause,
    }


def _rows(store, run_id):
    def count(table):
        return store.db.execute(
            f"SELECT COUNT(*) FROM {table} WHERE run_id=?", (run_id,)
        ).fetchone()[0]

    return {
        "volunteer_rows": count("volunteer_roster"),
        "outbox_rows": count("outbox"),
        "receipt_rows": count("receipts"),
        "receipts": [
            dict(row)
            for row in store.db.execute(
                "SELECT key,detail FROM receipts WHERE run_id=? ORDER BY rowid",
                (run_id,),
            )
        ],
    }


def _attempts(statements, table):
    return sum(
        " ".join(statement.lower().split()).startswith(
            f"insert or ignore into {table} "
        )
        for statement in statements
    )


def _interrupt(path):
    store = Store(path)
    state = store.create(_OWNER)
    run_id = state["id"]
    state = store.incident(
        _OWNER, run_id, [{"room": "A", "start": 600, "end": 840}], state["revision"]
    )
    request = _approval(state, "D11", _PAUSED_KEY, pause=True)
    trace = []
    store.db.set_trace_callback(trace.append)
    paused = store.approve(_OWNER, run_id, request)
    snapshot = _rows(store, run_id)
    assert paused["status"] == "paused" and paused["selected"] == "D11"
    assert not store.db.in_transaction
    assert snapshot["volunteer_rows"] == snapshot["receipt_rows"] == 1
    assert [row["key"] for row in snapshot["receipts"]] == ["redirect"]
    assert snapshot["outbox_rows"] == 0
    assert _attempts(trace, "volunteer_roster") == 1
    _say(
        {
            "pid": os.getpid(),
            "run_id": run_id,
            "revision": paused["revision"],
            "first_approval": request,
            "snapshot": snapshot,
            "roster_attempts": 1,
        }
    )
    # The committed connection is still live here. Bypass Python cleanup.
    os._exit(_INTERRUPTED)


def _recover(path, paused, replay):
    store = Store(path)
    run_id = paused["run_id"]
    try:
        state = store.read(_OWNER, run_id)
        reopened = _rows(store, run_id)
        assert os.getpid() != paused["pid"]
        assert state["status"] == "paused" and state["selected"] == "D11"
        assert (
            state["revision"] == paused["revision"] and reopened == paused["snapshot"]
        )

        trace = []
        store.db.set_trace_callback(trace.append)
        state = store.faults(
            _OWNER,
            run_id,
            {
                "revision": state["revision"],
                "closures": [
                    {"room": room, "start": 660, "end": 720} for room in ("D", "B")
                ],
            },
        )
        assert state["status"] == "ready"
        assert [plan["id"] for plan in state["plans"]] == ["B10"]
        stale = {
            **paused["first_approval"],
            "revision": state["revision"],
            "pause": False,
        }
        try:
            store.approve(_OWNER, run_id, stale)
        except Error as error:
            assert error.status == 409
        else:
            raise AssertionError(
                "The interrupted approval remained usable after replanning."
            )

        replay_rows = None
        if replay:
            prior = store.db.execute(
                "SELECT volunteer,assignment FROM volunteer_roster WHERE run_id=?",
                (run_id,),
            ).fetchone()
            replay_rows = store.db.execute(
                "INSERT OR IGNORE INTO volunteer_roster VALUES(?,?,?)",
                (run_id, prior["volunteer"], prior["assignment"]),
            ).rowcount
            assert replay_rows == 0

        request = _approval(state, "B10", _FRESH_KEY)
        published = store.approve(_OWNER, run_id, request)
        before_retry = len(trace)
        assert store.approve(_OWNER, run_id, request) == published
        assert _attempts(trace[before_retry:], "outbox") == 0
        assert _attempts(trace[before_retry:], "volunteer_roster") == 0
        verified = store.verify(_OWNER, run_id, published["revision"])
        final = _rows(store, run_id)
        recipients = {
            session["cohort"]
            for session in verified["event"]["sessions"]
            if session["cohort"]
        }
        outbox = [
            tuple(row)
            for row in store.db.execute(
                "SELECT approval_key,recipient FROM outbox WHERE run_id=? ORDER BY recipient",
                (run_id,),
            )
        ]
        assert outbox == [(_FRESH_KEY, recipient) for recipient in sorted(recipients)]
        assert final["volunteer_rows"] == 1 and final["outbox_rows"] == len(recipients)
        assert [row["key"] for row in final["receipts"]] == [
            "redirect",
            f"{_FRESH_KEY}:reserve",
            f"{_FRESH_KEY}:publish",
            f"{_FRESH_KEY}:outbox",
        ]
        assert final["receipt_rows"] == 4 and verified["receipts"] == final["receipts"]
        assert verified["status"] == "verified" and all(
            check["ok"] for check in verified["checks"]
        )
        sessions = {row["id"]: row for row in verified["event"]["sessions"]}
        assert (
            sessions["K"]["room"],
            sessions["K"]["start"],
            sessions["W"]["room"],
        ) == ("B", 600, "C")
        assert (sessions["L"]["room"], sessions["L"]["start"]) == ("L", 780)
        roster_attempts = _attempts(trace, "volunteer_roster")
        outbox_attempts = _attempts(trace, "outbox")
        assert roster_attempts == int(replay) and outbox_attempts == len(recipients)
        return {
            "pid": os.getpid(),
            "status": verified["status"],
            "plan": "B10",
            "roster_attempts": roster_attempts,
            "replay_rows_inserted": replay_rows,
            "outbox_attempts": outbox_attempts,
            "outbox_recipients": sorted(recipients),
            "checks": [check["name"] for check in verified["checks"]],
            "paused_db": reopened,
            "final_db": final,
        }
    finally:
        store.db.close()


def _worker(args, expected_exit, stdin=None):
    child = subprocess.run(
        [sys.executable, "-B", "-m", "eval.restart", *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=_ROOT,
        timeout=30,
    )
    if child.returncode != expected_exit:
        raise RuntimeError(
            f"Worker exited {child.returncode}, wanted {expected_exit}. {child.stderr.strip()}"
        )
    return json.loads(child.stdout)


def evaluate():
    results = {}
    with tempfile.TemporaryDirectory(prefix="restart-", dir=_ROOT / "eval") as folder:
        for label in ("recovery", "idempotent_replay"):
            path = str(Path(folder) / f"{label}.sqlite")
            paused = _worker(["--interrupt", path], _INTERRUPTED)
            result = _worker(["--recover", path, label], 0, stdin=json.dumps(paused))
            result.update(
                interrupted_pid=paused["pid"],
                interruption_exit=_INTERRUPTED,
                paused_roster_attempts=paused["roster_attempts"],
            )
            results[label] = result
    recovery, replay = results["recovery"], results["idempotent_replay"]
    assert (
        recovery["paused_db"] == replay["paused_db"]
        and recovery["final_db"] == replay["final_db"]
    )
    return {"fixture": "harbour", "second_fault_rooms": ["D", "B"], **results}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--interrupt"]:
        _interrupt(sys.argv[2])
    elif sys.argv[1:2] == ["--recover"]:
        _say(
            _recover(
                sys.argv[2], json.load(sys.stdin), sys.argv[3] == "idempotent_replay"
            )
        )
    else:
        _say(evaluate())
