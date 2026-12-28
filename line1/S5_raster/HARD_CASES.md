# S5_raster hard cases

1. Axis-aligned rectangle on integer pixels: interior coverage 1, outside 0.
2. Rectangle shifted by 0.5 pixel: edge pixels have coverage 0.5.
3. Triangle with a vertical edge: coverage equals the exact pixel area.
4. Cubic circle approximation: fill is closed and symmetric within flatten error.
5. Even-odd versus non-zero on a self-overlapping bowtie or star.
6. Hole: outer rect plus inner rect with opposite winding under non-zero leaves the hole empty.
7. Stroke of a horizontal line, width 2, butt cap: a  band of height 2.
8. Round cap extends past the end by half the width.
9. Square cap extends past the end by half the width as a square.
10. Miter join on a sharp corner; miter limit turns a long miter into a bevel.
11. Round join and bevel join.
12. Dash pattern splits a stroke; gap stays empty.
13. Feather softens the edge; feather 0 matches the hard fill.
14. Linear gradient interpolates along the axis; radial interpolates by distance.
15. Clip rectangle: pixels outside the clip stay unchanged.
16. Transparent outside the path; destination outside the touched box stays unchanged.
17. 1x1 picture, odd sizes, empty path.
18. threads 1/2/4 match.
19. Inputs unchanged.
20. 200 shapes in one 1920x1080 picture under 15 ms on the bench machine.
21. 200 random sizes compared with the numpy reference.
22. Unaligned and non-contiguous destination or path arrays are copied or refused, never read wrongly.
