# Data model

Field lists here are the source of truth until the models exist. After that, update both together.

```
Program ─< Mesocycle ─< Week ─< Session ─< Section ─< PlannedExercise >─ Exercise
                                  │                         │
                                  └── SessionLog ─< ExerciseLog ─< SetLog
                                          │             ├────< ClimbTally
                                          │             └──── StyleTag (many-to-many)
                                          └─< ClimbAttempt >─ NamedClimb

Test ─< TestResult          AppState (single row)
```

## library

**Exercise**: `name` (unique, ignoring case), `kind` (strength, hang, climbing, timed), `category`, `per_hand`, `notes`, `is_archived`
- Categories: fingers, pull, push, legs, core, power, endurance, technique, mobility, conditioning.
- `kind` cannot change once the exercise is used.
- A climbing exercise is never `per_hand`.

**StyleTag**: `name` (unique). Preloaded: sloper, crimp, pinch, roof, undercling, compression, dynamic, coordination, slab.

## planning

**Program**: `name`, `goal`, `start_date` (a Monday), `notes`
- The current program is the one whose weeks include today. There is no "active" flag.
- Weeks of two programs never overlap.
- Changing `start_date` moves every week and session of the program.

**Mesocycle**: `program`, `position`, `name`, `focus`, `notes`

**Week**: `mesocycle`, `position`, `start_date` (a Monday), `label`, `is_deload`
- Inserting or removing a week moves later weeks and their planned sessions by 7 days, after confirmation.
- This is refused if a session of a week that would move or be deleted has a log, complete or not. The same goes for a new `start_date`.
- Deleting a mesocycle moves later weeks the same way. The only week of a mesocycle cannot be removed.

**Session**: `week` (optional), `is_reusable`, `date`, `position`, `title`, `kind`, `is_high`, `status`, `replaces` (optional, one-to-one to Session), `notes`
- `kind`: climbing, fingers, strength, mixed, mobility, test, outdoor.
- `is_high` marks a high-intensity session. It is a label only and triggers no warning.
- `status`: planned, skipped, replaced. Only a planned session can be moved, skipped, replaced or logged. With a log, it can only be moved, and only while the log is partial. **Done is not a status**: a session is done when its log has `completed_at`.
- Reusable sessions have no week and no date. All others need a date. Enforce with a check constraint.
- A one-off session has a date but no week, even on a day inside a program.
- Moving a session changes `date`, to any day, and puts it last on that day. It still belongs to its original week, which lists it under "Moved" when the date is in another week. It can also skip the planned sessions of the new day that have no log.
- A session is **overdue** when it is planned, before today and has no finished log. It is not stored.

**Section**: `session`, `position`, `name`, `rounds` (default 1), `notes`

**PlannedExercise**: `section`, `position`, `exercise`, `notes`, `target_note`, plus the fields for its kind:

| Kind | Fields |
|---|---|
| Strength | `sets`, `reps`, `load_kg`, `load_left_kg`, `target_rpe`, `set_rest_s` |
| Hang | `sets`, `reps`, `work_s`, `rep_rest_s`, `set_rest_s`, `load_kg`, `load_left_kg`, `grip`, `edge_mm` |
| Climbing | `sets` (rounds), `problems` (per round), `duration_min`, `grade_min`, `grade_max`, `wall`, `work_s`, `rep_rest_s`, `set_rest_s` |
| Timed | `sets`, `work_s`, `duration_min`, `set_rest_s` |

- All of these are optional columns in one table. The form shows and validates the ones for its kind.
- `grip`: half crimp, open hand, 3-finger drag, full crimp, pinch, sloper. `wall` is free text.
- `target_rpe` is a whole number from 1 to 10. Accepted ranges are in `RANGES` in `planning/models.py`.
- `load_left_kg` is only for per-hand exercises when the left load differs.
- Numbers hold one value, used to prefill the log. `target_note` holds what a number cannot: "up to 6 sets, 7–10 s, 90–95%" or "3–4 tries". It is shown beside the numbers.
- Planned sets = `sets` × section `rounds`. With no `sets`, "Done" creates no set rows. This suits prehab, mobility and drills.
- `work_s` and `rep_rest_s` on climbing cover on-the-wall intervals, such as 30 s on / 30 s off.
- Rules that always apply to an exercise go in `Exercise.notes`; stop rules for one session go in `PlannedExercise.notes`. Both are shown in the session.

## logbook

**SessionLog**: `session` (one-to-one), `readiness` 1–5, `rpe` 1–10, `outcome` (great, ok, bad, injured), `injury_area`, `notes`, `completed_at`
- The first saved change creates it, not opening the page.
- No `completed_at` means a partial log. Completing requires an outcome; readiness and RPE stay optional. Exercises may stay unanswered.
- `completed_at` is internal. It is not a training time and is not shown.

**ExerciseLog**: `session_log`, `planned_exercise` (optional), `exercise`, `position`, `done` (yes, no, or not answered), `grip`, `edge_mm`, `notes`, `styles`
- No `planned_exercise` means it was added while logging, or removed from the plan afterwards.
- Unique per session log and planned exercise.
- `grip` and `edge_mm` are copied from the plan with the first logged change, and again when the log is completed. They are entered by hand only for an added hang. Later changes to the plan do not reach them.
- "Done" creates the planned sets, unless there are sets already. Without a planned load, a strength set gets the last load, except in a test session.
- The **last load** comes from the latest earlier day with the same exercise, grip and edge: the heaviest set of each side. For strength, test sessions are skipped. It is not stored.
- Entering a set value or a count marks the exercise done.
- Not done keeps the entered sets and counts. **They do not count:** leave out exercise logs that are not `done` in every total.

