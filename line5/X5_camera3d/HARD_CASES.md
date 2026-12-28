# X5 camera3d — hard cases written before code

1. Empty scene, one layer, six layers.
2. Camera behind a plane, plane behind the camera, plane crossing the near plane.
3. One-node camera (position + rotation) and two-node camera (position + point of interest).
4. Focal length change: longer lens zooms in.
5. Two planes that intersect: the nearer pixel wins, no whole-plane pop if they cross.
6. Transparent texel: shows what is behind.
7. Point light, spot light, ambient: moving the light changes the picture.
8. Soft shadow from one plane onto another.
9. Depth of field: a plane off the focus distance is blurrier than a plane on focus.
10. Orbit, push, and parallax presets.
11. Parallax from a flat picture plus a depth map: near pixels move more than far pixels.
12. Antialias: a diagonal plane edge is not a hard stair.
13. Input textures are not modified. Same input gives the same output.
14. 6 layers at 960x540 under 120 ms.
15. Zero focal length, negative size, NaN position: no crash, finite output.
