# Review: U10_own_icons

## Found

1. `test.js` never loaded `component.js`. Test: `test_sheet_scale_and_destroy`.
2. NaN or 0 scale produced a bad SVG size. Same test.
3. Scale 99 was accepted. Same test.
4. Contact sheet is not a full DCUI editor. Still open, and NOTES already say so.
5. `on()` is a no-op. Still open.
6. No keyboard on the sheet. Still open.
7. Full grid rebuilds every draw. Still open.
8. Path bound test reads every number in the path. Still open.
9. Distinct-path test allows some duplicates. Still open.
10. Two sheets share the global icon table. Still open.
11. A few icons look close at 20 px. Still open.
12. No PNG set. Still open.
13. Tests do not rasterize paths. Still open.
14. `set` after destroy is ignored. Covered by destroy test.
15. Unknown icon name returns "". Covered by existing test.

## Repaired

- Scale clamp.
- Sheet tests.

## Still open

- The sheet is a contact sheet, not a button widget.
