# Review: W2_audio_editors

## Found

1. EQ hit-test used gain/48 while the draw used gain/24. Test: `test_eq_hit_matches_draw_scale`.
2. Existing drag tests used the old hit Y. Tests updated to gain/24.
3. Knob DOM rebuilds every draw. Still open.
4. Canvas size is fixed at 480×220. Still open.
5. Only EQ has pointer drag. Still open.
6. Two editors share window pointer listeners. Still open.
7. No keyboard for knob fields. Still open.
8. Alt-drag Q has no tooltip. Still open.
9. Compressor curve is a drawing, not DSP. Still open.
10. De-esser draw can stroke twice. Still open.
11. Destroy does not clear the listener list. Still open.
12. Preset replace relies on later normalize. Still open.
13. Escape cancels EQ drag. Covered.
14. Keys 1-6 pick the effect. Covered.
15. Gate GR clamps. Covered.

## Repaired

- Hit-test Y matches the drawn handle.
- Window pointer listeners bind only during a drag. Tests: `test_destroy_unbinds_window`, `test_two_instances_drag_isolated`.

## Still open

- Knob rebuild on every draw.
