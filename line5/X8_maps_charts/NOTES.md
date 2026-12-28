# X8 maps charts

## How to use

```python
import maps_charts as M

img = M.render({
    "type": "bar",
    "aspect": "16:9",
    "title": "Quarter sales",
    "data": [{"label": "Q1", "value": 4}, {"label": "Q2", "value": 7}],
}, t=0.7)
```

Types: `bar`, `line`, `pie`, `counter`, `timeline`, `comparison`, `diagram`, `route`, `handwriting`.
`aspect` is `16:9` (960x540) or `9:16` (540x960). `width` and `height` override that.
`t` goes from 0 to 1. Diagram points and route points are fractions of the frame, 0..1.
A route may pass `background` as a picture. That picture is not changed.
Output is float32 HxWx4, 0..1.

## Measured speed

Machine: Windows, this workspace VM.

- Bar chart with title and 4 labels, 960x540: 4.6 ms

## What does not work

- Text uses OpenCV Hershey letters. Hindi, emoji, and other non-Latin letters may not draw.
- A title longer than the frame is shrunk. At the smallest size a very long title can still clip.
- Bar labels can overlap when there are many bars.
- Handwriting reveal draws the path with the same stroke as a route. It is not a pen with pressure.
- Pie labels sit in a left column and can overlap a large pie on a narrow 9:16 frame.
- Negative pie values are treated as zero.
- The diagram fills the given polygons. It does not invent brain regions.

## Example

`example_in.png` is a small dark plate, unused by the bar example.
`example_out.png` is the finished bar chart.
