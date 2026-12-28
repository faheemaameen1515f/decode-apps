# Y7 b-roll library — hard cases

## Index
- A folder of pictures and clips: colour, brightness, motion, camera move, face yes/no, shot size.
- File and folder names are split into words, including Hindi / Urdu / English roman.
- Duplicates: the same picture under two names is one group.
- Incremental: a second run skips files whose size and time did not change.
- The database stays small: features only, no full pictures.

## Search
- Text search finds a file by a word in its name or folder, and by a close word in another of the three languages.
- Similar-picture search ranks the same colour and layout first.
- "Matches this shot" prefers the same shot size and brightness, not only colour.

## Faces and shot size
- A skin-coloured oval on a plain field is a face, close or medium by size.
- A blue field with no skin is no face, wide or medium by fill.

## Edges
- Empty folder, one picture, unknown file type skipped.
- Same input, same index. Source files are not changed.
- Every hit has why and score.
- Prefer a miss over a wrong top hit.
