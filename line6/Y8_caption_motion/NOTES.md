# Y8 caption motion

## How to use

```python
import captions
print(captions.styles())
items = captions.layout(words, style="word_fade", t=0.60, platform="shorts")
preview = captions.render(words, style="word_fade", t=0.60, platform="shorts", width=360, height=640)
```

`layout` returns pure draw data: text, position, scale, rotation, opacity, blur, colour, box, why, score. `render` draws a preview. Platforms: `shorts`, `reels`, `tiktok`. Default canvas is 1080×1920.

Safe margins on 1080×1920, scaled with the canvas:
- Shorts: top 180, bottom 320, left 64, right 148
- Reels: top 160, bottom 340, left 60, right 156
- TikTok: top 150, bottom 300, left 56, right 168

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_captions.py`: all 7 tests passed.

| check | value |
| --- | ---: |
| styles that keep the spoken word visible | precision 1.000, recall 1.000 |
| preview render 360×640, one frame | 34.3 ms |

## Example

`example_input.json` is three words at t=0.60 with `word_fade`. `example_output.json` is the item list: spoken words opaque, later words still hidden.

## WHAT DOES NOT WORK

- The preview uses OpenCV Hershey text. It is a check picture, not the final editor type.
- The preview rotates and blurs each caption patch. The rotation is around the item box, so a long line can clip at the safe edge.
- Blur uses a small Gaussian on the preview only. The draw data still carries the blur number for the editor.
- Letter timing splits a word evenly. It does not follow real letter sounds.
- Long lines wrap only by clamping into the safe box. A very long word can be squeezed against the edge.
- Colour is one of four named colours, not a full palette.
- Safe margins are fixed numbers chosen for phone UI chrome. A new app layout can still cover the text.
- Python 3.12 was used here. The line asks for 3.13.
