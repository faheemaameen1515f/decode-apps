# review_page

One page to check an automatic edit. Doubtful places sit on the left with a reason. The program fills the video slot. Takes sit side by side. The whole decision flow works from the keyboard.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.review_page(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) { /* store ev.after, c.set(newState) */ });
  c.on("play", function (ev) { /* start or stop the program player */ });
  // put the program video element into c.videoSlot()
</script>
```

Open `demo.html` by double click.

Keys: 1-9 choose a take, `[` and `]` or Left/Right step through takes, Enter accepts and moves on, Space plays or pauses, Z undoes, Up/Down move between places. Keys also work from the document when focus is not in a text field.

Undo history is stored in `state.history`. The host must keep that field.

## Example

`example_input.json` is one jump-cut place with two takes.

`example_output.json` is the corrected state.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- playhead `set`, 30 times: median 0.10 ms, max 0.40 ms

Node mock 40 redraws of 80 places: 21 ms.

`node test.js`: 24 passed, 0 failed.
Review repairs: a key on the focused page is handled once, a second review page does not steal keys, and a partial `set` keeps places.

## WHAT DOES NOT WORK

- The video area is a slot. This pack does not decode or draw frames.
- Takes after the ninth have no number key. Use `[` and `]` to reach them.
- A take thumbnail is a colour or a data attribute. There is no picture decode.
- Enter on a place with no take only moves on.
- Play only flips `playing` and emits `play`. The host must move the playhead.
