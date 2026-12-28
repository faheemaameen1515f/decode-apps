# Hard cases for text_panels

1. Empty selection, one text layer, mixed values across several layers.
2. 3000 fonts: search, favourites, preview, virtualized list.
3. Font search with empty query, no match, mixed case, Hindi name.
4. Scrub a number: preview while moving, emit on release, Escape restores, input not mutated.
5. Size 0, negative, NaN, huge size, tracking beyond ±1000.
6. Leading auto vs fixed.
7. Paragraph indents that cross, first-line indent negative.
8. Align with no layers, one layer, layers of different sizes.
9. Distribute with fewer than 3 layers; distribute with a fixed gap.
10. Align relative to selection vs composition.
11. Glyphs: empty search, insert emits the character, recent list stays unique.
12. Same state, same mixed readout.
13. Keyboard: arrows scrub by 1, Shift by 10, Tab between panels.
14. Destroy twice.
15. Colour values that are not `#rrggbb`.
16. Favourite toggle does not drop the current font.
17. Composition size 1×1 and 8K.
18. Distribute spacing 0 and negative spacing.
