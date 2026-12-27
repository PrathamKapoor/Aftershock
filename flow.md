# Flow

## 1. Local bootstrap
    python -m venv .venv                 isolate candidate Python dependencies
     └─ .venv\Scripts\python -m pip install --only-binary=:all:    check wheel availability
         └─ .venv\Scripts\python -m pip check                    check compatibility
    npm ci --no-audit --no-fund          sibling UI reference only
     └─ npm run check                    lint, type check and build upstream baseline
Inputs are the packages listed in D-002 and the separate studio lock. On failure inspect sibling Aftershock-ops logs before retry. No product runtime exists yet.

## Changes in this session (bootstrap)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Source | Initialize separate repository and handoff, exclude private runtime. | .gitignore, decisions.md, flow.md, handoff.md | uncommitted | D-001 |
| Tooling | Verify candidate wheels in isolated environment. | .venv/ (ignored), decisions.md, flow.md, handoff.md | uncommitted | D-002 |


## 2. Seed and acceptance

    test_three()                         test_contract.py reads contracts/event.json
     └─ engine.solve()                   expect three keynote choices and pinned lunch or fail

Event times use minutes from local midnight in the specified zone.

## Changes in this session (Stage a writable copy and freeze the demo)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Stage a writable copy and freeze the demo | Preserve the four bootstrap files in a separate writable main with a v1 fixture and contract. | contracts/event.json, contracts/v1.md, test_contract.py, decisions.md, flow.md, handoff.md, .gitignore | uncommitted | D-003 |


## 3. Store lifecycle in service/__init__.py

    Store.create()                       seed an owner and public token
     ├─ _projection()                    attendee fields only
     └─ _calendar()                      serialize published events
    Store.incident() or Store.faults()   apply closure facts
     └─ Store._replan()                  invalidate stale approvals and call engine.solve
    Store.approve()                      check revision, digest, effects and retry key
     ├─ Store._receipt()                 record redirect once, optional pause
     └─ Store._save()                    commit room, schedule, calendar and sandbox queue
    Store.verify()                       read back against the approval
     └─ _parse_calendar()                validate published data with a separate library
    Store.reset()                        restore the seed

Store._transaction rolls back exceptions. Verification failures remain visible. Store.events exposes owner history. Store.public and Store.calendar use the public token.

## Changes in this session (Journal sandbox effects)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Journal sandbox effects | Store transactional runs, events, receipts, approvals, projections, volunteer_roster, reservations and outbox in SQLite. | service/__init__.py, service/test_service.py, decisions.md, flow.md | uncommitted | D-004 |


## 4. Browser API in app.py

    create_app()                         bind Store and static web/out when built
     └─ boundary()                       bound API requests, check content type, limit sites and rates
         ├─ create() POST /api/v1/runs   seed and bind HttpOnly owner
         ├─ read() GET /runs/{id}        owner state
         ├─ events() GET /events         sequenced journal
         ├─ incident() POST /incidents   validate facts and revision
         │   └─ Store.incident()         apply closure window
         │       └─ engine.solve()       enumerate, rank, report impact paths
         ├─ faults() POST /faults        extend closures and invalidate approval
         ├─ approve() POST /approve      Store.approve then Store.verify unless paused
         ├─ verify() POST /verify        repeat read-back
         ├─ reset() POST /reset          clear sandbox effects
         ├─ schedule() GET /schedule     attendee projection
         └─ calendar() GET /calendar.ics attendee download

Paths use the /api/v1 run or public prefixes in contracts/v1.md. Error handlers suppress validation inputs. Revision mismatch returns 409.

## Changes in this session (Rank repairs and expose owner and attendee routes)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Rank repairs and expose owner and attendee routes | Use bounded enumeration with a per-keynote optimum, same-origin FastAPI routes and a scoped cookie. | engine/__init__.py, engine/test_engine.py, app.py, test_api.py, decisions.md, flow.md | uncommitted | D-005 |


## 5. Optional intake and verification

    config() GET /api/v1/config               expose availability only
     └─ configured() service/intake.py        fixed endpoint, model, server key and opt-in
    template() GET /api/v1/template.csv       download a closure example
    incident() app.py                         require exactly one input
     ├─ parse_csv() engine/closures.py        reject malformed or unsafe rows
     └─ interpret() service/intake.py         require read-only tool and grounded text
    approve() app.py                          enforce plan scope
     ├─ validate() engine/validate.py         independently recalculate hard limits and score
     └─ read_back() app.py                    compare published data after writes
         ├─ check() service/readback.py       GET public schedule and ICS without owner credentials
         └─ Store.verify()                     combine artifact and local checks at same revision
    score() eval/baseline.py                  compare solver with Cartesian enumeration
    recovery() eval/baseline.py               measure repeated writes with the same durable key

A failed tool call keeps the manual path available. Failed checks never count as verified.

