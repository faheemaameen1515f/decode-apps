# X1 puppet pin warp

## How to use

```python
import puppet

pins = [
    {"type": "position", "rest": (40, 60), "pos": (40, 60)},
    {"type": "position", "rest": (120, 60),
     "keys": [{"t": 0.0, "pos": (120, 60)}, {"t": 1.0, "pos": (132, 48)}]},
    {"type": "starch", "rest": (80, 70), "radius": 24, "amount": 70},
    {"type": "overlap", "rest": (50, 60), "depth": 1.0, "radius": 30},
    {"type": "bend", "rest": (80, 60), "angle": 12},
]
out = puppet.puppet_warp(image, pins, t=0.5)
```

For video, build once and reuse:

```python
pup = puppet.Puppet(image, max_triangles=1500)
out = pup.warp(None, pins, t=frame / fps)
```

`image` may be uint8 or float, HxW, HxWx3 or HxWx4. The input is not changed.
Output keeps the same shape and dtype. Pins snap to the nearest mesh vertex.
Keyframes lerp; time before the first key holds that key, time after the last key holds that key.
Bend angles take the short way around the circle.

Pin types:
- `position`: the vertex follows `pos` or keyframed `pos`.
- `starch`: raises ARAP weights inside `radius`, amount 0..100.
- `overlap`: higher `depth` is drawn in front when triangles cover the same pixel.
- `bend`: holds the pin and its 1-ring in a rotated rest pose.

## Measured speed

Machine: Windows, this workspace VM (not the i5-8250U target). Numbers are the minimum of repeated runs after one warm-up.

- Mesh build + solver setup, 960x540 ellipse, 1218 triangles: 337 ms
- ARAP solve, 1492 triangles, 794 vertices, 3 iterations: 6.89 ms
- Full warp of a cached Puppet, 960x540, 1218 triangles: 54.9 ms

The 1500 triangle / 10 ms solve target was met on this VM. The 960x540 / 60 ms frame target was met on this VM for the cached path.

## What does not work

- Pins snap to the nearest mesh vertex. A pin between vertices does not use barycentric weights, so a small pin move can jump by one vertex.
- The output canvas is the same size as the input. Parts pulled outside the frame are clipped.
- Integer triangle fill can leave a 1-pixel crack; a neighbour fill closes most of them, not every one.
- Overlap is a painter's sort by pin depth, not a true 3D intersection.
- Starch is a local weight boost, not a separate rigid cluster solve.
- Bend only hard-holds the 1-ring. A large angle can still fold triangles farther out.
- Mesh build uses a Python Bowyer-Watson pass. It is fine for one setup, slow if you rebuild every frame.
- The solver is a dense inverse. It is fast at ~800 vertices and will slow down if the triangle budget is raised a lot.
- Soft alpha is meshed at alpha > 0.02. Very faint glow outside that cut is dropped.
- Two pins on the same vertex average their targets.
- Disconnected parts with no pin stay at rest. A pin on one blob does not move another blob.

## Example

`example_in.png` is an orange oval with two eyes.
`example_out.png` is the same picture with the right side pulled up and a 12 degree bend at the centre.
