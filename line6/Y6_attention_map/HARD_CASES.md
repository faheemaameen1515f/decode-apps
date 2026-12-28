# Y6 attention map — hard cases

## Questions
- A line with "kyun", "kya", "why", "how", or a question mark is a question raised.
- If later words share the content words of that question, it is answered.
- A question with no later overlap stays open.

## Promises in the hook
- Hook lines with "aaj hum", "bataunga", "I will", "today we" are promises.
- If later speech uses the promise content words, the promise is kept.
- If those words never return, the promise stays open.

## News and repeats
- A minute that only repeats earlier content words, with no cut and no picture change, is a stretch without news.
- The same idea said again later is a repeated idea.
- A cut or a picture change counts as news even if the words repeat.
- New content words count as news.

## Chart page
- One JSON object: minutes, questions, promises, stretches, repeats, and chart series.
- Minute rows cover the whole length, including a short last minute.

## Edges
- Empty words, one word, missing audio, missing frames, missing cuts.
- Hindi / Urdu / English roman mix.
- Frames may be an iterator and are read once.
- Inputs not mutated. Same input, same output.
- Every finding has why and score.
- Prefer a miss over calling a kept promise open.
