# T6 time vectors

Timecode, feet+frames, samples, ticks, mixed rates, SRT / VTT / ASS. 3000 rows.

## How to use

```text
python T6_time_vectors/build_vectors.py
python T6_time_vectors/run_tests.py
```

```python
from timecode import frame_to_tc, tc_to_frame, parse_srt
```

`vectors.json` has 3000 rows `{kind, in, expected, why}`.

## Rules used

- Rates: 23.976, 24, 25, 29.97 nd/df, 30, 50, 59.94 nd/df, 60.
- Drop frame skips 2 labels per minute at 29.97 and 4 at 59.94, except every tenth minute.
- 24 h wrap uses modulo of frames per day.
- Feet+frames: 16 frames per foot.
- Samples use exact frame/rate * sample_rate, truncated toward 0.
- Ticks use a stated ticks-per-second (254016000000 in the fill rows).
- Mixed rate maps by time, floor to the destination frame.
- SRT uses comma milliseconds. VTT uses a dot. ASS uses centiseconds.

## Measured speed

Pack-root tests including a scan of all 3000 rows: **0.010 s**, 9 tests. Hostile run: 100 inputs, 96 ok, 4 clean errors, 0 crashes.

## WHAT DOES NOT WORK

- 59.94 drop-frame is implemented with the same pattern as 29.97 (drop 4). Some tools disagree on 59.94 DF labels.
- Sample conversion truncates. It does not round to nearest.
- SRT parser is small. It does not handle every broken subtitle file.
- No STL, SCC, or TTML.
- vectors.json expected values come from these same functions. Hand tests lock the drop-frame landmarks.

## Example

Frame 1800 at 29.97 drop-frame is `00:01:00;02`.
