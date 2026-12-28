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
- `tracks[]`: id, name, mute, solo, arm, faderDb, pan, automation, meter, sends, inserts, optional `wave[]` samples in -1..1, optional `keys[]` `{time, param, value}`
- `master`: same without solo / arm
- `selected`: strip ids
- `meter`: `{l, r, peakL, peakR, clip}` levels in linear 0..1 (values up to 4 are kept). If peak is missing, peak = level. Clip is true if the flag is set or a level is >= 1.
- `automation`: `off` | `read` | `latch` | `touch` | `write`
- faderDb range is -60..+12. Below -60 stores -96 and shows `-inf`.

The program feeds new meter values every frame with `set`. Peak hold lives in that state so the same state always draws the same peak.

## Interaction

Fader and pan drag preview, then emit on release. Escape cancels. In `touch`, `latch`, or `write`, a fader or pan change emits `type: "keyframe"` with `{id, param, time, value, mode}`. In `off` and `read` the event type is the mix command.

The panel records one keyframe per finished gesture and writes that key into `after` `keys`. In `touch`, release returns the fader or pan to the value before the drag. Latch hold and continuous write during playback are the program's job.

Keys: `1` track mixer, `2` clip mixer, `M` mute, `S` solo, Up/Down fader, Left/Right select strip, Escape cancel.

## Example

`example_input.json` is a two-track mix. `example_output.json` is a touch-mode fader keyframe on A1.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U. Demo has 8 tracks + master.

120 full draws: min 0.50 ms, median 0.70 ms, max 5.30 ms. One `set` + draw: 1.20 ms.

`node test.js`: 78 checks, all passed. 32 tracks set+draw stayed under the test 250 ms guard on the stub DOM.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- Drag a send row left or right to set its level. A click with no move still mutes the send. Insert click still bypasses.
- In `read`, the fader and pan follow `keys` at `time`. In `touch`, release returns the control. Latch and write keep the moved value. Each finished gesture writes one key into `keys`. The panel does not thin keyframes.
- When any track is soloed, other tracks dim. Their mute flags stay as the program set them. The panel does not mix audio.
- Meter drawing uses the laid-out canvas box, measured once per draw, with 18×140 as the fallback when the box has no size. The meter fills the fader row height.
- Meter bars read `--ok`, `--warn`, `--bad`, and `--t1`. The clip waveform reads `--wave`. If those variables are missing, the meter uses the same hex values as the demo sheet.
- Clip mixer draws `wave[]` on each strip when the program supplies samples. With no samples it draws a flat line.
- Tests use a stub DOM. They do not check meter pixels.
- `-inf` is stored as -96, not IEEE -Infinity, so JSON stays finite.
