---
name: refactor
description: Workflow for restructuring Gradeually code without changing behavior.
---

# Refactor

1. Read `docs/architecture.md` and `docs/conventions.md`.
2. Name the problem being solved. "Cleaner" is not enough.
3. Make sure tests cover the current behavior. Add them first if not.
4. Work in small steps, with tests passing after each.
5. Change no behavior, URLs, database or visuals. If one must change, stop and use another workflow.
6. Prefer deleting code to adding a layer.
7. Moving code between apps or changing boundaries needs approval and an entry in `docs/decisions.md`.
