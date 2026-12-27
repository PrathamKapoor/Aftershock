# Aftershock

## Project description

I helped organize a hackathon with 50 submissions. When a room closes, changing a spreadsheet is easy. The harder question is whether the volunteer at the door, the public schedule and the attendee calendar agree.

Aftershock helps organizers investigate a disruption, compare feasible repairs and authorize the effects. A bounded agent can read event facts, simulate different priorities and recommend a verified plan. A separate solver and validator enforce availability, capacity, equipment, shared people, resources and budget. The organizer controls publication.

In the Harbour Summit demo, a volunteer is already assigned when two more rooms close. Aftershock invalidates the stale approval, keeps the assignment and finds a linked change for the keynote and workshop. It then checks the published schedule and calendar. Judges can edit a second venue and see a different decision, or close every AV room and inspect a refusal.

The local demo uses manual input. The live model path has been tested with simulated replies only. In 120 bounded synthetic trials, all 108 completed comparisons matched exhaustive enumeration and 12 deliberately exhausted searches returned unknown. Reservations and notices are sandbox records.

## Walkthrough script

| Seconds | On screen |
|---|---|
| 0–15 | Open the attendee schedule and introduce the organizer problem. |
| 15–40 | Explain manual mode. Close A from ten to two. Simulate without publishing. |
| 40–65 | Compare the fewest moves with keeping ten. Focus the keynote dependency and select Hall D. |
| 65–85 | Approve the redirect, pause and reload the saved receipt. |
| 85–110 | Close D and B at eleven. Review the linked moves and approve again. |
| 110–135 | Show the seven checks, stable attendee view and calendar download. |
| 135–150 | Close all AV rooms. Inspect a tested reopening that requires consent. |
| 150–171 | Edit Tidal, confirm a new run, replan, report the measured scope and show the local address. |

Use the [judge quickstart](../README.md), [technical FAQ](faq.md) and [evidence](phase2.md). The release needs independently verified public links and genuine live evidence before submission.
