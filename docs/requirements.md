# Requirements

## Vision

Replace a written plan and paper log with one app that shows what to train today, records what happened, and shows progress over time.

**User:** one climber who writes their own periodized plan. Checks the session on a phone at the gym, and usually logs it at home afterwards.

**Success:** after roadmap step 5, the paper log is no longer needed.

## Terms

| Term | Meaning |
|---|---|
| Program | A full training cycle made of mesocycles |
| Mesocycle | A block of weeks with one focus. The UI may say "Block A" as its name |
| Section | Ordered part of a session, such as Warm-up or Fingerboard. Can repeat as a circuit |
| Reusable session | A saved session that is copied into plans |
| Outcome | How a session went: great, OK, bad or injured |
| Tally | Count of flashes, sends and failed tries per grade |

"Section" is used for parts of a session so that "block" is never ambiguous.

## Requirements

### Exercises
- **EX1** Create, edit and archive exercises. Used exercises cannot be deleted.
- **EX2** Four types: strength, hang/pull, climbing, timed. Each form shows only its own fields.
- **EX3** A generic exercise list is preloaded.
- **EX4** An exercise can be marked as done per hand.

### Planning
- **PL1** Program → mesocycle → week → session → section → planned exercise.
- **PL2** A section can repeat for several rounds.
- **PL3** A week can have a label and a deload mark.
- **PL4** Duplicate a session, or a week into one or more empty weeks.
- **PL5** Save a session as reusable. Using it creates an independent copy.
- **PL6** Loads are entered in kg. An optional target note records ranges and intended intensity, such as "7–10 s at 90–95%".
- **PL7** Several sessions can share a day.
- **PL8** Mark a session as high intensity. The mark shows on session cards and in the week view.
- **PL9** Repeat a program from a new start date, or a mesocycle at the end of its program. Logs are not copied.
- **PL10** Change, add or remove a planned exercise in later weeks too. Weeks with their own values keep them.

### Calendar and Today
- **CA1** Week view is the default. Month view shows the outcome, and the session type where there is room. Logged, not logged, skipped and coming sessions look different.
- **CA2** Move or skip a planned session. If the new day has planned sessions, keep them or skip them. Other sessions stay where they are.
- **CA3** Replace any planned session, on any day, with an outdoor session.
- **CA4** Add a one-off session outside a program.
- **CA5** Home shows today's sessions, the current week and the current mesocycle, such as "Week 3 of 8".
- **CA6** Home lists earlier sessions to log: unlogged ones of the last 7 days, and every unfinished log.

### Logging
- **LO1** View a session as one list with expandable exercises.
- **LO2** Log at any time. A partial log is saved and can be finished later. A log can be deleted.
- **LO3** Mark each exercise done or not done. "Done" copies the planned values in one tap.
- **LO4** Edit reps, time and load per set, and per hand where relevant.
- **LO5** Tally flashes, sends and failed tries per V grade, from V0 to V17.
- **LO6** Optionally record named climbs (gym, Moonboard 40° or 25°, spraywall, outdoors), graded V0 to V10, and follow them across sessions.
- **LO7** Optional style tags on climbing exercises.
- **LO8** Readiness 1–5, session RPE 1–10, outcome and notes.
- **LO9** Outcomes:

| Outcome | Color | Meaning |
|---|---|---|
| Great | Green | An achievement or something learned |
| OK | Yellow | Went as planned |
| Bad | Red | Could not finish, or too tired |
| Injured | Black | Got injured. Offers an optional body part |

- **LO10** Add an unplanned exercise to a log.
- **LO11** Show the last load of each exercise. "Done" fills it in for strength exercises without a planned load, except in test sessions.
- **LO12** A hang keeps the grip and edge it was logged with. An added hang can have them too.

### Tests and progress
- **TE1** Define tests with a name, protocol, unit, optional grip, and whether each hand is tested.
- **TE2** Record results with date, value and optional bodyweight.
- **TE3** Show a result as a percentage of bodyweight, or of another test, when the test asks for it.
- **TE4** Enter all results of a test day on one page, opened from the session.
- **PR1** Test results over time.
- **PR2** Sends by grade, per week and per mesocycle.
- **PR3** Load history per exercise.
- **PR4** Planned, completed, skipped and replaced sessions.
- **PR5** Search notes, and filter them by outcome.
- **PR6** Readiness and RPE over a mesocycle.
- **PR7** Sessions per style in a mesocycle.
- **PR8** Failed tries by grade.

### Data and access
- **DA1** One account, signed in for 90 days per device.
- **DA2** Download the full database from Settings.
- **DA3** Home shows a reminder when the last download is over 30 days old, or there is none yet.
- **DA4** Reachable on the home network and through Tailscale.

## Quality requirements

- Usable one-handed at 360 px wide.
- English only, light theme only, V-scale only, kg only.
- Performance budgets: [architecture.md](architecture.md#performance-budgets).

## Out of scope

Timers, live tracking, start and finish times, offline mode, multiple users, social features, native app, direct Tindeq connection.

Planned for later: [roadmap.md](roadmap.md#later).
