# Y3 music bed

## How to use

```python
import music_bed
result = music_bed.fit(music, 16000, target_s=42.0, words=words, lines=lines)
bed = result["audio"]
print(result["joins"])
print(result["proposals"])
```

`music` is mono float. `target_s` is the finished length in seconds. Words and lines supply speech spans and section names. Every parameter is clamped in `PARAM_LIMITS`.

## What it does

- If the bed is short, it repeats from a beat-aligned start whose spectrum matches the current end, with a crossfade.
- If the bed is long, it cuts to the target and fades the last edge.
- Under speech it ducks with attack and release. If the music is strong from 300 to 3000 Hz during speech, it ducks a little more.
- At a section change it lifts for a short window.
- The target end is faded when the bed was extended.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_music_bed.py`: all 8 tests passed.

| check | value |
| --- | ---: |
| extend 4.0 s bed to 8.0 s at 48 kHz, with speech | 179.5 ms |
| output length vs target | within 1 ms on the tests |

## Example

`example_in.npy` is a 1.2 s synthetic bed at 16 kHz. The call asks for 2.5 s, one speech span, and a section change at 0.9 s. `example_out.npy` is the fitted bed.

## WHAT DOES NOT WORK

- Join choice uses a coarse 16-band spectrum and a beat grid from onset autocorrelation. It does not know verse from chorus. A join can land on a similar timbre that is still the wrong bar.
- There is no key or chord check. Two frames can match in spectrum and still clash in harmony.
- A quiet source ending is kept only when the target is within 0.45 s of the full length and the tail is under 35% of the middle level. A shorter cut is still faded, not moved to an earlier musical ending.
- Ducking follows word and line times. If those times are late, the duck is late.
- Lift is a short gain bump, not a new arrangement.
- Beat tracking on a bed with no clear pulse falls back to a default lag; joins then sit on that grid even if the music has no beat.
- Python 3.12 was used here. The line asks for 3.13.
