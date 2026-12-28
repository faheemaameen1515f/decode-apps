# Y8 caption motion — hard cases

## Styles
- Exactly 40 named animations, from calm to strong.
- Each style is pure data: unit (letter, word, or line) and curves for position, scale, rotation, opacity, blur, colour, and box.

## Timing
- Motion follows given word times.
- Before a word starts, that word is not fully shown.
- While a word is spoken, it is readable: opacity high, size at least the phone minimum.

## Safe areas
- Shorts, Reels, and TikTok each have a safe rectangle.
- Every drawn item stays inside that rectangle, including after scale and offset.

## Preview
- Renderer returns a picture of the canvas size.
- Same input and time give the same picture and the same item list.

## Edges
- Empty words, one word, one letter.
- Hindi / Urdu / English roman mix.
- Inputs not mutated.
- Every item has why and score.
