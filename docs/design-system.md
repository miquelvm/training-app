# Design system

## Character

Limestone at dusk: pale rock, heather, ember orange, calm type, plenty of space. It should feel like a well-kept notebook, not an admin panel.

- One main action per screen.
- Space and type create structure. Use borders sparingly and shadows only on dialogs.
- Color means something: heather is interactive, ember on tufa beige marks the current week and high sessions, outcome colors are outcomes. Everything else is stone.
- No gradients, textures, illustrations, emoji or decorative icons.
- The brand is the word **Gradeually** in weight 650. There is no logo.

## Words

- Labels are one to three words: "Log session", "Move", "Skip".
- No welcome text, motivational lines, or subtitles that restate the title.
- Help text only where a wrong entry is likely.
- Empty states: one short sentence and one action. "No session today." · **Add session**
- Sentence case. No exclamation marks. Same word for the same thing: see [Terms](requirements.md#terms).

## Color

Defined once in `static/css/tokens.css`. Components use tokens, never raw values.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#F5F2F4` | Page |
| `--surface` | `#FFFDFE` | Cards, inputs, dialogs, bars |
| `--sunk` | `#E9E3E8` | Planned values, inactive segments, chart grid |
| `--line` | `#D8CFD7` | Dividers. Decorative only |
| `--control` | `#837884` | Input and button borders |
| `--text` | `#2B2531` | Main text |
| `--muted` | `#625968` | Secondary text |
| `--accent` | `#6A3F7F` | Main buttons, links, selected, focus |
| `--accent-strong` | `#4F2C61` | Pressed, text on soft accent |
| `--accent-soft` | `#EADCF1` | Selected background |
| `--second` | `#97430F` | Ember: text on tufa |
| `--second-soft` | `#E7DACB` | "High" badge, current week card |
| `--danger` | `#9A3330` | Errors and delete |

**Outcomes** always show color, icon and label together. In the month view, use the icon with an accessible label. Phones show only the icon; the session type appears from 768 px.

| Outcome | Background | Text and icon | Lucide icon |
|---|---|---|---|
| Great | `#D3E8D3` | `#2B6238` | `sparkles` |
| OK | `#F6E7B4` | `#6E5200` | `check` |
| Bad | `#F5D2CD` | `#8F2F2B` | `trending-down` |
| Injured | `#2B2531` | `#FFFDFE` | `bandage` |

Text pairs above were checked at 4.5:1 or better, and `--control` at 3:1 or better. Recheck when changing a value. Never use pastel for text.

Skipped and replaced sessions use `--sunk`, `--muted` and a text label, not an outcome color.

## Type

Hanken Grotesk, variable weight, Latin subset, stored in the repository as WOFF2 (about 34 KB) with its license. Fallback: `system-ui, sans-serif`. Its digits are equal width, so numbers align.

| Token | Size / line | Weight | Use |
|---|---|---|---|
| `--type-title` | 26 / 32 px | 650 | Screen title |
| `--type-heading` | 19 / 26 px | 600 | Section |
| `--type-body` | 16 / 24 px | 400 | Text, inputs |
| `--type-label` | 14 / 20 px | 500 | Labels, metadata |
| `--type-value` | 22 / 28 px | 600 | Loads, reps, results |

Define sizes in `rem`. Nothing below 14 px. Inputs are never below 16 px.

## Space and shape

- Spacing: 4, 8, 12, 16, 24, 32, 48 px as `--space-1` to `--space-7`.
- Page margin 16 px, 24 px from 768 px. Between cards 12 px, between sections 32 px.
- Radius: 8 px controls, 14 px cards and dialogs, full for badges.
- Touch targets: at least 48 × 48 px, with 8 px between them.

## Layout

| Width | Layout |
|---|---|
| Under 768 px | One column, bottom bar. The base styles |
| 768 px and up | One column, 720 px maximum, bottom bar |
| 1024 px and up | 220 px sidebar, content up to 1040 px. Week view uses seven columns |

- Write base styles for phones and add `min-width` queries. Only these two breakpoints.
- No sideways page scrolling. Wide tables become stacked rows on phones; only charts may scroll inside their own container.
- Keep the main action within thumb reach. Sticky actions sit above the bottom bar.
- Respect `env(safe-area-inset-bottom)`.

## Navigation

Bottom bar, icon and label: **Today** `sun` · **Calendar** `calendar` · **Plan** `layers` · **Progress** `chart-line` · **More** `menu`

- More: Exercises, Climbs, Tests, Settings.
- Inner screens have a back link naming the parent: "‹ Week 3".
- Mark the current item with `aria-current="page"`, accent color and a soft accent background.

## Components

Each lives in `templates/components/` with its styles in `static/css/components.css`. Reuse or extend before creating one.

| Component | Rules |
|---|---|
| **Button** | Primary: accent fill, one per screen. Secondary: surface with control border. Quiet: text only. Danger: danger text, filled only in the confirm dialog. 48 px high |
| **Field** | Visible label above, unit inside at the end, error below. Never use a placeholder as a label. A checkbox sits before its label |
| **Number field** | Minus and plus buttons around the value. `inputmode="decimal"` for loads, `numeric` for counts. Steps: 1 for counts, 1.25 kg, 5 s of work, 30 s of rest between sets, 5 min, 5 mm. Typing any value is allowed |
| **Scale** | Readiness 1–5 and RPE 1–10 as radio buttons. RPE wraps to two rows of five |
| **Outcome picker** | Four radio tiles, two by two, with icon and label |
| **Card** | Surface, 14 px radius, 16 px padding, no shadow. Never put a card inside a card. The current week on Today is tufa |
| **Session card** | Title, type, "High" badge if marked, status or outcome, and "Not logged" when overdue without a log. Whole card opens the session. Under Notes, the same card shows the notes found, also for a test |
| **Session mark** | One session as a 28 px circle, in the week strip and month view: ring for planned, dashed ring with `minus` for overdue, `skip-forward` for skipped, `arrow-right-left` for replaced. Accessible label with type and status |
| **Segments** | Switch between two views of the same data, such as Week and Month |
| **Exercise row** | Closed: name, planned summary ("4 × 6 · 60 kg"), target note, last load ("Last: 6 × 60 kg · 2 Jan"), done state. Open: sets and notes, and for an added hang its grip and edge |
| **Set row** | One row of plain number inputs under column headings, without minus and plus: they do not fit on a phone. Per-hand sets show Left and Right. A value typed in an empty set also fills the later empty sets, and a changed load the later sets with the same load |
| **Grade tally** | One row per grade in the planned range. Flash, Send and Fail buttons show the count and add 1. **Edit** turns the counts into inputs. "Add grade" for others |
| **Choices** | Style tags as buttons that stay pressed, like the scale |
| **Pager** | Previous and next around a heading, such as a week or mesocycle |
| **Meter** | Name, "3 of 4" and a bar. For completed sessions, and sessions per style |
| **Badge** | Short status with text. Not clickable |
| **Table** | Desktop and chart data, and up to four short columns on phones, such as Set, Plan and Actual. Numbers right-aligned |
| **Dialog** | Native `<dialog>`. Bottom sheet on phones, centered on desktop. Confirms destructive actions only, with at most one checkbox. Opened with `command` and `commandfor`, no JavaScript |
| **Message** | One line above the content. Success clears after 4 s; errors stay |
| **Menu** | Secondary actions such as Move, Skip, Replace with outdoor, Duplicate, Delete. Opens as a dialog |

## Key screens

- **Today:** date · today's session cards with **Log** · earlier sessions to log · week strip of seven days · current mesocycle and week. Download reminder last, when due.
- **Session:** title, date, sections, exercise rows. **Log session** is sticky. After completion, each row compares plan and actual. A test session has **Enter results** from its day on. Opened from Today and Calendar; cards under Plan open the editor until the log is complete.
- **Log:** the same list, editable. "Done" on a closed row fills in the plan; open the row to edit it. **All as planned** marks every unanswered exercise. Then readiness, RPE, outcome, notes and **Finish**, the only primary button; Done and Not done are secondary.
- **Calendar week:** seven stacked days on phones, today first in view.
- **Calendar month:** one row per week. The whole row opens that week, because a single day is too narrow to tap.
- **Progress:** six links. Tests and Load open a list with the latest values, and each item opens its chart. Sends by grade, Trends, Sessions and Notes open directly. Results are added and edited here, or all at once from a test session; tests are defined under More.

## Interaction

| State | Treatment |
|---|---|
| Focus | 3 px accent outline, 2 px offset. Never removed |
| Pressed | Darker fill, immediately |
| Saving | Small "Saving", only after 300 ms |
| Saved | "Saved" beside the row, 2 s |
| Failed | "Not saved" and **Retry**. The entered value stays |
| Disabled | Avoid it. Allow the action and explain the problem |

- Prefer undo to confirmation. Confirm only deleting and moving later weeks.
- Moving to a day with planned sessions asks **Keep both** or **Skip**, with nothing chosen in advance.
- Reorder with Up and Down buttons, shown by a **Reorder** checkbox. Past the edge of its section, an exercise goes to the next one.
- Motion: 150 ms, opacity and small movement only. None with `prefers-reduced-motion`.

## Icons

Lucide, copied individually into `static/icons.svg` and used through `<use>`. 20 px in text, 24 px in navigation, 1.75 px stroke, `currentColor`. An icon without visible text needs an accessible name.

## Charts

- Colors are the `--chart-` tokens: `#7A4C92` first, `#D2742F` second. Right hand is always the first, left the second. This pair was checked for color-blind separation. Never use outcome colors for ordinary series.
- Flash and send are steps of one hue: `#6A3F7F` flash, `#C0A0D0` send. Failed tries have their own chart in `--chart-2`.
- Readiness and RPE always show their whole scale, so mesocycles compare.
- Charts are at most 480 px wide, so their text stays in proportion.
- At most two series. For more, use separate small charts. Never two vertical axes.
- Lines 2 px, points 8 px, or 4 px with more than 20 points, grid `--sunk`. Text uses text tokens, never the series color.
- Tapping shows exact values. Every chart has a one-line title, a legend if it has two series, and a "Show table" option.
- With fewer than two points, show the value instead of a chart.

## Accessibility

- WCAG 2.2 AA. Semantic HTML first; ARIA only where HTML has no equivalent.
- Everything works by keyboard, in visual order. After an HTMX update, focus stays in place; after a failed form, it moves to the first error.
- Announce save results through a polite live region.
- Never rely on color alone. Must work at 200% zoom.

## Implementation

- CSS files: `tokens.css`, `base.css`, `components.css`, plus `pages/<name>.css` only for a real one-off.
- Class names: `.set-row`, `.set-row__value`, `.set-row--done`. No IDs, inline styles or `!important`. Nesting at most one level.
- JavaScript: plain modules in `static/js/`, one per behavior, attached through `data-` attributes. No inline scripts. Use HTML or CSS first.
- Pass chart data with `json_script`.
