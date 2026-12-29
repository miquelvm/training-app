---
name: fix-bug
description: Workflow for diagnosing and fixing a bug in Gradeually.
---

# Fix a bug

1. Read the requirement that describes the correct behavior, and the docs for that area.
2. Reproduce it. If that is not possible, say what is missing instead of guessing.
3. Find the cause, not only where it shows.
4. Write a test that fails because of it.
5. Make the smallest fix. Leave unrelated cleanup out.
6. Look for the same mistake elsewhere.
7. If stored data was damaged, propose the repair separately and get approval.
8. Run the commit checks. Report the cause, the fix and the proof.
