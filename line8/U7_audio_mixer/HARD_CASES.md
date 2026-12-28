# U7 audio_mixer — hard cases

Written before tests and code.

## State
- Null, empty, missing tracks: mixer still draws a master strip.
- NaN / Infinity / strings in fader, pan, send, meter: clamp or default, never NaN in get().
- Fader below -inf threshold shows -inf and stores the floor value.
- Pan outside -1..1 clamps. Mute / solo / arm as booleans.
- Input is never mutated. get() returns a copy.
- Same state twice gives the same picture numbers.

## Faders and pan
- Drag fader maps y to dB on a non-linear scale: more travel near 0 dB.
- Double-click fader resets to 0 dB. Double-click pan resets to centre.
- Typed dB value. Keyboard arrows nudge the focused strip.
- Clip mixer uses the same strips with clip ids.

## Meters
- Levels 0, 1, above 1. Clip light stays on when state.meter.clip is true.
- Peak hold uses state.meter.peak when given; otherwise peak = level.
- Same meter state always draws the same peak. No hidden history.
- 60 fps set() of new meter values must stay cheap for 32 strips.

## Automation
- Modes: off, read, latch, touch, write. Unknown mode becomes read.
- In off and read, a fader move emits a mix change, not a keyframe.
- In touch, latch, write, a fader move emits a keyframe event with time and value.
- Write mode moving the playhead without a drag still records only on gesture; the program owns playback.
- Escape during a fader drag cancels and writes no keyframe.

## Sends, inserts, master
- Empty sends and inserts. Four sends. Six insert slots.
- Send mute. Insert bypass.
- Master fader, pan, mute, meter.
- Solo on one track does not change other strips' stored mute flags.

## Mixer size
- 0 tracks, 1 track, 32 tracks.
- Hindi and emoji track names.
- destroy() then set() is a no-op.

## Contract
- Preview during drag; emit on release; wait for set().
- Every command listed can run.
- commands() entries have name, label, keys, args.
