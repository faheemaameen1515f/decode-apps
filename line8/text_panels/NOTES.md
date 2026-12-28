# text_panels

Character, Paragraph, Align, and Glyphs panels for the compositor.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.text_panels(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) {
    // store ev.after, then c.set(newState)
  });
</script>
```

Open `demo.html` by double click. The demo loads 3000 font names.

`c.mixed(key)` tells whether the selected layers share a value. Mixed fields show `—`.

Scrub a blue number: drag sideways. The number updates while the mouse moves. Mouse up emits `setChar`. Escape cancels.

## Panels

- Character: font search, favourites, preview, size, leading, tracking, kerning, baseline, stroke width, fill, stroke, faux bold/italic, all caps, small caps.
- Paragraph: left / center / right / justify, indents, space before/after.
- Align: to selection or composition; left/center/right/top/middle/bottom; distribute; spacing.
- Glyphs: built-in character set, search, recent glyphs. Insert appends to selected layer text.

The font list is virtualized.

## Example

`example_input.json` has two selected layers with different fonts and sizes.

`example_output.json` shows mixed size, align left, and distribute with a 12 px gap.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html` with 3000 fonts.

- `set`: 4.8–6.1 ms
- font list scroll, 30 steps: median 0.3–0.4 ms, max 0.7–1.4 ms
- visible font rows: 11

Node mock `set`: 3 ms, 11 visible rows.

`node test.js`: 34 passed, 0 failed.
Review repair: scrub listeners bind only during a scrub, so two text panels do not share a drag.

## WHAT DOES NOT WORK

- Font preview uses the family name in CSS. If the face is not installed, the browser fallback is shown.
- Glyphs are a fixed built-in set, not the real cmap of the chosen font.
- Leading Auto is stored, but changing size only updates leading when `leadingAuto` is true.
- Distribute with fewer than 3 layers and no spacing does nothing.
- Align does not draw handles on the composition; it only rewrites layer `x` / `y`.
- There is no eyedropper for fill or stroke.
- Paragraph justify is a stored flag; the panel does not lay out lines.
- Scrub step is 1 for size/leading and 0.5 for the other numbers. There is no pixel-perfect snap.
