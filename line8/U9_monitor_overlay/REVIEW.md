# Review: U9_monitor_overlay

## Found

1. Trim picture `data` was stored by reference. Test: `test_trim_pictures`.
2. Scale handle uses distance to the unrotated centre. Still open.
3. Rotation hit uses a mixed anchor model. Still open.
4. Wheel zoom commits at once. Still open.
5. Pen click adds a point at once. Still open.
6. New guides commit on any release. Still open.
7. Toolbar titles have no keys. Still open.
8. Two overlays share window pointer listeners. Still open.
9. Snap runs on move, not on new masks. Still open.
10. Keyboard cannot edit masks or guides. Still open.
11. `_trimOff` canvas stays on the instance after destroy. Still open.
12. Ruler hit bands are fixed pixels. Still open.
13. `setTransform` relies on later normalize. Still open.
14. Tests stub the canvas. Still open.
15. Release event type is the handle kind. Still open.

## Repaired

- Picture data is copied in `cleanPicture`.
- Window pointer listeners bind only during a drag. Tests: `test_destroy_unbinds_window`, `test_two_instances_drag_isolated`.

## Still open

- Rotated scale/rotate handles.
