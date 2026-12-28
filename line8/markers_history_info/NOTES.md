# markers_history_info

Markers, History, Info, and Progress in one panel, with a message strip that stays in the layout.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.markers_history_info(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) { /* store ev.after, c.set(newState) */ });
</script>
```

Open `demo.html` by double click.

Markers have time, duration, colour, comment, name, and chapter. Filter by text, colour, and chapter.

History jump to an older step sets a warning that a later edit will drop the branch. The host owns the real undo stack.

Progress jobs may have a 0–1 value or `null` for unknown length. Cancel is ignored on a finished job.

The message area is the last row of the panel. It does not overlay the list.

## Example

`example_input.json` filters markers by the Hindi comment `नमस्ते`. Marker `c` has a bad colour and a negative duration.

`example_output.json` shows the corrected markers and the one filtered row.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- tab `set`, 30 times: median 0.10 ms, max 0.80 ms

Node mock `set` of 400 markers: 3 ms. Node mock `set` of 3000 markers: 17 ms, 14 visible rows.

`node test.js`: 22 passed, 0 failed.
Review repairs: `editMarker` writes only known marker fields, and a new marker id does not collide after deletes. The marker list and history list draw only the rows in the scroll window. Arrow keys move the marker selection.

## WHAT DOES NOT WORK

- History does not store project snapshots. Jump only changes `historyIndex` and the warning.
- Info is a plain key/value dump. Mixed values must be given as arrays.
- Unknown-length jobs show a fixed 30% bar in warning colour, not a real animation.
- Marker colours are limited to a seven-colour palette.
- There is no timeline ruler in this panel; times are a list.
- The chapter checkbox on the selected marker is a live control; the list only shows a triangle.
