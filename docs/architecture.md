# Architecture

One Django project, one SQLite file, one process manager. No separate API, queue, cache server or frontend build.

```
Phone / desktop ── home network or Tailscale ──> Gunicorn ── Django ── SQLite
                                                    └─ WhiteNoise: static files
```

## Dependencies

| Package | Purpose |
|---|---|
| Django 5.2 LTS | Framework |
| gunicorn | Application server |
| whitenoise | Static files |
| ruff (development only) | Lint and format |
| htmx 2.0.11, one file in the repository | Partial page updates |
| Chart.js 4.6.4, one file in the repository | Charts, loaded only on progress pages |

Nothing loads from a CDN. Adding anything needs approval: see [conventions.md](conventions.md#dependencies).

## Directory structure

Target structure. Create folders when a step needs them.

```
training-app/
├── CLAUDE.md, README.md
├── .claude/            skills/ and agents/
├── docs/
├── manage.py
├── requirements.txt    pinned runtime packages
├── requirements-dev.txt
├── pyproject.toml      ruff settings only
├── config/             settings.py, urls.py, wsgi.py
├── core/               login, More, settings page, database download, shared template tags
├── library/            exercises, style tags
├── planning/           programs to planned exercises, calendar, Today
├── logbook/            session page, logs, tallies, named climbs
├── progress/           tests, results, charts
├── templates/          bare.html, base.html, components/, <app>/
├── static/             css/, js/, fonts/, icons.svg
└── deploy/             systemd unit, update script, example environment file
```

## App boundaries

Imports go one way only:

`core` ← `library` ← `planning` ← `logbook` ← `progress`

- An app may import from any app to its left, never to its right.
- `planning` shows a session's outcome through the reverse relation `session.log`, without importing `logbook`.
- Links and redirects may name a URL of any app. Only imports have a direction.
- `config/urls.py` may include every app.

Inside an app:

| File | Contents |
|---|---|
| `models.py` | Fields, constraints, small properties about one object |
| `forms.py` | All input validation |
| `services.py` | Writes that touch several objects, in a transaction |
| `queries.py` | Reads used by several views, or too complex for one |
| `views.py` | Request in, response out. No business rules |
| `urls.py` | Named routes with `app_name` |
| `admin.py` | Django admin, for repairs |
| `tests/` | `test_models.py`, `test_services.py`, `test_views.py` |

Create `services.py` and `queries.py` only when needed. No repositories, base service classes or generic managers.

## URLs

| Path | Screen |
|---|---|
| `/` | Today |
| `/calendar/?week=YYYY-MM-DD`, `/calendar/month/?month=YYYY-MM` | Calendar |
| `/plan/`, `/plan/<program_id>/`, `/plan/weeks/<id>/` | Plan |
| `/plan/reusable/` | Reusable sessions |
| `/sessions/new/?day=YYYY-MM-DD` | Add a one-off session |
| `/sessions/<id>/`, `/sessions/<id>/edit/`, `/sessions/<id>/log/` | View, plan and log a session |
| `/progress/`, `/progress/tests/`, `/progress/test-day/YYYY-MM-DD/`, `/progress/grades/`, `/progress/trends/`, `/progress/load/`, `/progress/sessions/`, `/progress/notes/` | Progress |
| `/exercises/`, `/climbs/`, `/tests/`, `/settings/` | Under More |

## HTMX

- Each page works from its own URL with a normal GET.
- Views return a partial when `HX-Request` is present, otherwise the full page.
- Partials are named `_name.html` and are included by the full page, so markup exists once.
- Changes use POST. Invalid forms return status 422 with the form and its errors; HTMX is configured to swap 422 responses.
- Creating, editing and deleting whole objects, and moving, skipping and replacing sessions, use normal form posts and redirects. Use HTMX for logging, reordering and tallies.
- The log saves on change, one form at a time and in order. A failed save stays visible with a Retry button.
- Forms marked `data-autosave` are saved by `static/js/autosave.js`. Success is an empty 204 answer, so nothing being typed is replaced. An error replaces only the status line.
- **Finish** waits for open saves. Edits left when the page closes are sent with `sendBeacon`.

## Security

- `LoginRequiredMiddleware` protects every page. Only login is public.
- One account, created with `createsuperuser`. No registration, email or password reset. Reset with `manage.py changepassword`.
- `SESSION_COOKIE_AGE` is 90 days. CSRF protection stays on everywhere.
- HTTP only, so secure-cookie and HTTPS redirect settings stay off. This is acceptable only because the app is limited to a trusted home network and Tailscale. **Never forward a router port to it.**
- `DEBUG` is off unless explicitly enabled. `SECRET_KEY` comes from the environment, and production refuses to start without it.
- Django admin, at `/admin/`, is on everywhere, behind the same account. It lists every model and skips the rules in forms and services, so use it for repairs only, after downloading a copy of the data.

## Settings

One `settings.py`, reading environment variables. `DEBUG=1` turns on development mode; then runserver serves static files and WhiteNoise is off. In both modes, the URL of a stylesheet or script changes with the file. No split settings files or settings package.

`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DATABASE_PATH`, `TIME_ZONE`

SQLite options: WAL journal, `synchronous=NORMAL`, 5-second timeout, `transaction_mode="IMMEDIATE"`.

Locale: `en-gb`, weeks start on Monday.

## Performance budgets

Targets on the Pi 3B+ (1 GB RAM, microSD). Measure in the step that adds the page.

| Measure | Budget |
|---|---|
| Server time, normal page | under 300 ms |
| Server time, progress page | under 800 ms |
| Database queries per page | 12 or fewer, and constant as data grows |
| First load without charts | under 150 KB compressed |
| App memory, all workers | under 200 MB |

- Two Gunicorn workers.
- Fix query count first, then indexes. Add caching only with a measurement that justifies it.
- Avoid needless writes: they wear the card. Do not save sessions on every request or log to files.