## Changes in this session (Validate intake, repairs and public artifacts)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Validate intake, repairs and public artifacts | Validate closures before planning, close the comparison after publication, skip completed redirect writes and check both attendee endpoints through ASGI. | app.py, service/__init__.py, service/intake.py, service/test_intake.py, service/readback.py, service/test_readback.py, engine/closures.py, engine/test_closures.py, engine/validate.py, engine/test_validate.py, eval/baseline.py, qa/test_boundaries.py, test_api.py, requirements.txt, decisions.md, flow.md | uncommitted | D-006 |


## 6. Static frontend

    npm ci then npm run check                      web/package.json
     └─ next build                                  web/next.config.ts exports web/out
    Home() web/src/app/page.tsx                     fetch config and resume scoped session or seed
     ├─ analyze()                                   submit facts to /incidents
     ├─ approve()                                   selected plan, effects, revision and key
     ├─ disrupt()                                   add closures at reservation boundary
     └─ send()                                      show server state or report a failed request
    AttendeePage() web/src/app/attendee/page.tsx    poll public schedule every five seconds
     └─ GET /calendar.ics                           download scoped calendar
    run() qa/browser.py                             separate browser contexts check visible outcomes

## Changes in this session (Export a responsive event console)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Export a responsive event console | Retain the Next scaffold and license, bind the selected digest and load attendee data with a separate public request. | web/package.json, web/package-lock.json, web/next.config.ts, web/tsconfig.json, web/eslint.config.mjs, web/postcss.config.mjs, web/LICENSE, web/src/app/layout.tsx, web/src/app/globals.css, web/src/app/page.tsx, web/src/app/attendee/page.tsx, qa/browser.py, .gitignore, decisions.md, flow.md | uncommitted | D-007 |


## 7. Calendar recovery

    repair() POST /api/v1/runs/{id}/repair-calendar     require owner, current revision and approved digest
     ├─ Store.reissue() service/__init__.py               reject mismatched public schedule or missing failure
     │   └─ _calendar()                                  serialize the same approved target
     └─ read_back() app.py                               repeat all seven checks and persist results

The endpoint refuses stale attempts with 409. The operator can only invoke reissue for a failed calendar. No reset is required.

## Changes in this session (Block empty repairs and allow calendar reissue)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Block empty repairs and allow calendar reissue | Refuse no-impact input, condition the redirect on closure A and allow an owner to reissue only a failed calendar against the existing plan and public revision. | app.py, service/__init__.py, service/test_service.py, qa/browser.py, qa/test_boundaries.py, engine/__init__.py, web/src/app/page.tsx, web/src/app/globals.css, contracts/v1.md, decisions.md, flow.md | uncommitted | D-008 |


## 8. Install, deploy and evaluate

    render.yaml                       specify one Python web service with Node for the build
     ├─ pip install -r requirements.txt   install pinned runtime and verification dependencies
     ├─ npm ci                            restore web lock
     ├─ npm run check                     enforce lint, types and static export
     └─ uvicorn app:create_app --factory  serve assets and API on the assigned port
    python -m eval.baseline               synthetic evaluation
     └─ docs/benchmark.json               retained measurements from a completed run

Use the backend environment only. AFTERSHOCK_LIVE defaults off. The Python adapter checks the fixed base and route, a separate server secret and the explicit opt-in. An interrupted build is not deployable.

## Changes in this session (Prepare a single-service rehearsal)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Prepare a single-service rehearsal | Use one static export, a Python server factory, a manual default and a free-plan Render blueprint. Retain a private captioned browser walkthrough. | README.md, THIRD_PARTY.md, docs/attendee.png, docs/comparison.png, docs/benchmark.json, docs/faq.md, docs/research.md, render.yaml, .env.example, web/package.json, web/package-lock.json, web/src/app/attendee/page.tsx, web/src/app/layout.tsx, web/src/app/globals.css, web/src/app/page.tsx, decisions.md, flow.md, handoff.md | uncommitted | D-009 |

## Release review updates
Local Start-Aftershock.cmd → start.py → optionally qa.live.main → service.intake.interpret → engine.solve → uvicorn only after successful live verification or explicit manual launch. A configured remote can choose a second distinct read-only lookup. An ambiguous time range fails before any approval. The hosting blueprint starts app.create_app directly.

Home in web/src/app/page.tsx restores the first interval and lists additional intervals from the saved run. Manual Find repairs or Recalculate sends the first revised interval plus all remaining closures. Store.faults in service/__init__.py requires paused status. Otherwise it returns 409 without changing the run.

## Changes in this session (review)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Console | Preserve constraints and name the changed session | web/src/app/page.tsx, service/__init__.py | uncommitted | D-010 |
| Intake | Verify provider use and bound follow-up | start.py, qa/live.py, service/intake.py | uncommitted | D-011 |


