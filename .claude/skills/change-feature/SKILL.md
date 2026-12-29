---
name: change-feature
description: Workflow for modifying behavior that already exists in Gradeually.
---

# Change a feature

1. Read the requirement, its related decisions and the relevant docs from `CLAUDE.md`.
2. Read the code and tests. State the current behavior and the new one.
3. If the change contradicts a requirement or decision, stop and ask.
4. Find everything that uses it: templates, services, queries, tests.
5. Check the effect on existing data, especially completed sessions.
6. Change the tests to describe the new behavior, then the code.
7. Remove what is no longer used.
8. Update `docs/requirements.md` if behavior changed. Run `/review-changes`.
