# X6 particles — hard cases written before code

1. Empty emitter, zero birth, zero life: no particles, picture unchanged when amount is off.
2. Point, line, box, and layer-alpha emitters place births in the right region.
3. Same seed, time, and parameters give the same particles on every run.
4. Seek to time t equals stepping from 0 to t. A later seek does not depend on an earlier draw.
5. Checkpoints: seeking backward and forward matches a fresh seek.
6. Gravity, wind, turbulence, and drag change the path in the expected direction.
7. Size and colour change over life. A dead particle is gone.
8. Sprites and trails draw. Trails follow the recent path.
9. Bounce off the floor reverses vertical speed and keeps the particle above the floor.
10. 5000 live particles render under 40 ms at 960x540.
11. 24 presets exist, look different, and pass the FX checker.
12. Preview at half and quarter size matches the full picture made small.
13. Input image is not changed. Output is premultiplied, finite, 0..1.
14. Negative count, NaN time, one-pixel buffer: no crash, finite output.
15. Layer coordinates stay put when the buffer is a padded preview.
