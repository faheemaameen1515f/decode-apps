# S3_blur hard cases

1. Radius 0.1, 1, 2.5, 10, 50, 500. Output stays finite.
2. 1x1, 1xN, odd sizes.
3. Transparent edges: outside counts as 0, so a white picture darkens at the border.
4. Repeated edges: outside copies the edge pixel, so a constant picture stays constant.
5. Gaussian impulse response vs a true sampled gaussian: max error below 0.5% of the peak.
6. Box blur of a constant picture stays constant with repeated edges.
7. Directional blur at 0 degrees matches a horizontal box-like blur.
8. Radial and zoom blur of a constant picture stay nearly constant in the interior.
9. Unsharp with amount 0 returns the source.
10. Glow of a dark picture stays dark; a bright spot spreads.
11. Median 3x3 and 5x5 remove a single salt pixel and keep a flat field.
12. threads 1/2/4 match.
13. Inputs unchanged.
14. Radius outside 0.1..500 is refused for gaussian.
