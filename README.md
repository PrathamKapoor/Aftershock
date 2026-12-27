# Aftershock

When an auditorium closes, fixing a spreadsheet is only the first step. An organizer also needs to know whether the volunteer at the door, the public schedule and the downloadable calendar agree. Aftershock lets an organizer rehearse that recovery at Harbour Summit, a fictional campus event in Mumbai.

**Try the public demo.** Open the [Aftershock organizer console](https://aftershock-harbour.vercel.app/). The hosted demo persists organizer runs and public schedules in PostgreSQL. Structured input works without credentials. Reservations, volunteer assignments and queued notices are sandbox records. No guest messages are sent.

![Choosing Hall D while keeping the workshop in place](docs/comparison.png)

## Try the recovery in 30 seconds

1. Open the console and **Attendee view** in separate tabs. Keep the default 10:00–14:00 Auditorium A closure. Select **Find repairs**.
2. Select **Hall D · 11:00**, check **Pause after volunteer redirect** and choose **Approve & pause**. Reload if you want to confirm the receipt survives.
3. Keep **Hall D + Studio B** selected and choose **Replan with closures**. Approve **Move keynote to B · 10:00**. The workshop moves to Seminar C. The redirect remains assigned once and lunch stays at 13:00.
4. Compare the attendee tab after its five-second refresh and download the calendar. Try **Close all AV rooms**. Publication stops. **Reset** clears this demo's effects.

Repeat using **Hall D only** to see Studio B remain available at 11:00. Open **Why affected?** for dependencies or **Constraint details** for rejections. **Closure CSV** replaces the entire list after confirmation and accepts the downloadable CSV template, up to 12 rows and 4 KiB.

## Change the scenario

- Select **Simulate only** with **Keep start times**. B at 10:00 displaces the workshop. Undo to leave receipts and the public schedule untouched. After applying a repair proposal, use **Add closure** to test another room before approval.
- Open **Events** or expand the event editor. Load **Tidal**, change a capacity and preview the JSON. Confirm to start a separate run. Closing Pier at 09:15 tests a shared stream, 45-minute sessions and three different priorities. Inspect the [custom venue](docs/custom.png).
- For the exact schema, supported notes and API requests see [the organizer guide](docs/organizer.md). The [evidence record](docs/phase2.md) separates synthetic experiments from real provider access.

## Windows quick start

Extract this package into a fresh directory. Keep the original project, SQLite run and Git index separate. With Python 3.12 on PATH run the following in that directory. The prebuilt rehearsal ZIP includes web/out. From source, first build the console using the Node steps below. The first launch needs network access for Python dependencies.

```powershell
.\Start-Aftershock.cmd --port 8766
```

Visit http://127.0.0.1:8766/ and stop with Ctrl+C. Starting without --live explicitly selects manual mode. For the agent path, confirm provider access and quota first. The following command will make up to seven NVIDIA calls for a fictional incident before serving. Later AI notes also use provider quota. Use the dedicated server key at the hidden prompt. Avoid putting secrets in the command, frontend or repository.

```powershell
.\Start-Aftershock.cmd --live --port 8766
```

The launcher sets the endpoint, model and AFTERSHOCK_LIVE flag for this process. It requires a grounded lookup, a simulation and a verified B10 recommendation. It stops on failure. Once it passes, choose **Use AI note**, inspect the example, then **Find repairs**. Verify the tool trace before recording. This probe does not certify ongoing provider availability. On a hosted service the launcher is bypassed. Set all four variables explicitly, including AFTERSHOCK_LIVE=1. The existing Render blueprint defaults to manual mode.

## Local setup

Use Python 3.12.10, Node 24.21.0 and npm 11.19.0. In PowerShell from the project root run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
Set-Location web
npm.cmd ci --no-audit --no-fund
npm.cmd run check
Set-Location ..
.\.venv\Scripts\python.exe -m uvicorn app:create_app --factory --host 127.0.0.1 --port 8766 --no-access-log
```

Open [the local console](http://127.0.0.1:8766/). The app creates its SQLite tables on startup. Each new run copies [the fixture](contracts/event.json). Rebuild the static export after frontend edits. Keep one server process. For a separate database, set `AFTERSHOCK_DB` to a writable file path before starting the server.

## How it works

```mermaid
flowchart LR
    Input[Closure form or CSV] --> API[FastAPI]
    Note[Optional incident note] --> Agent[Inkling investigator]
    Agent --> Tools[Read schedule, commitments and simulations]
    Tools --> Agent
    Agent --> API
    API --> Solver[Bounded search]
    Solver --> Preview[Compare proposed changes]
    Preview --> Approval[Organizer approval]
    Approval --> Store[PostgreSQL in production, SQLite locally]
    Store --> Pause[Optional reservation pause]
    Pause --> API
    Store --> Public[Public schedule and calendar]
    Public --> Verify[Read-back checks]
    Verify --> API
```

The optional interpreter chooses one or both distinct read-only schedule and commitments lookups and proposes explicit closures. The server validates evidence, times and room IDs. It can then simulate distinct objectives, inspect returned metrics and select a verified plan. The model has no write tool. The solver checks availability, AV, capacity, shared people, time limits, room costs and pinned work. The default order is changed sessions, summed session seats, absolute minutes displaced and total room cost. Time and cost objectives change the first term. A separate validator checks the proposed assignment at approval. Exhausting the search budget yields an unknown result.

The owner cookie and the read-only attendee link have separate scopes. The organizer approves a digest, revision and named effects. The pause leaves a committed volunteer record before the reservation. Changing availability invalidates the old approval. The next plan reuses the roster record. A repeated request with the same key returns existing results. The reservation, public artifacts and sandbox outbox are committed together.

Seven checks in the standard example cover the roster, reservation, stored projection, stored calendar, outbox, public JSON and downloaded calendar. The final two use HTTP requests inside the application process. Browser tests separately inspect the rendered attendee page. Verification compares session identities, rooms, times and sequence numbers. A failed calendar can be reissued against the same approval after checking the schedule still matches. A notice in the outbox is evidence of queuing only.

## Test and reproduce

With the app running, use another PowerShell window from the same directory.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pytest -q
& $python -m ruff check --isolated --select E4,E7,E9,F,I --exclude web .
& $python -m eval.baseline
& $python -m eval.phase2
& $python -m eval.restart
$env:DEMO_URL = "http://127.0.0.1:8766"
& $python -m playwright install chromium
& $python qa/browser.py
& $python qa/branches.py
& $python qa/judge.py
```

For an existing compatible browser, set `CHROMIUM_PATH` to its executable and omit the download. `DEMO_URL` and `CAPTURES` override the browser test defaults. Captures go into ignored output. See [API examples](contracts/v1.md), [research notes](docs/research.md) and [raw measurements](docs/benchmark.json).

**Synthetic comparison.** The planner matched the tiny enumerator on 30/30 feasibility cases, including 16 feasible schedules. Flexible-first greedy found 1/16 feasible schedules. Case 9 was a tie. This intentionally difficult ordering does not establish performance on real events. Both redirect strategies had zero duplicate records. Replaying the durable insert made one extra attempt.

## Optional backend and hosting

The preferred target is Vercel. Import the repository root as a [FastAPI project](https://vercel.com/docs/frameworks/backend/fastapi) with Node 24. The entry point in `pyproject.toml` selects `main:app`. The build in `vercel.json` checks and generates the Next.js export. FastAPI mounts that export at the root after declaring the API routes. Check `/healthz` for process health and `/readyz` for storage readiness.

**Shared production storage.** The Vercel entry point requires PostgreSQL. Connect a pooled Neon database as `AFTERSHOCK_DATABASE_URL` in the Vercel Production environment and deploy. The public `/readyz` reports `storage: postgresql`. A missing or unreachable database returns 503. Local development uses SQLite. Existing temporary-host runs need to be recreated after switching storage.

Run `python -m qa.production_smoke https://aftershock-harbour.vercel.app` from a network-enabled terminal with Playwright Chromium installed. This creates two synthetic organizer sessions and checks the published attendee link from separate guest contexts, retries after a delay, and validates downloaded calendar fields. With a second accessible deployment on the same database, add `--reader-url https://<second-deployment>` to test cross-deployment HTTP reads. The operator's seven checks cover the database and in-process HTTP. The smoke test separately verifies external HTTP and browser rendering.


For live investigation obtain a separate [application key](https://build.nvidia.com/thinkingmachines/inkling-2-small). Set the following under Vercel Project Settings → Environment Variables for the backend, then redeploy. For local use start the masked launcher above. A running process will not inherit values from another terminal.

| Variable | Value |
|---|---|
| AFTERSHOCK_API_KEY | Dedicated secret, never a client variable |
| AFTERSHOCK_LIVE | 1 |
| AFTERSHOCK_BASE_URL | https://integrate.api.nvidia.com/v1 |
| AFTERSHOCK_MODEL | thinkingmachines/inkling-2-small (default) |
| AFTERSHOCK_PROTOCOL | `native` by default. Use `json` for the structured action protocol if native tools fail verification. |

No dotenv file loads automatically. Confirm included usage before enabling the endpoint. Run `python -m qa.live` for a no-send check. The launcher already runs the opt-in probe, so do not run a second probe for the same launch. The guard limits one process to 30 provider requests. A public deployment can have multiple processes. Keep hosted live mode off without provider-level spending controls.

## Limits

One IST day, up to eight rooms, twelve sessions, six movable sessions and eight candidate starts. Schedules use synthetic data. No ticketing integration, production accounts or external delivery. Runs expire after seven days. Old rows are not automatically purged. Keep attendee links private to the trial. See [provenance](THIRD_PARTY.md), [judge questions](docs/faq.md) and [the public view](docs/attendee.png).
## Diagnose NVIDIA from Windows

After installing the Python dependencies, run `.\Diagnose-NVIDIA.cmd`. It reads `AFTERSHOCK_API_KEY` from the current process and falls back to masked entry in an interactive terminal. The diagnostic checks the outgoing Inkling model at Stage A and reports status, latency, model IDs, finish reason, token counts and tool argument validity. It excludes credentials, raw responses and reasoning text.

A through D test plain text, JSON, a model-selected read and observation continuation. E and F test a grounded incident and an objective-dependent recommendation. Use `--through A` to verify the provider and exact model identity with a single request. Confirm available included quota before running a probe. See [NVIDIA's Inkling API reference](https://build.nvidia.com/thinkingmachines/inkling-2-small/apireference).

The diagnostic can switch to the structured JSON action protocol when the provider rejects native tool selection or continuation. Use `--protocol json` to select it explicitly. The app uses the same allowlisted tools and argument validation for either protocol. After A–F passes, `python -m qa.live_cases --send` checks a baseline incident, an unfamiliar renamed room in the Tidal event and an ambiguous incident.
