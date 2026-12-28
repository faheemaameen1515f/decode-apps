# T7 hard cases (written before tests and code)

1. The monkey finds visible buttons, inputs, and links without a hand-written list.
2. A forbidden control is never clicked.
3. The monkey never follows a link that leaves the page.
4. The same seed gives the same replay list.
5. A thrown error is recorded.
6. A button that does nothing is recorded.
7. Overlapping text is recorded.
8. Cut-off text is recorded.
9. Lost focus after a click is recorded.
10. A frame longer than 50 ms is recorded.
11. The report is JSON with a replay list.
12. The demo page plants 25 mistakes. The monkey must find at least 22.
13. Hidden controls are not treated as visible.
14. Typing goes into the focused field.
15. Drag stays inside the page.
