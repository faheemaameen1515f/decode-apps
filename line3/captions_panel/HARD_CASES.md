# Hard cases for captions_panel

1. Empty list, one caption, 3000 captions.
2. Overlapping times, end before start, negative times, NaN, times past duration.
3. Empty text, one word, Hindi and emoji, very long lines.
4. Split at start, at end, in the middle of a word, with a cursor past the text length.
5. Merge of one caption, non-adjacent captions, three selected captions.
6. Search with empty query, no match, overlapping matches, Hindi query, replace all.
7. Line break by length 42 and by reading speed; warnings when a caption is too long or too fast.
8. Multi select with Ctrl and Shift, select all, click empty space.
9. Nudge that would push a caption below 0 or past the duration, or into a neighbour.
10. Style: missing font, size 0, invalid colour, position outside 1–9.
11. Undo is an event with `before`; the panel does not keep a private history.
12. Same state always draws the same list window.
13. Input state is never mutated.
14. Escape cancels an in-place edit; Enter commits.
15. Keyboard: arrows move selection, Delete removes, Ctrl+F search, Ctrl+H replace.
16. Destroy twice is safe.
17. Duration of 3 hours, caption of 1 frame.
18. Speaker empty vs named speakers.
19. Word highlight and word animation flags stored in style, not applied by mutating captions.
20. Scroll position stays valid after delete of the last visible rows.
