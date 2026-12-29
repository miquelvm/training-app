---
name: review-changes
description: Review Gradeually changes against the project rules before a commit or handoff.
---

# Review changes

1. Read the full diff, `CLAUDE.md` and the docs for the areas touched.
2. Check in this order:
   - **Correct:** meets the requirement, handles invalid and missing input
   - **History:** completed sessions and copies are safe
   - **Private:** no personal data, addresses or secrets
   - **Scope:** nothing beyond the request, no unapproved dependency
   - **Structure:** right app, import direction, no rules in views or templates
   - **Database:** constraints, migration, query count
   - **Interface:** tokens, existing components, 360 px, keyboard, few words
   - **Tests:** cover the behavior and can fail
   - **Docs:** match the code
3. Run the commit checks in `docs/conventions.md`.
4. List problems by severity, with file and line, the effect and a fix. If there are none, say so.

Review only, unless asked to fix.
