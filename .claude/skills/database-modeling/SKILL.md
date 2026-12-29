---
name: database-modeling
description: Gradeually models, constraints, queries and migrations. Use when adding or changing a model, field, index or data migration.
---

# Database modeling

**Covers:** models, constraints, migrations, query shape.
**Read:** `docs/data-model.md`, all of it.

## Workflow
1. Check that the field is not already derivable. Do not store calculated values.
2. If the change differs from `docs/data-model.md`, get approval first.
3. Put rules in database constraints as well as forms.
4. Create the migration, read it, and check the SQL with `sqlmigrate` if it alters an existing table.
5. Test the constraint and the migration on a copy with data.
6. Update `docs/data-model.md` in the same commit.

## Watch for
- SQLite rebuilds the table for many column changes. Take care with tables that hold logs.
- `flashes` are not included in `sends`.
- Copying must include any new planned field. Extend the copy test every time.
- `on_delete=CASCADE` must never reach a log from the library.
