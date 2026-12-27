<div align="center">

<a href="https://aftershock-harbour.vercel.app/"><img src="docs/assets/aftershock-wordmark.svg" alt="Aftershock" width="380"></a>

<h3>Recovery that survives disruption.</h3>

<p>An agentic event-recovery workbench that turns room closures into constraint-verified schedule repairs, keeps completed actions when a second disruption hits, and publishes a consistent attendee schedule under organizer control.</p>

[![Next.js](https://img.shields.io/badge/Next.js-16.4.6-0f172a?style=flat-square&logo=nextdotjs)](web/package.json)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168.5-0f766e?style=flat-square&logo=fastapi&logoColor=white)](requirements.txt)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-2d55a0?style=flat-square&logo=postgresql&logoColor=white)](docs/phase2.md)
[![Recovery checks](https://github.com/PrathamKapoor/Aftershock/actions/workflows/ci.yml/badge.svg)](https://github.com/PrathamKapoor/Aftershock/actions/workflows/ci.yml)

**[Live product](https://aftershock-harbour.vercel.app/)** · **[Launch recovery demo ↗](https://aftershock-harbour.vercel.app/workbench/?demo=1)** · [Gallery](#product-gallery) · [Walkthrough](#try-aftershock) · [Architecture](#architecture) · [Run locally](#run-locally)

<sub>No account required · Fictional Harbour Summit event · Structured recovery mode</sub>

<br />

<a href="https://aftershock-harbour.vercel.app/workbench/?demo=1"><img src="docs/assets/aftershock-hero.png" alt="Aftershock recovery workbench showing Auditorium A closed, proposed Studio B keynote move, and live recovery stage strip" width="100%"></a>

</div>

---

## Recover the workflow, not just the timetable

A keynote loses its room. A replacement is approved. A volunteer is already redirecting arrivals when the backup venue closes too.

Aftershock does not restart from scratch or silently overwrite live commitments. It invalidates the obsolete approval, preserves the completed redirect receipt, searches for a feasible replacement, and requires a fresh organizer decision before anything changes for attendees.

<div align="center">
<img src="docs/assets/recovery-loop.svg" alt="Recovery loop: Detect, Plan, Verify, Approve, Execute, Recover, Publish. A new disruption invalidates the stale approval and loops back to planning while committed effects remain." width="100%">
</div>

| Stage | What the organizer sees |
| --- | --- |
| **Detect** | The closed room and time window alongside the current event schedule. |
| **Plan** | Feasible repair options ranked by moves, displaced minutes, affected seats, and cost. |
| **Verify** | Independent hard-constraint checks; infeasible and budget-limited unknown results stay distinct. |
| **Approve** | A concrete plan bound to its revision, digest, and intended effects. |
| **Execute** | Reservations, publication, and sandbox notifications written with durable receipts. |
| **Recover** | A second closure invalidates the stale approval while committed effects remain recorded. |
| **Publish** | Updated attendee schedule and `.ics` calendar verified against the approved revision. |

---

## Product gallery

### Landing page & initial workbench

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/01-landing.png" alt="Aftershock landing page showing asymmetric hero and live HTML5 Canvas recovery illustration" width="100%">
      <br><sub><b>Landing page</b> — Product-led hero and Canvas recovery story</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/02-workbench.png" alt="Aftershock initial workbench ready state showing compact closure controls, room schedule, constraints, and Event Wizard" width="100%">
      <br><sub><b>Recovery workbench</b> — Ready state, constraints, and Event Wizard</sub>
    </td>
  </tr>
</table>

### Repair alternatives & human approval

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/03-repair-alternatives.png" alt="Proposed recovery timeline after Auditorium A closes from 10:00 to 14:00" width="100%">
      <br><sub><b>Proposed repair</b> — Visual schedule diff with recovery stage strip</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/04-human-approval.png" alt="Organizer comparing Hall D 11:00 and other feasible alternatives with pause after volunteer redirect checked" width="100%">
      <br><sub><b>Human approval</b> — Explicit options, tie-break rule, and pause gate</sub>
    </td>
  </tr>
</table>

### Second disruption, replanning & durable receipts

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/05-second-disruption.png" alt="Reservation paused after volunteer redirect with Hall D and Studio B selected as additional closures" width="100%">
      <br><sub><b>Second disruption</b> — Backup rooms close mid-recovery</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/06-recovery-execution.png" alt="Replacement plan after replanning showing stale approval invalidated and volunteer redirect retained once" width="100%">
      <br><sub><b>Replanning</b> — Obsolete approval rejected; redirect kept once</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/07-execution-receipts.png" alt="Internal verification checks and durable recovery receipts after publishing the corrected schedule" width="100%">
  <br><sub><b>Verification &amp; receipts</b> — Internal checks, durable receipt keys, and sandbox publication confirmation</sub>
</p>

### Attendee schedule & responsive layouts

<table>
  <tr>
    <td width="58%" align="center">
      <img src="docs/assets/08-attendee.png" alt="Independent read-only attendee schedule showing updated room assignments and Add to calendar button" width="100%">
      <br><sub><b>Attendee schedule</b> — Read-only link with <code>.ics</code> calendar export</sub>
    </td>
    <td width="21%" align="center">
      <img src="docs/assets/09-mobile-workbench.png" alt="Mobile organizer workbench at 390px width" width="100%">
      <br><sub><b>Mobile organizer</b></sub>
    </td>
    <td width="21%" align="center">
      <img src="docs/assets/10-mobile-attendee.png" alt="Mobile attendee schedule at 390px width" width="100%">
      <br><sub><b>Mobile attendee</b></sub>
    </td>
  </tr>
</table>

---

## Core capabilities

- **Constraint-verified planning** — Bounded deterministic search respects room capacity, AV/projector needs, operating hours, speaker/cohort conflicts, exclusive resources, pinned sessions, buffers, and room cost.
- **Independent validation** — A separate validator confirms every displayed plan satisfies hard constraints; budget-limited searches report `unknown` instead of guessing.
- **Revision-bound human approval** — Approvals bind the selected plan, digest, revision, and intended effects. Stale approvals are rejected when conditions change.
- **Interruption-safe execution** — Durable receipts and idempotency keys protect committed actions (such as a volunteer redirect) from duplication during replanning.
- **Consistent attendee publication** — Schedule, calendar export, and sandbox notification outbox commit together behind a read-only token isolated from organizer controls.
- **Non-JSON Event Wizard & imports** — Configure rooms, capacities, and sessions directly in the Event Wizard, or preview/import JSON and paired CSV schedules (including the Tidal example).
- **Optional bounded investigation** — Server-side incident-note interpretation via Thinking Machines Inkling 2 Small (NVIDIA) uses read-only tools only; it cannot approve or execute changes.

---

## Try Aftershock

**[Launch the Harbour Summit demo — no account required](https://aftershock-harbour.vercel.app/workbench/?demo=1)**

1. Open **Attendee view** in a separate tab. Keep the default **Auditorium A** closure and select **Find repairs**.
2. Choose **Hall D · 11:00**, enable **Pause after volunteer redirect**, and approve. Reload to confirm the committed receipt persists.
3. Keep **Hall D + Studio B** selected and click **Replan with closures**. The earlier approval is invalidated automatically.
4. Approve **Move keynote to B · 10:00**. The keynote moves to Studio B, the workshop moves to Seminar C, and the volunteer redirect stays recorded once.
5. Refresh the attendee tab to see the updated rooms and download the `.ics` calendar.
6. Select **Close all AV rooms** to inspect an explicit infeasible outcome.

[Walkthrough outline](docs/submission.md#walkthrough-outline) · [Organizer guide](docs/organizer.md)

---

## Architecture

<div align="center">
<img src="docs/assets/architecture.svg" alt="Aftershock system architecture separating the optional AI investigator from deterministic planning, independent validation, human approval, transactional execution, PostgreSQL persistence, recovery protection, and read-only attendee publication." width="100%">
</div>

| Component | Responsibility |
| --- | --- |
| [Web client](web/) | Landing Canvas, state-dependent workbench, Event Wizard, activity feed, and attendee view. |
| [FastAPI app](app.py) | Owner session and read-only public-token routes with strict request and revision validation. |
| [Engine](engine/) | Bounded constraint search and independently implemented hard-constraint validator. |
| [Service layer](service/) | Revision-aware execution, receipts, replay protection, and public readback. |
| [Storage](service/storage.py) | SQLite locally; pooled Neon PostgreSQL in production. |
| [Optional investigator](service/agent.py) | Bounded read-only tool loop; never approves or commits side effects. |

**Deployed mode:** Structured incident input works without any external model key. Live NVIDIA Inkling inference requires a separately configured backend credential and is not claimed enabled on the public demo.

[API v1 contract](contracts/v1.md) · [Phase 2 contract](contracts/phase2.md) · [Research notes](docs/research.md)

---

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16.4.6 (static export), React 19.3.1, TypeScript 5.x, CSS Modules, Tailwind CSS 4.x, Base UI 1.3+, Lucide, HTML5 Canvas |
| Backend | Python 3.12, FastAPI 0.168.5, Pydantic 2.14.4, Uvicorn 0.58.0 |
| Persistence | Neon PostgreSQL (production), SQLite (local), Psycopg 3.3.3 |
| Calendar | iCalendar 7.3.3 (`.ics` with stable UIDs and revision sequence) |
| Optional AI | Thinking Machines Inkling 2 Small via NVIDIA |
| Hosting & CI | Vercel, GitHub Actions, Playwright, pytest, Ruff |

Manifests: [requirements.txt](requirements.txt) · [web/package.json](web/package.json) · [web/package-lock.json](web/package-lock.json)

---

## Run locally

**Prerequisites:** Git, Python 3.12, Node.js 24+, and npm.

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

```bash
git clone https://github.com/PrathamKapoor/Aftershock.git
cd Aftershock
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix web ci --no-audit --no-fund
npm --prefix web run check
.venv/bin/python start.py --port 8766
```

Open [localhost:8766](http://127.0.0.1:8766/) or [the local workbench](http://127.0.0.1:8766/workbench/). SQLite initializes automatically on startup; no API key is required for structured recovery. For hosted deployments, set `AFTERSHOCK_DATABASE_URL` to a pooled PostgreSQL connection string and serve `main:app`. See [.env.example](.env.example).

---

## Documentation

| Guide | Contents |
| --- | --- |
| [Organizer guide](docs/organizer.md) | Event creation, JSON/CSV import, objectives, and optional note input |
| [API v1](contracts/v1.md) · [Phase 2](contracts/phase2.md) | Endpoints, state machine, approval, and publication contracts |
| [Reproduction guide](docs/reproduce.md) | Commands for local checks, persistence, and browser verification |
| [Verification notes](docs/phase2.md) · [Earlier notes](docs/verification.md) | Dated technical evidence and raw artifacts |
| [Submission walkthrough](docs/submission.md) | Repeatable judging itinerary |
| [FAQ](docs/faq.md) | Boundaries and operational questions |

---

## Scope & credits

Aftershock models one Asia/Kolkata event day with up to eight rooms, twelve sessions, and six movable sessions. The public demo uses fictional event records; reservations, volunteer assignments, and notifications are sandbox effects rather than live external bookings or delivered messages. Third-party assets retain their original licenses in [THIRD_PARTY.md](THIRD_PARTY.md) and [web/LICENSE](web/LICENSE).

<div align="center">

Built by **[Pratham Kapoor](https://github.com/PrathamKapoor)**

[Launch Aftershock ↗](https://aftershock-harbour.vercel.app/)

</div>
