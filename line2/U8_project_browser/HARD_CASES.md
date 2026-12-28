# U8 project_browser — hard cases

Written before tests and code.

## Data
- Null / empty state: empty bin, no crash.
- 0 items, 1 item, 5000 items.
- Missing fields, NaN duration, negative duration, huge usage count.
- Hindi and emoji names. Search must find them.
- Input never mutated. get() is a copy.
- Same state twice gives the same visible ids.

## Bins
- Nested bins. Click a bin shows items in that bin and its children or only that bin — choice: only that bin, plus an "all" root.
- Empty bin. Unknown currentBin falls back to root.

## List and icons
- List columns: name, label, duration, fps, size, codec, usage, status.
- Sort each column, reverse on second click.
- Icon view with thumbnail. Hover x picks a frame from `frames` when given.
- In/out marks on the thumbnail from item.in / item.out in 0..1.
- Missing media: name marked, no throw if thumb is empty.

## Search and filters
- Empty search shows all in the bin.
- Search with no hits.
- Filter by type, label, missing.
- Search and filter together.

## Edit
- Rename via command and F2. Empty name rejected.
- Multi-select with Ctrl and Shift.
- Drag out emits ids, does not remove items.
- Usage count is display only.

## Virtual list
- 5000 items: draw only a window of rows, not 5000 DOM nodes.
- Scroll changes the window.
- Keyboard up/down moves selection.

## Contract
- Preview not needed for most clicks; rename and drag emit and wait for set.
- Escape cancels rename.
- commands() complete.
- destroy() then set() is a no-op.
