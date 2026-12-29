---
name: change-model
description: Workflow for creating or modifying a Gradeually database model.
---

# Change a model

1. Read `docs/data-model.md`. Use the `database-modeling` skill.
2. Write down: the need, the proposed fields and constraints, what happens to existing rows, and how to undo it.
3. Get approval if it differs from `docs/data-model.md`. Always get approval to remove or rename a column.
4. Change the model and create a named migration. Read it.
5. Update forms, the copy service, queries and tests.
6. Migrate a fresh database, then a copy with data.
7. Update `docs/data-model.md`. Run `/review-changes`.
