# X2 roto

## How to use

```python
import roto

strokes = [
    {"label": "fg", "points": [(80, 64), (76, 70)], "radius": 5},
    {"label": "bg", "points": [(4, 4), (150, 10)], "radius": 6},
]
alpha = roto.seed_matte(frame, strokes)          # float32 HxW, 0..1
clean = roto.clean_edge_color(frame, alpha)

frames = [frame0, frame1, frame2]
mattes = roto.roto_sequence(
    frames,
    seeds={0: strokes},
    corrections={2: [{"label": "bg", "points": [(10, 10)], "radius": 4}]},
)
```

Foreground and background strokes are polylines with a radius in pixels.
The first seeded frame builds a matte from colour samples, a random walk on a grid of regions, and a soft edge.
Later frames carry the matte with optical flow plus a masked template shift, then refresh colour from the carried sure FG/BG.
Correction strokes on a later frame pull the matte back.

## Measured speed

Machine: Windows, this workspace VM.

- Seed matte, 960x540: 233 ms
- Carry one 960x540 frame: 168 ms
- Two-frame sequence, 960x540: 555 ms
- Seed IoU on the easy synthetic circle: 0.922
- Hard synthetic video (close colours, thin strand, 8 px motion), mean IoU over 6 frames: 0.867
- Per-frame hard IoU: 0.866, 0.868, 0.868, 0.867, 0.868, 0.867

The 60 ms/frame video target was not met. Seed and carry are both above 60 ms at 960x540.

## What does not work

- Regions are a regular grid, not edge-snapped SLIC superpixels. Thin parts thinner than a cell can leak.
- The random walk is Jacobi iteration, not an exact linear solve.
- Carry assumes the object is mostly a translated blob. Fast rotation, strong deformation, or a new occlusion can drift.
- Farneback flow is weak when FG and BG colours are close; the template shift is the fallback, and it is a single global shift.
- Hair is a soft colour unmix in a band around the hard matte, not a full trimap closed-form matter.
- Colour cleaning uses local FG/BG means. A busy background can tint the edge.
- No strokes on the first frame gives an empty matte.
- A stroke marks a whole grid cell if it covers enough of that cell, so a fat radius can over-seed.
- 960x540 seed is about 230 ms on this VM, so interactive scrubbing needs a smaller preview.

## Example

`example_in.png` is a textured frame with a green circle and a thin strand.
`example_matte.png` is the seed matte.
`example_out.png` is the frame multiplied by that matte.
