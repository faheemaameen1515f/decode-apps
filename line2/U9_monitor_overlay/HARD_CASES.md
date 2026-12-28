# U9 monitor_overlay — hard cases

Written before tests and code.

## View
- Zoom 0, negative, NaN, huge. Clamp to a usable range.
- Pan far off. Picture still maps.
- Host size 0. No throw.
- Same state twice gives the same handle positions.

## Transform
- Move, scale from a corner, rotate around the anchor.
- Anchor drag. Rotation wrap.
- Scale 0 or negative clamps to a small positive value.
- Shift keeps aspect on corner scale.

## Crop
- Crop edges stay ordered: left < right, top < bottom.
- Crop outside 0..1 clamps.

## Masks
- Rect, ellipse, pen with 0, 1, 2, many points.
- Bezier handles on pen points.
- Close path. Delete last point.
- Hit test on a handle.

## Motion, guides, grid, safe
- Motion path with 0 keys, 1 key, many keys. Current time picks the playhead mark.
- Guides horizontal and vertical. Drag a guide. Snap to guides and centre when snap is on.
- Grid spacing 0 becomes a default.
- Safe areas: 16:9 action/title, and Shorts / Reels / TikTok vertical safe.

## Trim and shuttle
- Trim monitor shows two sides. Cut position 0..1.
- JKL: J reverse, K pause, L forward, repeated J/L raise speed.
- Shuttle state is in the state object.

## Contract
- Drag preview, emit on release, Escape cancel.
- Input not mutated.
- commands() complete.
- destroy() then set() is a no-op.
- Hindi names on masks kept.
