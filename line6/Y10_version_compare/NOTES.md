# Y10 version compare

## How to use

```python
import compare
result = compare.compare(old_cut, new_cut)
for row in result["changes"]:
    print(row["text"])
```

Each cut may hold `words`, `audio`, `sr`, `frames`, and `colour` as RGB gains. The result is a short list of human sentences: added, removed, moved, changed, loudness, colour, picture, sound shift.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_compare.py`: all 7 tests passed.

| check | value |
| --- | ---: |
| tiny made-up set | precision 1.000, recall 1.000 |
| two short word lists, no audio | 0.05 ms |

## Example

`example_input.json` adds the word "baat". `example_output.json` says `Added 'baat'.`

## WHAT DOES NOT WORK

- Word match is longest common spelling. A reordered sentence can look like many removes and adds.
- A spelling change is caught only when the two words share a start of 3 letters.
- Sound offset uses a 1 ms envelope search up to 2 s. A noisy second device can lock on the wrong lag.
- Loudness is whole-cut RMS. A louder ending with a quieter start can cancel out.
- Picture match uses mean brightness plus left and right halves. A change inside one half that keeps those means is still missed.
- Colour compare needs the grade numbers. It does not read colour from the frames.
- Python 3.12 was used here. The line asks for 3.13.
