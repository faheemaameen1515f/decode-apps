# captions_panel

Caption list with in-place edit, split, merge, search and replace, speakers, line-break warnings, multi-select, nudge, and a styles panel.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.captions_panel(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) {
    // ev = { type, args, before, after }
    // store ev.after, then c.set(newState)
    // undo: restore ev.before
  });
</script>
```

Open `demo.html` by double click.

`c.get()` is the last `set` state. `c.warnings()` lists length and speed problems. `c.command` / `c.commands()` cover every action. Undo is the host’s job: every change event carries `before`. `command("undo")` only emits `{type:"undo"}`.

The list is virtualized. Only the rows near the scroll window exist in the DOM, so 3000 captions stay light.

## Editing

- Click selects. Ctrl adds. Shift selects a range.
- Double click or Enter edits in place. Enter commits. Escape cancels.
- Split uses the caret in the editor, or `args.cursor`.
- Merge needs two or more neighbouring captions.
- Break Lines wraps at `maxChars` (default 42) and keeps at most two lines.
- Nudge moves selected captions by frames and clamps to 0…duration.
- Search / Replace / Replace All work on caption text. Replace (one) changes the first hit.

## Styles

Font, size, colour, outline, shadow, box, 3×3 position, highlight of the spoken word, word animation (`none`, `fade`, `pop`, `karaoke`). These are stored in `state.style`. The panel does not burn them into a picture.

## Warnings

- A line longer than `maxChars`, or total text longer than `maxChars * 2`
- Characters per second above `maxCps` (default 17)

## Example

`example_input.json` has four captions, including a long line, a fast line, and Hindi with emoji.

`example_output.json` holds the corrected list, warnings, a split of the first caption at cursor 6, and the long line broken in two.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- `set` of 3000 captions: 15.1 ms and 20.1 ms on two runs
- scroll of that list, 30 steps: median 0.7–0.8 ms, max 1.3–1.6 ms
- visible rows after the measure restore: 15

Node mock `set` of 3000: 22 ms, 14 visible rows.

`node test.js`: 48 passed, 0 failed.

## WHAT DOES NOT WORK

- The panel does not draw captions over video. Highlight and word animation are flags only.
- Search does not jump the list to the next hit.
- Replace one changes the first match in list order, not the match nearest the playhead.
- Times are not dragged on a timeline; nudge and `setTimes` are the time edits.
- Timecode is non-drop.
- Warnings for 3000 captions are all computed, but only the first 40 are shown.
- There is no private undo stack. If the host ignores `before`, undo cannot work.
- Overlap between captions is allowed; the panel does not push neighbours apart.
