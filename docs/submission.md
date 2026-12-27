# Aftershock

**Category** · AI agents for event operations

**Public demo** · [Aftershock](https://aftershock-harbour.vercel.app/) · [Recovery workbench](https://aftershock-harbour.vercel.app/workbench/?demo=1)

**Source** · [GitHub](https://github.com/PrathamKapoor/Aftershock)

## Short description

Aftershock helps organizers recover when a live event schedule breaks. It compares feasible repairs, keeps completed work if a second disruption invalidates an approval, and checks that the attendee schedule and calendar reflect the new plan.

## Project description

When an auditorium closes, the volunteer at the door, the workshop speaker, and everyone holding an old calendar still need to know where to go. Aftershock gives the organizer one place to inspect the disruption, compare recovery options, and approve the changes that affect attendees.

The organizer can choose a structured room closure or enable a bounded incident-note investigator. The investigator reads event facts, checks commitments, and asks a deterministic solver to simulate alternatives. The solver checks room capacity, AV, speaker and resource conflicts, locked sessions, timing, and budget. The organizer reviews the proposed moves and approves a specific plan revision before any effects are written.

The Harbour Summit demonstration starts with a closed keynote room. The organizer chooses Hall D and pauses after assigning a volunteer to the original door. Hall D and Studio B then both become unavailable at eleven. Aftershock invalidates the stale approval, preserves the volunteer receipt, and proposes moving the keynote to Studio B at ten and the workshop to Seminar C. A second approval publishes the correction. A separate attendee browser opens the public link and downloads the verified calendar.

The deterministic engine matched exhaustive enumeration in all 108 completed cases in the expanded synthetic benchmark. Twelve deliberately budget-limited cases returned unknown, and no hard violations appeared in 104 displayed plans. A real process interruption test confirmed that a second process could recover with one volunteer assignment. Public acceptance separately verified PostgreSQL persistence, repeated guest reads, and calendar download. The public walkthrough uses structured input. The optional Inkling provider needs a separately configured backend credential and still requires live verification. Reservations and messages in the demo are sandbox records.

## Stack

Next.js static export, React, TypeScript, HTML5 Canvas, Base UI, FastAPI, Pydantic, Neon PostgreSQL, SQLite, NVIDIA Inkling 2 Small, iCalendar, pytest, Playwright, GitHub Actions, and Vercel.

## Walkthrough outline

| Time | What to show |
| --- | --- |
| 0:00–0:30 | Animated landing illustration, then the real closure and the event constraints that make it consequential |
| 0:30–0:52 | Compare the cost of protecting the keynote start time with moving one session |
| 0:52–1:18 | Pause after redirect, reload, and show the saved receipt |
| 1:18–1:42 | Introduce the second closure, explain stale approval, and show the replacement |
| 1:42–2:07 | Approve the replacement and show the resulting checks |
| 2:07–2:51 | Open the published schedule in a separate session, download the calendar, and summarize the benchmark |

See the [quickstart](../README.md#run-locally), [organizer guide](organizer.md), and [benchmark evidence](phase2.md).
