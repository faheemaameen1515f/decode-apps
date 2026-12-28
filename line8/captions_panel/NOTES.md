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
- Search jumps to the first hit and scrolls that row into view. Find Next / Find Previous (F3 / Shift+F3) walk the hits and wrap.
- Replace / Replace All work on caption text. Replace (one) changes the hit nearest the playhead.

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

- `set` of 3000 captions: 16.2 ms
- scroll of that list, 30 steps: median 0.8 ms, max 1.3 ms
- visible rows after the measure restore: 15

Node mock `set` of 3000: 25–28 ms, 14 visible rows.

`node test.js`: 57 passed, 0 failed.
Review repairs: merge of different speakers stores an empty speaker, scroll no longer writes `state.scrollTop`, Ctrl+H runs replace, and search/replace ignore case.

## WHAT DOES NOT WORK

- The panel does not draw captions over video. Highlight and word animation are flags only.
- Search and replace ignore case. They are still plain substring matches, not whole-word matches.
- Times are not dragged on a timeline; nudge and `setTimes` are the time edits.
- Timecode is non-drop.
- Warnings for 3000 captions are all computed. The panel lists the first 40 and then a count of the rest.
- There is no private undo stack. If the host ignores `before`, undo cannot work.
- Overlap between captions is allowed; the panel does not push neighbours apart.
