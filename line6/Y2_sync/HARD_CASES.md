# Y2 sync — hard cases

Align 2 to 6 recordings of the same moment. Offset to 1 ms. Drift up to 200 ppm. Say when takes do not belong together.

## Belong together
- Same take, second recorder started 0.350 s later: offset 350 ms ± 1 ms.
- Same take, different level (one 12 dB quieter): still aligns.
- Same take, one with extra hiss: still aligns.
- Clock drift +80 ppm and -120 ppm: drift curve reported, residual after correction under 1 ms at the ends of a 4 s clip.
- Gap in one recorder (dropout of 40 ms): still finds the global offset; gap is reported, not treated as a new take.
- 16 kHz and 48 kHz inputs: both work. Mixed rates are refused or resampled with a stated rule.
- 2, 3, and 6 recordings.

## Does not belong
- Two different sentences: `belongs` false, low confidence.
- Same speaker, different day, different words: false.
- Silence vs speech: false.
- One file reversed: false.

## Edges
- Empty, one sample, identical files, one file much shorter.
- Offset larger than half the shorter file: low confidence or does not belong.
- Inputs are not mutated.
- Same input, same output.
- Every proposal has why and score.
- Precision and recall on made-up pairs: prefer "does not belong" over a wrong lock.
