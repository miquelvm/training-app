---
name: check-performance
description: Workflow for checking Gradeually speed, memory and Raspberry Pi compatibility.
---

# Check performance and Pi compatibility

1. Read Performance budgets in `docs/architecture.md` and Pi checks in `docs/deployment.md`. Use the `performance` skill.
2. List the affected pages. Load invented data at realistic size.
3. Record query count, page weight and server time. Note the machine used.
4. Check that new packages install on `aarch64` and what they add to memory.
5. Compare with the budgets. Fix only what exceeds them, measuring before and after.
6. Report as a table: page, measure, budget, result, machine. Mark anything not measured on the Pi.
