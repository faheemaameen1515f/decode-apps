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
- `crop`: l, t, r, b
- `masks[]`: type rect|ellipse|pen, box or points with in/out handles
- `motion[]`: `{t, x, y}` sorted by time
- `guides[]`: `{id, axis: v|h, pos}`
- `show`: rulers, grid, safe169, safeShorts, snap
- `trim`: enabled, cut 0..1
- `shuttle.rate`: -8..8. J / K / L change it. The program moves the playhead.

## Interaction

Drag preview, emit on release, Escape cancel. Wheel zooms. Pen tool click adds a point.

Keys: V C M P H tools, J K L shuttle, `'` grid.

Snap pulls a move to 0, 0.5, 1 and to guides when snap is on.

## Example

`example_input.json` is a default overlay. `example_output.json` is a move event.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U.

60 draws of the demo overlay: min 0.00 ms, median 0.10 ms, max 0.70 ms.

`node test.js`: 47 checks, all passed.

## WHAT DOES NOT WORK

- The overlay does not paint the program picture or the two trim pictures. Trim is a split line and In / Out labels.
- The transform box is a 0.4 × scale square around the position, not the layer bounds from the compositor.
- Mask tool does not drag a new rect or ellipse. Add those with `addMask`. Pen click adds corner points; handles default to the point.
- Crop drag on empty space moves the right and bottom edges. Edge hits move one side.
- Rulers are tick marks, not a dragged-out guide well. Add guides with `addGuide`.
- Rotation drag uses atan2 from the anchor and does not keep the grab offset.
- Safe-area sizes are the usual 90% / 80% action and title, and a 9:16 centre column for vertical apps. They are not a legal certification of any platform.
- Tests use a stub canvas. They check state and mapping, not pixels.
