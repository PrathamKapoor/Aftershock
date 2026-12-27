# Decisions

### D-001: Separate new source, private operations and UI reference
- Date / phase / commit: 2026-12-26, bootstrap, uncommitted
- Context: Launch folder contained only a private brief. No existing Git project there.
- Decision: Initialize main in a new sibling, reserve contracts/ and docs/, exclude runtime and private material, keep reference and logs outside source. Initialize continuity files for a CLI transfer.
- Why: The brief requires a separate source tree and the original process cannot inherit new shell variables.
- Alternatives considered: Building in the launch folder could expose the brief. Restarting setup would duplicate work.
- Consequences: No commit until required local identity matches. Inspect existing studio before further edits.
- Files: .gitignore, decisions.md, flow.md, handoff.md

### D-002: Probe Python wheels in an isolated environment
- Date / phase / commit: 2026-12-26, bootstrap, uncommitted
- Context: ARM64 laptop with several interpreters and limited free memory.
- Decision: Test binary installs with Python 3.12.10 in ignored .venv, defer project lock until stack chosen.
- Why: pip check returned no broken requirements.
- Alternatives considered: System packages would affect other work. Python 3.13 ARM64 wheel coverage untested.
- Consequences: No public dependency manifest yet. Rehearse from a clean copy later.
- Files: .venv/ (ignored), decisions.md, flow.md, handoff.md
- Package: fastapi 0.168.5, uvicorn 0.58.0, httpx 0.29.0, pytest 9.2.0, icalendar 7.3.3, ruff 0.17.8, playwright 1.66.1
- Why this package: Candidate HTTP service, client, tests, calendar parsing, lint and browser checks.
- Packages compared: none


### D-003: Stage a writable copy and freeze the demo
- Date / phase / commit: 2026-12-26, integration, uncommitted
- Context: Sibling source and operations refused new directories.
- Decision: Preserve the four bootstrap files in a separate writable main with a v1 fixture and contract.
- Why: No previous commits. First test failed to import engine.
- Alternatives considered: Editing the original is blocked by workspace permissions.
- Consequences: Reconcile with the original before future edits. Private supervision remains outside source.
- Files: contracts/event.json, contracts/v1.md, test_contract.py, decisions.md, flow.md, handoff.md, .gitignore


### D-004: Journal sandbox effects
- Date / phase / commit: 2026-12-26, integration, uncommitted
- Context: A replacement can disappear after a volunteer is assigned.
- Decision: Store transactional runs, events, receipts, approvals, projections, volunteer_roster, reservations and outbox in SQLite.
- Why: Five isolated service tests passed with a stub planner.
- Alternatives considered: In-memory receipts would vanish on restart.
- Consequences: Run expiry is seven days. Reset discards previous sandbox effects. No external notification transport.
- Files: service/__init__.py, service/test_service.py, decisions.md, flow.md


### D-005: Rank repairs and expose owner and attendee routes
- Date / phase / commit: 2026-12-26, integration, uncommitted
- Context: F1 needs distinct alternatives and F2 requires fresh authorization.
- Decision: Use bounded enumeration with a per-keynote optimum, same-origin FastAPI routes and a scoped cookie.
- Why: Eleven solver and contract cases and the HTTP restart recovery test passed.
- Alternatives considered: A first-fit strategy can consume the only eligible room.
- Consequences: Unknown is separate from infeasible. A single service instance owns the database.
- Files: engine/__init__.py, engine/test_engine.py, app.py, test_api.py, decisions.md, flow.md


### D-006: Validate intake, repairs and public artifacts
- Date / phase / commit: 2026-12-26, integration, uncommitted
- Context: A header-only CSV returned 200 and an old alternative could be approved after publication.
- Decision: Validate closures before planning, close the comparison after publication, skip completed redirect writes and check both attendee endpoints through ASGI.
- Why: 76 tests passed including rejected empty input, old alternative, validator corruption and read-back.
- Alternatives considered: Trusting stored projections alone would miss a broken public route.
- Consequences: Live intake stays off unless explicitly enabled. The HTTP transport used for automatic checks stays inside the process.
- Files: app.py, service/__init__.py, service/intake.py, service/test_intake.py, service/readback.py, service/test_readback.py, engine/closures.py, engine/test_closures.py, engine/validate.py, engine/test_validate.py, eval/baseline.py, qa/test_boundaries.py, test_api.py, requirements.txt, decisions.md, flow.md
- Package: exact runtime and development pins in requirements.txt (pip freeze of D-002 environment)
- Why this package: preserve installed versions for clean reproduction
- Packages compared: none
- Symptom: HTTP 200 instead of 422 or 409
- Root cause: empty rows were valid input to the solver and old plan IDs stayed selectable after publication
- Regression test: qa/test_boundaries.py test_manual and test_retry_lost_response

