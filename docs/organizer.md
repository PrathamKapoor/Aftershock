# Run a different event

Start in the [workbench](https://aftershock-harbour.vercel.app/workbench/) with **Events** or the event editor below the timeline. Select **Load Tidal example**, change the name and Reef capacity, then choose **Preview JSON**. Inspect the normalized document and choose **Confirm and create new run**. Copy the new attendee link. Reset restores the imported original and clears sandbox actions in that run.

## A reproducible comparison

The [Tidal example](../contracts/tidal.json) uses five rooms and four movable sessions. Close Pier between 09:15 and 11:30. With the supplied inputs, fewest moves favors Reef at 10:15. Keeping start times favors Reef at 09:15 and relocates Materials lab. Lowest extra cost favors Deck at 10:15. Change Reef capacity to 80 to exclude it for the 85-seat opening. A result that hits the work ceiling is unknown.

The comparison shows up to three placements of the directly affected session, breaking priority ties by larger attendance, earlier start and ID. Each placement has its best full assignment. The summed headcount counts seats per changed session and can count the same person twice. Room costs are total booking costs in paise. All options share the same original cost, so lowest total and lowest difference have the same ordering. One-closure witnesses are individual tests, with no global minimum claim.

## Data rules

Use one calendar day between 1970 and 2099 in Asia/Kolkata (+05:30). Minutes are local integers starting at midnight. End times may reach 1440. Each ID starts with an ASCII letter and contains up to 24 letters, digits, underscores or hyphens. IDs are unique within each table. Use printable, synthetic display names. Keep import requests within 48 KiB. Other requests are limited to 8 KiB.

- Required metadata includes version 1, id, name, city, date in YYYY-MM-DD, zone, starts, rooms and sessions. The initial revision is 1. Supply one to eight distinct candidate starts. Unchanged placements may keep their original time. Travel buffer and total budget default to zero. A redirect_room needs an existing room and a volunteer ID.
- Rooms require id, name, positive capacity, explicit av and projector flags and opens. Optional closes defaults to 1440, cost to zero. Optional reserved_for restricts the room to one session ID. AV satisfies projector needs. Limit eight rooms.
- Sessions require id, name, room, start, duration in 1–720 minutes, people and need (av, projector or null). Optional speaker, cohort and exclusive resource IDs may be null. The special cohort all shares attendance with every named cohort. Pinned defaults to false and until to 1440. Limit twelve sessions and six movable sessions. The published schedule must already be feasible.
- **Paired CSV** uses the JSON metadata and replaces both tables. Download the two templates from the event editor. Keep all columns in order. Use true or false for flags and blanks for optional values. Preview both files together and confirm. The file selectors accept up to 16 KiB each.
- **Closure CSV** uses room,start,end and 24-hour HH:MM times through 23:59. One example row is Pier,09:15,11:30. Limit twelve rows and 4 KiB. The separate upload replaces all existing closures after confirmation. Manual recalculation retains additional closures.

## HTTP examples

Use one cookie jar for owner operations. The API prefix is /api/v1. The calls below use requests from the same origin. In PowerShell, start a fresh demo and compare without writing.

```powershell
$api = 'http://127.0.0.1:8766/api/v1'
$run = Invoke-RestMethod "$api/runs" -Method Post -Body '{}' -ContentType application/json -SessionVariable owner
$root = "$api/runs/$($run.id)"
$inputData = @{revision=1; objective="time"; closures=@(@{room="A";start=600;end=840})} | ConvertTo-Json -Depth 6
Invoke-RestMethod "$root/simulate" -WebSession $owner -Method Post -ContentType application/json -Body $inputData
$event = Invoke-RestMethod "$api/examples/tidal"
$body = @{revision=1;event=$event} | ConvertTo-Json -Depth 10
$preview = Invoke-RestMethod "$root/import-preview" -WebSession $owner -Method Post -ContentType application/json -Body $body
$preview.event.sessions
```

After inspection, POST the previewed event and digest together with revision to /runs/{id}/import. The returned run has a new id and public token. GET /runs/{id}/export downloads its original. GET /runs/{id}/events?after=0 returns ordered evidence. The other operations are documented in [v1](../contracts/v1.md) and the [additive contract](../contracts/phase2.md).

## Optional note input

Use a clear affirmative sentence for every room. Try “A closes 10:00–14:00. Keep the keynote at ten if possible.” Or use “Auditorium A is closed from 10 to 2. Disturb the fewest sessions.” The model must read the event, simulate a permitted objective and return an observed plan ID. Follow-up constraints use separate sentences such as “Opening keynote speaker leaves at 11:30. Budget 50 INR.” Explicit changes need a second click. Ambiguous input, unsupported edits and ungrounded model output stop the proposal. No model action grants approval.

Only send fictional events. Enabling live mode sends the note and relevant schedule facts to NVIDIA. Each investigation allows up to seven requests in 25 seconds and up to 500 output tokens per request. Structured input remains available if the provider fails.
