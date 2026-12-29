# Gradeually

Personal climbing training app: plan, log, review. One user, mostly on a phone, hosted on a Raspberry Pi 3B+.

Django 5.2 LTS · Python 3.13 · SQLite · Django templates · HTMX · custom CSS · Chart.js on progress pages only.

**Status: preparation.** Do not write application code until the user approves [docs/readiness-checklist.md](docs/readiness-checklist.md).

## Rules that always apply

1. **Stay in scope.** Build only what the current step in [docs/roadmap.md](docs/roadmap.md) needs.
2. **Ask before** adding a dependency, changing the architecture or data model beyond the docs, or changing the design system. Present options and a recommendation. Record the outcome in [docs/decisions.md](docs/decisions.md).
3. **The repository is public.** Never commit training plans, loads, test results, IP addresses, hostnames, passwords or database files. Use invented data in tests and examples.
4. **Completed history is never changed** by editing a plan, a reusable session or a test.
5. **Mobile first.** Design and check at 360 px wide before anything else.
6. **Few words.** UI text is short labels. No slogans, filler, or paragraphs explaining the screen. Docs, comments and commits follow the same rule.
7. **Docs change with the code**, in the same commit.
8. **Report honestly.** Say which checks ran and which did not.

## Read before you change something

| Task | Read |
|---|---|
| Anything | This file and the current roadmap step |
| Behavior or scope | [docs/requirements.md](docs/requirements.md) |
| Code structure, URLs, settings | [docs/architecture.md](docs/architecture.md) |
| Models, migrations, queries | [docs/data-model.md](docs/data-model.md) |
| Any Python, test or commit | [docs/conventions.md](docs/conventions.md) |
| Templates, CSS, JS, UI text | [docs/design-system.md](docs/design-system.md) |
| The Pi, settings, backup | [docs/deployment.md](docs/deployment.md) |
| Agents, skills, handoffs | [docs/ai-workflow.md](docs/ai-workflow.md) |

## If instructions conflict

User's current request → this file → `docs/decisions.md` → other `docs/` → skills → agents.

If a request contradicts a recorded decision, say so before acting. Each fact lives in one file; link to it rather than copying it.
