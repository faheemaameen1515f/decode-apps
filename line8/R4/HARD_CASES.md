# R4 hard cases

1. Every line-2 and line-3 component must mount in one window with made-up data.
2. No component may call another component. They only emit on the bus.
3. The bus list is written and unknown events are refused.
4. Shared button, field, slider, dropdown, tabs, menu, dialog, and tooltip must exist.
5. A scrub field must preview while dragging and commit on release.
6. Escape during a scrub must cancel.
7. Start of the page must finish under 1.5 s.
8. A drag frame must stay under 16 ms.
9. Two panels that both listen must not share one drag.
10. destroy of the shell must drop bus listeners.
11. Empty project, empty captions, and empty markers must show an empty state, not a blank hole.
12. 1366 x 768 must keep the menu, project, monitors, and timeline reachable.
13. 1920 x 1080 and a mid size must keep the same regions.
14. Keyboard: Ctrl+K palette, Space play flag, 1-9 cameras when the multicam page is open.
15. Export, captions, colour, mixer, and scopes must open from the menu without a reload.
16. Same made-up state must draw the same page twice.
17. Hindi names in the project and captions must survive the bus.
18. A missing host must throw, not draw on document.body by accident.
