# Review: review_page

## Found

1. Root keydown and document keydown both ran `onKey` when the page was focused, so one key could fire twice in a browser. Repaired: document handler ignores events inside the root.
2. Two review pages both listened on the document. Repaired: only the last focused page handles outside keys.
3. `set` cloned the given object and dropped missing fields. Test: `test_partial_set_keeps_places`.
4. Takes after 9 have no number key. Still open.
5. Video is a slot. Still open.
6. Play only flips a flag. Still open.
7. Enter with no take moves on. Still open.
8. Keys 1-9. Covered.
9. Undo. Covered.
10. Empty places. Covered.
11. Ten takes with `[` `]`. Covered.
12. Input not mutated. Covered.
13. Progress. Covered.
14. Destroy twice. Covered.
15. Hindi reason text. Covered.

## Repaired

- Single key handling.
- Last focused page owns document keys.
- Partial `set` keeps places.

## Still open

- No real video decode.
- Takes past 9 need `[` and `]`.
