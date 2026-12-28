# Y2 sync

## How to use

```python
import sync
result = sync.sync([take_a, take_b, take_c], 16000)
# result["belongs"]     True if every take locks to take 0
# result["offsets_s"]   seconds; add this shift to that take to line up with take 0
# result["drift_ppm"]   clock drift versus take 0
# result["drift_curve"] list of {t, offset_s, corr} per take
# result["gaps"]        low-correlation spans per take
# result["confidence"]  lowest pair confidence
# result["why"]
```

2 to 6 takes. Sample rate 16000 or 48000. 48 kHz is analysed at 16 kHz; offsets stay in seconds.

A positive offset means that take starts later than take 0, so its content must be moved earlier by that many seconds.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_sync.py`: all 10 tests passed.

| check | value |
| --- | ---: |
| test file belong/reject set | precision 1.000, recall 1.000 |
| extra 7 pairs | precision 1.000, recall 1.000 |
| 350 ms start delay | within 1 ms |
| +120 ppm clock | reported -119.2 ppm |
| 2.0 s pair, 48 kHz | 27.4 ms |

The drift sign is the slope of offset versus time. A recorder whose clock runs fast produces a negative slope.

## Example

`example_a.npy` is 0.80 s of synthetic voice at 16 kHz. `example_b.npy` is the same take delayed by 125 ms. The reported offset of take 1 is 0.125 s.

## WHAT DOES NOT WORK

- Two takes of the same speaker saying different words can share a similar envelope. The lock uses waveform GCC-PHAT, which rejected the made-up mismatches, but two real takes with the same room tone and similar rhythm could still look closer than they are.
- Drift is a straight line. A clock that jumps, or a recorder that pauses, is not modelled. Gaps are reported, not filled.
- Analysis at 16 kHz for 48 kHz files is enough for 1 ms, but a delay that sits between 48 kHz samples is rounded to the 16 kHz grid (0.0625 ms), then refined. The tests asked for 1 ms and passed.
- Mixed sample rates in one call are not accepted. Resample first.
- More than 6 takes is refused.
- Very short files (under 32 analysis samples) do not belong.
- The noise test used light hiss. Heavy noise that buries the consonants will drop the GCC peak; the pack then says the takes do not belong rather than guessing.
- Python 3.12 was used here. The line asks for 3.13.
