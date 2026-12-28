# preferences

Settings window built from a JSON schema: pages, search with highlight, checkbox, number, folder, colour, and key.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.preferences(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) {
    // browseFolder is a request; other events: store ev.after, c.set(newState)
  });
</script>
```

Open `demo.html` by double click.

`state.schema.pages[].fields[]` uses `type` of `checkbox`, `number`, `folder`, `colour`, or `key`. A number may have `min` and `max`. `restart: true` shows a restart hint when the value differs from the default.

Restore Defaults resets only the current page.

Search looks at page and field labels. Matching rows get a highlight class.

## Example

`example_input.json` has autosave 0, scale 125, and a bad colour.

`example_output.json` clamps autosave to 1, keeps scale 125, and restores the default colour.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- redraw `set`, 30 times: median 0.20 ms, max 1.00 ms

Node mock 40 redraws: 13 ms.

`node test.js`: 17 passed, 0 failed.
Review repairs: search updates on input, captured keys are stored as Ctrl+P style names, and the empty-schema test can fail.

## WHAT DOES NOT WORK

- Browse on a folder only emits `browseFolder`. There is no folder dialog.
- Search is substring match, not fuzzy.
- An unknown control type is skipped and a note is shown.
- Key capture stores the key name; it does not check shortcut conflicts.
- The default schema is a short sample. The host should pass the real schema.
- Empty `pages: []` stays empty; the panel does not invent pages.
