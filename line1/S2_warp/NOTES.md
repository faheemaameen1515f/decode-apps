# S2_warp

## What it does

Resample a premultiplied float32 RGBA picture with:

- affine (2x3) or perspective (3x3) matrix, source to destination
- nearest, bilinear, bicubic Catmull-Rom, area
- map-based remap (`map_x`, `map_y` are source coordinates)
- motion blur: average of n matrix warps

## Pixel convention

Pixel `(x, y)` covers `[x, x+1) x [y, y+1)`. The sample point is the centre `(x+0.5, y+0.5)`.

The matrix maps source coordinates to destination coordinates. The C code inverts it and walks destination pixels.

Outside the source the sample is transparent black `(0,0,0,0)`. Bilinear and bicubic mix with that transparent outside, which antialiases the edge.

## Build

```
gcc -O3 -std=c11 -shared -o warp.dll warp.c
```

## Use

```python
import warp
dst, box = warp.warp(src, matrix, out_shape=(h, w, 4), filter="bilinear", threads=4)
out = warp.remap(src, map_x, map_y, filter="bicubic", threads=2)
blur = warp.motion(src, [m0, m1, m2], filter="bilinear", threads=4)
```

`box` is `(x0, y0, x1, y1)` of the touched destination rectangle. Pixels outside that rectangle are left as they were. A new destination from `warp.warp` starts as zeros.

Area filter: if the destination pixel covers more than about one source pixel, the covered axis-aligned box is integrated. If the footprint is smaller, area falls back to bilinear.

## Example

`example_src.npy` is 4x4. Matrix is translation by `(1, 0)`. Nearest output is `example_out.npy`.

## Measured speed

Same VM as S1 (Xeon 8488C, 4 cores), not the i5-8250U. 1920x1080, small affine, milliseconds:

| filter | 1 thread | 2 threads | 4 threads |
| --- | ---: | ---: | ---: |
| nearest | 26.713 | 21.228 | 16.760 |
| bilinear | 47.092 | 31.034 | 19.627 |
| bicubic | 110.971 | 60.045 | 36.236 |
| area | 95.216 | 51.986 | 30.653 |

`cv2.warpAffine` on the same picture: bilinear 6.099 ms, nearest 5.530 ms.

Tests: identity, translation, half pixel, 200 random sizes, remap, motion, threads, area shrink, sanitizer. All passed.

## WHAT DOES NOT WORK

- This warp is slower than OpenCV on the same affine 1080p job.
- Area uses an axis-aligned box around the inverse Jacobian, not the exact parallelogram of the destination pixel. Strong shear is only approximate.
- Motion blur writes the whole destination, not only a touched rectangle, and allocates two temporary frames.
- Bicubic identity is exact in the interior. The 2-pixel border mixes with transparent outside.
- Perspective quads that cross the horizon (w changes sign) can get a loose bounding box.
- Singular matrices are refused.
- Remap always writes the whole destination.
- No AVX2 sample kernel yet; `warp_have_avx2` is reported but sampling is scalar.
