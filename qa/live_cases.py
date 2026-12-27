"""Bounded opt-in synthetic incident checks; print only sanitized outcomes."""

import argparse
import json
import time

from event_io import example
from service import agent, intake


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--send", action="store_true", help="Permit up to 21 provider requests"
    )
    args = parser.parse_args()
    if not args.send or not intake.configured():
        print(json.dumps({"sent": False, "configured": intake.configured()}))
        return 1
    cases = [
        (
            "baseline",
            "harbour",
            "A closes 10:00–14:00. Keep the keynote at ten if possible",
            "A",
            600,
            840,
        ),
        (
            "unfamiliar",
            "tidal",
            "Coral room is closed from 11:00 to 13:00. Minimize cost.",
            "Reef",
            660,
            780,
        ),
        (
            "ambiguous",
            "harbour",
            "A might close sometime in the afternoon.",
            None,
            None,
            None,
        ),
    ]
    reports = []
    for label, event_name, note, room, start, end in cases:
        meter = intake.Investigation(time.monotonic() + 25, lambda *args: None)
        event = example(event_name)
        if label == "unfamiliar":
            next(room for room in event["rooms"] if room["id"] == "Reef")["name"] = (
                "Coral room"
            )
        try:
            result = agent.investigate(note, {"event": event}, meter.emit, meter=meter)
            passed = room is not None and result["closures"] == [
                {"room": room, "start": start, "end": end}
            ]
        except ValueError:
            passed = room is None and meter.reached and meter.identity
        except RuntimeError:
            passed = False
        reports.append(
            {
                "case": label,
                "passed": passed,
                "requests": meter.requests,
                "provider_reached": meter.reached,
                "identity_matched": meter.identity,
            }
        )
    print(
        json.dumps(
            {
                "protocol": __import__("os").getenv("AFTERSHOCK_PROTOCOL", "native"),
                "cases": reports,
            }
        )
    )
    return 0 if all(case["passed"] for case in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
