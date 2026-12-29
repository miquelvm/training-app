---
name: update-docs
description: Workflow for updating Gradeually documentation.
---

# Update docs

1. Read Documentation in `docs/conventions.md`.
2. Find the one file that owns the fact. Change it there and link from elsewhere.
3. Compare with the code. If they disagree, find out which is right before editing.
4. Search all Markdown files for the old name or rule, including `.claude/`.
5. Record decisions as new entries in `docs/decisions.md`.
6. Cut anything outdated, generic or repeated. Check the links.
7. Check for personal data.
