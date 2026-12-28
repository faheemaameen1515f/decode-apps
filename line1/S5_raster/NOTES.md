# S5_raster

## What it does

Antialiased fill and stroke of paths made of move, line, cubic and close.

- fill rules: non-zero and even-odd
- strokes: butt / round / square caps, miter / round / bevel joins, miter limit, dashes
- feather
- linear and radial gradients
- clip rectangle
- writes premultiplied float32 RGBA over the destination

Cubics are flattened with a 0.15 pixel flatness limit. Coverage is the filled length inside each pixel, integrated over the pixel height. Horizontal edges are kept so thin shapes still mark the pixels they cross.

Python copies a non-contiguous destination, draws, then writes back.

## Build

```
gcc -O3 -std=c11 -shared -o raster.dll raster.c
```

## Use

```python
import raster
dst = numpy.zeros((1080, 1920, 4), numpy.float32)
raster.fill(dst, [("M", 10, 10), ("L", 80, 10), ("L", 80, 60), ("Z",)], [1, 0, 0, 1], threads=4)
raster.stroke(dst, [("M", 10, 10), ("L", 80, 60)], [1, 1, 1, 1], width=3, cap="round", join="miter")
```

## Example

`example_src.npy` is a clear 16x16 picture. Fill of the rectangle (3.5, 3.5, 8, 8) with white gives `example_out.npy`.

## Measured speed

Same VM (Xeon 8488C). 1920x1080, 200 filled rectangles:

| threads | ms |
| ---: | ---: |
| 1 | 11.927 |
| 2 | 10.646 |
| 4 | 10.732 |

One large rectangle, 1 thread: 5.921 ms.

cv2 200 filled rectangles on uint8: 0.972 ms.

200 rectangles stay under 15 ms on this VM.

Jobs shorter than 32 rows run on one thread, so 200 small shapes do not pay thread-pool cost.

## WHAT DOES NOT WORK

- Coverage splits each pixel only at edge vertices. An edge that enters the pixel through a vertical side can make the filled-length curve change slope inside a y-span. Rectangle tests stayed within 0.02, but a thin diagonal can be a little off.
- A pixel row with more than 512 edges, or a y-span with more than 256 crossings, drops the extras.
- Round caps and joins are polylines with a 0.3 radian step, not exact arcs.
- Closed strokes are an outer contour plus an inner hole. A very thick stroke on a small shape can make the hole invert.
- Feather is a triangle blur of the coverage, not a true gaussian.
- Gradients are two-stop only.
- The AVX2 composite path still paints one pixel at a time.
- Dash offset on a closed path can leave a short remainder at the seam.
- Path coordinates must be finite and inside -1e6..1e6. Feather must be 0..64. Stroke width must be 0..4096.
- A NaN already in a destination pixel is replaced with 0 only when that pixel is painted. An untouched NaN stays NaN.
- `test_hostile.py` runs 100 hostile inputs. Each case returns a finite result or a clean error.
