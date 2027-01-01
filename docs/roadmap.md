# Roadmap

One step at a time. A step is finished when its checks pass, it runs on the Pi, and the user accepts it.

**Current step: none.** Steps 1 to 13 are finished and run on the Pi. The next one comes from [Later](#later).

## MVP

### 1. Foundation
Project setup, settings, login, base template, navigation, design tokens, core components, deployment files.
- [x] Signed-out visitors only reach the login page
- [x] The five navigation destinations open on phone and desktop
- [x] Runs on the Pi and restarts after a reboot
- [x] Reachable on the home network and through Tailscale

### 2. Exercises (EX1–EX4)
- [x] The preloaded list appears after migration
- [x] "Per hand" is offered for every type except climbing
- [x] An exercise can be archived, restored and deleted

### 3. Planning (PL1–PL8)
- [x] A 28-week program with four mesocycles can be created
- [x] An 8-week mesocycle can be filled from one week in a single action
- [x] A duplicated week can be edited without affecting the original
- [x] Editing a reusable session changes no existing plan
- [x] Each exercise type shows only its own fields
- [x] A used exercise can be archived but not deleted, and its type is locked

### 4. Calendar and Today (CA1–CA5)
- [x] Moving a session changes only that session
- [x] Outdoor replacement keeps the original visible as replaced
- [x] Home is correct on training days, rest days and outside a program

### 5. Logging (LO1–LO10)
- [x] A session done exactly as planned is logged in under a minute
- [x] Leaving and returning to a partial log loses nothing
- [x] Plan and actual values can be compared after completion
- [x] The paper log is no longer needed
- [x] Style tags are preloaded
- [x] The plan of a completed session is read-only until the log is reopened
- [x] A logged session cannot be deleted or moved by a program, mesocycle or week change

### 6. Tests and progress (TE1–TE3, PR1–PR4)
- [x] Past results can be entered with their original dates
- [x] Each view has a useful empty state and a table alternative

### 7. Data (DA2–DA3)
- [x] A downloaded file has been restored successfully once
- [x] The reminder appears after 30 days and clears after a download

DA1 and DA4 belong to step 1. The pre-update database copy is part of the update script, also in step 1.

## After the MVP

### 8. Last load, To log and test day (LO11, CA6, TE4)
- [x] A session shows the last load of each exercise, per grip and hand
- [x] "Done" fills the last load of a strength exercise when the plan has none
- [x] Loads of a strength exercise never pass between tests and training
- [x] A session forgotten yesterday can be logged from Today
- [x] All results of a test day are entered on one page

### 9. Notes (PR5)
- [x] Notes of sessions, exercises and tests can be searched
- [x] Every injury can be listed

### 10. Trends (PR6–PR8)
- [x] Readiness and RPE show per mesocycle
- [x] Sessions per style show per mesocycle, with unused styles at 0
- [x] Failed tries show beside the sends

### 11. Repeat a program (PL9)
- [x] A program can be repeated from a new start date
- [x] A mesocycle can be repeated at the end of its program
- [x] The original and its logs do not change

### 12. Later weeks and logged grips (PL10, LO12)
- [x] A planned exercise can be changed, added or removed in later weeks in one action
- [x] Logged sessions and values that differ in a later week stay as they are
- [x] Removing an exercise from the plan keeps the grip and edge of its logged loads
- [x] An added hang has a grip and edge
- [x] Runs on the Pi and is accepted

### 13. Move to a busy day (CA1, CA2)
- [x] Moving to a day with planned sessions asks to keep them or skip them
- [x] Logged sessions of that day stay as they are
- [x] Past sessions without a finished log look different from coming ones
- [x] Runs on the Pi and is accepted

## Later

Not ordered. Do not prepare code for these.

- Climb filters: type, and sent or not sent
- Mesocycle comparison
- Loads calculated from test results
- CSV export, automatic off-device backups
- Dark theme
- Training rule warnings, such as a weekly limit on hard finger sessions
- Plan import from AI output
- Optional session duration and training load
