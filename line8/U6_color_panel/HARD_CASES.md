# U6 color_panel — hard cases

Written before tests and code.

## State and numbers
- Missing state, null state, empty object: panel still draws with defaults.
- NaN, Infinity, -Infinity, strings, nulls in every numeric field: clamp or default, never NaN in get().
- Values far outside range: temperature 1e9, exposure -400, wheel x=50, wipe=-3.
- Input object is never mutated by set, drag, command, or get.
- Same state twice gives the same get() and the same drawn layout numbers.

## Wheels
- Puck at centre (0,0), on the rim, and dragged past the rim: radius stays <= 1.
- Luma at -1, 0, +1 and beyond.
- Three wheels independent: moving shadows does not change midtones.
- Double-click a wheel resets that wheel only.
- Keyboard arrows move the focused wheel; Shift is fine step.

## Curves
- Zero points, one point, two points, 40 points.
- Unsorted x, duplicate x, x outside 0..1, y outside 0..1.
- End points stay: cannot delete the first or last point of a tone curve.
- Hue curves wrap: a point at hue 0 and hue 1 are the same neighbourhood.
- Click empty curve adds a point; drag moves it; Delete removes a middle point.
- Eyedropper with a sample colour adds a point on the active curve at the matching axis.
- Eyedropper with no sample, or sample with NaN, does nothing harmful.
- Monotone cubic: a rising set of points never overshoots outside the neighbour y range.

## Sliders
- Coloured tracks still report a number when the track width is 0.
- Scrub, typed value, reset on double-click.
- Temperature track is cool-to-warm; tint is green-to-magenta.

## HSL secondary
- Hue range that wraps past 0 (hi < lo).
- Soft handles cannot cross the hard handles.
- Invert flips the matte, not the handle positions.
- All four handles of one range stay ordered after a drag.

## Wipe and looks
- Wipe at 0, 0.5, 1, and drag past the edges.
- Before / after / split modes.
- Empty look list, one look, 200 looks.
- Look with missing thumbnail, Hindi name, emoji name.
- Applying a look emits the look id; intensity 0..1.

## Interaction contract
- Drag previews; mouse-up emits {type, args, before, after}; state stays old until set().
- Escape during a drag cancels and emits nothing.
- Every command in commands() can be run.
- Keyboard can reach every action.
- destroy() removes listeners; later set() is a no-op.
- Rapid set() during a drag does not throw.
- Host of size 0 does not throw.

## Hostile extras
- Hindi and emoji in labels stored in state.
- 3-hour-looking timecode is not this panel's job; ignore unknown fields.
- Wrong types: curves as a string, looks as an object.
