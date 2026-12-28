# Hard cases for shortcuts_editor

1. Empty command list, one command, hundreds of commands.
2. A command with no keys, one key, several keys.
3. Two commands sharing a key in the same panel: conflict shown.
4. Same key in two different panels: not a conflict.
5. Assign a key that is taken: conflict remains until solved.
6. Solve by moving the key, or by clearing the old command.
7. Search with empty query, no match, mixed case, Hindi label.
8. Switch sets: own, like Premiere, like After Effects.
9. Import JSON that is empty, truncated, or missing bindings.
10. Export JSON round-trips.
11. Per-panel filter hides other panels.
12. Listening for a key: Escape cancels, a real key assigns.
13. Modifier-only press is ignored.
14. Printable sheet lists every command and key.
15. Same state, same picture.
16. Input not mutated.
17. Destroy twice.
18. Duplicate keys on the same command are collapsed.
19. Unknown command id in a binding is dropped.
20. Keyboard navigation of the command list.
