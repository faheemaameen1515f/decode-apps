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

Clipping warning shows when any channel is 0 or 1. Mouse on a scope pane names that scope and reads IRE from the plot height. The demo also samples the source picture.

## Example

`example_input.json` is two grey pixels. `example_output.json` is the analyse summary and a sample.

## Measured speed

Machine: this Windows VM, not the i5-8250U.

Node, 480×270 float RGB, 10 analyse calls after one warm-up: 4, 4, 7, 4, 4, 3, 3, 3, 3, 3 ms.

Edge headless `demo.html`, analyse + draw of four scopes, after one warm-up, 20 runs: min 7.20 ms, median 7.60 ms, max 9.30 ms. The maximum is under 12 ms.

`node test.js`: 36 checks, all passed.
Review repairs: `command` waits for `set`. Hover is local and is not written into the stored state. Analyse reuses the column map on the bins object. Node analyse of 480×270 after that change: 3–7 ms. That is not twice as fast as the earlier 3–5 ms run.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- RGB waveform composites R, G and B into one buffer. Overlap is brighter, still not a measured phosphor.
- Vectorscope uses BT.601-style Cb/Cr. The skin line is a fixed 123° ray, not a measured skin cluster.
- Mouse readout uses the pane under the pointer. IRE comes from the plot height. The source sample is taken from the same pane fraction, not from a lit trace pixel.
- Parade uses the same waveform columns for each channel, scaled into a third of the pane.
- Tests stub the canvas. They check bins and speed of analyse, not scope pixels.
- NaN pixels are skipped. Inf values clamp to 0 or 1.
