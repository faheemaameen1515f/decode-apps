# Review: effects_browser

## Found

1. Drag wrote `dragId` into state, so `get()` changed without `set`. Test: `test_drag_and_folder`.
2. No Escape cancel for drag. Same test.
3. Document drag listeners lived for the life of the panel. Now bind only during drag.
4. Rename folder has no field. Still open.
5. Own folder delete is one level. Still open.
6. Fuzzy search can over-match. Still open.
7. 500 effects. Covered.
8. Typo `gausian`. Covered.
9. Favourites folder. Covered.
10. Apply event. Covered.
11. Keyboard arrows. Covered.
12. Missing badge. Covered.
13. Frame index. Covered.
14. Two browsers. Still open in a real browser; listeners now unbind after drag.
15. Destroy twice. Covered.

## Repaired

- Local drag state.
- Escape cancels drag.
- Document listeners only while dragging.

## Still open

- No in-place folder rename.
