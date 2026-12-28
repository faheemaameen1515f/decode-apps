# T3 media zoo

A local script that builds about 150 difficult media files. Each picture carries its frame number as a bar code. Each second has a short beep.

## How to use

```text
python T3_media_zoo/make_zoo.py --ffmpeg ffmpeg --out T3_media_zoo/_generated
python T3_media_zoo/run_tests.py
```

Read a frame number:

```python
from read_media import read_frame_number
n = read_frame_number("ffmpeg", path, 5, 160, 90)
```

Each file lives in `<name>.d/` with `expected.json`. After the file is written, `ffprobe` fills `probe_ok`, stream counts, size, codec and channels.

## What is made

23.976 / 29.97 / 59.94, VFR concat, rotation metadata 90/180/270, odd sizes, no sound, late sound, long sound, 5.1, mono, 44.1 kHz, 10-bit, HLG, alpha, one frame, cut-off, wrong header, long GOP, open GOP, B-frames, edit-list offset, negative start, spaces / Hindi / emoji names, zero bytes, plus fill files to 150.

## Measured speed

Full zoo of **150** files: **11.629 s** on this machine with the local ffmpeg. Pack-root tests: **0.633 s**, 8 tests. Hostile run: 100 inputs, 98 ok, 2 clean errors, 0 crashes. Barcode read-back on compressed files returned the drawn frame numbers (0, 5, 2, 1).

## WHAT DOES NOT WORK

- Rotation is metadata. Pixels are not transposed.
- Negative start and edit lists depend on the local ffmpeg muxer. Some players ignore them.
- Cut-off and wrong-header files may still open in a tolerant decoder.
- The beep finder uses short-window energy. A loud non-beep can look like a beep.
- yuv compression can damage the bar code on very small or very low bitrate files. Tested down to 99x51 at the sizes in the catalog.
- Files are short (under 2 s) and small so the zoo stays cheap. They are not camera-length clips.
- Generated media is not stored in git. Run `make_zoo.py` to build it.
- Open GOP uses libx264 `-flags -cgop`. Some builds treat that flag loosely.
- 10-bit and HLG need libx265, which this ffmpeg has.

## Example

`example_input.json` is the 24 fps spec. `example_output.json` is the expected.json from a real build, plus barcode reads 0 and 5.
