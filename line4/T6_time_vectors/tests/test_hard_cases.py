"""Hard-case tests for time vectors."""

from __future__ import annotations

import json
import os
import sys
import unittest
from fractions import Fraction

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from timecode import (
    feet_frames,
    format_srt_time,
    frame_to_sample,
    frame_to_tc,
    mixed_rate_frame,
    parse_ass_time,
    parse_srt,
    parse_srt_time,
    parse_vtt_time,
    tc_to_frame,
)


class TestTime(unittest.TestCase):
    def test_df_skip(self):
        self.assertEqual(frame_to_tc(1799, "29.97df"), "00:00:59;29")
        self.assertEqual(frame_to_tc(1800, "29.97df"), "00:01:00;02")
        self.assertEqual(tc_to_frame("00:01:00;02", "29.97df"), 1800)

    def test_df_ten_minute(self):
        # 10 minutes of drop-frame: 17982 frames
        self.assertEqual(frame_to_tc(17982, "29.97df"), "00:10:00;00")
        self.assertEqual(tc_to_frame("00:10:00;00", "29.97df"), 17982)

    def test_ndf(self):
        self.assertEqual(frame_to_tc(1800, "29.97nd"), "00:01:00:00")

    def test_wrap(self):
        # 24 fps, one day of frames
        day = 24 * 3600 * 24
        self.assertEqual(frame_to_tc(day, "24"), "00:00:00:00")

    def test_feet(self):
        self.assertEqual(feet_frames(0), (0, 0))
        self.assertEqual(feet_frames(16), (1, 0))
        self.assertEqual(feet_frames(17), (1, 1))

    def test_sample(self):
        self.assertEqual(frame_to_sample(1, "24", 48000), 2000)

    def test_mixed(self):
        # frame 24 at 24 fps is 1 second -> frame 30 at 30 fps
        self.assertEqual(mixed_rate_frame(24, "24", "30"), 30)

    def test_srt_vtt_ass(self):
        self.assertEqual(parse_srt_time("00:00:01,500"), Fraction(3, 2))
        self.assertEqual(format_srt_time(Fraction(3, 2)), "00:00:01,500")
        self.assertEqual(parse_vtt_time("00:00:01.500"), Fraction(3, 2))
        self.assertEqual(parse_ass_time("0:00:01.50"), Fraction(3, 2))
        cues = parse_srt("1\n00:00:00,000 --> 00:00:01,000\nHi\n")
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0]["text"], "Hi")

    def test_3000(self):
        path = os.path.join(ROOT, "vectors.json")
        with open(path, encoding="utf-8") as fh:
            rows = json.load(fh)
        self.assertEqual(len(rows), 3000)
        for row in rows:
            self.assertIn("kind", row)
            self.assertIn("expected", row)
            if row["kind"] == "frame_to_tc":
                tc = frame_to_tc(row["in"]["frame"], row["in"]["rate"])
                self.assertEqual(tc, row["expected"]["tc"])
                self.assertEqual(tc_to_frame(tc, row["in"]["rate"]), row["expected"]["back"])


if __name__ == "__main__":
    unittest.main()
