# Review: preferences

## Found

1. `test_empty_schema` used `|| true` and could not fail. Test repaired.
2. Search ran on change, not input. Repaired.
3. Captured keys were stored raw, so `p` stayed `p`. Test: `test_listen_key_normalizes`.
4. Browse only emits. Still open.
5. Unknown type skipped. Covered.
6. Restore page. Covered.
7. Escape cancels listen. Covered.
8. Changed values marked. Covered.
9. Empty pages stay empty. Covered.
10. NaN scale. Covered.
11. No folder exists check. Still open.
12. Key capture does not check conflicts. Still open.
13. Default schema is a sample. Still open.
14. Two windows. Still open.
15. Destroy twice. Covered.

## Repaired

- Empty-schema test.
- Live search.
- Key names.

## Still open

- No conflict check on captured keys.
