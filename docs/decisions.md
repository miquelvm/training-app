# Decisions

Newest last. Do not rewrite an entry: add a new one that replaces it, and mark the old one "Replaced by D-xx".

**Agreed** = chosen by the user. **Proposed** = chosen while writing the docs, awaiting the user's review.

| ID | Decision | Reason | Rejected | State |
|---|---|---|---|---|
| D-01 | Django monolith with SQLite | One user, 1 GB RAM | Separate API or services | Agreed |
| D-02 | Django 5.2 LTS | Supports Python 3.13, maintained until April 2028 | Newer non-LTS releases | Agreed |
| D-03 | Templates, HTMX, custom CSS; no build step | Light, simple, distinctive | Tailwind, JavaScript frameworks | Agreed |
| D-04 | Gunicorn, WhiteNoise and systemd on the Pi | Light and easy to maintain | Docker, nginx | Agreed |
| D-05 | Tailscale for remote access, plain HTTP | Encrypted remotely, no open ports | Self-managed WireGuard, HTTPS | Agreed |
| D-06 | One account, 90-day sign-in | Protection with little friction | No login | Agreed |
| D-07 | Manual download, 30-day reminder, copy before updates | User prefers no automatic backups | Nightly off-device backup | Agreed |
| D-08 | Program above mesocycles | Groups and compares full cycles | Standalone mesocycles | Agreed |
| D-09 | Reusable sessions are copied | Protects history and future weeks | Live links | Agreed |
| D-10 | Four fixed exercise types | Short forms, reliable statistics | One long form, custom fields | Agreed |
| D-11 | Loads entered in kg by the user | Simplicity | Calculated from tests | Agreed |
| D-12 | Tally per grade, optional named climbs | Fast, still useful | Logging every climb | Agreed |
| D-13 | No timers, live tracking or session times | Logged afterwards; another app does timing | Built-in timers | Agreed |
| D-14 | Light pastel theme, chalk and rock, blue accent | User preference; blue stays distinct from outcomes | Dark theme | Replaced by D-42 |
| D-15 | Working name "Gradeually" | User's choice for now | | Agreed |
| D-16 | Five Django apps with one-way imports | Clear boundaries without many small apps | One app, or one per model | Agreed |
| D-17 | Planned fields in one table, validated by type | Simple queries and copying | A table per type, JSON | Agreed |
| D-18 | Reusable and scheduled sessions share a table | One editor and one copy function | Separate template tables | Agreed |
| D-19 | "Done" comes from the log, not a session status | Two sources could disagree | A done status | Agreed |
| D-20 | Completed plans are read-only until reopened | Keeps planned-versus-actual reliable | Snapshot of the plan in each log | Agreed |
| D-21 | Hanken Grotesk, stored locally | Character for 34 KB; equal-width digits | System font | Agreed |
| D-22 | Django's test runner and plain helpers | No extra packages | pytest, factory packages | Agreed |
| D-23 | Admin only in development | Less exposed; the app covers daily use | Admin on the Pi | Replaced by D-51 |
| D-24 | One number per planned field, plus a target note for ranges | Prefills the log without doubling every field | Minimum and maximum for each field | Agreed |
| D-25 | High-intensity mark on sessions, without warnings | Plans use it; warnings stay out of the MVP | Mark in the title | Agreed |
| D-26 | Fill several weeks from one | A mesocycle mostly repeats one week | Duplicating one week at a time | Agreed |
| D-27 | Fixed list of grips, free text for the wall | Progress can be grouped by grip | Free text for both | Agreed |
| D-28 | Programs cannot overlap | The current program comes from the date | An "active" flag | Agreed |
| D-29 | Target RPE is a whole number | One number prefills the log; ranges go in the target note | Half steps | Agreed |
| D-30 | An outdoor replacement has no exercise | Outdoor days are not planned in detail | One climbing exercise | Agreed |
| D-31 | Sessions added from Today or Calendar stay one-off | Copying a week or moving a program leaves them alone | Joining the week of their date | Agreed |
| D-32 | Move, skip and replace are normal form posts | They sit on the session page, so nothing updates in place | HTMX | Agreed |
| D-33 | A tally button adds 1; an Edit checkbox turns counts into inputs | A button and a number do not both fit at 360 px | Tapping the number to edit it | Agreed |
| D-34 | Set rows are plain inputs, and a typed value fills later empty sets | Three values per set fit on a phone; the same load is typed once | Minus and plus buttons | Agreed |
| D-35 | A log can be deleted | Otherwise a log made by mistake blocks its session forever | Reopening only | Agreed |
| D-36 | Sends and load count on the day of the session, planned or not | A week shows everything climbed, outdoors too | The planned week only | Agreed |
| D-37 | Partial logs count for sends and load, not for completed sessions | The climbing happened | Completed logs only | Agreed |
| D-38 | Load history is separate for each grip | Loads of different grips do not compare | One line per exercise | Replaced by D-52 |
| D-39 | Tests and Load open a list before the chart | Shows every latest value at once | A chart with a picker | Agreed |
| D-40 | The reminder shows until the first download | Data without any copy is the most at risk | Waiting 30 days | Agreed |
| D-41 | Downloads leave out sign-ins | They would let anyone with the file open the app | A complete copy | Agreed |
| D-42 | Limestone at dusk: heather accent, ember on tufa beige as second color | Blue did not suggest climbing | Moss green; rust with grey slate | Agreed |
| D-43 | The last load is shown for every loaded exercise, and filled in by "Done" only for strength | A load is typed only when it changes. The load of a max pull is a result, so filling it would invent one | Filling hangs too; asking for starting loads | Agreed |
| D-44 | Changing a load also changes the later sets that had the same load | Filled sets are no longer empty, so D-34 alone would need every set retyped | Editing each set | Agreed |
| D-45 | Today lists unlogged sessions for 7 days, unfinished logs always | Older ones were probably not done; an unfinished log is never meant | No limit | Agreed |
| D-46 | One page for all tests of a day; clearing a value deletes that result | Test sessions stay free of links to tests, so the data model does not change | Linking each planned exercise to a test | Agreed |
| D-47 | For strength, "Done" fills no load in a test session, and the last load skips test sessions. Adds to D-43 | A training load is not a test result, and a tested maximum is not a training load | Treating test sessions like any other | Agreed |
| D-48 | Searching notes also matches exercise and test names, not session titles | "Pull-up" finds every note on pull-ups; a title would match every note of the session | Note text only | Agreed |
| D-49 | Readiness and RPE show as weekly averages | Sessions of different types differ anyway; the average shows build-up and deload | One point per session | Agreed |
| D-50 | Failed tries have their own chart, and replace Total in the table | Tries and sends do not add up; five columns do not fit on a phone | A third part of the sends bar | Agreed |
| D-51 | Admin on the Pi too, for repairs | The real data is there, and the app cannot fix every fault | Repairing a downloaded copy and restoring it | Agreed |
| D-52 | The log stores its own grip and edge, and load history is separate for each pair | Removing an exercise from the plan lost the grip of its logged loads; loads of different edges do not compare either | Reading them from the plan | Agreed |
| D-53 | Later weeks get only the changed values, and only where they had the same value | Weeks differ on purpose, such as a back-off week | Copying the whole session over later weeks | Agreed |
| D-54 | The option for later weeks starts unticked | A change for one week must not spread by accident | Ticked; asking each time | Agreed |
| D-55 | A session moved to a busy day can skip the sessions planned there | Undo brings them back, and they still count as skipped | Deleting them; marking them replaced, which is for outdoor sessions | Agreed |
| D-56 | Overdue sessions get a dashed ring and "Not logged", without an outcome color | A forgotten session looked like a coming one | Marking them skipped automatically | Agreed |
