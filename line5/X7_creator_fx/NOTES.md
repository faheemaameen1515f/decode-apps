# X7 creator fx

## How to use

```python
import creator_fx as F

out = F.EFFECTS["halftone"]["fn"](img, F.EFFECTS["halftone"]["defaults"], ctx)
```

`img` is premultiplied float32 RGBA, 0..1. The input is not changed.
`ctx` holds `t`, `fps`, `s`, `ox`, `oy`, and `rect`.
Amount 0 returns the input unchanged.

## Measured speed

Machine: Windows, this workspace VM.
Checker times are at the end of this file. The slowest 1920x1080 result was blueprint at 292 ms.

## What does not work

- Datamosh smear uses only the current frame. There is no previous-frame buffer in `ctx`.
- Pixel sort sorts bright pixels inside each row. It does not sort columns.
- Super-8 has grain, vignette, and a warm grade. Gate weave was dropped to keep the speed limit.
- Scribble outline is an edge mask that shifts sideways with the frame. It is not a drawn stroke path.
- Halftone and dot matrix use soft dots so a small preview stays close to the full picture.
- Blueprint edges come from a Sobel gradient. Fine lines can change a little between preview sizes.
- Glass and liquid warp use a smooth noise or sine field, not a physical lens.
- Camera shake is a hashed translation. There is no rotation shake.
- Speed-ramp blur is horizontal only.
- A flat picture is left almost unchanged by sort, smear, glass, and shake, because those effects need detail or brightness.

## Effects

- film_burn: warm burn from the edges
- halation: glow from bright areas
- super8: warm grain and vignette
- datamosh: block smear
- pixel_sort: row pixel sort
- halftone: print dots
- paper_cut: posterised cut-paper edge
- collage_tear: torn strip
- scribble: moving edge outline
- ink_reveal: ink blot reveal
- glass: noise refraction
- liquid: time ripple
- speed_blur: horizontal blur
- shake: hashed camera offset
- zoom_echo: stacked zooms
- light_sweep: moving highlight
- neon: coloured edge glow
- dot_matrix: lamp grid
- blueprint: blue paper and pale edges
- dream: soft glow

## Checker

```
film_burn
  960x540: 59 ms
  1920x1080: 250 ms
halation
  960x540: 58 ms
  1920x1080: 250 ms
super8
  960x540: 45 ms
  1920x1080: 205 ms
datamosh
  960x540: 52 ms
  1920x1080: 233 ms
pixel_sort
  960x540: 46 ms
  1920x1080: 183 ms
halftone
  960x540: 53 ms
  1920x1080: 239 ms
paper_cut
  960x540: 61 ms
  1920x1080: 260 ms
collage_tear
  960x540: 56 ms
  1920x1080: 245 ms
scribble
  960x540: 66 ms
  1920x1080: 266 ms
ink_reveal
  960x540: 56 ms
  1920x1080: 246 ms
glass
  960x540: 29 ms
  1920x1080: 131 ms
liquid
  960x540: 23 ms
  1920x1080: 100 ms
speed_blur
  960x540: 23 ms
  1920x1080: 96 ms
shake
  960x540: 9 ms
  1920x1080: 39 ms
zoom_echo
  960x540: 39 ms
  1920x1080: 179 ms
light_sweep
  960x540: 57 ms
  1920x1080: 249 ms
neon
  960x540: 63 ms
  1920x1080: 271 ms
dot_matrix
  960x540: 55 ms
  1920x1080: 228 ms
blueprint
  960x540: 68 ms
  1920x1080: 292 ms
dream
  960x540: 42 ms
  1920x1080: 143 ms
ALL GOOD
```

## Example

`example_in.png` is a gradient plate with a bright block.
`example_out.png` is the halftone print of that plate.
