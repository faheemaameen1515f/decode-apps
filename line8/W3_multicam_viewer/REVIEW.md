# Review: W3_multicam_viewer

## Found

1. Delete key committed `args.index` after `selectedCut` was already -1. Test: `test_delete_cut_command`.
2. `deleteCut` was missing from `commands()`. Same test.
3. Pointer move/up were bound on both the root and the window, so one event could run twice. Guarded with the event object.
4. `set` during a cut drag is used by the existing test, so drag is kept across `set`. Still open as a host hazard.
5. Extra cameras above 9 are dropped. Still open.
6. No visible focus on tiles. Still open.
7. Record only while playing. Covered.
8. Audio follow. Covered.
9. Cut drag Escape. Covered.
10. Two viewers share window listeners. Still open.
11. Tests stub pictures. Still open.
12. Change cut does not clamp camera until normalize. Still open.
13. Destroy does not clear the change listener list. Still open.
14. Program and preview on the same camera: red wins. Still open.
15. Hindi camera name. Covered.

## Repaired

- `deleteCut` command and key.
- Duplicate pointer event guard.
- Window pointer listeners bind only during a cut drag. Test: `test_destroy_unbinds_window`.

## Still open

- `set` during a live cut drag keeps the drag, because the existing test does that.
