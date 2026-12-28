# Review: captions_panel

## Found

1. Merge of two speakers always kept the first speaker. Test: `test_split_and_merge`.
2. Scroll wrote `state.scrollTop` in place. Repaired: draw uses the list scroll.
3. Ctrl+H was listed and not wired. Test: `test_ctrl_h_replace`.
4. Search was case sensitive. Test: `test_search_case_insensitive`.
5. Overlap is allowed. Still open.
6. Undo only emits. Still open.
7. Timecode is non-drop. Still open.
8. Warnings for 3000 rows are all computed. Still open.
9. Split id suffix is weak. Still open.
10. Break lines can cut mid-word when forcing two lines. Still open.
11. 3000 captions stay virtualised. Covered.
12. Hindi and emoji. Covered.
13. Empty list. Covered.
14. Destroy twice. Covered.
15. Find-next test is loose. Still open.

## Repaired

- Mixed-speaker merge.
- Scroll no longer mutates state.
- Ctrl+H.

- Search and replace ignore case. Test: `test_search_case_insensitive`.

## Still open

- Overlapping captions.