### D-007: Export a responsive event console
- Date / phase / commit: 2026-12-26, integration, uncommitted
- Context: The template build passed but the first proposal action used index zero and two home links failed lint.
- Decision: Retain the Next scaffold and license, bind the selected digest and load attendee data with a separate public request.
- Why: npm run check exited 0. Chromium completed four screen sizes including reload, attendee poll, refusal and reset.
- Alternatives considered: A separate frontend server complicates cookie scope.
- Consequences: The manual workflow is available offline. No independent hosted visual review occurred.
- Files: web/package.json, web/package-lock.json, web/next.config.ts, web/tsconfig.json, web/eslint.config.mjs, web/postcss.config.mjs, web/LICENSE, web/src/app/layout.tsx, web/src/app/globals.css, web/src/app/page.tsx, web/src/app/attendee/page.tsx, qa/browser.py, .gitignore, decisions.md, flow.md
- Package: Next 16.4.6, React and React DOM 19.3.1, lucide-react ^1.83.0, ESLint ^9, TypeScript ^5 and scaffold packages pinned by web/package-lock.json
- Why this package: use the existing checked UI reference with static output
- Packages compared: none
- Symptom: lint rejected plain internal home links and the UI ignored plan selection
- Root cause: anchor navigation and a fixed plans[0] approval target
- Regression test: qa/browser.py run and npm run check

### D-008: Block empty repairs and allow calendar reissue
- Date / phase / commit: 2026-12-26, integration, uncommitted
- Context: Closing an unused room offered plans. A corrupt download had no explicit recovery action.
- Decision: Refuse no-impact input, condition the redirect on closure A and allow an owner to reissue only a failed calendar against the existing plan and public revision.
- Why: 78 tests passed with one deprecation warning. The browser passed keyboard focus and the recovery path at four sizes.
- Alternatives considered: Replaying the whole approval risks extra work.
- Consequences: Reissue does not replace an inconsistent schedule. A different schedule needs a fresh plan.
- Files: app.py, service/__init__.py, service/test_service.py, qa/browser.py, qa/test_boundaries.py, engine/__init__.py, web/src/app/page.tsx, web/src/app/globals.css, contracts/v1.md, decisions.md, flow.md
- Symptom: 200 on no impact and 405 on repair-calendar
- Root cause: missing overlap test and missing explicit artifact reissue endpoint
- Regression test: qa/test_boundaries.py test_no_impact and test_corruption_reissue

### D-009: Prepare a single-service rehearsal
- Date / phase / commit: 2026-12-26, integration, uncommitted
- Context: Need reproducible startup, evidence, deployment configuration and a public-safe source package.
- Decision: Use one static export, a Python server factory, a manual default and a free-plan Render blueprint. Retain a private captioned browser walkthrough.
- Why: Production export passed. Local speech APIs returned access denied and internal speech error. The 171-second recording has captions and click effects.
- Alternatives considered: Public provisioning requires separate authorization. Two hosted services would need cross-origin authorization.
- Consequences: Local database persistence assumes a stable disk. A free service can lose all state. No voiceover.
- Files: README.md, THIRD_PARTY.md, docs/attendee.png, docs/comparison.png, docs/benchmark.json, docs/faq.md, docs/research.md, render.yaml, .env.example, web/package.json, web/package-lock.json, web/src/app/attendee/page.tsx, web/src/app/layout.tsx, web/src/app/globals.css, web/src/app/page.tsx, decisions.md, flow.md, handoff.md

### D-010: Make reviewed scope and interrupted work visible
- Date / phase / commit: 2026-12-26, release review, uncommitted.
- Context and symptom: Workshop-only moves named the keynote. Manual recalculation discarded secondary closures. A transient restore error could start a new run.
- Decision and cause: Replace keynote-only labels with actual changed-session data. Preserve secondary intervals in the manual payload. Restore inputs from persisted facts and only abandon a missing run on 404. Require a paused run for faults. Use a light timetable, navy header and self-hosted type for readable comparison.
- Package: @fontsource-variable/manrope 6.0.0. Local loading gives consistent display geometry without an outside font request. System fonts vary by machine.
- Consequences: A new note or CSV replaces the list. Reset clears all. Preserve the applied summary and masked prompt in future work.
- Files: web/src/app/{page.tsx,layout.tsx,globals.css}, web/public/wave.svg, web/package*.json, service/__init__.py, qa/branches.py, qa/test_boundaries.py.
- Regression: qa/branches.py exercise and test_unpaused_fault_is_rejected.

### D-011: Make live provider verification explicit
- Date / phase / commit: 2026-12-26, release review, uncommitted.
- Context: Configuration alone does not demonstrate inference. The old tool choice prevented a second distinct lookup.
- Decision: Allow one additional distinct tool, guard duplicate or malformed calls and reject multiple possible time ranges in one clause. Require a real canary for local live startup. The alternative of silently switching to manual would obscure a failed provider.
- Consequences: The canary consumes up to three requests. Hosted deployments need separate testing.
- Files: service/intake.py, service/test_intake.py, qa/live.py, start.py, Start-Aftershock.cmd.
- Regression: test_followup_lookup_and_bound, test_bad_provider_message and test_ambiguous_second_interval.


