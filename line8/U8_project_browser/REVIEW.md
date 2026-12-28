# Review: U8_project_browser

## Found

1. Shift-select read `this.state.selected` instead of the pending view. Repaired in `_onDown`.
2. Escape restored a column resize but did not cancel an item drag. Test: existing `test_column_resize`; Escape now also clears `_dragIds`.
3. Column widths live on the instance, not in `get()`. Still open.
4. Column resize does not emit a change event. Still open.
5. `rowPool` is unused. Still open.
6. Rename field is not auto-focused. Still open.
7. Search fires on every input. Still open.
8. Scroll is local until `setScroll`. Still open.
9. Orphan bins with a missing parent stay hidden. Still open.
10. Icon scrub writes `img.src` until the next draw. Still open.
11. 5000-item timing guard is machine dependent. Still open.
12. `dragOut` emits before === after. Still open.
13. Factory ignores options. Still open.
14. In/out clamp can span the full thumb. Still open.
15. Pointer-up on window only clears flags. Still open.

## Repaired

- Shift-select uses `view().selected`.
- Escape cancels item drag-out.
- Column widths live in `colW`. Test: `test_col_width_in_state`.
- Window pointer-up binds only during a drag or resize. Test: `test_destroy_unbinds_window`.

## Still open

- Rename focus.
