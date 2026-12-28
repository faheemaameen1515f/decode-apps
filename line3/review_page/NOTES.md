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

Open `demo.html` by double click. Click the page once if keys do nothing.

Keys: 1-9 choose a take, Enter accepts and moves on, Space plays or pauses, Z undoes, Up/Down or Left/Right move between places.

Undo history is stored in `state.history`. The host must keep that field.

## Example

`example_input.json` is one jump-cut place with two takes.

`example_output.json` is the corrected state.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- playhead `set`, 30 times: median 0.10 ms, max 0.20 ms

Node mock 40 redraws of 80 places: 15 ms.

`node test.js`: 20 passed, 0 failed.

## WHAT DOES NOT WORK

- The video area is a slot. This pack does not decode or draw frames.
- Takes after the ninth have no number key. The list still shows them.
- A take thumbnail is a colour or a data attribute. There is no picture decode.
- Keys work when the page has focus. A click on another panel can steal focus.
- Enter on a place with no take only moves on.
- Play only flips `playing` and emits `play`. The host must move the playhead.
