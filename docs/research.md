# What is worth demonstrating?

The testable claim is narrow. After a room becomes unavailable between an approved redirect and a reservation, the organizer can keep the assignment, authorize a different repair and check the attendee artifacts. Existing systems address substantial parts of this problem. The following are public documentation observations from 26 December 2026. No competing service was purchased, installed or benchmarked.

| Evidence | Overlap | Gap and adoption decision |
|---|---|---|
| [Sessionboard](https://www.sessionboard.com/capabilities/ai-agenda/) | AI agenda building and multi-track scheduling | A commercial integration would require account and data access. No claim of novelty for agenda generation. |
| [pretalx](https://docs.pretalx.org/user/schedule/) | Rooms, a schedule editor, versioning and publication | An integration could target a schedule version. API mapping and consent would be required. Keep a separate read-only public projection. |
| [Luma](https://help.luma.com/p/updating-event-information) | Guest notification prompts and calendar changes for qualifying updates | Real delivery needs an authorized event. Keep notices in a sandbox and verify an ICS download. |
| [Zoho Backstage](https://www.zoho.com/backstage/event-content-management.html) and [LASSO](https://www.lasso.io/rundown) | Event content coordination and live rundown updates | Useful comparison for operator visibility. No connectors or vendor credentials used. |
| [Timefold](https://docs.timefold.ai/timefold-solver/latest/responding-to-change/non-disruptive-replanning) and [university timetabling research](https://arxiv.org/abs/2008.12342) | Pinning and minimizing disruption are established goals | A solver runtime would add integration work. Test changes and locks directly in a tiny bounded search. |
| [PyconUK](https://github.com/PyconUK/ConferenceScheduler), [Conference Schedule Optimizer](https://github.com/marketdesignresearch/Conference-Schedule-Optimizer), [OR-Tools](https://developers.google.com/optimization/assignment/assignment_teams) | Scheduling and constrained assignment baselines | Input and objective adaptation required. No copied solver implementation. Use exhaustive evaluation on two-session cases. |

The reviewed sources do not establish whether a competing product preserves a completed volunteer assignment and independently checks both downloads in this particular failure trace. Absence of evidence is inconclusive. Sched's conflict guide and independent operational claims about AssistMi were not verified. No prior-art source code was imported. Third-party software licenses beyond the dependencies in use were not assessed for reuse.

## Experiment

Seed 271226. The solver and a separate Cartesian enumerator use the same synthetic inputs. The enumerator handles two simultaneous one-hour sessions, one flexible and one requiring AV, and two candidate rooms. The flexible session goes first for the greedy baseline. This deliberately stresses a weak ordering. It is not a comparison with a tuned scheduling service. Cases 25–29 are marked for evaluation. No solver tuning used these labels. This was a local check without a separate external evaluator.

An explicit control repeats the roster insert with the same durable key after the interruption. The constrained path checks the completed roster first. Count duplicate business records separately from attempted inserts. Both runs retain a single redirect, lunch at 13:00 and five store checks. Retrying the idempotent insert also produces zero duplicates. Only the repeat attempt differs. This control simulates the repeated action, not a complete system restart. A separate API test reopens the SQLite database mid-run. Single-run timings include cold imports and support no speed claim.

Run `python -m eval.baseline` for rows and elapsed times. The retained [raw result](benchmark.json) measures synthetic planning and sandbox recovery only. No live interpretation was scored.
