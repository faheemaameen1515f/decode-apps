# W3 multicam_viewer

## What it does

Up to 9 camera pictures given by the program. Switch with click or keys 1-9. Yellow frame is preview, red frame is program. Record a cut list. Change a cut later. Audio follows video or stays on one camera.

```js
const c = DCUI.multicam_viewer(hostElement);
c.set(state);
c.get();
c.on("change", fn);
c.command(name, args);
c.commands();
c.destroy();
```

## State

- `cameras[]`: `{id, name, picture}` picture is a URL or data URL. Max 9.
- `program`, `preview`, `audio`: camera indexes
- `followAudio`: when true, audio = program
- `playing`, `recording`, `time`
- `cuts[]`: `{time, camera}` kept sorted by time
- `selectedCut`

A switch while `recording` is true appends `{time, camera}`. The program owns playback and should keep `time` current.

Keys: 1-9 switch, R record, A follow audio, Space play, arrows change the selected cut camera, Delete removes the selected cut, Escape cancels a cut drag.

## Example

`example_input.json` is a three-camera session. `example_output.json` is a recorded switch.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U.

30 draws of a 6-camera grid: min 0.00 ms, median 0.00 ms, max 0.50 ms.

`node test.js`: 31 checks, all passed.
Review repairs: `deleteCut` keeps the cut index. Window pointer listeners bind only during a cut drag.
Review repairs: `deleteCut` is a command, the delete key keeps the cut index, and a repeated pointer event is ignored.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- Pictures are whatever URL the program gives. This pack does not decode video or keep cameras in sync.
- Tiles are reused while the camera count stays the same. A new picture URL still replaces the image `src`.
- Yellow and red are CSS borders. If preview equals program, the tile shows red only.
- Drag a cut row left or right to change its time. Escape cancels the drag. The list is not a full timeline.
- Audio follow is a flag and an index. This pack plays no sound.
- A switch while paused still changes program. A cut is recorded only when `playing` and `recording` are both true.
- Tests stub the DOM and do not load pictures.
