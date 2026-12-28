# X5 camera3d

## How to use

```python
import camera3d as c3

layer = c3.Layer(texture, position=(0, 0, 0), size=(2, 1.2), rotation=(0, 15, 0))
cam = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=35, width=960, height=540,
                mode="two", focus=4.0, aperture=0.0)
lights = [c3.Light("ambient", intensity=0.3),
          c3.Light("point", position=(1, 1, -2), intensity=0.8, shadow=True)]
img = c3.render([layer], cam, lights=lights, aa=2)

orbit = c3.preset_camera("orbit", cam, t=0.25, radius=4)
push = c3.preset_camera("push", cam, t=0.4)
para = c3.preset_camera("parallax", cam, t=0.25)
slices = c3.parallax_layers(picture, depth, slices=6)
```

`mode="one"` uses `rotation`. `mode="two"` looks from `position` to `poi`.
Focal length is millimetres on a 36 mm film width.
A depth map value of 1 is nearer than 0.
Textures are not modified. Output is float32 HxWx4 straight RGBA, 0..1.

## Measured speed

Machine: Windows, this workspace VM.

- 6 layers at 960x540, two lights, no AA: 114.0 ms
- One tilted layer example rendered with AA 2

The 6 layer / 120 ms target was met on this VM. A slower laptop may miss it.

## What does not work

- Lighting without shadows is evaluated at the plane centre, so a large plane has no light falloff across its face.
- Soft shadows shoot a few rays per pixel and are slow. They are off unless `shadow=True`.
- A plane that crosses the near plane is clipped, then sampled per pixel. That path is slower than the usual warp.
- Intersecting planes use per-pixel depth. A seam of a few pixels can still differ by a small amount after antialias.
- Depth of field blends a few blur levels. It is not a true lens gather.
- Camera motion presets are translation, orbit, and a lateral parallax move. No handheld noise.
- Parallax slices a depth map into hard layers. A smooth depth ramp shows steps.
- One-node and two-node match only when the one-node rotation looks along +Z toward the POI.
- AA renders at 2x and downsamples. It is not analytic coverage.
- A layer with a NaN position is skipped.

## Example

`example_in.png` is a two-colour layer texture.
`example_out.png` is that layer tilted, lit, and rendered with AA.
