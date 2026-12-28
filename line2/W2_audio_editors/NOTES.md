# W2 audio_editors

## What it does

One editor look for parametric EQ, compressor, limiter, gate, reverb and de-esser. Numbers are editable. Each effect has bypass. Presets: Default, Voice, Punch.

```js
const c = DCUI.audio_editors(hostElement);
c.set(state);
c.get();
c.on("change", fn);
c.command(name, args);
c.commands();
c.destroy();
```

## State

- `effect`: eq | compressor | limiter | gate | reverb | deesser
- `bypass` per effect
- `eq.bands[]`: freq 20..20000, gain -24..24, q 0.1..18, type peak|lowshelf|highshelf. At most 8 bands.
- compressor: threshold, ratio, knee, attack, release, makeup, gr
- limiter: ceiling, release, gr
- gate: threshold, range, attack, hold, release
- reverb: size, decay, mix, predelay
- deesser: freq, threshold, range
- `spectrum[]`: 0..1 values drawn behind the EQ curve
- `preset` name

EQ points drag on a log frequency axis. Escape cancels. Keys 1-6 pick the effect, B toggles bypass.

## Curve maths

EQ display sums RBJ biquad magnitudes at 48 kHz. Peak bands use the band Q. Shelves use slope 1.
Compressor display uses a hard or soft knee and `threshold + over/ratio`. Ratio 1 is a straight line.

This pack does not process audio.

## Example

`example_input.json` is a two-band EQ. `example_output.json` is a band drag event.

## Measured speed

Machine: this Windows VM, Edge headless, not the i5-8250U.

40 draws: min 0.50 ms, median 0.70 ms, max 0.90 ms.

`node test.js`: 43 checks, all passed.
`node hostile.js`: 100 hostile inputs, 0 failed.

## WHAT DOES NOT WORK

- No DSP. The program must run the filters and fill `gr` and `spectrum`.
- EQ curve is the cascade of RBJ biquads at 48 kHz. Shelves use slope 1, so the band Q does not change a shelf. The audio engine may use another sample rate or topology.
- Reverb view is a decaying sketch, not an impulse from the engine.
- De-esser view draws the band marker and, when `spectrum` is given, that spectrum behind it. It is not a live sibilance scope of its own.
- Drag an EQ point to change freq and gain. Hold Alt and drag vertically to change Q. Q is also a number field.
- Preset Voice sets EQ bands, a light compressor, de-esser, limiter, a light gate, and a short low-mix reverb.
- Gate, limiter, and compressor share one gain-reduction meter. Gate reads `gate.gr` from the program.
- Tests stub the canvas.
