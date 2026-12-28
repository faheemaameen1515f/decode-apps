# Y3 music bed — hard cases

## Length
- Music shorter than the target: output length equals the target within 1 ms. Joins sit on similar frames, not at a random sample.
- Music longer than the target: output length equals the target. The end is a real ending or a fade at a phrase edge, not a hard chop in the middle of a hit.
- Target equal to music length: no join, same length.
- Target shorter than one beat: still returns the target length, with a fade.

## Joins
- A join is a short crossfade. The sample at the join must not click (no step bigger than the local slope).
- Same input, same joins.

## Duck and lift
- Under a speech span, music RMS is lower than in a nearby gap.
- Duck attack and release are not instant: gain moves over tens of milliseconds.
- At a section change, music lifts for a short time.
- If the music has strong energy in 300-3000 Hz during speech, duck a bit more.

## Safety
- Inputs are not mutated.
- Empty music, zero target, negative target: no crash, honest result.
- 16 kHz and 48 kHz.
- Every proposal has why and score.
