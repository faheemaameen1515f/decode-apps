# T4 hard cases (written before tests and code)

1. Multiply of 0.5 and 0.5 is 0.25. Screen of 0.5 and 0.5 is 0.75.
2. Normal with alpha 0 leaves the background. Alpha 1 replaces it.
3. Premultiplied edge: a half-alpha red over black is (0.5, 0, 0) if stored straight after unpremultiply, or (0.5,0,0,0.5) if premultiplied.
4. Area-exact scale of a 2x2 picture to 1x1 is the average of the four pixels.
5. Gaussian blur of a constant picture stays constant.
6. Identity 3D LUT returns the same colour.
7. sRGB to linear of 0 is 0, of 1 is 1. Mid grey is darker in linear.
8. YUV round trip of a grey stays grey within 1e-6 for the chosen matrix.
9. Comparer reports shift when the picture is rolled by 2 pixels.
10. Comparer reports half pixel when the picture is shifted by 0.5.
11. Comparer reports gamma when a gamma curve is applied.
12. Comparer reports range when values are scaled into 16-235.
13. Comparer reports colour matrix when channels are swapped.
14. Comparer reports edge halo when a bright rim is added on edges.
15. All 38 blend modes return a finite picture of the same size.
16. Same input, same output.
