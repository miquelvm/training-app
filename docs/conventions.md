# Conventions

## Python

- `ruff format` and `ruff check` must pass. Line length 100.
- Names say what a thing is: `planned_sets`, not `data`. Include units: `load_kg`, `work_s`.
- Type hints on functions in `services.py` and `queries.py`. Optional elsewhere.
- Comments explain why, never what. No docstring that repeats the function name.
- Write the direct version first. Extract a helper at the third repetition.

## Django

**Models**
- Singular names. Every model has `__str__`, and `Meta.ordering` when order matters.
- Set `related_name` and `on_delete` deliberately, following [data-model.md](data-model.md).

**Views**
- Function-based views, with `require_POST` or `require_http_methods`.
- Use `get_object_or_404`. Load related data with `select_related` and `prefetch_related` in the view or query, not the template.

**Forms**
- Every write is validated by a form or formset, including HTMX requests.
- Rules that need several fields go in `clean()`. Views never read `request.POST` directly for data.

**URLs**
- `app_name` plus names like `session-detail`, `session-log`. Always reverse; never hardcode a path.

**Templates**
- `templates/<app>/session_detail.html`, partials `_exercise_row.html`, shared parts in `templates/components/`.
- No queries or business logic. Move anything beyond a simple `if` or `for` into the view or a template tag.

**Services**
- Plain functions named with a verb: `copy_session`, `replace_with_outdoor`. Use `transaction.atomic` when there is more than one write.
- Do not use signals.

## Errors

- Expected problems appear beside the field or action, and say what to do: "Enter a load from 0 to 500 kg".
- Services raise `ValidationError` for broken rules; views show it.
- Never catch bare `Exception` or hide a failure. Unexpected errors go to the system journal with a traceback, and the user sees a plain error page.

## Security

- Keep Django's defaults: CSRF, auto-escaping, ORM queries.
- No `mark_safe` on user input, no `csrf_exempt`, no SQL built from strings.
- Never log passwords, cookies or full form contents.

## Dependencies

Prefer the standard library, then Django, then a mature small package. Before proposing one, state:
1. What it saves, and what the version without it would look like
2. Size, memory use and whether it installs on `aarch64` without compiling
3. Maintenance status and license

The user approves. Pin the exact version and add an entry to [decisions.md](decisions.md).

## Testing

Use Django's test runner: `python manage.py test`.

**Always test:** services, constraints and form rules, copying and history protection, grade totals and percentages, and each view's main success and failure path.

**Do not test:** Django itself, exact CSS or full HTML output.

- Create data in small helper functions. No fixtures or factory package.
- Name tests by behavior: `test_moving_session_keeps_other_dates`.
- A bug fix starts with a test that fails.
- Use `assertNumQueries` on Today, calendar, session and progress pages.
- UI changes also need a manual check: 360 px and 1280 px wide, keyboard only, empty state, long text and error state.

Before every commit, with `DEBUG=1` set:

```
ruff format --check . && ruff check .
python manage.py makemigrations --check --dry-run
python manage.py test
```

## Git

- `main` is always deployable. Work on `feat/…`, `fix/…`, `refactor/…` or `docs/…`.
- Commit messages: `feat(planning): duplicate a week`. Types: feat, fix, refactor, test, docs, chore. Add a body only when the reason is not obvious.
- One purpose per commit. Do not mix refactoring with behavior changes.
- Commit, push or merge only when the user asks.
- Check the diff for personal data first: the repository is public.

## Documentation

- One home per fact. Link instead of repeating.
- State the rule, then the reason if it is not obvious. Delete what is out of date.
- Do not document what the code already makes clear.
- Record a decision when it is hard to reverse or a reasonable person would ask "why?".
