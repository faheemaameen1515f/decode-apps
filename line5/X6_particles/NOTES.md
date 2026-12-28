# X6 particles

## How to use

```python
import particles as P

engine = P.ParticleEngine(P.PRESETS["snow"])
state = engine.seek(1.25, rect=(0, 0, 960, 540))
overlay = P.draw_particles(540, 960, state, P.PRESETS["snow"])

# Compositor effect:
out = P.EFFECTS["snow"]["fn"](img, P.EFFECTS["snow"]["defaults"], ctx)
```

Emitters: `point`, `line`, `box`, `alpha`.
Seek uses a closed form when bounce is off, and fixed steps plus checkpoints when bounce is on.
Same seed and time give the same particles. The input image is not changed.
Effect output is premultiplied float32 RGBA.

## Measured speed

Machine: Windows, this workspace VM.

- 5000 snow particles at 960x540: 9.2 ms
- Checker times are listed at the end of this file

## What does not work

- Sprites are blurred splats. There is no imported sprite sheet.
- Trails are capped at 2 samples.
- Turbulence is a closed-form offset, not a true integrated noise field.
- Bounce uses a flat floor and a fixed step. A slanted floor is not supported.
- Particles can leave the frame and are not wrapped.
- The sparks and fountain presets use a box emitter so the burst stays visible. A point burst is still available on the engine.
- Soft large particles can look like blobs after the blur.
- Preview match depends on lengths scaling with `ctx["s"]`. A one-pixel buffer cannot keep the same sprite shape.

## Effects

- snow: falling flakes. 960x540 23 ms, 1920x1080 80 ms
- rain: falling streaks. 56 / 149 ms
- sparks: warm burst. 50 / 184 ms
- confetti: falling squares. 44 / 179 ms
- dust: slow motes. 43 / 175 ms
- embers: rising sparks. 23 / 100 ms
- smoke: rising puffs. 18 / 81 ms
- bubbles: rising circles. 49 / 186 ms
- stars: twinkling stars. 45 / 180 ms
- glitter: sparkle on opaque areas. 47 / 191 ms
- leaves: drifting squares. 28 / 97 ms
- ash: rising flecks. 44 / 176 ms
- fountain: upward spray. 51 / 185 ms
- explosion: outward burst. 19 / 72 ms
- fireworks: star burst. 21 / 73 ms
- fireflies: wandering lights. 59 / 230 ms
- pollen: slow yellow motes. 44 / 173 ms
- hail: falling pellets with bounce. 42 / 119 ms
- steam: rising soft puffs. 22 / 89 ms
- ink: spreading drops. 16 / 68 ms
- lens_dust: large faint discs. 49 / 184 ms
- orbs: drifting lights. 64 / 249 ms
- debris: chunks with bounce. 22 / 74 ms
- warp_sparks: streaks from opaque areas. 62 / 258 ms

## Checker

```
snow
  960x540: 23 ms
  1920x1080: 80 ms
rain
  960x540: 56 ms
  1920x1080: 149 ms
sparks
  960x540: 50 ms
  1920x1080: 184 ms
confetti
  960x540: 44 ms
  1920x1080: 179 ms
dust
  960x540: 43 ms
  1920x1080: 175 ms
embers
  960x540: 23 ms
  1920x1080: 100 ms
smoke
  960x540: 18 ms
  1920x1080: 81 ms
bubbles
  960x540: 49 ms
  1920x1080: 186 ms
stars
  960x540: 45 ms
  1920x1080: 180 ms
glitter
  960x540: 47 ms
  1920x1080: 191 ms
leaves
  960x540: 28 ms
  1920x1080: 97 ms
ash
  960x540: 44 ms
  1920x1080: 176 ms
fountain
  960x540: 51 ms
  1920x1080: 185 ms
explosion
  960x540: 19 ms
  1920x1080: 72 ms
fireworks
  960x540: 21 ms
  1920x1080: 73 ms
fireflies
  960x540: 59 ms
  1920x1080: 230 ms
pollen
  960x540: 44 ms
  1920x1080: 173 ms
hail
  960x540: 42 ms
  1920x1080: 119 ms
steam
  960x540: 22 ms
  1920x1080: 89 ms
ink
  960x540: 16 ms
  1920x1080: 68 ms
lens_dust
  960x540: 49 ms
  1920x1080: 184 ms
orbs
  960x540: 64 ms
  1920x1080: 249 ms
debris
  960x540: 22 ms
  1920x1080: 74 ms
warp_sparks
  960x540: 62 ms
  1920x1080: 258 ms
ALL GOOD
```

## Example

`example_in.png` is a flat colour plate.
`example_out.png` is the snow preset over that plate.
