"""Synthetic opt-in probe for NVIDIA. Never logs prompts, tokens or raw responses."""

import argparse
import json
import os
import time

from event_io import example
from service import agent, intake

from .diagnose_nvidia import metadata


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--send",
        action="store_true",
        help="Allow up to seven requests using the dedicated app key",
    )
    args = p.parse_args()
    observed = []
    responses = []

    def observe(payload, data, status, elapsed, failure):
        key = os.environ["AFTERSHOCK_API_KEY"]
        report = metadata(data, status, payload, key)
        report["elapsed_ms"] = round(elapsed * 1000)
        report["failure"] = report["category"] or failure
        responses.append(report)

    meter = intake.Investigation(
        time.monotonic() + 25, lambda *row: observed.append(row), observe=observe
    )
    report = dict(
        configured=intake.configured(),
        sent=False,
        provider_reached=False,
        identity_returned_and_matched=False,
        accepted_observed_alias=False,
        tool_verified=False,
        recommendation_verified=False,
        deployed_verified=False,
        requests=0,
        responses=responses,
        validation_failure=False,
    )
    if args.send and report["configured"]:
        try:
            result = agent.investigate(
                "A closes 10:00–14:00. Keep the keynote at ten if possible",
                {"event": example("harbour")},
                meter.emit,
                meter=meter,
            )
            tools = [o["tool"] for o in result["observations"]]
            report["tool_verified"] = bool(
                tools
                and tools[0] in ("lookup_schedule", "inspect_commitments")
                and "simulate" in tools
                and result["closures"] == [dict(room="A", start=600, end=840)]
            )
            report["recommendation_verified"] = (
                meter.identity
                and report["tool_verified"]
                and result["objective"] == "time"
                and result["recommended"] == "B10"
            )
        except (RuntimeError, ValueError):
            report["validation_failure"] = True
        report.update(
            sent=meter.requests > 0,
            provider_reached=meter.reached,
            identity_returned_and_matched=meter.identity and not meter.observed_alias,
            accepted_observed_alias=meter.observed_alias,
            requests=meter.requests,
        )
    print(json.dumps(report))
    if not report["configured"] or (
        args.send and not report["recommendation_verified"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
