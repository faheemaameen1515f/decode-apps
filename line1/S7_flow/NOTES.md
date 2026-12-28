# S7_flow

## What it does

- dense optical flow with a luma pyramid and Lucas-Kanade
- warp a picture by a flow field; outside is transparent
- occlusion mask from forward-backward disagreement
- in-between frame for slow motion
- block difference score, with frozen and cut tests

Flow `(u, v)` means a point in the first frame moves by `(u, v)` in the second frame. Warp samples the source at `(x + u, y + v)`.

Pictures are premultiplied float32 RGBA. Flow runs on unpremultiplied luma.

Lucas-Kanade runs on every pyramid level, including full resolution.

## Build

```
gcc -O3 -std=c11 -shared -o flow.dll flow.c
```

## Use

```python
import flow
u, v = flow.dense(a, b, threads=4)
warped = flow.warp(a, u, v, threads=4)
mid = flow.inbetween(a, b, 0.5, threads=4)
scores, frame = flow.block_score(a, b, block=16)
```

## Example

`example_src.npy` is frame A. Frame B is the same pattern shifted by 2 pixels. `example_out.npy` is the in-between at t=0.5.

## Measured speed

Same VM. Dense flow at 480x270:

| threads | ms |
| ---: | ---: |
| 1 | 18.840 |
| 2 | 12.035 |
| 4 | 9.039 |

Block score at 480x270: 0.398 ms.
cv2 Farneback at 480x270: 26.026 ms.

The 15 ms target is met at 2 and 4 threads. One thread is 18.840 ms.

A 2-pixel shift on a 48x64 pattern gave median flow 2.0, 0.0.

## WHAT DOES NOT WORK

- One thread at 480x270 is 18.840 ms, over the 15 ms target. Two and four threads are under 15 ms.
- The Lucas-Kanade window is 3x3. Large textureless areas stay near zero, and a 3x3 window is weak on thin edges.
- Warp uses bilinear sampling and does not keep premultiplied edges exact.
- Occlusion is a simple forward-backward length, not a learned mask.
- In-between blends two warped frames. A bad flow shows as a double image.
- Block score is a mean absolute difference. A slow fade can look like a cut if the threshold is low, and a cut between similar frames can be missed.
- Flow itself is not compared against a numpy Lucas-Kanade reference on 200 sizes. Block score is.
- NaN and Inf in a frame or a flow field become 0. `t` must be finite. Block size must be an integer >= 1.
- `test_hostile.py` runs 100 hostile inputs. Each case returns a finite result or a clean error.
