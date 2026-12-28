# X7 creator fx — hard cases written before code

1. Amount 0, or the named off values, returns the input unchanged.
2. The input array is never written.
3. Same image, params, and time give the same output.
4. Output is premultiplied float32, finite, rgb <= alpha <= 1.
5. Half and quarter preview match the full picture made small.
6. Lengths and patterns follow layer coordinates, not buffer pixels alone.
7. Frame-based motion uses int(floor(t * fps + 1e-6)), not a random module.
8. Film burn, super-8 grain, and scribble stay stable across a second run.
9. Pixel sort and datamosh smear change the picture and stay finite on a flat field.
10. Camera shake and speed-ramp blur move with time and are still at amount 0.
11. One-pixel and fully transparent inputs stay finite.
12. 20 effects, each changes the picture with its defaults.
13. Checker prints ALL GOOD.
14. 960x540 stays inside the checker time limit.
