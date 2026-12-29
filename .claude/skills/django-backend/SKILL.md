---
name: django-backend
description: Django views, forms, services, URLs and settings in Gradeually. Use when writing or changing Python outside models and migrations.
---

# Django backend

**Covers:** views, forms, services, queries, URLs, settings, login.
**Read:** `docs/architecture.md`, `docs/conventions.md`, and the requirement IDs involved in `docs/requirements.md`.

## Workflow
1. Choose the app using the boundaries in `docs/architecture.md`. If an import would go the wrong way, the code is in the wrong app.
2. Write the form first: it defines valid input.
3. One write stays in the view. Several writes go in a service, inside a transaction.
4. Return the same partial for HTMX and the full page. Return 422 for an invalid form.
5. Test success, invalid input and any history rule.

## Watch for
- Editing the plan of a completed session: refuse it on the server, not only by hiding the button.
- Partial logs: missing answers are valid until the user finishes.
- "Done" comes from `SessionLog.completed_at`, never from `Session.status`.
- Actions that change data through GET.
- Dates: use `timezone.localdate()`, not `date.today()`.
