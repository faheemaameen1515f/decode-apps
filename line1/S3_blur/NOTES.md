# S3_blur

## What it does

Blur and related filters on premultiplied float32 RGBA.

- gaussian: `radius` is sigma, range 0.1 to 500
- box
- directional, radial, zoom
- unsharp mask
- glow: threshold, three gaussian radii, add back
- median 3x3 and 5x5

Edges: `repeat` copies the edge pixel. `transparent` treats outside as `(0,0,0,0)`.

## Gaussian method

Separable FIR kernel truncated at 5 sigma, for every allowed radius. That is slower than a recursive filter and is the method that met the 0.5% error limit.

Measured impulse error relative to the peak:
- sigma 2: 2.70e-7
- sigma 16: 1.59e-6
- sigma 32: 1.59e-6

A Young-van Vliet recursive path and a downsample path were tried and missed 0.5%, so they are not used.

## Build

```
gcc -O3 -std=c11 -shared -o blur.dll blur.c
```

## Use

```python
import blur
out = blur.gaussian(src, 5.0, edge="repeat", threads=4)
out = blur.box(src, 3.0, edge="transparent", threads=2)
out = blur.unsharp(src, 2.0, 0.6, threads=4)
out = blur.glow(src, 0.7, 8.0, 1.0, threads=4)
out = blur.median(src, 3, threads=4)
```

## Example

`example_src.npy` is a 9x9 picture with a white pixel in the centre.  
`example_out.npy` is gaussian sigma 1.5, repeated edges.

## Measured speed

Same VM as earlier packs (Xeon 8488C). 1920x1080, milliseconds:

| call | 1 thread | 2 threads | 4 threads |
| --- | ---: | ---: | ---: |
| gaussian sigma 5 | 164.520 | 106.161 | 70.125 |
| box radius 5 | 26.445 | 22.228 | 19.805 |
| median 3x3 | 552.166 | 280.069 | 142.509 |

cv2.GaussianBlur sigma 5: 19.337 ms. cv2.blur 11x11: 20.311 ms.

Gaussian interior pixels now read the row directly. AVX2 is used for those pixels when the CPU has it. Median fetches each neighbour once and reuses it for all four channels.

Box blur now uses a sliding sum, so radius 32 costs about the same as radius 5. The vertical pass is one running sum over the picture and does not split across threads.

## WHAT DOES NOT WORK

- Gaussian and median are still slower than OpenCV on this 1080p test. Box at 4 threads is close to cv2.blur.
- Box blur vertical pass runs on one thread. Horizontal pass uses the caller thread count.
- Radial and zoom use 16 samples. Fast motion can show banding.
- Directional blur caps at 256 samples.
- Glow adds the blurred highlights on top of the source and can push values above 1.
- Median 5x5 uses insertion sort. It is correct and faster than the first qsort version, still not a histogram median.
- Large gaussian radii are expensive: the FIR kernel grows with sigma, so radius 500 on 1080p is far slower than radius 5.
- The 0.5% impulse test was measured at sigma 2, 16 and 32. Radius 500 uses the same FIR rule and was not timed on 1080p in this pack.
- NaN and Inf in the source become 0. Radius, angle, centre and amount must be finite. Box and directional radius must be 0..500. Glow radius must be 0.1..250 so the doubled pass stays inside 500.
- `test_hostile.py` runs 100 hostile inputs. Each case returns a finite result or a clean error.
