---
name: testing
description: Gradeually automated and manual checks. Use when writing tests, choosing what to test or validating a change.
---

# Testing

**Covers:** automated tests, manual checks, regressions.
**Read:** Testing in `docs/conventions.md`, and the checks in the current roadmap step.

## Workflow
1. List the behavior that must hold, using requirement IDs.
2. Test at the lowest useful level: constraint, form, service, then view.
3. Confirm that a new test can fail.
4. Run the app's tests, then all tests, lint and the migration check.
5. For UI changes, do the manual checks as well.

## Always protect
- Copies are independent, both ways
- Completed plans cannot be edited
- Moving a session changes nothing else
- Totals per grade do not count a named climb twice
- Partial logs survive leaving the page
- Signed-out requests redirect to login

Report exactly what ran, with failures. Never weaken a test to make it pass.
