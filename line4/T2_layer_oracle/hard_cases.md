# T2 hard cases (written before tests and code)

1. Identity transform: anchor 0, position 0, scale 1, rotation 0 maps a point to itself.
2. Anchor then scale then rotate then position. Order is fixed.
3. Scale 0 sends every point to the layer position. Inverse is UNDEFINED.
4. Negative scale reflects through the anchor/position.
5. Parent chain of 20 multiplies 20 matrices. A point must match the slow loop.
6. Parent scale 0 collapses the child to the parent position.
7. Linear keyframes: midpoint is the average. Outside the first/last key, hold the end value.
8. Hold keyframes keep the left value until the next key time.
9. Bezier with influence and speed uses cubic handles. Influence 0 with matching speeds is not the same as linear unless the speeds equal the linear slope.
10. Auto bezier and continuous bezier produce a smooth speed through an interior key.
11. Spatial bezier follows the curve, not the straight chord.
12. Spatial motion uses arc length so equal time steps cover equal distance when speed is constant.
13. Roving keys get times from arc length between the locked keys.
14. Time stretch 200% makes the layer last twice as long and play at half speed.
15. Time remap reads source time from remap keys, not from layer time.
16. Nested comp without collapse: child point is mapped in the nested comp, then by the precomp layer.
17. Nested comp with collapse: child transform is multiplied by the precomp transform in one chain.
18. Layer order: lower index is drawn later (on top), matching a top-first stack.
19. Track matte alpha uses the matte alpha. Inverted alpha uses 1-alpha. Luma uses Rec.709 luma.
20. Adjustment layer lists the visible layers below it.
21. Motion blur sample times: shutter open = t + phase/360 * frame, length = angle/360 * frame. Samples are evenly spaced, including both ends when sample count > 1.
22. Numbers in cases must match to 1e-9.
23. Same input, same output. Inputs are not changed.
24. Scale values of 0 and negative values stay exact; no epsilon clamp.
