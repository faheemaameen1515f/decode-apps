# Y11 publish pack — hard cases

## Only spoken words
- Chapters, description, search words, and the pinned question use words that appear in the transcript.
- A search word that was never said is not added.

## Chapters
- A new chapter starts at a section change or a long pause.
- Chapter titles come from the first spoken words of that stretch.

## Subtitles
- Roman subtitle file with the given word times.
- For every Short, a time-shifted copy whose times start at 0.

## Checklist
- Missing chapters, missing subtitles, no question, or a very short description is listed.
- A complete pack has an empty missing list, or only optional notes.

## Edges
- Empty words, one word, no Shorts.
- Hindi / Urdu / English roman mix.
- Inputs not mutated. Same input, same output.
- Every chapter and checklist row has why and score.