## Phase 2 integration
1. Compare supplied bases against working files before applying reviewed changes.
2. Recheck index and keep the original projections on the existing service. Validate new code in separate disposable databases.
3. Freeze the event and simulation examples in contracts/phase2.md before integrating scoped changes.

## Changes in this session (Preserve the staged baseline and merge the reviewed kit)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Preserve the staged baseline and merge the reviewed kit | Back up index, diffs and source privately, compare all bases and apply the 25 matching paths. | docs/verification.md, contracts/v1.md, web, service, qa, start.py | uncommitted | D-012 |


## Custom event and simulation
1. An owner requests an example or exports the stored original. CSV pairs replace only rooms and sessions in the draft.
2. Preview parses and validates the initial assignment. Confirm compares digest and revision again before Store.create writes a new seed, projection and token in SQLite.
3. Simulation solves in memory. Applying an incident invalidates active approvals. The solver ranks feasible placements, regenerates the graph and tests one-closure witnesses if necessary.
4. Approval names a plan digest, revision, key and effects. The store retains a completed roster receipt across faults, then verifies the reservation, projection, calendar and sandbox outbox. Reset reads originals.

## Changes in this session (Isolate event versions and compare whole repairs)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Isolate event versions and compare whole repairs | Normalize event JSON or paired tables, bind confirmation to its run and revision, then create a new owner-scoped run. Rank independently validated assignments by objective. | contracts/phase2.md, contracts/tidal.json, event_io.py, app.py, engine/, service/, qa/test_events.py, qa/test_peer.py | uncommitted | D-013 |


## Recommendation and interruption
1. A note reaches the constraint parser. Unsupported or ambiguous instructions stop. Explicit edits require confirmation.
2. Agent calls are outside transactions. Each safe observation checks the run revision. Recompute the candidate and compare the stored digest before displaying a recommendation.
3. Only the organizer may approve. A second disruption at the pause cancels the first approval. Read the retained assignment before executing the remaining effects.
4. The timeline reads a monotonic cursor from events. Public requests use only the random token and expose projected fields.

## Changes in this session (Bound live decisions and test interrupted recovery)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Bound live decisions and test interrupted recovery | Require evidence, then one or more distinct objective simulations before a model can recommend an observed plan. Enforce the process guard and one deadline. | service/agent.py, service/intake.py, constraints.py, qa/live.py, qa/test_decision.py, eval/phase2.py, eval/restart.py | uncommitted | D-014 |


## Operator and attendee screens
1. On entry read config and restore the saved run. A transient error keeps the identifier for Reconnect.
2. A simulation changes only the visible plan. Applying it creates a reviewable proposal. The timeline reconnects with backoff and filters by sequence.
3. Focus a changed session to open its relationships. Confirm an upload only after inspecting the normalized draft.
4. Attendees request the projection and ICS with a read-only token. A refresh failure retains the last schedule and shows the offline state.

## Changes in this session (Expose evidence and keep recovery usable offline)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Expose evidence and keep recovery usable offline | Use matching gutters, short room badges with full venue names, inline approval scope, a separate closure upload and a focused dependency list. Allow a system font when the optional Manrope package is unavailable. | web/src/app, web/next.config.ts, web/package*.json, qa/browser.py, qa/branches.py, qa/judge.py | uncommitted | D-015 |


## Release verification
1. Build the static console with Node 24. FastAPI serves the local export. The hosting build copies the export into public/.
2. Check /healthz for application startup and /readyz for a readable store. Check /api/v1/config separately for configured live mode.
3. A note without times offers the event window for consent. Unsupported or stale requests stop. Manual form and CSV inputs remain available.
4. The CI workflow installs Python and web dependencies, runs the two benchmarks and interruption test, then drives the real HTTP service with Chromium. A remote run needs independent verification.

## Changes in this session (Separate the hosted demo from durable local recovery)
| Area | Change | Files | Commit | Decision |
|---|---|---|---|---|
| Separate the hosted demo from durable local recovery | Use a temporary-instance warning, explicit health and database probes, and a list when the board becomes too narrow. Require confirmation before applying an unspecified event window. | main.py, vercel.json, app.py, constraints.py, web/src/app, .github/workflows/ci.yml, docs/phase2.md | uncommitted | D-016 |

## NVIDIA diagnostic
From an interactive terminal, masked input opens the pinned endpoint probe. Each successful stage advances to plain text, JSON, tool selection, tool continuation, grounded incident and objective validation in sequence. Failed stages stop the run. The launcher canary also reports sanitized response metadata.

### Hosted frontend
Vercel builds web/out. FastAPI wires the API and readiness routes first, then mounts the built export. Hosted runs use temporary instance storage.

## Shared storage and public verification
Vercel requires shared PostgreSQL and returns 503 for storage-backed API requests if unavailable. Each Store operation connects through the configured pooler. Transactions lock the write boundary before reading revisions. The HTTP/browser smoke process verifies the public publication separately.
