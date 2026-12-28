# Y10 version compare — hard cases

## Words
- A word present only in the new cut is added.
- A word present only in the old cut is removed.
- The same word at a new time is moved.
- The same word with a new spelling is changed.

## Sound and picture
- A loudness change is reported.
- A colour change is reported.
- Sound is matched even if one cut starts later.
- Picture is matched by frame look, not only by index.

## Human list
- Each finding is one short sentence, with why and score.
- Two identical cuts give an empty change list, or a single "same" line with no false adds.

## Edges
- Empty cuts, one word, missing audio, missing frames.
- Inputs not mutated. Same input, same output.
- Prefer a miss over calling a kept word removed.
