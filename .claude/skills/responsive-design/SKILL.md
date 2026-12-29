---
name: responsive-design
description: Layout across phone and desktop widths in Gradeually. Use when building or fixing layout, breakpoints, touch targets or overflow.
---

# Responsive design

**Covers:** layout, breakpoints, touch, overflow.
**Read:** Layout, Space and shape, and Navigation in `docs/design-system.md`.

## Workflow
1. Finish the 360 px layout first.
2. Widen the window until it looks wrong, then use one of the two breakpoints.
3. Check 360, 412, 768 and 1280 px, plus 200% zoom.
4. Check with the on-screen keyboard open: the active field and its error stay visible.

The main device is a Samsung A54 with Chrome, about 412 px wide.

## Watch for
- Sideways scrolling caused by long names or number fields. Use `min-width: 0` in flex and grid children.
- Sticky actions covering the last field or the bottom bar.
- `100vh`; use `100dvh`.
- Anything that needs hover.
