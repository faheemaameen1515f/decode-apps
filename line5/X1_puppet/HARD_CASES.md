# X1 puppet — hard cases written before code

1. Empty or fully transparent image: no crash, output equals input.
2. One-pixel image, and a 2x2 image.
3. Fully opaque rectangle: mesh covers the interior, rest pose is identity.
4. Soft alpha fringe: mesh includes the fringe, warp keeps a soft edge.
5. Hole in the alpha: triangles do not fill the hole.
6. Two disconnected blobs: a pin on one blob does not drag the other.
7. Thin one-pixel-wide stroke: mesh still builds, or a clear empty-mesh fallback.
8. No pins, or pins that stay at rest: pixels stay put (mean error near zero).
9. One position pin moved: the pinned region follows, distant region lags.
10. Two position pins pulled apart: the shape stretches, mesh stays valid.
11. Pin outside the opaque region: attaches to the nearest mesh vertex.
12. Two pins that land on the same vertex: no singular matrix.
13. Starch pin: the starched region stays closer to rigid than the same pull without starch.
14. Overlap pin: when two parts occupy the same pixel, the higher depth is in front.
15. Bend pin: rotating the pin turns the nearby mesh.
16. Keyframes: linear blend between keys; hold before the first and after the last key.
17. Keyframes with the same time: later key wins, no divide by zero.
18. Large pin motion: no NaN, alpha stays in range.
19. Input array is not overwritten.
20. Same input twice gives the same output.
21. uint8 and float32 images both work; output dtype matches.
22. About 1500 triangles: solve time under 10 ms.
23. RGB image without alpha: treated as fully opaque.
24. Pins with missing keys: rest pose is used.
25. Bend angle wraps across 180 degrees on the short path.
