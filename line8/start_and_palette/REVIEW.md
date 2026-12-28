# Review: start_and_palette

## Found

1. Ctrl+K works only when the start page has focus. Still open.
2. Tooltip timer is cleared on destroy. Covered by code read.
3. Fuzzy `expt` finds Export. Covered.
4. Empty tour stays off. Covered.
5. Hindi recent name. Covered.
6. Escape closes palette or tour. Covered.
7. New and Open only emit. Still open.
8. Tour rect is given, not found. Still open.
9. Thumbnails are colours. Still open.
10. Tooltip position on cards is fixed. Still open.
11. Recent commands. Covered.
12. No match. Covered.
13. Input not mutated. Covered.
14. Two start pages. Still open.
15. Destroy twice. Covered.

## Repaired

- Ctrl+K works from the document for the last start page. Test: `test_ctrl_k_from_document_and_destroy`.
- `get()` returns corrected state. Same test.
- destroy removes the document key listener. Same test.

## Still open

- Tour does not find a live control.
- Two start pages: only the last created or focused page handles document keys.
