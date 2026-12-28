# Review: W1_scopes

## Found

1. `command` wrote `this.state` at once. Test: `test_layout_and_commands`.
2. Hover wrote `this.state.hover` on mouse move. Test: `test_hover_does_not_write_state`.
3. Invalid layout from command was not cleaned until the next `set`. Test: `test_command_layout_invalid`.
4. Brightness has a command and no key. Still open.
5. IRE readout uses pane height, not a lit trace. Still open.
6. Skin line is a fixed ray. Still open.
7. Tests stub the canvas. Still open.
8. `scale` is always `"100"`. Still open.
9. Clip warning is global, not per channel. Still open.
10. RGBA length check uses `w*h*3`. Still open.
11. Destroy does not drop bin arrays. Still open.
12. Analyse of 480×270 is under 12 ms. Measured 3–4 ms after repair.
13. Two instances are independent. Good.
14. NaN pixels are skipped. Covered.
15. Same input gives the same bins. Covered.

## Repaired

- Command waits for `set`.
- Hover is local.
- Invalid layout is normalized in the event.
- Analyse reuses the column map. Test: `test_analyse_reuse_same_bins`.

## Still open

- Hover IRE is from the plot, not the trace.
- No brightness key.
