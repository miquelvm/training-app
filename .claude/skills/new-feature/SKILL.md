---
name: new-feature
description: Workflow for starting a new Gradeually feature or roadmap step.
---

# New feature

Input: a roadmap step or requirement ID.

1. Read `CLAUDE.md`, the step in `docs/roadmap.md`, its requirements, and the docs listed for the task in `CLAUDE.md`.
2. If the feature is not in the current step, stop and ask.
3. Look at existing code for something to reuse.
4. Present a short plan: behavior, files, model changes, screens, tests, open questions. Wait for approval.
5. Create a `feat/` branch.
6. Build in this order: model, form and service, view, template, styles. Test along the way.
7. Run `/review-changes`.
8. Update the docs and tick only the roadmap checks that were verified.
9. Report what works, what was checked, and what was not.