### D-012: Preserve the staged baseline and merge the reviewed kit
- Date / phase / commit: 2026-12-27, Phase 2, uncommitted
- Context: The repository had 45 staged paths on unborn main. Existing service and data must survive.
- Decision: Back up index, diffs and source privately, compare all bases and apply the 25 matching paths.
- Why: The dry run found 18 edits and seven additions. The second found zero pending or divergent paths. The staging tree stayed at 2204da5.
- Alternatives considered: Replacing the checkout would lose staging context.
- Consequences: 82 tests passed after integration. Manrope 6.0.0 was absent from the offline cache. Only the isolated baseline browser build used the prior lockfile and fallback font.
- Files: docs/verification.md, contracts/v1.md, web, service, qa, start.py


### D-013: Isolate event versions and compare whole repairs
- Date / phase / commit: 2026-12-27, Phase 2, uncommitted
- Context: An imported venue can have different resources, IDs, dates and start times.
- Decision: Normalize event JSON or paired tables, bind confirmation to its run and revision, then create a new owner-scoped run. Rank independently validated assignments by objective.
- Why: The immutable seed supports export and reset. The timetable can compare options without invalidating a real approval.
- Alternatives considered: Direct replacement could strand active links. An exhaustive search without a work limit could stall the console.
- Consequences: The engine returns unknown at the cap. Harbour keeps short IDs for compatibility. Other IDs include a digest over the complete schedule. TestClient verified two dates and independently parsed their calendars.
- Files: contracts/phase2.md, contracts/tidal.json, event_io.py, app.py, engine/, service/, qa/test_events.py, qa/test_peer.py


### D-014: Bound live decisions and test interrupted recovery
- Date / phase / commit: 2026-12-27, Phase 2, uncommitted
- Context: The original extractor could identify a closure but could not compare verified repairs.
- Decision: Require evidence, then one or more distinct objective simulations before a model can recommend an observed plan. Enforce the process guard and one deadline.
- Why: Persisted receipts and revision checks let a new process resume after a committed redirect.
- Alternatives considered: A single free-form answer would have no verifiable plan reference.
- Consequences: Mocked decisions covered B10, B11, ambiguity and late responses. No provider call passed. The 120-case trial found 104 valid displayed plans, 12 forced unknown cases and zero rank mismatches. The restart control and resume both prevented duplicate rows.
- Files: service/agent.py, service/intake.py, constraints.py, qa/live.py, qa/test_decision.py, eval/phase2.py, eval/restart.py


### D-015: Expose evidence and keep recovery usable offline
- Date / phase / commit: 2026-12-27, Phase 2, uncommitted
- Context: Browser review found a 27 px header overflow at zoom, a sticky approval bar covering content, clipped room codes and a missing closure CSV control.
- Decision: Use matching gutters, short room badges with full venue names, inline approval scope, a separate closure upload and a focused dependency list. Allow a system font when the optional Manrope package is unavailable.
- Why: The operator can inspect commitments before accepting. No external font request is required.
- Alternatives considered: Bundling an unverified font or relying on a runtime CDN would weaken reproducibility.
- Consequences: A production export and Chromium verified both fixtures, a renamed venue, 150% CSS zoom, offline reconnect and a stale tab. The UI uses system fonts on the offline machine.
- Files: web/src/app, web/next.config.ts, web/package*.json, qa/browser.py, qa/branches.py, qa/judge.py


### D-016: Separate the hosted demo from durable local recovery
- Date / phase / commit: 2026-12-27, Phase 2, uncommitted
- Context: The preferred host may route requests to different instances. The browser also exposed a narrow timetable at high zoom.
- Decision: Use a temporary-instance warning, explicit health and database probes, and a list when the board becomes too narrow. Require confirmation before applying an unspecified event window.
- Why: Public routing and model access require their own evidence. A browser can test scheduling independently.
- Alternatives considered: A frontend-only deployment would omit real approvals and verification.
- Consequences: The clean Python suite passed 133 tests. Hosting, remote CI, persistent production storage and live inference remain unverified.
- Files: main.py, vercel.json, app.py, constraints.py, web/src/app, .github/workflows/ci.yml, docs/phase2.md

### D-017: Diagnose the NVIDIA response at each stage
The local live canary reached the provider once and finished without verified tool or model evidence. Record sanitized HTTP and response metadata, progressively test capabilities, and keep the existing model identity gate pending evidence.

### D-018: Serve the Next.js export on Vercel
The first deployed API was healthy while the organizer and attendee pages returned 404. Mount the built export from FastAPI on Vercel as in local rehearsals. The redeployed homepage, attendee page and readiness endpoints returned HTTP 200.

### D-019 Shared hosted state
The public recovery reproduced a split SQLite store. Use PostgreSQL in Vercel, serialize write transactions with a transaction-scoped advisory lock and keep SQLite locally. Label database and in-process checks. Use the external smoke runner for public access evidence.

### D-020 Pinned NVIDIA alias
A successful provider response used a specific, different model ID. The explicit opt-in accepts that exact pair. The canary and diagnostic report exact and alias acceptance separately.
