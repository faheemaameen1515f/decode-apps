# U10 own_icons

## What it does

331 own icons on a 20×20 grid, one colour (`currentColor`), as `icons.js`:

```js
DCUI.icons.play;          // path string
DCUI.iconPath("play");    // same, or "" if unknown
const sheet = DCUI.own_icons(host, { scale: 1 });
```

`demo.html` is the contact sheet at 100, 125, 150 and 200 %.

Rebuild the path table with `node make_icons.js` if the name list changes. The shipped file is `icons.js`.

## Use

```html
<svg viewBox="0 0 20 20" width="20" height="20">
  <path d="" fill="none" stroke="currentColor" stroke-width="1.4"/>
</svg>
```

Set `d` from `DCUI.iconPath(name)`. Colour comes from CSS, not from the path.

## Names

Transport, edit tools, compositor tools, project, mixer, colour, scopes, audio editors, multicam, panels, and common window actions. The full list is `Object.keys(DCUI.icons)`.

## Example

`example_input.json` asks for `play`. `example_output.json` is the path.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U.

331 icons × four scales drawn in 9.20 ms on first paint of `demo.html`.

`node test.js`: 6343 checks, all passed (count, unique names, 0..20 bounds, required names, unknown name, at least 280 distinct paths, sheet scale clamp and destroy).
Review repair: scale is clamped to 0.5..4, and NaN or 0 becomes 1.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- Each name has its own path. A few pairs still look close at 20 px, such as `save` and `disk`, or `preview` and `reveal`.
- Paths are stroke-first. A few closed shapes also fill if the host sets fill.
- There is no icon font and no PNG set.
- `component.js` builds a contact sheet. It is not a button widget.
- Tests do not rasterize the paths. They check the path strings.
