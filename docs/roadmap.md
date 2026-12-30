# Roadmap

One step at a time. A step is finished when its checks pass, it runs on the Pi, and the user accepts it.

**Current step: 6. Tests and progress.** Steps 1 to 5 are finished and run on the Pi.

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
- [ ] A downloaded file has been restored successfully once
- [ ] The reminder appears after 30 days and clears after a download

DA1 and DA4 belong to step 1. The pre-update database copy is part of the update script, also in step 1.

## Later

Not ordered. Do not prepare code for these.

- Climb filters: type, and sent or not sent
- Style-tag balance, readiness and RPE trends, mesocycle comparison
- Loads calculated from test results
- CSV export, automatic off-device backups
- Dark theme
- Training rule warnings, such as a weekly limit on hard finger sessions
- Plan import from AI output
- Optional session duration and training load
