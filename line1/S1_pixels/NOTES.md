# S1_pixels

## What it does

Native pixel conversion and compositing for pictures stored as `(h, w, 4)`.

- `uint8` <-> `float32` (divide or multiply by 255, clamp on the way back)
- premultiply / unpremultiply
- sRGB <-> linear with an 8192-entry table and linear interpolation
- 38 blend modes, opacity, optional matte, optional rectangle

Pictures used by blend are **premultiplied** float32 RGBA. sRGB conversion unpremultiplies, converts RGB, then premultiplies again. Alpha is never gamma-converted.

## Build

```
gcc -O3 -std=c11 -shared -o pixels.dll pixels.c
```

On Linux use `-fPIC -lm` and name the file `pixels.so`. AVX2+FMA is chosen at run time. A plain C path is always present.

Sanitizer run used on this Windows image:

```
clang -fsanitize=address,undefined -g -O1 -std=c11 -shared -o pixels_asan.dll pixels.c
```

The WinLibs gcc package here does not ship libasan/libubsan, so the sanitizer binary was built with LLVM-MinGW clang. The release binary is still gcc as required.

## Use from Python

```python
import numpy as np
import pixels

src_f = pixels.u8_to_f32(src_u8, threads=4)
lin = pixels.srgb_to_linear(src_f, threads=4)
pixels.blend(dst, src, mode="overlay", opacity=0.8, matte=None,
             rect=(x, y, w, h), dst_xy=(0, 0), seed=1, frame=0, threads=4)
```

`blend` writes into `dst` in place. `src` is not changed. `rect` is in destination pixels. Only that rectangle is written. `dst_xy` is where source pixel `(0, 0)` lands.

`threads=1` runs on the caller. Larger values use a process-wide pool. Two callers take turns on that pool; results stay the same.

Mode names are in `pixels.MODE_NAMES`. Integer ids are 0..37 in that order.

## Blend rules

Separable modes follow the usual compositor formulas (W3C / PDF where those exist). Hue, saturation, color and luminosity use the W3C non-separable helpers (`lum`, `sat`, `clip_color`, `set_lum`, `set_sat`).

Classic Color Burn / Classic Color Dodge / Classic Difference are the older unguarded forms:

- Classic Color Burn: if source is 0 then 0, else clamp(`1 - (1-backdrop)/source`)
- Classic Color Dodge: if source is 1 then 1, else clamp(`backdrop/(1-source)`)
- Classic Difference: `abs(backdrop - source)` with no 0..1 clamp of the inputs
- Difference: same abs after clamping inputs to 0..1

Add is `backdrop + source` with no clamp. Linear Dodge clamps the sum to 1. Linear Burn, Subtract, Linear Light and Divide may leave 0..1.

Dissolve: hash of `(x, y, seed)` is compared with source alpha after opacity and matte. A selected pixel is painted with the unpremultiplied source colour at coverage 1. Dancing Dissolve mixes `frame` into the seed first.

Stencil Alpha / Silhouette Alpha scale the premultiplied destination by source coverage or its inverse. Stencil Luma / Silhouette Luma use `luma * alpha`.

Alpha Add adds premultiplied source, clamps alpha to 1, then clamps RGB to alpha. Luminescent Premul adds all four channels and clamps alpha to 1.

Darker Color / Lighter Color keep the backdrop when luminances are equal.

Darker/Lighter, Hue and the other non-separable modes unpremultiply first. Alpha 0 gives RGB 0, never NaN.

## Example

Inputs: `example_dst.npy`, `example_src.npy`.  
Call: Normal, opacity 1, rectangle `(1, 1, 2, 2)`.  
Output: `example_out.npy`.

The 2x2 block becomes `[0.85, 0.20, 0.20, 1.0]`. Pixels outside the rectangle stay `[0.10, 0.20, 0.30, 1.0]`.

## Measured speed

Machine for these numbers: Windows VM, Intel Xeon Platinum 8488C, 4 cores, 16 GB. This is **not** the i5-8250U target. Treat the times as relative, not as the laptop numbers.

1920x1080, milliseconds, gcc `-O3` DLL:

| call | 1 thread | 2 threads | 4 threads | numpy / cv2 |
| --- | ---: | ---: | ---: | ---: |
| u8_to_f32 | 11.860 | 6.960 | 4.839 | numpy 22.099, cv2 path 19.033 |
| f32_to_u8 | 4.036 | 2.604 | 1.825 | |
| srgb_to_linear | 23.163 | 13.167 | 7.625 | |
| blend normal | 14.814 | 12.701 | 9.261 | numpy premul over 90.503 |
| blend overlay | 82.558 | 45.556 | 26.927 | |
| blend hue | 100.594 | 54.159 | 31.483 | |

sRGB table max error against the analytic curve: 3.96e-8 (to linear), 4.66e-6 (to sRGB). Limit is 1/4096 = 2.44e-4.

Tests: 200 random sizes, all 38 modes, AVX2 vs scalar, 1/2/4 threads, then the same tests on the sanitizer DLL. All passed.

## WHAT DOES NOT WORK

- Overlay, hue and the other non-Normal modes are still scalar per pixel. At 1080p they are several times slower than Normal.
- The thread pool is one process-wide pool. Two callers cannot blend at the same time; the second waits. Worker threads stay alive until the process ends.
- `pixels_force_scalar` is a process-wide test switch. Do not use it while another thread is converting pixels.
- Dissolve paints selected pixels as opaque source colour. A half-transparent source pixel that wins the hash becomes fully covering. That matches a hard random replace, not a soft dissolve.
- Classic modes are documented formulas, not a claim of bit-match with any commercial product.
- Float pointers must be aligned to 4 bytes. SIMD loads are unaligned at 32-byte granularity, not at 1-byte granularity.
- Blend refuses overlapping `dst` and `src` buffers. In-place blend of a picture onto itself is not supported.
- Values outside 0..1 are kept for several modes. Writing those results to uint8 clamps.
- This pack does not convert YUV, warp, or blur.
