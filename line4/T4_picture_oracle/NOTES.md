# T4 picture oracle

Float reference pictures and a comparer that names the kind of damage.

## How to use

```text
python T4_picture_oracle/run_tests.py
```

```python
from blend import blend, MODES
from sample import scale_area, gaussian_blur
from color import srgb_to_linear, rgb_to_yuv_709, apply_lut3d
from compare import compare
```

Pictures are float arrays, usually HxWx4, values 0..1.

## Rules used

- 38 blend modes listed in `blend.MODES`.
- Channel modes use the usual public formulas (multiply, screen, overlay, and so on).
- Result is composited over the base with source alpha.
- Dissolve uses a seeded RandomState so the same seed gives the same picture.
- Area scale averages the covered source area.
- Gaussian blur is a separable kernel, radius 3 sigma, edge clamp.
- sRGB uses the IEC curve. YUV 709 and 601 matrices are included.
- 3D LUT is trilinear.
- Comparer looks for shift, half pixel, colour matrix (channel reverse), range, gamma, and edge halo.

## Measured speed

38 blends on 32x32: **0.0048 s**. Gaussian blur sigma 1.5 on 32x32: **0.0422 s**. Area scale 32 to 16: **0.0026 s**. Pack-root tests: **0.029 s**, 18 tests. Hostile run: 100 inputs, 99 ok, 1 clean error, 0 crashes.

## WHAT DOES NOT WORK

- Classic colour burn / dodge / difference use the same formula as the non-classic names. Public docs often do not give a separate numeric definition.
- Soft light uses the common piecewise curve, not a vendor-private variant.
- Hue/sat/color/luminosity use a simple set-lum / set-sat. Out-of-gamut clipping is a scale toward luma.
- Dissolve is a seeded coin flip, not a match to any product's noise.
- The comparer can name more than one cause. It is a hint, not a proof.
- Half-pixel detection only checks a 1-pixel box average on X.
- Blur and scale are Python loops. They are slow on large pictures.
- No 16-bit integer path. Everything is float.
- A picture with NaN or Inf is rejected by blend. The comparer reports `nan`.

## Example

Multiply of 0.5 and 0.5 gives 0.25. See the example JSON files.
