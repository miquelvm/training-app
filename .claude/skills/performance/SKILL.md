---
name: performance
description: Speed and memory use of Gradeually on a Raspberry Pi 3B+. Use when a page is slow, or when adding queries, assets or background work.
---

# Performance

**Covers:** queries, page weight, memory, SD card writes.
**Read:** Performance budgets in `docs/architecture.md`.

## Workflow
1. Measure first, on the Pi if possible. A laptop is many times faster, so its timings prove little; query counts and page weight carry over.
2. Fix in this order: repeated queries, too much data, missing index, template work, assets.
3. Change one thing and measure again.
4. Lock in the query count with `assertNumQueries`.

Test with about three years of invented data: 700 sessions, 15,000 set rows.

## Watch for
- Queries triggered by a template loop
- Loading all history to show one chart; aggregate in the database
- Writes on every page view
- Caching added without a measurement
