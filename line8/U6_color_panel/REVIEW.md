# Review: U6_color_panel

## Found

1. HSL correction number fields were drawn with no `data-hslcorr-num` and no input handler. Test: `test_hsl_correction_input_and_split_key`.
2. Eyedropper during a curve drag called `command("eyedrop")` and dropped the drag without a clean cancel. Test: existing curve drag tests still pass; the path now cancels the drag first.
3. Split wipe had no key. Test: `test_hsl_correction_input_and_split_key`.
4. Curve points can be unsorted during a drag until mouse-up. Still open.
5. Wheel and curve canvases read layout on each draw. Still open.
6. Two colour panels share window pointer listeners. A drag on one can hear the other if both are dragging. Still open.
7. Look grid is not virtualised. Still open.
8. Tests stub the canvas and do not check pixels. Still open.
9. Hue wrap uses the same monotone cubic as tone curves. Still open.
10. Keyboard arrows edit the last clicked control, not every control. Still open.
11. Empty look thumb draws a flat colour. Still open.
12. HSL mask is a flag only. Still open.
13. Wipe is a control; the real viewer is outside. Still open.
14. `evalCurve` rebuilds tangents for every sample. Still open.
15. A 1 px HSL canvas can divide by a small width. Still open.

## Repaired

- HSL correction inputs commit through `setHslCorrection`.
- Eyedropper cancels the curve drag, then applies the sample.
- `S` sets split wipe.
- Window pointer listeners bind only during a drag. Tests: `test_destroy_unbinds_window`, `test_two_instances_drag_isolated`.

## Still open

- Curve preview is cleaned only on release.
- No pixel tests on a real canvas.
