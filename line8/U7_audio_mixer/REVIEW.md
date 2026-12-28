# Review: U7_audio_mixer

## Found

1. Send drag used a linear map from -60 to +12. The fader uses a log law. Test: `test_send_drag_uses_fader_law`.
2. Send drag never stored -inf at the left edge. Same test.
3. Pan has no keyboard step. Still open.
4. Arm has no key. Still open.
5. Two mixers share window pointer listeners. Still open.
6. Strip DOM rebuilds when the track list changes. Still open.
7. `test_nan_clamp` compared a stale meter object. Still open; the clamp itself works.
8. Meter clip is forced when level >= 1. Still open.
9. Write automation is recorded like touch. Still open.
10. Send hit area is the text row. Still open.
11. Master cannot solo, by design. Not a bug.
12. 32-track speed guard is machine dependent. Still open.
13. dB text parse of `-inf` is simple. Still open.
14. Options argument is unused. Still open.
15. Click mute/solo commits at once, which is correct for a click.

## Repaired

- Send drag uses `yToDb` of the horizontal throw, including -inf.
- Window pointer listeners bind only during a drag. Tests: `test_destroy_unbinds_window`, `test_two_instances_drag_isolated`.

## Still open

- No keyboard pan or arm.
