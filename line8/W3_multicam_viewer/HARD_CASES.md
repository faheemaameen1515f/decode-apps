# W3 multicam_viewer — hard cases

- 0 cameras, 1 camera, 9 cameras, 10 cameras (keep 9).
- Missing picture: empty tile, no throw.
- Switch with keys 1-9 while playing. Camera 9 with only 4 angles does nothing.
- Yellow frame = preview / next, red frame = program / live.
- Record cuts as events `{time, camera}`.
- Change a cut afterwards: camera or time.
- Audio follows video on or off. When off, audio camera stays.
- Playing flag. Cuts only record when recording is on.
- Same state same active camera.
- Input not mutated.
- Hindi camera names.
- commands() complete.
- destroy() then set() is a no-op.
