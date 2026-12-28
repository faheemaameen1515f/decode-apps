# S2_warp hard cases

Written before tests and code.

## Geometry and convention

1. Pixel `(x, y)` covers `[x, x+1) x [y, y+1)`. The centre is `(x+0.5, y+0.5)`.
2. Identity affine with nearest, bilinear, bicubic and area must return the source (area and bilinear exact on identity; bicubic exact on identity for interior pixels).
3. Integer translation by `(tx, ty)` moves pixels by that many pixels with no blur for nearest.
4. Half-pixel translation: nearest picks the documented neighbour; bilinear mixes the two neighbours 50/50.
5. 1x1, 1xN, odd sizes, unaligned-enough pointers, strided rows.
6. Source fully outside destination: touched rectangle empty or fully transparent.
7. Source partly outside: only the touched destination rectangle is written.
8. Singular matrix: refuse, do not crash.
9. Perspective with w' near 0: treat as outside, write transparent.
10. Transparent outside the source, including a 1-pixel fringe.

## Filters

11. Nearest never reads outside the source; outside is transparent.
12. Bilinear at the source edge mixes with transparent (premultiplied), so edges antialias.
13. Bicubic Catmull-Rom at the edge uses transparent outside samples.
14. Area filter when shrinking 2x: each dest pixel is the average of the covered source area, no nearest-style shimmer.
15. Area filter when enlarging falls back to bilinear (documented).
16. Area filter of a constant image stays constant.

## Remap and motion blur

17. Remap with identity maps equals the source.
18. Remap with maps that point outside writes transparent.
19. Motion blur of n identical transforms equals one warp.
20. Motion blur of a 0-length translation list is refused.
21. threads 1/2/4 give the same result.
22. Inputs are not changed.

## Rectangle

23. Only the touched rectangle is computed; pixels outside keep their old values.
24. Empty destination or source is refused.
