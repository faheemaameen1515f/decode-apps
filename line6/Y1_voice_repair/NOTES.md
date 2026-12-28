# Y1 voice repair

## How to use

```python
import numpy as np
import voice_repair

audio = np.load("take.npy")  # mono float32, 16000 or 48000 Hz
result = voice_repair.repair(audio, 16000, words=None, lines=None, params=None)
clean = result["audio"]          # new array, input is not changed
print(result["proposals"])       # each item: kind, a, b, score, why
print(result["damage"])          # hollow, watery, corr, total
print(result["left_alone"])
```

`analyze(...)` returns the same proposals and leaves audio unchanged.

Every number in `params` is clamped to the limits in `PARAM_LIMITS`.

Sample rate must be 16000 or 48000. Other rates raise `ValueError`.

## What it repairs

Mouth clicks, plosive low bursts, sibilance, 50/60 Hz hum with harmonics, flat clipped peaks, a single delayed room copy, and broadband noise. The noise print is taken from pauses. If there is no usable pause, noise is left alone.

Clean speech is left unchanged. A repair that makes the voice hollow or watery is skipped.

## Measured numbers

Run on this VM, 28 Dec 2026.

| check | value |
| --- | ---: |
| `python test_voice_repair.py` | all 14 tests passed |
| made-up set, 32 clips, 8 clean + 24 labelled | precision 1.000, recall 1.000 |
| test file tiny set | precision 1.000, recall 1.000 |
| clean 0.45 s voice, max change | 0 (left alone) |
| clean damage total | 1.15e-12 |
| noise pause rms before / after | 0.0204 / 0.0107 |
| speech-region corr after that denoise | 0.971 |
| denoise damage total / hollow / watery / mid_loss | 0.166 / 0.191 / 0.000 / 0.362 |
| 3.0 s clean voice, 16 kHz | 38.5 ms |
| 3.0 s clean voice, 48 kHz | 98.1 ms |
| 1.2 s mixed take, 48 kHz | 62.9 ms |

## Example

`example_in.npy` is 0.30 s of synthetic voice at 16 kHz with one mouth click at sample 1200 (value 0.904). `example_out.npy` is the repair: that sample becomes -0.002. `example_output.json` holds the proposal.

## WHAT DOES NOT WORK

- Denoise does not drive pause noise to zero. On the measured clip, pause rms fell from 0.0204 to 0.0107. Mid-band energy also dropped (mid_loss 0.362). Speech-region correlation stayed 0.971, but a quiet talker under heavy hiss will lose some body.
- Echo repair is one inverse comb at one delay. Late reverb with many reflections is only partly reduced. A wrong delay is refused when the cepstrum peak is weak; a strong musical tone can still look like a delay.
- Hum notches are narrow, but a voice harmonic that sits on 100, 150, 200 Hz can lose a little energy when 50 Hz hum is real.
- Declip uses a local parabola. Peaks that were crushed for more than about 20 ms are only partly restored.
- Plosive repair high-passes a short window. A plosive that is also a wanted low thump in the performance will be thinned.
- Sibilance repair turns down the band above 5 kHz in the detected span. A naturally bright /s/ that is not louder than the rest of the take is left alone; a loud /s/ can still sound a bit dull.
- Only 16 kHz and 48 kHz. Stereo input uses channel 0 and says so in `notes`.
- Tests use made-up harmonic voice, not a real Hindi/Urdu/English lav recording. Real rooms, phone mics, and overlapping defects will be harder than these numbers.
- Combined defects are repaired in a fixed order: click, clip, plosive, hum, sibilance, echo, noise. A later stage sees the already changed audio.
- Python 3.12 was used here. The line asks for 3.13; the code uses only numpy besides the standard library.
