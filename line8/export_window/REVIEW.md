# Review: export_window

## Found

1. Document drag listeners were bound for the life of the page, so two export pages both heard mouse-up. Test: `test_two_instances_drag_isolated`.
2. `onlyPlayheadChanged` ignored `playing` and `showFolderNote`. Repaired.
3. Own preset ids can collide after delete. Still open.
4. Timecode is non-drop. Still open.
5. Size estimate is a planning number. Still open.
6. Preview is a stand-in. Still open.
7. Browse only emits. Still open.
8. Search is substring. Still open.
9. Queue is blocked on empty location. Covered.
10. Escape cancels drag. Covered.
11. Many actions have no key. Still open.
12. Full rebuild loses focus. Still open.
13. GIF fps cap. Covered by correctState.
14. Empty source. Covered.
15. Destroy twice. Covered.

## Repaired

- Drag listeners bind only during a drag.
- Play and folder-note changes redraw fully.

## Still open

- Non-drop timecode.
- Heuristic size estimate.
