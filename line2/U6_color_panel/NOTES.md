# U6 color_panel

## What it does

A Lumetri-style colour panel for the editor: Basic sliders, three wheels with luma, nine curves, HSL secondary, look browser, and a before/after wipe bar.

```js
const c = DCUI.color_panel(hostElement, options);
c.set(state);
c.get();
c.on("change", fn);
c.command(name, args);
c.commands();
c.destroy();
```

Load `component.js` and `component.css`. The host should have a height. Demo: open `demo.html`.

## State

- `section`: `basic` | `wheels` | `curves` | `hsl` | `looks`
- `basic`: temperature, tint, exposure, contrast, highlights, shadows, whites, blacks, saturation
- `wheels.shadows|midtones|highlights`: `{x, y, luma}` with the puck inside the unit circle
- `curves.active` and point lists `{x, y}` in 0..1. Tone curves keep ends at x=0 and x=1. Hue curves wrap.
- `hsl`: hue / sat / luma ranges with soft handles, invert, showMask, correction
- `wipe`: enabled, position 0..1, mode `wipe|before|after|split`
- `looks`: `{id, name, thumb}` where `thumb` is an image URL or data URL given by the program
- `lookId`, `lookIntensity`, `sample` `{r,g,b}` in 0..1
- `picture`: optional frame `{width, height, data, bytes, channels}` used for the HSL mask preview. Stored as at most 160×90.

`set` never writes into the object you pass. `get` returns a copy.

## Interaction

Drag draws a preview. Mouse-up emits `{type, args, before, after}` and waits for `set`. Escape cancels a drag. Commands and keys emit the same way.

Keys: `1-5` sections, `R` reset section, `I` eyedropper, `W` wipe, `B` before, `A` after, arrows adjust the last focused wheel, basic slider, or HSL handle, Tab cycles HSL handles, Shift is a fine step, Delete removes a curve point.

Eyedropper uses `state.sample` or `command("eyedrop", {r,g,b})`. The program picks the pixel; this panel does not read the viewer.

## Curve maths

Points are sorted and cleaned. Evaluation is Fritsch–Carlson monotone cubic, then clamped to the neighbour y values so a rising grade cannot overshoot.

## Example

`example_input.json` is a full state. `example_output.json` is the change event after moving the highlights wheel x from 0.18 to 0.22.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U target. Treat as relative.

`demo.html` 30 full `draw()` calls after first paint:

- min 0.80 ms
- median 1.10 ms
- max 3.20 ms

Limit in the contract is 8 ms per gesture frame. These draws include three wheels, the curve or the open page, HSL canvases when that page is built, and the wipe bar.

`node test.js`: 98 checks, all passed. 200 looks set+draw stayed under the test's 250 ms guard on the stub DOM.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- This pack draws controls. It does not apply the grade to pixels. The program must run the colour maths.
- Look thumbnails are shown as given. Empty `thumb` draws a flat colour from the look id, not a graded frame.
- The curve and wheel canvases size from `getBoundingClientRect` once per draw. A host with zero size falls back to 140 / 360×220.
- Hue-curve wrap uses the same monotone cubic as the rest of the curve.
- Keyboard arrows edit the last clicked wheel, basic slider, or HSL range. Tab cycles the HSL handles: low soft, low, high, high soft.
- HSL `showMask` dims the range tracks outside the selection. When `picture` is given, the HSL page also draws a mask preview up to 160×90. The program picture itself is outside this pack.
- Wipe is a control. The split picture in the demo is only a stand-in; the real viewer is outside this pack.
- Canvas wheel hues and temperature track colours are painted values, not CSS variables. The rest of the chrome uses the given variables.
- Tests use a stub DOM and a stub 2D context. They check state, events, and cleaning, not pixels on a real canvas.
- Above 48 looks, the grid draws a scrolling window of 48 cards. The window uses the first card height and the grid width, measured once per look draw. A zero-size host falls back to 72 px and 4 columns.
