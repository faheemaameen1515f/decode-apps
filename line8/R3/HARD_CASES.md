# R3 hard cases

1. A colour, mixer, overlay, EQ, or multicam drag on one instance must not move a second instance on the same page.
2. destroy() during a drag must remove the window pointer listeners that drag added.
3. Escape in the middle of a drag must cancel and leave no window listener.
4. set() during a drag must win, and the later pointer-up must not write the old drag.
5. Project column widths must survive get() and set().
6. Caption search and replace must find Hello when the query is hello.
7. Ctrl+K must open the command palette when the start page is not focused.
8. 3000 markers must not build 3000 live rows.
9. 3000 captions and 3000 fonts must stay virtualised.
10. 5000 project items must stay virtualised.
11. Keyboard must reach the main actions: sections, mute, layout, cameras, export queue, caption find, review takes.
12. 100 / 125 / 150 / 200 % scaling must keep canvas backing size tied to devicePixelRatio.
13. A 1366 x 768 window must still show the panel chrome; lists scroll inside the panel.
14. Two review pages must not both handle one document key.
15. Tooltip timers must be cleared on destroy.
16. Same state must give the same picture after a repair.
17. Hostile empty, NaN, Hindi, and huge inputs must not throw.
18. Speed of the slowest measured function must be written from a real run.
