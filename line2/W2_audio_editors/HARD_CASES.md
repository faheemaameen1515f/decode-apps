# W2 audio_editors — hard cases

- Empty state, unknown effect name, NaN on every knob.
- EQ: 0 bands, 1 band, 8 bands. Freq 0, negative, above Nyquist. Q 0. Gain huge.
- Drag an EQ point: x is log frequency, y is gain.
- Spectrum array empty, short, long. Drawn behind the curve.
- Compressor: threshold, ratio 1 and 20, knee, attack, release. Curve at ratio 1 is a straight line. GR meter 0 and 24 dB.
- Limiter ceiling, release.
- Gate threshold, range, attack, hold, release.
- Reverb size, decay, mix, predelay.
- De-esser freq, threshold, range.
- Bypass per effect. Preset load. Numbers typed in fields.
- Same state same curve samples.
- Input not mutated.
- Escape cancels a drag.
- commands() complete.
