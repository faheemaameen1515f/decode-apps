# T2 layer oracle

Reference compositor maths. Slow on purpose. Compare numbers to 1e-9.

## How to use

```text
cd T2_layer_oracle
python run_tests.py
python build_cases.py
```

```python
from layer import map_point
from interp import eval_keys
from timeops import source_time
from blur import motion_blur_times
```

`cases.json` has 500 cases. Each case has `kind`, `args`, `expected`, `why`, `certainty`.

## Rules used

- Transform order: translate -anchor, scale, rotate, translate position.
- 3D path `map_point3`: -anchor, scale, rotate Z/Y/X, orientation Z/Y/X, position. No camera projection.
- Positive rotation is clockwise.
- Parent world = parent_world * local. Chains of 20 are tested.
- Scale 0 is allowed. Inverse of a zero scale is UNDEFINED.
- Linear, hold, bezier (influence and speed), auto, continuous.
- Bezier handles: time offset = influence/100 * dt, value offset = speed * influence/100 * dt.
- Auto / continuous use neighbour slope and influence 100/3. End keys get speed 0.
- Spatial bezier uses cubic tangents. Motion along the path uses arc length from 400 samples.
- Roving keys get times from arc-length fractions between the locked keys.
- Time stretch: source = (comp_time - start) * (100/stretch) + in_point. Stretch 200 plays at half speed.
- Time remap evaluates remap keys at that source time.
- Nested without collapse: map in the nested comp, then map that point by the precomp layer.
- Nested with collapse: multiply child matrix by precomp matrix.
- Track matte luma uses Rec.709 weights 0.2126, 0.7152, 0.0722.
- Adjustment layer affects enabled layers with a higher index (below it).
- Motion blur: open = t + phase/360 * frame, length = angle/360 * frame. Samples include both ends.

## Measured speed

Replay of 500 cases: **0.0365 s** (about **0.073 ms** per case). Pack-root tests: **0.044 s**, 27 tests. Hostile run: 100 inputs, 76 ok, 24 clean errors, 0 crashes.

## WHAT DOES NOT WORK

- 3D maps a point through orientation and rotation. There is still no camera, no lights, and no perspective divide.
- Auto-bezier is a documented stand-in (neighbour slope, influence 100/3). It is not a vendor-private AE curve.
- Arc length uses 400 straight samples. A very tight curve can miss the true length by more than 1e-9. Cases compare against this same sampler.
- Spatial temporal ease is applied as a 0..1 fraction, then walked by arc length. Separate X/Y temporal eases are not modelled.
- Collapse does not change effect order or blending, only the point transform.
- Track mattes are a factor from one RGBA sample. No pixel pipeline.
- Motion blur returns sample times only. It does not average pictures.
- No masks, no parenting of opacity, no separate dimensions.
- cases.json expected values were written by this same oracle. The hand tests are the independent check.
- A NaN keyframe time is rejected as UNDEFINED. An empty matte sample is rejected.

## Example

`example_input.json`: point (1,1), position (10,20), scale 2. `example_output.json`: (12, 22).
