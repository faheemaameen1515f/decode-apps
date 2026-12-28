"""Hard-case tests for the media zoo. Standard library only."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from barcode import blank_picture, make_picture, read_barcode
from beep import find_beeps, write_wav
from catalog import catalog
from make_zoo import build_one
from read_media import read_frame_number, read_wav_beeps

FFMPEG = "ffmpeg"


class TestBarcodeBeep(unittest.TestCase):
    def test_barcode_roundtrip(self):
        for n in (0, 1, 17, 255, 1024):
            img = make_picture(160, 90, n, 30)
            self.assertEqual(read_barcode(img), n)

    def test_blank_not_valid(self):
        img = blank_picture(160, 90)
        self.assertIsNone(read_barcode(img))

    def test_beep_found(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "b.wav")
        write_wav(path, 2.0, 48000, 1)
        times = read_wav_beeps(path)
        self.assertTrue(any(abs(t - 0.0) < 0.05 for t in times))
        self.assertTrue(any(abs(t - 1.0) < 0.05 for t in times))

    def test_silence_no_beep(self):
        samples = [0.0] * 48000
        self.assertEqual(find_beeps(samples, 48000), [])


class TestCatalogAndBuild(unittest.TestCase):
    def test_catalog_size_and_kinds(self):
        items = catalog()
        self.assertGreaterEqual(len(items), 150)
        kinds = {i["kind"] for i in items}
        for need in ("vfr", "rotate", "nosound", "sound_late", "sound_long", "channels",
                     "tenbit", "hlg", "alpha", "one_frame", "cut_off", "wrong_header",
                     "long_gop", "open_gop", "b_frames", "edit_list", "negative_start", "zero"):
            self.assertIn(need, kinds)
        names = [i["name"] for i in items]
        self.assertTrue(any(" " in n for n in names))
        self.assertTrue(any("हिन्दी" in n for n in names))
        self.assertTrue(any("🎬" in n for n in names))
        fps = {i.get("fps") for i in items}
        self.assertIn("24000/1001", fps)
        self.assertIn("30000/1001", fps)
        self.assertIn("60000/1001", fps)

    def test_build_small_set_and_read(self):
        out = tempfile.mkdtemp()
        specs = [
            {"name": "t_rate.mp4", "kind": "rate", "fps": "30", "seconds": 0.5, "width": 160, "height": 90},
            {"name": "t_one.mp4", "kind": "one_frame", "fps": "30", "seconds": 0.1, "width": 160, "height": 90},
            {"name": "zero_bytes.mp4", "kind": "zero", "fps": "30", "seconds": 0, "width": 160, "height": 90},
            {"name": "file with spaces.mp4", "kind": "rate", "fps": "25", "seconds": 0.4, "width": 160, "height": 90},
        ]
        for spec in specs:
            build_one(FFMPEG, out, spec)
            folder = os.path.join(out, spec["name"] + ".d")
            with open(os.path.join(folder, "expected.json"), encoding="utf-8") as fh:
                exp = json.load(fh)
            self.assertEqual(exp["name"], spec["name"])
            if spec["kind"] == "rate":
                self.assertTrue(exp.get("probe_ok"))
                self.assertEqual(exp.get("probe_width"), spec["width"])
        zero = os.path.join(out, "zero_bytes.mp4.d", "zero_bytes.mp4")
        self.assertEqual(os.path.getsize(zero), 0)
        path = os.path.join(out, "t_rate.mp4.d", "t_rate.mp4")
        n0 = read_frame_number(FFMPEG, path, 0, 160, 90)
        n3 = read_frame_number(FFMPEG, path, 3, 160, 90)
        self.assertEqual(n0, 0)
        self.assertEqual(n3, 3)

    def test_odd_and_nosound(self):
        out = tempfile.mkdtemp()
        build_one(FFMPEG, out, {"name": "odd.mp4", "kind": "rate", "fps": "25", "seconds": 0.4, "width": 161, "height": 91})
        build_one(FFMPEG, out, {"name": "silent.mp4", "kind": "nosound", "fps": "30", "seconds": 0.4, "width": 160, "height": 90})
        with open(os.path.join(out, "silent.mp4.d", "expected.json"), encoding="utf-8") as fh:
            exp = json.load(fh)
        self.assertEqual(exp.get("audio_streams"), 0)

    def test_hostile_count(self):
        with open(os.path.join(ROOT, "hostile.json"), encoding="utf-8") as fh:
            rows = json.load(fh)
        self.assertEqual(len(rows), 100)


if __name__ == "__main__":
    unittest.main()
