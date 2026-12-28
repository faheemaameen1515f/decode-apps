# S4_color

## What it does

One pass over a premultiplied float32 RGBA picture:

exposure (stops), white balance, contrast, highlights / shadows / whites / blacks, saturation, vibrance, master and RGB curves as 256 tables, hue / sat / lum curves, lift-gamma-gain wheels, optional 17/33/65 3D LUT with tetrahedral interpolation, vignette, grain by hash.

Also RGB <-> YUV 4:2:0 for NV12, I420 and P010, BT.601 / 709 / 2020, limited or full range.

## Colour rules

The chain unpremultiplies, grades straight RGB, then premultiplies. Alpha 0 stays 0.

Exposure multiplies RGB by `2^stops`. Values may go above 1.

Curves are 256 floats. Index 0 is value 0, index 255 is value 1, with linear interpolation. A curve clamps its input to 0..1.

Hue-hue table replaces hue. Hue-sat and hue-lum tables are multipliers. Identity for those two tables is 1, not a 0..1 ramp.

LUT layout is `(n, n, n, 3)` with axes `(b, g, r)`.

Grain uses a hash of `(x, y, seed)`. Same seed, same grain.

YUV conversion averages 2x2 RGB for chroma. P010 stores 10-bit values in the high bits of uint16, packed as bytes in the returned buffer.

Python copies non-contiguous and unaligned arrays before the C call.

## Build

```
gcc -O3 -std=c11 -shared -o color.dll color.c
```

## Use

```python
import color
out = color.grade(src, exposure=0.3, saturation=1.1, lut=lut, threads=4)
yuv = color.rgb_to_yuv(src, fmt="nv12", matrix="bt709", yuv_range="limited")
rgb = color.yuv_to_rgb(yuv, 1920, 1080, fmt="nv12")
```

## Example

`example_src.npy` is a grey 4x4. Exposure +1 stop gives `example_out.npy` with RGB doubled.

## Measured speed

Same VM (Xeon 8488C). 1920x1080:

| call | 1 thread | 2 threads | 4 threads |
| --- | ---: | ---: | ---: |
| grade with 33-point LUT | 158.504 ms | 82.888 ms | 43.809 ms |
| rgb_to_yuv NV12 | 22.728 ms | 12.844 ms | 8.034 ms |

cv2 RGB to I420 on uint8: 0.961 ms.

numpy grade of 32x32 with the same LUT: 9.846 ms.

## WHAT DOES NOT WORK

- The AVX2 grade path still does most of the chain one pixel at a time. It uses AVX loads and stores, not a full SIMD colour pipeline. yuv_to_rgb AVX2 calls the scalar row loop.
- YUV is slower than OpenCV. 4:2:0 chroma is a box average, not a filtered downsample.
- P010 limited range uses the 8-bit 16/235 style scaled into 10-bit codes, not the exact 64/940 studio swing.
- Highlights, shadows, whites and blacks are simple luma masks, not a film-style tone curve.
- Hue curves are 256 tables indexed by hue in 0..1. They are not a full hue-vs-hue spline editor.
- Curves clamp to 0..1, so a curve after a strong exposure clips highlights.
- Odd YUV sizes are refused. RGB grade allows 1x1.
- Grade does not clamp the result to 0..1. Later packs must handle values outside that range.
- NaN and Inf in the picture, curves or LUT become 0. Grade parameters that are not finite are refused.
- Sides larger than 16384 are refused.
- `test_hostile.py` runs 100 hostile inputs. Each case returns a finite result or a clean error.
