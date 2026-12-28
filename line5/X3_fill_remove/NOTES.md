# X3 fill remove

## How to use

```python
import fill_remove as fr

# frames: list of HxWx3 images
# masks: list of HxW, 1 or 255 = remove
outs = fr.remove_object(frames, masks)
```

The tool estimates a camera shift between frames from the unmasked background,
warps every frame into the first frame, and copies background that other frames
reveal. Pixels that no frame ever shows are filled from the nearest known patch
and smoothed. The result is warped back and blended with a soft mask edge.
Unmasked pixels stay equal to the input.

## Measured speed

Machine: Windows, this workspace VM.

- 3 frames at 960x540, 120x120 hole: 843 ms total, 281 ms a frame
- Uncovered sliding object, hole MAE vs true background: 10.46
- Panned textured background, hole MAE: 19.54
- Example hole MAE: 10.36

The 60 ms/frame video target was not met.

## What does not work

- Camera motion is a translation from phase correlation. Rotation, zoom, and parallax are not modelled.
- A mask that covers most of the frame leaves too little background to align.
- Patch fill copies the nearest known pixel and blurs. It is not a full PatchMatch search, so a large never-seen hole looks soft and can smear texture.
- Temporal stabilise blends aligned holes. A moving background pattern can ghost.
- Soft mask values between 0 and 1 are treated as a blend weight, not a true partial occlusion.
- One frame with a hole uses patch fill only.
- Float output of an RGBA input gets alpha 1.

## Example

`example_in.png` is the first frame of a sliding red block on a textured background.
`example_out.png` is that frame after the block is removed from the sequence.
