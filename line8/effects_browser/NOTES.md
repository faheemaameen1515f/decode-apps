# effects_browser

Effects tree with folders, fuzzy search, favourites, own folders, badges, and animated thumbnails from given frames.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.effects_browser(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) { /* store ev.after, c.set(newState) */ });
  c.on("apply", function (ev) { /* apply ev.id to the selection */ });
  c.on("drag", function (ev) { /* start a drag of ev.id */ });
</script>
```

Open `demo.html` by double click. The demo advances `frameIndex` so thumbnails cycle the given colour frames.

Search allows typing mistakes: `gausian` finds Gaussian Blur. Double click or Enter applies. Drag past 4 px emits `drag` and does not apply.

Keyboard: arrows move, Enter apply, F favourite, Ctrl+F search, Left/Right toggle a folder.

## Example

`example_input.json` searches `gausian`.

`example_output.json` lists the visible rows, including Gaussian Blur.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- redraw `set`, 30 times: median 0.20 ms, max 0.80–1.00 ms

Node mock `set` of 500 effects: 6 ms.

`node test.js`: 20 passed, 0 failed.
Review repairs: drag state is local, Escape cancels a drag, and document listeners bind only while dragging.

## WHAT DOES NOT WORK

- Thumbnails are colour frames given by the host, not real effect previews.
- The built-in tree is a short sample, not the full effects list of the program.
- Own folders are added at the root. Effects are not moved into them by drag inside this panel.
- Rename of an own folder is a command only; there is no in-place rename field.
- Search walks every effect on each draw. 500 effects measured fine; tens of thousands were not tried.
- A missing effect still appears, with a Missing badge.
