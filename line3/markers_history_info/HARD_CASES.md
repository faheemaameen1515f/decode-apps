# Hard cases for markers_history_info

1. Empty markers, one marker, hundreds of markers.
2. Marker duration 0, negative, past the sequence end, NaN.
3. Filter by colour, chapter, and comment text, including Hindi.
4. History jump to an old step; a later edit warns that the branch will be lost.
5. History with one step and with a missing current index.
6. Info panel with no selection and with mixed clip values.
7. Progress jobs: 0%, 100%, unknown length, cancel.
8. Message area stays in the layout and does not cover the work.
9. Same state, same picture.
10. Input not mutated.
11. Keyboard: M add marker, Delete remove, Enter jump history.
12. Destroy twice.
13. Marker colour that is not in the palette.
14. Two markers at the same time.
15. Cancel of a finished job is ignored.
