# U9 monitor_overlay

## What it does

Overlay on the program monitor: transform box with scale, rotation and anchor, crop, rect / ellipse / pen masks with bezier handles, motion path keys, guides, rulers, grid, 16:9 safe areas, Shorts / Reels / TikTok safe, snapping, zoom and pan, trim split, JKL shuttle.

```js
const c = DCUI.monitor_overlay(hostElement, options);
c.set(state);
c.get();
c.on("change", fn);
c.command(name, args);
c.commands();
c.destroy();
```

The host should sit on top of the picture. This pack draws lines and handles. It does not decode video.

Positions are composition fractions 0..1 unless noted. `toScreen` / `toComp` map through zoom and pan.

## State

- `compW`, `compH`, `zoom` 0.05..32, `panX`, `panY`
- `tool`: select, crop, mask, pen, hand
- `transform`: x, y, scaleX, scaleY, rotation degrees, anchorX, anchorY
- `bounds`: layer width and height as composition fractions. Default 0.4 × 0.4. The transform box uses these times scale.
- `crop`: l, t, r, b
- `masks[]`: type rect|ellipse|pen, box or points with in/out handles
- `motion[]`: `{t, x, y}` sorted by time
- `guides[]`: `{id, axis: v|h, pos}`
- `show`: rulers, grid, safe169, safeShorts, snap
- `trim`: enabled, cut 0..1, optional `outPicture` and `inPicture` as `{width, height, data, bytes, channels}`
- `picture`: optional program frame `{width, height, data, bytes, channels}` painted under the handles
- `shuttle.rate`: -8..8. J / K / L change it. The program moves the playhead.

## Interaction

Drag preview, emit on release, Escape cancel. Wheel zooms. Pen tool click adds a point. Mask tool drag draws a rect; hold Shift for an ellipse; a click adds a 0.2 box. Crop tool drag draws a new crop box; drag an edge to move that side. Drag from a ruler to place a guide. Rotation keeps the grab offset.

Keys: V C M P H tools, J K L shuttle, `'` grid.

Snap pulls a move to 0, 0.5, 1 and to guides when snap is on. While a move is snapped, the overlay draws a line on that axis.

## Example

`example_input.json` is a default overlay. `example_output.json` is a move event.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U.

60 draws of the demo overlay: min 0.00 ms, median 0.10 ms, max 0.50 ms.

`node test.js`: 64 checks, all passed.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- When `picture` is given, the overlay paints that frame under the handles. With no picture, the host draws the program. Trim paints `outPicture` on the left of the cut and `inPicture` on the right when those frames are given. With no frames, trim is a split line and In / Out labels.
- Pen click adds a point with short handles along the path. Drag a point or an in/out handle to reshape it.
- Safe-area sizes are the usual 90% / 80% action and title, and a 9:16 centre column for vertical apps. The overlay labels those boxes Action, Title, and 9:16. They are not a legal certification of any platform.
- Tests use a stub canvas. They check state and mapping, not pixels.
