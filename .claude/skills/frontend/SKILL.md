---
name: frontend
description: Gradeually templates, CSS, HTMX and JavaScript. Use when implementing or changing anything rendered in the browser.
---

# Frontend

**Covers:** templates, CSS, HTMX, JavaScript, charts.
**Read:** `docs/design-system.md` and the HTMX section of `docs/architecture.md`.

## Workflow
1. Look for the component in `templates/components/` and `static/css/components.css`. Extend it before creating one.
2. Write semantic HTML that works as a full page.
3. Style with tokens, phone first.
4. Add HTMX where it saves a page load during logging or planning.
5. Add JavaScript only if HTML, CSS and HTMX cannot do it.
6. Check every state: empty, long text, error, saving, failed.

## Watch for
- Raw colors or sizes in components. Use tokens.
- Behavior lost after an HTMX swap. Attach listeners to a parent, or handle `htmx:load`.
- Focus or scroll jumping when a set is saved.
- Chart.js loaded outside progress pages.
