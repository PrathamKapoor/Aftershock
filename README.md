<div align="center">

<a href="https://aftershock-harbour.vercel.app/"><img src="docs/assets/aftershock-wordmark.svg" alt="Aftershock" width="460"></a>

<h2>Recovery that survives disruption.</h2>

<p>An agentic event-recovery workbench that turns disruptions into constraint-verified schedule repairs, preserves completed actions when conditions change, and publishes a consistent schedule under organizer control.</p>

[![Next.js 16.4.6](https://img.shields.io/badge/Next.js-16.4.6-171923?style=flat-square&logo=nextdotjs)](web/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168.5-009688?style=flat-square&logo=fastapi&logoColor=white)](requirements.txt)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=flat-square&logo=postgresql&logoColor=white)](docs/phase2.md)
[![Recovery checks](https://github.com/PrathamKapoor/Aftershock/actions/workflows/ci.yml/badge.svg)](https://github.com/PrathamKapoor/Aftershock/actions/workflows/ci.yml)

**[Live product](https://aftershock-harbour.vercel.app/)** · **[Launch recovery demo ↗](https://aftershock-harbour.vercel.app/workbench/?demo=1)** · [Judge walkthrough](#try-aftershock) · [Architecture](#architecture) · [Quickstart](#run-locally)

<sub>No account required · Fictional Harbour Summit event · Structured recovery mode</sub>

</div>

---

## Recover the workflow, not just the timetable.

A keynote loses its room. A replacement is approved. A volunteer is already redirecting arrivals when the backup venue becomes unavailable.

Aftershock does not restart the workflow from scratch. It invalidates the obsolete approval, retains the completed redirect, searches for a feasible replacement and requires a new organizer decision before publishing. The attendee schedule and calendar are then checked against the approved revision.

<div align="center">
<img src="docs/assets/recovery-loop.svg" alt="Recovery loop: detect, plan, verify, approve, execute, recover, publish. A second disruption invalidates the old approval and loops back to planning while committed effects remain." width="100%">
</div>

The flow above illustrates the product's recovery logic, not a screenshot of the interface. [Open the interactive workbench](https://aftershock-harbour.vercel.app/workbench/?demo=1) to explore the actual timeline, decisions and receipts.

## The recovery experience

| Stage | What the organizer sees |
| --- | --- |
| **Detect** | The closure and its affected time window, alongside the current event schedule. |
| **Plan** | Ranked repair options with changed sessions, time displacement, affected seats and booking cost. |
| **Verify** | Constraint checks; infeasible and budget-limited unknown outcomes remain distinct. |
| **Approve** | A concrete plan and the effects that will be committed, bound to a revision and digest. |
| **Execute** | Room reservations, schedule publication and sandbox actions, with durable receipts. |
| **Recover** | A second closure invalidates the old decision. Completed effects stay recorded while unfinished work is replanned. |
| **Publish** | The corrected schedule, attendee changes and iCalendar export, checked by independent public readback. |

On the normal path execution publishes directly; recovery is entered when an interruption or changed condition requires a fresh plan. In the API, run states include `initial`, `ready`, `paused`, `verified`, `infeasible`, `unknown` and `failed`. The loop is a workflow view rather than seven distinct backend state values.

## Built for controlled recovery

### Constraint-aware alternatives

Compare genuine alternatives instead of blindly moving a session to the next empty room. The bounded deterministic search considers capacity, AV/projector requirements, room hours and reservations, speaker/cohort conflicts, exclusive resources, pinned sessions, travel buffers and cost. Select the objective that matters: fewest moves, keeping start times or lowest extra cost.

### Human decisions with revision safety

An approval binds the selected plan, digest, revision and intended effects. Changed conditions make an earlier approval stale; the server rejects that decision instead of letting an obsolete schedule silently overwrite the new state. Simulations and optional incident-note interpretation are not authorization to execute.

### Interruption-safe execution

A committed volunteer redirect has a durable receipt. When the next disruption arrives, Aftershock replans outstanding work without assigning that volunteer again. Transactional writes and retry keys protect the modeled effects against duplicate insertion. The [execution contract](contracts/v1.md) defines the exact behavior.

### Consistent attendee publication

After approval, the published schedule, calendar and sandbox notification outbox are updated together. Independent readback checks the public results against the approved state. Attendees use a read-only link, see changed sessions, and can download an updated `.ics` calendar without accessing the organizer's workspace.

### Bring another event

Import an event as JSON or paired CSV, preview the normalized data, and explicitly create a new run. The Tidal example demonstrates competing objectives on a different schedule. [Organizer guide](docs/organizer.md) covers accepted fields, limits and import steps.

## Try Aftershock

**[Start the recovery demo — no account needed](https://aftershock-harbour.vercel.app/workbench/?demo=1)**

The Harbour Summit scenario is designed to demonstrate the second failure, not merely the first successful repair.

1. Open **Attendee view** in another tab. In the workbench, keep the default Auditorium A closure and choose **Find repairs**.
2. Select **Hall D · 11:00**. Enable **Pause after volunteer redirect** and approve. Reload to inspect the retained receipt.
3. With **Hall D + Studio B** selected, choose **Replan with closures**. The original approval is no longer current.
4. Approve **Move keynote to B · 10:00**. The keynote moves to Studio B and the design workshop to Seminar C; the existing volunteer redirect remains.
5. Refresh the attendee tab and download the calendar. Compare the published schedule with the organizer's approved recovery.
6. For a negative control, try **Close all AV rooms** and inspect the infeasible outcome.

[Under-three-minute walkthrough outline](docs/submission.md#walkthrough-outline) · [Organizer guide](docs/organizer.md)

## Architecture

The same deterministic planning and verification core serves manual input and the optional bounded model-assisted investigator. A model may interpret an incident and request read-only tools; it cannot grant approval or directly commit effects.

```mermaid
flowchart TD
    O[Organizer workbench] --> I[Structured incident API]
    O -. Optional incident note .-> A[Bounded investigator]
    A <--> T[Read event and simulate alternatives]
    A --> E[Validate extracted incident evidence]
    E --> I
    I --> S[Deterministic constraint search]
    S --> V[Independent constraint validator]
    V --> C[Compare feasible repairs]
    S --> U[Infeasible or budget-limited unknown]
    C --> H{Organizer approves plan and revision}
    H --> X[Transactional execution]
    X --> D[(Run state, effect keys and receipts)]
    X --> P[Published schedule, calendar and sandbox outbox]
    D --> R[Resume after interruption]
    R --> F[New closure invalidates stale approval]
    F --> I
    P --> G[Read-only attendee API]
    G --> Q[Independent public readback]
    Q --> W[Verification result]
```

| Boundary | Responsibility |
| --- | --- |
| [Web client](web/) | Event timeline, option comparison, approval controls, recovery journal and attendee schedule. |
| [FastAPI application](app.py) | Owner session and public-token endpoints; validates request and revision boundaries. |
| [Planner and validator](engine/) | Bounded search and independently implemented hard-constraint checks. |
| [Service layer](service/) | Incident interpretation, revision-aware execution, persistence and public readback. |
| [Storage adapter](service/storage.py) | SQLite for local use; PostgreSQL for shared hosted persistence. |
| [Optional investigator](service/agent.py) | Reads event facts and simulates permitted objectives within bounded tool/time budgets. |

**Deployed workflow:** structured incident input does not require live inference. The optional Thinking Machines Inkling 2 Small integration via NVIDIA requires a separately configured backend credential; live inference is not claimed verified on the final deployment.

[API contract](contracts/v1.md) · [Additive contract](contracts/phase2.md) · [Research notes](docs/research.md)

## Tech stack

| Layer | Technology & manifest version | Why this choice |
| --- | --- | --- |
| Application UI | Next.js **16.4.6**, React **19.3.1** | Static-exported organizer and attendee surfaces served alongside the API. |
| Interface | TypeScript **5.x**, Tailwind CSS **4.x**, Base UI **1.3+**, Lucide | Typed domain UI, accessible primitives and compact operational displays. |
| Backend | Python **3.12**, FastAPI **0.168.5**, Pydantic **2.14.4**, Uvicorn **0.58.0** | Explicit request contracts, validation and one application service for local and hosted operation. |
| Planning | Project-native bounded constraint search and independent validator | Reproducible feasibility decisions, objective ranking and explicit abstention when the search budget runs out. |
| Persistence | SQLite, Neon PostgreSQL, Psycopg **3.3.3** | Zero-config local operation and transactional hosted state. PostgreSQL 17 is used in CI. |
| Optional AI | Thinking Machines Inkling 2 Small via NVIDIA | Bounded incident interpretation and proposal tools; deterministic execution remains separate. |
| Calendar | iCalendar **7.3.3** | Portable calendar files with stable session identity and revision information. |
| Verification | pytest **9.2.0**, Playwright **1.66.1**, Ruff **0.17.8**, GitHub Actions | Backend checks, browser journeys, persistence and public export validation. |
| Hosting | Vercel | Serves the application and exported frontend from a public URL. |

Exact dependency definitions: [Python requirements](requirements.txt) · [Frontend manifest](web/package.json) · [Frontend lockfile](web/package-lock.json).

## Run locally

**Prerequisites:** Git, Python 3.12, Node.js 24 or newer and npm.

### Windows PowerShell

```powershell
git clone https://github.com/PrathamKapoor/Aftershock.git
cd Aftershock
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix web ci --no-audit --no-fund
npm.cmd --prefix web run check
.\Start-Aftershock.cmd --port 8766
```

### Linux

The CI workflow uses Python 3.12 and Node 24 on Ubuntu.

```bash
git clone https://github.com/PrathamKapoor/Aftershock.git
cd Aftershock
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix web ci --no-audit --no-fund
npm --prefix web run check
.venv/bin/python start.py --port 8766
```

Open [localhost:8766](http://127.0.0.1:8766/) or [the local workbench](http://127.0.0.1:8766/workbench/). SQLite initializes locally; structured recovery requires no provider key.

### Configuration

- **Local:** the launcher defaults to manual mode and loopback binding. See [environment variables](.env.example); values belong in the process environment, not a frontend bundle. The app does not automatically load a dotenv file.
- **Hosted:** configure a pooled PostgreSQL connection as `AFTERSHOCK_DATABASE_URL` in the server's secret store, and serve `main:app`. Use `/readyz` to check storage readiness.
- **Optional live investigation:** configure credentials server-side only. `start.py --live` runs a synthetic provider canary before serving. See the [organizer guide](docs/organizer.md#optional-note-input). Never submit real participant records to the demo.

### Verify your installation

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix web run check
```

The [CI workflow](.github/workflows/ci.yml) also runs PostgreSQL integration checks, evaluation commands and Chromium journeys. See [reproduction commands](docs/reproduce.md) and [verification documentation](docs/phase2.md) for the methodology and linked raw evidence.

## Documentation

| Guide | Contents |
| --- | --- |
| [Organizer guide](docs/organizer.md) | Event import, objectives, data validation and optional note input |
| [API v1](contracts/v1.md) · [Phase 2 contract](contracts/phase2.md) | Endpoints, states, approval and publication contracts |
| [Submission walkthrough](docs/submission.md) | Repeatable judging itinerary and presentation outline |
| [Verification archive](docs/phase2.md) · [Earlier verification](docs/verification.md) | Dated evidence and reproduction guidance |
| [FAQ](docs/faq.md) | Operational questions and boundaries |
| [GitHub Actions](https://github.com/PrathamKapoor/Aftershock/actions) | Current CI status and execution history |

## Scope and credits

Aftershock is a bounded event-operations prototype: one Asia/Kolkata event day, up to eight rooms, twelve sessions and six movable sessions. The demo uses fictional records. Reservations, volunteer assignments and notifications are sandbox effects, not external venue bookings, staffing actions or delivered messages. A budget-limited unknown is not treated as infeasibility or a verified repair. Hosted durability and provider behavior should be assessed separately from local checks.

Third-party components retain their original notices, including the [frontend scaffold license](web/LICENSE) and [provenance and credits](THIRD_PARTY.md). No repository-wide license is asserted here.

<div align="center">

Built by **[Pratham Kapoor](https://github.com/PrathamKapoor)**

[Launch Aftershock ↗](https://aftershock-harbour.vercel.app/)

</div>
