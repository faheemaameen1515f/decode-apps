# U7 audio_mixer

## What it does

Track mixer and clip mixer: strips with mute / solo / arm, stereo meters, dB faders, pan, automation mode, send and insert labels, and a master strip.

```js
const c = DCUI.audio_mixer(hostElement, options);
c.set(state);
c.get();
c.on("change", fn);
c.command(name, args);
c.commands();
c.destroy();
```

## State

- `kind`: `track` or `clip`
- `time`: seconds, used when a keyframe is recorded
- `tracks[]`: id, name, mute, solo, arm, faderDb, pan, automation, meter, sends, inserts
- `master`: same without solo / arm
- `selected`: strip ids
- `meter`: `{l, r, peakL, peakR, clip}` levels in linear 0..1 (values up to 4 are kept). If peak is missing, peak = level. Clip is true if the flag is set or a level is >= 1.
- `automation`: `off` | `read` | `latch` | `touch` | `write`
- faderDb range is -60..+12. Below -60 stores -96 and shows `-inf`.

The program feeds new meter values every frame with `set`. Peak hold lives in that state so the same state always draws the same peak.

## Interaction

Fader and pan drag preview, then emit on release. Escape cancels. In `touch`, `latch`, or `write`, a fader or pan change emits `type: "keyframe"` with `{id, param, time, value, mode}`. In `off` and `read` the event type is the mix command.

The panel records one keyframe per finished gesture. Touch return-to-previous, latch hold, and continuous write during playback are the program's job.

Keys: `1` track mixer, `2` clip mixer, `M` mute, `S` solo, Up/Down fader, Left/Right select strip, Escape cancel.

## Example

`example_input.json` is a two-track mix. `example_output.json` is a touch-mode fader keyframe on A1.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U. Demo has 8 tracks + master.

120 full draws: min 0.40 ms, median 0.60 ms, max 4.40 ms. One `set` + draw: 1.00 ms.

`node test.js`: 74 checks, all passed. 32 tracks set+draw stayed under the test 250 ms guard on the stub DOM.
Review repairs: send drag uses the fader law. Window pointer listeners bind only during a drag.
Review repair: send drag now uses the same fader law as the channel fader, including -inf at the left edge.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- Drag a send row left or right to set its level. A click with no move still mutes the send. Insert click still bypasses.
- Automation modes share one record path. The panel does not play back automation or thin keyframes.
- When any track is soloed, other tracks dim. Their mute flags stay as the program set them. The panel does not mix audio.
- Meter drawing uses the laid-out canvas box, measured once per draw, with 18×140 as the fallback when the box has no size. The meter fills the fader row height.
- Meter bar colours are painted values, not CSS variables.
- Clip mixer is the same strip UI with `kind: "clip"`. It does not show clip waveforms.
- Tests use a stub DOM. They do not check meter pixels.
- `-inf` is stored as -96, not IEEE -Infinity, so JSON stays finite.
