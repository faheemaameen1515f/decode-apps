# Y7 b-roll library

## How to use

```python
import broll
broll.index_folder(r"D:\broll", r"D:\broll\lib.sqlite")
print(broll.search_text(r"D:\broll\lib.sqlite", "ladki sadak"))
print(broll.search_similar(r"D:\broll\lib.sqlite", r"D:\shot.ppm"))
print(broll.match_shot(r"D:\broll\lib.sqlite", r"D:\shot.ppm"))
print(broll.duplicates(r"D:\broll\lib.sqlite"))
```

Pictures: ppm, png, jpg, jpeg, bmp, webp, tif. Clips: avi, mp4, mov, mkv, webm, or a folder whose name ends in `.clip` and holds ordered pictures. A second `index_folder` skips files whose size and time did not change. The sqlite file stores features only.

## Measured numbers

Run on this VM, 28 Dec 2026. `python test_broll.py`: all 6 tests passed.

| check | value |
| --- | ---: |
| tiny made-up set | precision 1.000, recall 1.000 |
| index 1000 pictures of 16×16 | 1758 ms |
| sqlite file after those 1000 | 782336 bytes |
| second index of the same 200 pictures | 16.2 ms, 200 skipped |
| index 20000 pictures of 8×8 | 31092 ms |
| sqlite file after those 20000 | 15372288 bytes |
| second index of the same 20000 | 1558 ms, 20000 skipped |

## Example

`example_media/` holds two pictures. `example_input.json` searches for "girl". `example_output.json` returns `girl_window.ppm` first.

## WHAT DOES NOT WORK

- Face yes/no is a skin-colour fraction. A wooden wall or a hand can count as a face. A face in shadow can be missed.
- Shot size uses that same skin blob, or edge fill when there is no skin. It is not a real lens size.
- Camera move is mean optical flow on a few frames. A subject walking across a locked shot can look like a pan.
- Duplicates use an 8×8 average hash. Two different pictures with the same coarse layout can group together.
- Text search reads file and folder names, plus a short three-language list. A picture named `IMG_2033` cannot be found by what it shows.
- Similar search uses a 4×4×4 colour histogram and the same hash. Two shots with the same palette and different action rank close.
- OpenCV on this VM crashed while reading a hand-written uncompressed AVI. Video files that OpenCV cannot read are skipped. A `.clip` folder of pictures is the safe clip form here.
- 20 000 tiny 8×8 pictures indexed in 31092 ms. Real camera files will take longer, because each file must be decoded.
- Python 3.12 was used here. The line asks for 3.13.
