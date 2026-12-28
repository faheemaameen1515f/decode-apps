# S7_flow hard cases

1. Identical frames: flow is near zero, block score is near zero, frozen flag is true.
2. A frame shifted by 2 pixels: flow near (2, 0) in the interior.
3. A hard cut: block score is high, cut flag is true.
4. Warp with zero flow returns the source.
5. Warp with constant flow shifts the picture; outside is transparent.
6. Occlusion mask is high where forward and backward flow disagree.
7. In-between at t=0 matches the first frame; t=1 matches the second, within warp error.
8. In-between at t=0.5 of a 2-pixel shift lands near a 1-pixel shift.
9. 1x1, odd sizes, and pictures smaller than a pyramid level.
10. threads 1/2/4 match.
11. 480x270 flow under 15 ms.
12. Inputs unchanged.
13. 200 random sizes for block score against numpy.
14. Unaligned arrays are copied or refused.
