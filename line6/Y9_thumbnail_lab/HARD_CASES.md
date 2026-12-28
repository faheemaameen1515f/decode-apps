# Y9 thumbnail lab — hard cases

## Best frames
- A sharp, well-lit frame with a face ranks above a dark or blurry frame.
- A frame with no face can still be used, but a clear face ranks higher.

## Layouts
- Exactly 12 named layouts.
- Each proposal has a crop, a text place, why, and score.
- Text places stay off the face when a face box is given.

## Checks
- Contrast: dark text on a dark field fails; light text on a dark field passes.
- Small size: text that becomes too small at 168 px wide fails the readability check.
- YouTube time label: bottom-right box. Warn if it covers the face or the text.

## Edges
- Empty frames, one frame, no face boxes.
- Inputs not mutated. Same input, same output.
- Prefer no proposal over a layout that covers the face.
