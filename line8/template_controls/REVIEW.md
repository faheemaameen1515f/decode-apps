# Review: template_controls

## Found

1. `select` wrote `state.selectedId` and skipped the change event. Test: `test_select_waits_for_set`.
2. Slider preview did not redraw. Repaired: `previewValue` calls `drawAll`.
3. Colour picker. Covered.
4. Hindi and emoji text. Covered.
5. Empty controls. Covered.
6. Key at playhead. Covered.
7. Arrow nudge. Covered.
8. Escape cancels preview. Covered.
9. Editor add/remove. Covered.
10. Cannot move a control across groups. Still open.
11. Media only emits. Still open.
12. No colour eyedropper. Still open.
13. Unknown type becomes text. Still open.
14. 40 sliders redraw. Covered.
15. Destroy twice. Covered.

## Repaired

- Select waits for `set`.
- Preview redraws.

## Still open

- No cross-group drag in the editor.
