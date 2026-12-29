---
name: build-component
description: Workflow for creating or changing a Gradeually frontend component or screen.
---

# Build a component

1. Read `docs/design-system.md`. Use the `frontend` and `ui-ux` skills.
2. Check whether an existing component can do it. If not, describe the new one and get approval.
3. Define its content, states and behavior on a phone.
4. Build the HTML, then styles with tokens, then HTMX or JavaScript if needed.
5. Check 360 and 1280 px, keyboard, long text, empty, error and failed-save states. Look at the result in a browser; if that is not possible, say so.
6. Add new components to the table in `docs/design-system.md`. Run `/review-changes`.
