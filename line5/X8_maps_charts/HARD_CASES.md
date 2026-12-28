# X8 maps charts — hard cases written before code

1. Empty data, one value, and many values.
2. Bar, line, pie, counter, timeline, comparison, shape diagram, route, and handwriting reveal.
3. 16:9 and 9:16 frames.
4. A title or label of any length still fits inside the frame.
5. Animation at t=0 is the start, t=1 is the finished chart, and the same t gives the same picture.
6. Negative values, zero total pie, and NaN values do not crash.
7. Route draws on a given picture and does not change that picture.
8. Handwriting reveal of any path shows more of the path as t grows.
9. Shape diagram uses the given polygons and labels.
10. Output is finite float32 and the same size as requested.
11. Very long text shrinks or wraps instead of drawing outside the frame.
12. One-pixel and odd sizes stay finite.
