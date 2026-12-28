# Y9 thumbnail lab

## How to use

```python
import thumbs
result = thumbs.lab(frames, faces, text="KYUN DAR")
print(result["best_frames"][0])
print(result["layouts"])
print(result["warnings"])
check = thumbs.check_text(frames[0], box, colour=(255, 255, 255), text="KYUN DAR")
```

`frames` are HxWx3 pictures. `faces` is one list of boxes per frame: `{"x","y","w","h"}`. There are 12 layouts. The YouTube time label is the bottom-right box.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_thumbs.py`: all 7 tests passed.

| check | value |
| --- | ---: |
| tiny made-up set | precision 1.000, recall 1.000 |
| one 80×45 frame, 12 layouts | 1.8 ms |

## Example

`example_input.json` names the text and the face box. `example_output.json` ranks the frame, proposes a face crop, and lists the 12 layouts.

## WHAT DOES NOT WORK

- Sharpness is mean neighbour difference. A noisy dark frame can look sharper than a clean soft face.
- Face boxes must be given. The lab does not find faces by itself.
- Text is moved off the face by a side rule. A face in the centre can still crowd a banner.
- Contrast uses the mean colour under the text box. A bright stripe behind one word can still hide that word.
- Small-size check scales the box to 168 px wide. It does not draw the real font.
- The time-label box is a fixed fraction of the frame. A different YouTube layout can sit elsewhere.
- Cut-out is a rectangle around the face, not a hair-level mask.
- Python 3.12 was used here. The line asks for 3.13.
