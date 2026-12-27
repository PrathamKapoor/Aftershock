# Reproduce the verification

The committed reports are historical evidence for synthetic configurations, not a new certification of the current deployment. Keep these raw results unchanged; use separate working copies for fresh evaluation runs.

Install the project using the [README quickstart](../README.md#run-locally). From the repository root on Windows PowerShell:

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip check
& $python -m pytest -q
& $python -m eval.baseline
& $python -m eval.phase2
& $python -m eval.restart
& $python -m playwright install chromium
& $python -m qa.production_smoke https://aftershock-harbour.vercel.app/
```

On Linux, use `.venv/bin/python` in place of the Windows interpreter path. Consult [CI](../.github/workflows/ci.yml) for the PostgreSQL integration configuration and browser scripts.

## Evidence

- [Methodology, denominators, outcomes and limitations](phase2.md)
- [Original baseline raw results](baseline-results.json)
- [Expanded comparison raw results](phase2-results.json)
- [Process interruption and replay-control results](restart-results.json)
- [Earlier verification](verification.md)
- [CI runs](https://github.com/PrathamKapoor/Aftershock/actions)

For a new hosted verification, use isolated synthetic runs and a separate attendee browser context. Do not publish real participant data or commit credentials. Confirm the exact deployment revision before associating fresh test results with that revision.
