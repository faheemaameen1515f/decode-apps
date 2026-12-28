# template_controls

Properties panel for motion templates, plus a designer editor that adds, removes, reorders, and changes control types.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.template_controls(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) { /* store ev.after, c.set(newState) */ });
  c.on("pickMedia", function (ev) { /* open a file for ev.args.id */ });
</script>
```

Open `demo.html` by double click. Edit Controls switches to the designer list.

Control types: group, text, number, slider, colour, checkbox, media, dropdown. Each value row has a keyframe button. K toggles a key on the selected control at the playhead.

Slider and number preview on `input` and commit on `change`. Escape drops a preview.

`add` can take `parentId` to put a control inside a group.

## Example

`example_input.json` is a title, size slider, and fill colour.

`example_output.json` is the corrected state.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- playhead `set`, 30 times: median 0.20 ms, max 0.70 ms

Node mock 40 redraws of 40 sliders: 12 ms.

`node test.js`: 30 passed, 0 failed.

## WHAT DOES NOT WORK

- Colour has a native picker and a hex field. There is no eyedropper.
- Media slot only emits `pickMedia`. There is no file dialog or thumbnail.
- `select` updates the local selected id so K and arrows work. The host is not asked to store that selection.
- Preview of a slider does not redraw the panel, so other linked readouts would stay still until release.
- The editor cannot drag a control from one group into another. Use remove and add with `parentId`.
- Key times are stored as given numbers. There is no interpolation between keys; the host owns the animation.
