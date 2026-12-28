# W1 scopes — hard cases

Written before tests and code.

- Empty image, 1×1, 480×270, wrong size vs data length.
- RGB as 0..1 floats or 0..255 bytes. Detect by max > 1.5 or a flag.
- NaN pixels skipped, not drawn as spikes.
- Waveform luma and RGB. Parade of R G B side by side.
- Vectorscope: grey sits in the centre. Skin line at about 123 degrees I/Q or the usual R-Y / B-Y skin angle.
- Histogram of luma and RGB.
- Scale marks 0, 50, 100.
- Brightness of the trace.
- Layout of 1, 2, 3, 4 scopes.
- Clipping warning when any channel is 0 or 1 (or 0 / 255).
- Mouse readout returns x, y, RGB, luma, IRE.
- Same input gives the same bins.
- Input array is not mutated.
- 480×270 analysis + draw under 12 ms.
- No worker.
