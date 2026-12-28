# U8 project_browser

## What it does

Project panel: bins, list with metadata columns, icon view with hover scrub, sort, search, filters, labels, in/out marks, usage, rename, missing media, drag-out events. 5000 items stay virtualised.

```js
const c = DCUI.project_browser(hostElement, options);
c.set(state);
c.get();
c.on("change", fn);
c.command(name, args);
c.commands();
c.destroy();
```

## State

- `view`: `list` or `icon`
- `bins[]`: `{id, name, parent}` (`parent` is `root` or another bin id)
- `currentBin`: `root` shows items whose bin is `root`; any other id shows items in that bin only. `filters.children` also shows items in nested bins.
- `items[]`: id, name, bin, type, duration (seconds), fps, size (bytes), codec, label, usage, missing, `in`/`out` in 0..1, thumb URL, `frames[]` URLs for hover scrub
- `sort`: `{column, dir}`
- `search`, `filters`: `{type, label, missing, children}`
- `selected`: ids
- `scroll`: optional start scroll
- `scrub`: optional `{id, frame}` written by `get()` after a hover scrub. `set` ignores it.

`visibleItems` is exported on the factory for tests. The list draws only the rows that fit the scroll window.

## Interaction

Click selects. Ctrl toggles. Shift ranges. Drag more than 6 px, or an HTML drag, emits `dragOut` and does not remove items. An HTML drag puts the ids on `text/plain`. Double-click or F2 renames. Empty rename is ignored. Escape cancels rename.

Hover in icon view maps x across the thumbnail to a frame in `item.frames`. `get().scrub` reports that item and frame.

Keys: `1` list, `2` icon, arrows move selection, Ctrl+A selects the visible set, Ctrl+F focuses search.

## Example

`example_input.json` is a small bin. `example_output.json` is a drag-out event.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U. Demo holds 5000 items.

60 list draws of the Day 1 bin: min 1.00 ms, median 1.10 ms, max 4.10 ms. Under the 8 ms gesture limit.

`node test.js`: 80 checks, all passed. 5000-item set+draw stayed under the test 400 ms guard on the stub DOM, and drew fewer than 80 rows.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- A bin shows items whose `bin` matches. The Children button also shows items in nested bins.
- The top bar filters type, label, missing, and children.
- Hover scrub changes the shown frame and keeps that frame across `draw()`. `get()` reports `scrub`. The stored item list stays unchanged.
- Drag-out emits on a 6 px pointer move and on HTML `dragstart`. The program still has to accept the drop. Items stay in the project.
- Drag the right edge of a column header to resize it. Escape restores the width. Shift-click a header hides that column. The last visible column stays shown.
- Rename focuses the name field when F2 or double-click starts it.
- Tests use a stub DOM. They do not check thumbnail pixels.
- Search splits on spaces. Every word must appear in name, codec, label, or type. It is not fuzzy.
- Nested bins follow parent links. A cycle is skipped after the first visit so draw cannot recurse forever.
