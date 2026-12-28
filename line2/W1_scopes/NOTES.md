# W1 scopes

## What it does

Waveform (luma or RGB), RGB parade, vectorscope with a skin line, and luma histogram from a small RGB array. No worker.

```js
const c = DCUI.scopes(hostElement);
c.set({ layout, mode, brightness, image });
DCUI.scopes.analyse(image);
DCUI.scopes.sampleAt(image, x, y);
```

`image`: `{ width, height, data, bytes, channels }`. `data` is packed RGB, or RGBA when `channels` is 4. Floats 0..1 or bytes 0..255 (`bytes: true`). If `bytes` is omitted, a max above 1.5 means bytes.

Scale marks are 0, 50, 100. Layout holds 1 to 4 scopes. Keys `1-4` change layout, `M` toggles luma / RGB waveform.

Clipping warning shows when any channel is 0 or 1. Mouse on the canvas maps to a pixel and shows IRE. The demo also samples the source picture.

## Example

`example_input.json` is two grey pixels. `example_output.json` is the analyse summary and a sample.

## Measured speed

Machine: this Windows VM, not the i5-8250U.

Node, 480×270 float RGB, mean of 10 analyse calls after one warm-up: 6.30 ms.

Edge headless `demo.html`, analyse + draw of four scopes, after one warm-up, 20 runs: min 6.40 ms, median 6.80 ms, max 26.50 ms. Median is under the 12 ms limit. One later run spiked to 26.50 ms.

`node test.js`: 21 checks, all passed.

## WHAT DOES NOT WORK

- Draw of four scopes rebuilds four 256×256 ImageData buffers. A slow frame can pass 12 ms even when the median does not.
- RGB waveform paints R, G and B on the same plot. Overlap turns pale; it is not a true additive phosphor.
- Vectorscope uses BT.601-style Cb/Cr. The skin line is a fixed 123° ray, not a measured skin cluster.
- Mouse readout on the scope canvas maps canvas x/y onto the source image. It does not read the trace under the pointer.
- Histogram is luma only. RGB histogram bins are computed and not drawn.
- Parade uses the same waveform columns for each channel, scaled into a third of the pane.
- Tests stub the canvas. They check bins and speed of analyse, not scope pixels.
- NaN pixels are skipped. Inf values clamp to 0 or 1.