**SetLog**: `exercise_log`, `number`, `side` (both, left, right), `reps`, `seconds`, `load_kg`, `rpe`
- Unique per exercise log, number and side.
- Which fields a type uses is in `SET_FIELDS` in `logbook/models.py`. Climbing has no sets, only a tally. A timed exercise planned in minutes is stored in seconds.

**ClimbTally**: `exercise_log`, `grade` 0–17, `flashes`, `sends`, `failed_tries`
- Unique per exercise log and grade.
- `flashes`: sent first try. `sends`: sent after more than one try, **excluding flashes**. `failed_tries`: every try that did not send.

**NamedClimb**: `name`, `kind` (gym, Moonboard 40°, Moonboard 25°, spraywall, outdoors), `grade`, `place`, `notes`
- `place` is only for outdoors.
- The form offers V0 to V10. The database accepts 0–17, like the tally.

**ClimbAttempt**: `named_climb`, `session_log`, `tries`, `sent`. Unique per climb and session log.

**Failed tries per grade** = tally failed tries + the tries of climb attempts, without the one that sent.

**Total sends per grade** = tally flashes + tally sends + sent climb attempts. A climb attempt sent with `tries` = 1 counts as a flash. A named climb is therefore not tallied as well, and the log screen says "Not in tally" beside it.

## progress

**Test**: `name`, `protocol`, `unit`, `grip`, `per_hand`, `show_bodyweight_percent`, `percent_of` (optional, another Test), `is_archived`
- One test gives one number. RFD is two tests: 20–80% and 0–200 ms.
- `unit` and `per_hand` cannot change once the test has results or another test uses it.
- `percent_of` needs a test with the same unit and the same `per_hand`. It uses the other test's latest result on or before the same date, for the same side.

**TestResult**: `test`, `date`, `side`, `value`, `bodyweight_kg`, `notes`. Unique per test, date and side.
- The form shows both hands of a day together, with one bodyweight and one note. One hand is enough.
- The date is today or earlier.
- A test day page shows every active test with one bodyweight. It belongs to a date, not to the session: moving a logged test session leaves its results behind. Saving replaces that day's results of the tests shown.

Nothing calculated is stored. Percentages, totals and chart data come from queries:
- **Sends, failed tries and load** count on the date of the session, planned or not. Partial logs count.
- **Load** is the heaviest set of each day, separate for each logged grip and edge. A set with both hands counts for each hand if others were logged per hand.
- **Readiness and RPE** are averaged per week, by the date of the session. Partial logs and one-off sessions count, empty values do not.
- **Styles** count sessions, by date: a style used twice in a session counts once. The whole is the sessions with a done climbing exercise, so outdoor sessions with only named climbs are left out.
- **Sessions** count in the week they were planned for, and only completed logs count as done. One-off sessions are left out. An outdoor replacement counts once, as the replaced session.
- **Notes** come from session logs, exercise logs and test results, finished or not, done or not. Every word must be in the same note, its exercise or test name, or beside a session note in the body part. An outcome filter uses the outcome of the session, so it leaves out tests. "Injured" also lists injuries without a note.

## core

**AppState**: `last_download_at`. One row, created by the first download.
- The date is saved when the copy is ready. Whether the browser finished saving it is not known.

## Rules

- **Copying:** one service copies a session with its sections and planned exercises. Reusable sessions, duplicated sessions, duplicated weeks, and repeated mesocycles and programs all use it. Duplicating a week can fill several weeks of the mesocycle at once. Weeks that already have sessions are not overwritten. Copies start as planned. Copying a week keeps each session's weekday and leaves out outdoor replacements. Repeating also copies the week labels and deload marks, and is refused if the new weeks overlap another program. One-off sessions and logs are never copied.
- **Later weeks:** a change to a planned exercise can also go to later weeks of the mesocycle. It reaches planned sessions without a log and with the same title, and the exercise at the same place among its repeats; if the number of repeats differs, the week is skipped. An edit copies only the fields that changed, and only where the old value was the same. Both loads change together, and so do both grades. An added exercise goes last in the section of the same name.
- **History:** a completed session's plan is read-only. To correct it, reopen the log first. Plan views are guarded by `edits_plan` in `planning/views.py`; add it to every new one. Editing any other session cannot affect it.
- **Outdoor replacement:** in one transaction, mark the original `replaced` and create an `outdoor` session on the same date and week, with no sections or exercises. Undo deletes the new session, and is possible until it has a log. Deleting the new session is the same as undo. Deleting the original keeps the new session.
- **Deleting:** `PROTECT` from exercises, tests and named climbs that are in use, and from sessions with a log. `CASCADE` inside a plan and inside a log. A program with any log cannot be deleted. Deleting a log frees its session.

## Database conventions

- Loads, test values and bodyweight are `DecimalField(max_digits=6, decimal_places=2)`. Never floats.
- Choices use `TextChoices`. Text fields use `blank=True` with an empty string, never null.
- Ordered children have `position` starting at 1. A service renumbers them on reorder. No unique constraint: SQLite cannot defer it, so swapping two items would fail.
- Put ranges and uniqueness in database constraints as well as forms.
- Index `Session.date`. Foreign keys are indexed already. Add others only for a measured slow query.

## Migrations

- One focused migration per change, with a readable name: `0004_session_replaces.py`.
- Never edit a migration that has run on the Pi. Add a new one.
- Keep schema and data changes in separate migrations. Data migrations need a reverse function, or `noop` with a reason.
- Preloaded exercises and tags use a data migration that skips existing names.
- Removing or renaming a column requires user approval and a tested copy of real-shaped data.
