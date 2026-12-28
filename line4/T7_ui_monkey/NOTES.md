# T7 UI monkey

One JavaScript file for an embedded Chromium page. It finds visible controls, acts with a seed, and writes a JSON report with a replay list.

## How to use

Load `monkey.js` in the page, then:

```javascript
var report = runMonkey({seed: 3, steps: 40, forbidden: ["forbid"]});
```

Demo:

```text
python T7_ui_monkey/run_demo.py
python T7_ui_monkey/test_hard_cases.py
node T7_ui_monkey/test.js
python T7_ui_monkey/run_hostile.py
```

The demo needs local Edge at `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`.

## What it watches

- errors
- controls that do nothing
- overlapping text
- cut-off text
- lost focus
- frames or clicks over 50 ms
- links that would leave the page (skipped)

## Measured speed

Headless Edge demo run: **1.514 s**. Planted mistakes found: **25 of 25**. Node test: 7 checks. Hostile run: 100 option sets, 0 crashes.

## WHAT DOES NOT WORK

- The demo counts a planted bug when a finding carries `data-bug`. A real app without those marks still gets findings, but the count is by kind, not by planted id.
- A click that leaves the page snapshot unchanged is reported as does_nothing, even without a planted mark.
- Steps above 500 are capped so a huge hostile step count cannot hang the page.
- Throw handlers are also marked with `data-throw` so the scan can tag the button. Window error text is recorded too.
- Overlap uses bounding boxes. Nested text can look like overlap if the parent is also counted; parents that contain children are skipped.
- Headless dump needs a tall window or low overlaps are treated as not visible.
- Drag only sends mouse events. It does not use HTML5 drag-and-drop.
- The monkey does not close native dialogs.
- Forbidden matching uses id, name, text, or a CSS selector.

## Example

`example_input.json` is the demo call. `example_output.json` is a real report from the last demo run.
