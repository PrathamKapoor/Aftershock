# Aftershock · release candidate

The dedicated landing page and the organizer workbench are separate routes. The landing page creates no recovery run. Open `/workbench/` for the organizer and retain `/attendee/?token=…` links for guests. The production runtime uses the existing Neon PostgreSQL integration. The notes below are historical checkpoints. The dedicated NVIDIA credential remains necessary for live verification.

## 1. Current Phase
Feature freeze on 27 December 2026. Build cutoff 18:32:50 IST and submission deadline 20:00 IST.
## 2. Work Completed
Integrated the reviewed delta and generalized the planner, event editor, simulation, investigation, recovery and public verification. Recorded a 171-second captioned manual walkthrough.
## 3. Files Changed
See D-012 through D-016, contracts/phase2.md, docs/organizer.md, docs/phase2.md and docs/submission.md.
## 4. Current Architecture / State
One FastAPI service with a static Next.js console, SQLite projections and optional server-only NVIDIA investigation. Vercel instance storage is temporary.
## 5. Decisions Made
Independent validation and explicit approval remain authoritative. A paused redirect survives replanning. Material changes require new consent.
## 6. Requirements and Constraints
Use synthetic data, included usage only and separate app credentials. Public repository and Vercel release authorized. No competition submission authorized.
## 7. Testing and Verification
133 tests passed in a fresh Python environment. Production export passed. See docs/phase2.md for benchmark scope and local browser evidence.
## 8. Known Issues / Risks
Live model, remote CI, anonymous clone and public hosting remain unverified. Offline font fallback used. Temporary hosted sessions can disappear.
## 9. Unfinished Work
Verify local author email, publish with the intended authenticated account, test external routing and run a dedicated live canary.
## 10. Next Subphase
After access is available, verify public links and a live investigation before recording the live variant.
## 11. Critical Context
Keep the original service and database separate. Use a disposable file and port 8766 for rehearsals. Preserve the original staged snapshot.
## 12. Agent Instructions
Read decisions.md and flow.md before changes. Verify current Git and remote state. Keep operational records and secrets outside source. Never represent simulated replies as provider evidence.

## Live inference follow-up
The local launcher reached NVIDIA but stopped at its first response. Run Diagnose-NVIDIA.cmd from an interactive terminal with the dedicated application key and use the sanitized report to identify the first failing stage. The sandbox network remains restricted.

### Hosted release checkpoint
The Vercel production alias https://aftershock-harbour.vercel.app/ serves the organizer and attendee HTML. Health and readiness returned 200. The full public browser recovery has yet to be verified. GitHub push and live canary evidence remain pending.

### Production attendee correction
The public production readiness endpoint reported PostgreSQL. The external smoke confirmed repeated guest reads, attendee reload, cookie isolation and calendar download. The NVIDIA path is pinned to Inkling 2 Small. Run the diagnostic through F from the process that holds the dedicated application key, then run the distinct-incident checks. Provider evidence is pending.
