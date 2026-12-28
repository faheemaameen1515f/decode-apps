# X4 clean — hard cases written before code

1. Empty / one-pixel / 2x2 frames.
2. A still noisy sequence: temporal denoise should drop noise without smearing a static edge.
3. A moving object: motion compensation must not leave a long ghost.
4. Global flicker: mean brightness jumps from frame to frame and should settle.
5. Banding in a smooth gradient: steps should shrink, dither should hide the rest.
6. JPEG-like 8x8 blocks: block edges should soften, real edges should stay.
7. Sharpen a soft edge without a bright halo.
8. Dust speck and a thin scratch: remove them, keep nearby texture.
9. Input is not changed. Same input gives the same output.
10. uint8 and float frames.
11. A single frame with no neighbours: denoise still runs spatially.
12. All-black and all-white frames.
13. Scratch that is only one pixel wide.
14. Flicker that is only in one channel.
