# Y4 mistake finder

## How to use

```python
import mistakes
result = mistakes.find(words, lines, audio, 16000)
for span in result["spans"]:
    print(span["class"], span["a"], span["b"], span["confidence"], span["why"])
```

`audio` may be `None`. Then only word mistakes are reported. Sample rate 16000 or 48000.

Classes: `false_start`, `repeat_begin`, `restart_middle`, `cough`, `again_word`, `breath`, `lip_smack`, `off_topic`.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_mistakes.py`: all 8 tests passed.

| check | value |
| --- | ---: |
| tiny made-up set | precision 1.000, recall 1.000 |
| 8.0 s of audio at 16 kHz, one word | 19.4 ms |

## Example

`example_input.json` is a false start: "aaj hum" then the full line. `example_output.json` marks the first "aaj hum" and leaves the full line.

## WHAT DOES NOT WORK

- Word rules need the transcript. A false start that the recogniser dropped is invisible.
- "phir" alone is kept, because it can mean "then". Only "phir se" and "phirse" count as again. A speaker who says only "phir" to mean "again" is missed.
- Off-topic uses a short word list. A new aside that is not on the list is missed.
- A sentence said twice on purpose survives only when both copies match the line text exactly and sit back to back.
- Cough, breath, and lip smack use energy in pauses. A loud room, or a word the transcript missed, can be labelled as a cough.
- Breath and a soft laugh look alike.
- No language model. Mixed Hindi/Urdu/English is handled only as roman tokens.
- Python 3.12 was used here. The line asks for 3.13.
