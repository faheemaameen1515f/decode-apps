# Review: text_panels

## Found

1. Document scrub listeners lived for the life of the panel, so two panels shared a drag. Test: `test_two_instances_scrub_isolated`.
2. Mixed checkbox click can set false. Still open.
3. Align does not clamp to the composition. Still open.
4. Distribute with two items and no spacing is a no-op. Still open.
5. Font list is virtualised. Covered.
6. 3000 fonts. Covered.
7. Escape cancels scrub. Covered.
8. Mixed values. Covered.
9. Hindi font name. Covered.
10. No keyboard for align. Still open.
11. Glyph set is built-in. Still open.
12. Leading Auto only on size command. Still open.
13. Scrub preview updates the label only. Still open.
14. Destroy twice. Covered.
15. Input is not mutated. Covered.

## Repaired

- Scrub listeners bind only during a scrub.

## Still open

- Mixed checkbox.
- Align clamp.
