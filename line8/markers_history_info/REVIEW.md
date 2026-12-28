# Review: markers_history_info

## Found

1. `editMarker` copied every arg onto the marker, including `id`. Test: `test_edit_marker_ignores_extra_args`.
2. New marker id `m` + length + 1 could collide after deletes. Same test.
3. 400 markers were a full DOM list. Test: `test_three_thousand_markers`.
4. History jump does not truncate. Still open.
5. Null job progress draws 30%. Still open.
6. Seven colours only. Still open.
7. Filter. Covered.
8. Hindi comment. Covered.
9. Cancel done job is a no-op. Covered.
10. Input not mutated. Covered.
11. Message area. Still a layout claim.
12. Marker and history lists are virtualised. Test: `test_three_thousand_markers`.
13. Delete needs a selection. Still open.
14. Tab keys are partial. Still open.
15. Destroy twice. Covered.

## Repaired

- Known marker fields only.
- Unique new ids.

- 3000 markers stay virtualised. Test: `test_three_thousand_markers`.
- Arrow keys move the marker selection. Same test.

## Still open

- History jump warning only.
