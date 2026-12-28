# R4 one editor window

`shell.html` puts every line-2 and line-3 screen component into one window with made-up data. Components do not call each other. The shell listens to each component and sends a named event on the bus in `controls.js`.

## Use

Open `shell.html`. The hash picks the page: `#start`, `#edit`, `#colour`, `#audio`, `#captions`, `#export`, `#review`, `#prefs`, `#more`.

```html
<link rel="stylesheet" href="controls.css">
<script src="controls.js"></script>
<script src="shell.js"></script>
<script>
  var editor = DCUI.shell(document.getElementById("app"));
</script>
```

Shared controls: button, field with scrubbing, slider, dropdown, tabs, menu, dialog, tooltip. Each component calls `DCUI.controls.adopt` on set, so its buttons, fields, and menus use the shared classes.

Bus events: `project.select`, `project.open`, `monitor.time`, `timeline.select`, `effect.change`, `mixer.change`, `colour.change`, `scopes.image`, `captions.change`, `export.queue`, `command.run`, `layout.page`, `markers.change`, `review.change`. An unknown name throws.

Edit page: project browser, source picture, program picture with the monitor overlay, effects browser, and a timeline stand-in. Lines 2 and 3 do not include the timeline pack, so the timeline is drawn by the shell.

More page: multicam, markers, text, and template controls. Those do not fit on the edit page at 1366 x 768 without covering another panel.

## Pictures

`pictures/` has every page at 1366 x 768, 1600 x 900, and 1920 x 1080. They were taken in Edge headless and looked at.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U.

Status line on the pictured loads: start 146 ms to 321 ms. Dump of `#edit` at 1366 x 768: `Started in 210 ms`. All under 1.5 s.

Scrub drag of 24 pointer moves: 0.6 ms to 0.7 ms total, slowest single move 0.1 ms. Under 16 ms.

`node test.js`: 104 passed, 0 failed.

## WHAT DOES NOT WORK

- The timeline is a shell stand-in. It is not the line-1 timeline, and clips do not trim or ripple.
- Components keep their own buttons and fields. `adopt` adds the shared classes. It does not rebuild each control with `controls.button` or `controls.field`.
- At 1366 x 768 the overlay toolbar stops after Safe. Shorts, Snap, and Trim stay off the right edge. The effects button "New Folder" wraps onto two lines.
- Project columns after Duration scroll sideways. fps and later columns are off the first view at 1366 x 768.
- Export at 1366 x 768 clips the estimated-size line. Queue stays visible. The page scrolls.
- Text panel fields below Tracking need a scroll on the More page at 1366 x 768.
- Multicam pictures sit in the top of each tile and leave a black band under them.
- Drag time is a synthetic scrub on a shared field, not a hand drag of a colour wheel.
- Start time is this VM. It was not measured on the i5-8250U.
- Lines 4 and 5 are test machines and picture tools. They add no extra screen component, so the shell does not load them.
