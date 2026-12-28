# Y6 attention map

## How to use

```python
import attention
result = attention.map_video(words, lines, audio, 16000, cuts=cuts, frames=frames, fps=2.0)
print(result["chart"])
print(result["questions"])
print(result["promises"])
```

`frames` may be an iterator of pictures, or of `{"t", "frame"}`. It is read once. `cuts` is a list of times in seconds. Sample rate 16000 or 48000.

The JSON page has `minutes`, `questions`, `promises`, `stretches_without_news`, `repeated_ideas`, and `chart` series for a plot.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_attention.py`: all 9 tests passed.

| check | value |
| --- | ---: |
| tiny made-up set | precision 1.000, recall 1.000 |
| 80 s of words, 200 tokens, no frames | 0.68 ms |

## Example

`example_input.json` asks "kyun dar lagta hai?" and later says "dar tab lagta hai". `example_output.json` marks the question answered and fills one minute of chart data.

## WHAT DOES NOT WORK

- A question is a question word or a final "?". A rising spoken question with neither is missed.
- An answer is later word overlap. A true answer that uses new words is left open.
- A promise is a hook phrase such as "aaj hum" or "samjhenge". A quiet promise with none of those words is missed.
- News is new content words, a cut, or a picture change. A new feeling said with old words looks like no news.
- Picture change treats a frame peak of 1.5 or less as 0–1 float, and a higher peak as 0–255. A mixed range in one video can still score wrong.
- Repeated ideas are repeated content pairs. A paraphrase is not caught.
- Stretch detection uses 10 s windows. A 30 s pause inside a lively minute can be missed if the minute still has new words.
- Python 3.12 was used here. The line asks for 3.13.
