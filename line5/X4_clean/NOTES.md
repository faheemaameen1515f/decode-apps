# X4 clean

## How to use

```python
import clean

out = clean.clean_frame(frame, prev=prev, nxt=nxt)
outs = clean.clean_sequence(frames)

# Single tools, same dtype in and out:
clean.remove_dust(frame)
clean.remove_banding(frame)
clean.deblock(frame)
clean.sharpen(frame, amount=0.6)
```

`clean_sequence` runs flicker match, dust/scratch removal, motion-compensated
temporal denoise, banding dither, 8x8 deblock, and clamped sharpen.
Each tool can be turned off with a flag.

## Measured speed

Machine: Windows, this workspace VM.

- Full clean sequence, 960x540: 231 ms a frame
- Temporal denoise MSE on a still noisy clip: 145.37 -> 106.16
- Flicker mean std: 20.01 -> 8.53

The 60 ms/frame video target was not met. Optical flow is the main cost.

## What does not work

- Flow is Farneback at half size. Fast motion and thin objects can ghost.
- Flicker removal matches per-channel means. A local light flicker is not fixed.
- Banding uses a small bilateral blur plus Bayer dither. Strong posterise can remain.
- Deblock only softens 8x8 seams that are already close in colour. Real edges on a block border stay.
- Sharpen clamps to the 3x3 min/max, so it cannot invent detail, and a 1-pixel line may not get sharper.
- Dust removal uses a 3x3 median and neighbour agreement. A scratch wider than 1 pixel can survive.
- A single frame gets spatial denoise only.
- Full clean can raise MSE against a clean truth because dither and sharpen change values on purpose.

## Example

`example_in.png` is a noisy frame.
`example_out.png` is the cleaned middle frame of a 5-frame noisy clip.
