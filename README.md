<div align="center">

# Aftershock

**A recovery console for live events when the schedule breaks.**

[Explore Aftershock](https://aftershock-harbour.vercel.app/) · [Open workbench](https://aftershock-harbour.vercel.app/workbench/) · [Architecture](#architecture) · [Run locally](#run-locally)

</div>

[![Aftershock landing page showing the recovery path visualization](docs/landing.png)](https://aftershock-harbour.vercel.app/)

A room closure affects more than the timetable. A workshop might lose its room, a speaker might run past their departure time, and the volunteer at the old door still needs to know where to send people. Aftershock checks those dependencies, compares feasible repairs, and gives the organizer control over what gets published.

The demo starts at a fictional conference in Mumbai. Halfway through executing an approved plan, two more rooms close. Aftershock invalidates the approval, keeps the completed volunteer assignment, and finds a new plan. An independent attendee page and calendar let you check what actually changed.

## Try the scenario

1. Open the [recovery demo](https://aftershock-harbour.vercel.app/workbench/?demo=1) and **Attendee view** in separate tabs. Keep the default Auditorium A closure and select **Find repairs**.
2. Pick **Hall D · 11:00**, enable **Pause after volunteer redirect**, and approve. Reload to see the saved receipt.
3. Leave **Hall D + Studio B** selected and choose **Replan with closures**. Approve **Move keynote to B · 10:00**. The workshop moves to Seminar C and the original volunteer redirect remains assigned once.
4. Refresh the attendee tab and download the calendar. Back in the console, try **Close all AV rooms** to see what happens when no repair meets the constraints.

| Compare the recovery options | Check what attendees see |
| --- | --- |
| ![Organizer comparing proposed room and time changes](docs/comparison.png) | ![Attendee schedule showing the published locations and calendar download](docs/attendee.png) |
| Compare changed sessions, displaced minutes, affected seats, and room cost. | Open the public schedule without an organizer session and download the current calendar. |

[Workbench](docs/console.png) · [Mobile landing](docs/landing-mobile.png) · [Mobile workbench](docs/console-mobile.png) · [Mobile attendee schedule](docs/attendee-mobile.png)

## What it does

- **Find feasible alternatives.** Account for capacity, AV, room hours, shared people and resources, pinned sessions, and budget. Compare options by disruption, time, or cost.
- **Recover halfway through execution.** Pause after the volunteer redirect, preserve the receipt, and require fresh approval when a later closure changes the plan.
- **Publish and verify.** Commit the schedule, calendar, and sandbox outbox together. Check public room assignments, start times, session identities, and revision numbers.
- **Rehearse a different event.** Import JSON or use the Tidal example. Review is read-only until the organizer applies a proposal and approves its effects.

## Architecture

```mermaid
flowchart LR
    Report[Room closure] --> API[FastAPI]
    Note[Optional incident note] --> Agent[Inkling investigation]
    Agent --> Tools[Read schedule and simulate]
    Tools --> Agent
    Agent --> API
    API --> Solve[Constraint solver]
    Solve --> Compare[Compare repairs]
    Compare --> Approve[Organizer approval]
    Approve --> Commit[Transactional effects and receipts]
    Commit --> Pause[Recover after interruption]
    Pause --> Solve
    Commit --> Public[Public schedule and calendar]
    Public --> Verify[Independent readback]
```

The bounded investigation path can read the schedule, inspect commitments, and simulate alternatives. It checks the evidence behind each extracted closure before the solver receives it. The solver and independent validator enforce the event constraints. Approval binds a specific plan and revision, while retries reuse committed effects. When search reaches its limit, the solver reports an unknown result.

## Tech stack

| Layer | Stack |
| --- | --- |
| Landing, organizer and attendee UI | Next.js static export, React, TypeScript, HTML5 Canvas, Base UI, Lucide, React Bits motion patterns |
| API and planner | Python 3.12, FastAPI, Pydantic, bounded constraint search |
| Persistence | Neon PostgreSQL in production, SQLite locally, Psycopg |
| Optional investigation | Thinking Machines Inkling 2 Small via NVIDIA |
| Calendar and verification | iCalendar, pytest, Playwright, GitHub Actions |
| Hosting | Vercel, with the static Next.js export served by FastAPI |

## Results

| Check | Observed result |
| --- | --- |
| Original synthetic feasibility benchmark | **30/30** matched exhaustive enumeration |
| Expanded synthetic benchmark | **108/108** completed comparisons matched. **12** deliberately budget-limited searches returned unknown. |
| Hard constraints | **0** observed violations across **104** displayed plans |
| Process interruption | A new process resumed after the committed redirect and completed recovery with **one** volunteer assignment. |
| Hosted attendee access | **5/5** repeated guest reads, plus a separate attendee session, reload, and calendar download |

The benchmarks use fictional events. See [the evidence and methodology](docs/phase2.md) and [raw measurements](docs/phase2-results.json). The public demo uses structured incident input. Live inference has its own server-side configuration and remains unverified for this release.

## Run locally

Install Python 3.12 and Node.js 24 or later, then run these commands from PowerShell.

```powershell
git clone https://github.com/PrathamKapoor/Aftershock.git
cd Aftershock
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix web ci --no-audit --no-fund
npm.cmd --prefix web run check
.\Start-Aftershock.cmd --port 8766
```

Open the [landing page](http://127.0.0.1:8766/) or go directly to the [workbench](http://127.0.0.1:8766/workbench/). Local SQLite initializes on startup. A recovery run begins when you open the workbench. For hosting, configure a pooled PostgreSQL connection via the server environment and use `main:app`. `/readyz` reports storage readiness. See [configuration values](.env.example), the [organizer guide](docs/organizer.md), and the [API contract](contracts/v1.md).

<details>
<summary>Run the tests and benchmarks</summary>

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pytest -q
& $python -m eval.baseline
& $python -m eval.phase2
& $python -m eval.restart
& $python -m playwright install chromium
& $python -m qa.production_smoke https://aftershock-harbour.vercel.app/
```

</details>

## Demo scope

Aftershock models one IST event day, up to eight rooms and twelve sessions. Reservations, volunteer assignments, and notices are sandbox records. Guests receive the public schedule and calendar through a read-only link. See [third-party credits](THIRD_PARTY.md).
