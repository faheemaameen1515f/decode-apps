# Hard cases for export_window

1. Empty host, missing source, duration 0, duration of 3 hours.
2. In point after out point, in below 0, out past duration, NaN and negative times.
3. Width or height of 1, odd sizes for H.264 / HEVC, sizes above 8192.
4. fps 0, negative, NaN, 23.976, 29.97, 59.94.
5. Vertical presets (Shorts, Reels, TikTok) on a landscape source: size and fps must be corrected with a visible note.
6. YouTube preset with a vertical frame: keep the preset size, show a letterbox / pillarbox note when the source aspect differs.
7. GIF or PNG sequence with audio, loudness, or burn-in captions.
8. CRF together with 2-pass fields; VBR 1 or 2 pass with missing or zero bitrate.
9. Captions burn-in or sidecar file when the source has no captions.
10. Loudness on when audio is off or the format has no audio.
11. Interlaced field order on a progressive-only format.
12. File name empty, or with `\ / : * ? " < > |`, Hindi, and emoji.
13. Empty folder path.
14. Preset search with empty query, no match, and mixed case.
15. Favourite toggle, own preset save, own preset delete, built-in preset delete refused.
16. Queue with settings that still contradict: correct first, then queue the corrected settings.
17. Drag of in, out, or playhead: preview while moving, emit on release, Escape cancels, input state is not mutated.
18. Same state always gives the same get() and the same estimate.
19. Keyboard: Space play, I / O marks, arrows nudge, Enter queue, Escape cancel, Tab focus.
20. Destroy removes listeners; a second destroy is safe.
21. Range entire / in-out / work area with a missing work area.
22. Match-source size vs custom size after a preset change.
23. One-pixel preview host and a huge 8K frame.
24. Queue twice with the same settings: two jobs, stable ids from a counter in state.
