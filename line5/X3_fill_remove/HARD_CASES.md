# X3 fill remove — hard cases written before code

1. Empty mask: output equals input.
2. Full-frame mask: must still return a picture, not crash.
3. One frame only: no other view of the background, patch fill only.
4. Object that moves and uncovers the background in later frames.
5. Camera pan: background must be aligned before it is copied.
6. A pixel never seen in any frame: patch fill from neighbours.
7. Mask that touches the border.
8. Soft mask edge: blend, do not leave a hard seam.
9. Temporal stability: a still background should not flicker after fill.
10. Input frames and masks are not modified.
11. Same input gives the same output.
12. uint8 and float frames.
13. One-pixel frame and a 2x2 frame.
14. Mask and frame size mismatch: clear failure or safe crop, not a crash.
15. Object covering a textured background: filled region should look like the texture, not a flat smear.
