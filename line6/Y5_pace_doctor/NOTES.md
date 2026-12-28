# Y5 pace doctor

## How to use

```python
import pace
result = pace.doctor(words, lines, audio, 16000)
for pause in result["pauses"]:
    print(pause["kind"], pause["a"], pause["b"], pause["why"])
for prop in result["proposals"]:
    print(prop["kind"], prop["a"], prop["b"], prop["delta_s"], prop["why"])
```

`audio` may be `None`. Then pause kind uses time and line ends only, and pitch / loudness monotony are skipped. Sample rate 16000 or 48000.

Pause kinds: `breath`, `thought`, `effect`, `tight`, `plain`.
Flags: `too_tight`, `too_loose`, `monotone_speed`, `monotone_pitch`, `monotone_loudness`.
Proposals: `lengthen_pause` or `shorten_pause`. Each proposal sits in the gap between two words.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_pace.py`: all 8 tests passed.

| check | value |
| --- | ---: |
| tiny made-up set | precision 1.000, recall 1.000 |
| 8.0 s of audio at 16 kHz, 12 words | 9.6 ms |

## Example

`example_input.json` is two words with 1.4 s of dead air. `example_output.json` marks the gap too loose and proposes a shorter pause. The words stay as they are.

## WHAT DOES NOT WORK

- Breath needs quiet noise in the gap. A silent recorded pause is called thought or plain, not breath.
- Effect uses a short left word plus a peak in the gap. A held pause with no peak is not called effect.
- Pitch is one autocorrelation peak per word. Unvoiced words, or a word with two notes, give a weak or wrong F0, and monotony can be missed.
- Monotony needs 6 words in a section. A short hook is never called monotone.
- Speed monotony uses word length only, not syllables. A line of equal-length words that still sounds alive can be flagged.
- No proposal is made for monotony, because fixing it would mean touching words or the read itself.
- A pause that is both a needed thought and longer than 1.2 s is shortened. The thought is kept only up to 550 ms.
- Python 3.12 was used here. The line asks for 3.13.
