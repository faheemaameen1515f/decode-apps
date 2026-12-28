# start_and_palette

Start screen with recent projects, templates, crash recover, a Ctrl+K command palette with fuzzy ranking, guided tours, and delayed tooltips.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.start_and_palette(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) { /* store ev.after, c.set(newState) */ });
  c.on("run", function (ev) { /* ev.id: file.new, file.open, openRecent, recover, or a command id */ });
</script>
```

Open `demo.html` by double click. Ctrl+K opens the palette.

Ranking: exact, prefix, substring, edit distance ≤ 2, then subsequence. Recent commands get a boost when the query is empty.

Tour steps use a given `rect` for the spotlight. Escape or Leave tour ends it.

Tooltip `showTip` waits `delay` ms (default 400) and then fades in.

## Example

`example_input.json` searches `expt`.

`example_output.json` ranks Export first.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- palette query `set`, 30 times after a warm open: median 0.10 ms, max 0.30–0.50 ms

Node mock 40 redraws: 5 ms.

`node test.js`: 19 passed, 0 failed.
Review repairs: Ctrl+K works from the document for the last start page, `get()` returns corrected state, and destroy removes the document key listener and the tooltip timer.

## WHAT DOES NOT WORK

- Thumbnails are colour values, not real project pictures.
- The tour spotlight uses the rectangle given in the step. It does not find a live control by id.
- Tooltip delay uses `setTimeout`. A test or host that needs a still picture should pass `delay: 0` or set `tooltip.visible`.
- Open and New only emit events. There is no file dialog.
- Fuzzy match is on the English command label. It does not search key names.
- The start screen is a full page. It is not a small welcome dialog.
