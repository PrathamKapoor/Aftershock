# Release verification

The uploaded source archive contained 45 files. The separate README matched after line-ending normalization. The source contained no recording, Git history or agent logs. Testing used an isolated Linux workspace with Python 3.12.16 and Node 24.24.0.

| Check | Observation |
|---|---|
| Original | Fresh Python and npm dependencies, 78 passing Python tests, production build and browser recovery passed at all four sizes. |
| Revised | 82 Python tests passed with a Starlette TestClient deprecation warning. pip check and selected Ruff checks passed. |
| Web | ESLint, TypeScript and static export passed. Playwright drove organizer and attendee pages at 1440×900, 1366×768, 768×1024 and 390×844. |
| Alternate branches | Workshop-only repair, D and D+B interruption followed by reload and recalculation, persisted redirect and a harmless closure passed. |
| Benchmark | 30/30 small feasibility outcomes. Only 16 have solutions. Both durable redirect strategies prevent duplicates. The restart control deliberately repeats an insert. It is not a real process restart benchmark. |
| Tool use | Tests use mocked HTTP. The service enforces read-only lookups and a separate optimizer. No live NVIDIA credential or endpoint was tested. |
| Out of scope for this environment | Laptop directory permissions, Git staging, exact role or watchdog runs, prior video, Windows executable behavior, remote deploy, provider credits and submission. |

A recovery test is not a full accessibility, load or security audit. The attendee JSON and calendar checks use in-process HTTP. The browser test independently reads the rendered public page. Do not extrapolate the tiny benchmark to real conferences.
