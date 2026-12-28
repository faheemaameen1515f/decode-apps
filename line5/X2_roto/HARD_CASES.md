# X2 roto — hard cases written before code

1. Empty frame, one-pixel frame, and a frame with no strokes.
2. Only foreground strokes, only background strokes, and both.
3. Strokes that miss the object, and strokes that sit on the border.
4. Foreground and background colours that are close.
5. A thin strand a few pixels wide (hair-like).
6. A hole in the object that must stay background.
7. Object touching the frame edge.
8. Fast motion between frames: flow must carry the matte.
9. Correction strokes on a later frame override a drifted matte.
10. Flicker: alpha of a still object should not chatter from frame to frame.
11. Soft edge: hair and motion blur need values between 0 and 1.
12. Colour cleaning: edge pixels should not keep a background halo.
13. Input frames and strokes are not modified.
14. Same input gives the same matte.
15. uint8 and float frames.
16. A stroke with one point, and a stroke with a repeated point.
17. More frames than seeds: later frames still get a matte.
18. Synthetic video with texture, similar colours, and a thin part: report overlap with the truth.
