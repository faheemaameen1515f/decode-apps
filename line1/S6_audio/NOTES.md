# S6_audio

## What it does

float32 audio, shape `(n, ch)`.

- mix with a gain ramp
- windowed-sinc resample, Blackman window, 32 taps, edge samples repeated
- biquad low-pass bank with cutoff moving from freq0 to freq1
- stereo-linked compressor
- true-peak limiter with look-ahead; true peak uses 4x linear interpolation
- EBU R128 / BS.1770 integrated loudness with K-weighting and the two gates
- WSOLA stretch from 0.25x to 4x
- waveform min/max peaks

Denormals in filter state are flushed to zero.

## R128 check

Stereo 1 kHz sine at -23 dBFS, 48 kHz, 4 seconds: **-23.037 LUFS**.
The published EBU Tech 3341 value for that signal is -23.0 LUFS.

## Build

```
gcc -O3 -std=c11 -shared -o audio.dll audio.c
```

## Use

```python
import audio
audio.mix(dst, src, gain0=0.5, gain1=1.0, threads=4)
out = audio.resample(src, 44100, 48000)
lufs = audio.loudness(src, 48000)
```

## Example

`example_src.npy` is 8 stereo samples of 0.5. Mix into zeros with gain 0.5 gives `example_out.npy` of 0.25.

## Measured speed

Same VM. 1 second stereo 48 kHz:

| call | time |
| --- | ---: |
| mix, 1 thread | 0.066 ms |
| mix, 2 threads | 0.121 ms |
| mix, 4 threads | 0.103 ms |
| resample 48 kHz to 44.1 kHz, 1 thread | 67.486 ms |
| resample 48 kHz to 44.1 kHz, 2 threads | 33.921 ms |
| resample 48 kHz to 44.1 kHz, 4 threads | 30.128 ms |
| loudness | 1.454 ms |
| numpy multiply by 0.8 | 0.135 ms |

Jobs shorter than 256 frames run on one thread.

## WHAT DOES NOT WORK

- Resample is scalar inside each output sample. One second of stereo takes 70 ms on one thread and 18 ms on four threads.
- True-peak uses linear interpolation, not a 4x sinc oversampler. A sharp inter-sample peak can still pass.
- The limiter recovery is a fixed 0.001 step per sample, not a timed release.
- Stretch overlap is divided by 2. Starts and ends are quieter, and a long stretch can drift a little in timing.
- The biquad bank is low-pass only. There is no high-pass or shelf design in the public call.
- Loudness treats every channel with weight 1. Surround weights for LFE and rear channels are not applied.
- Mix AVX2 still writes one stereo frame at a time.
- Clips shorter than 400 ms skip the R128 gates and use the ungated mean square.
- Empty clips are refused. A clip or a resampled result longer than 3 hours at 48 kHz is refused.
- NaN and Inf samples become 0. Gains, rates and times must be finite.
- `test_hostile.py` runs 100 hostile inputs. Each case returns a finite result or a clean error.
