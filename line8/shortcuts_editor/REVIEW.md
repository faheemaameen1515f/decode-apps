# Review: shortcuts_editor

## Found

1. Clear the other command called the same solve as Give key to this command. Test: `test_solve_clear_does_not_assign`.
2. Conflict paint looked up the full key on a bare cap, so Ctrl+M did not mark M. Repaired.
3. Import has no text field. Still open.
4. Built-in Ctrl+M conflict is intentional. Still open.
5. Command list is a short sample. Still open.
6. Numpad keys are not drawn. Still open.
7. Escape cancels listen. Covered.
8. Modifier-only press ignored. Covered.
9. JSON round trip. Covered.
10. Same panel conflict. Covered.
11. Shared key title. Covered.
12. Input not mutated. Covered.
13. Two editors are independent. Still not tested in a browser.
14. Print is an event. Still open.
15. Meta is stored as Ctrl. Still open.

## Repaired

- `clearOthers` no longer assigns the key to keep.
- Modified conflicts mark the letter cap.

## Still open

- No import field in the page.
- Sample command list.
