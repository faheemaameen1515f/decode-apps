"""Hard-case tests for the picture oracle. Standard library only."""

from __future__ import annotations

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from blend import MODES, blend, premultiply, unpremultiply
from color import apply_lut3d, identity_lut, linear_to_srgb, rgb_to_yuv_709, srgb_to_linear, yuv_to_rgb_709
from compare import compare
from pictures import (
    checker_2,
    close_picture,
    close_value,
    const_rgb,
    finite_picture,
    gamma_picture,
    half_shift,
    halo_picture,
    pattern_16,
    pixel,
    range_picture,
    reverse_channels,
    rgb_pixel,
    roll_x,
    solid_rgba,
)
from sample import gaussian_blur, scale_area


class TestBlendAndColor(unittest.TestCase):
    def test_mode_count(self):
        self.assertEqual(len(MODES), 38)

    def test_multiply_screen(self):
        a = solid_rgba(2, 2, [0.5, 0.5, 0.5, 1])
        b = solid_rgba(2, 2, [0.5, 0.5, 0.5, 1])
        m = blend(a, b, "multiply")
        s = blend(a, b, "screen")
        self.assertTrue(close_value(pixel(m, 0, 0)[0], 0.25))
        self.assertTrue(close_value(pixel(s, 0, 0)[0], 0.75))

    def test_normal_alpha(self):
        bg = solid_rgba(1, 1, [0, 0, 1, 1])
        fg0 = solid_rgba(1, 1, [1, 0, 0, 0])
        fg1 = solid_rgba(1, 1, [1, 0, 0, 1])
        self.assertTrue(close_value(pixel(blend(bg, fg0, "normal"), 0, 0)[2], 1))
        self.assertTrue(close_value(pixel(blend(bg, fg1, "normal"), 0, 0)[0], 1))

    def test_premul_edge(self):
        img = solid_rgba(1, 1, [1, 0, 0, 0.5])
        p = premultiply(img)
        self.assertTrue(close_value(pixel(p, 0, 0)[0], 0.5))
        u = unpremultiply(p)
        self.assertTrue(close_value(pixel(u, 0, 0)[0], 1.0))

    def test_all_modes_finite(self):
        a = solid_rgba(3, 3, [0.2, 0.4, 0.6, 1])
        b = solid_rgba(3, 3, [0.7, 0.3, 0.1, 0.8])
        for mode in MODES:
            out = blend(a, b, mode, seed=1)
            self.assertEqual(tuple(out.shape), tuple(a.shape))
            self.assertTrue(finite_picture(out), mode)

    def test_area_scale(self):
        out = scale_area(checker_2(), 1, 1)
        self.assertTrue(close_value(float(out[0, 0, 0]), 0.5))

    def test_blur_constant(self):
        img = const_rgb(6, 6, 0.3)
        out = gaussian_blur(img, 1.2)
        self.assertTrue(close_picture(out, 0.3))

    def test_identity_lut(self):
        rgb = rgb_pixel(0.2, 0.4, 0.6)
        out = apply_lut3d(rgb, identity_lut(5))
        self.assertTrue(close_picture(out, rgb))

    def test_srgb_ends(self):
        self.assertTrue(close_value(float(srgb_to_linear(0)), 0, 1e-12))
        self.assertTrue(close_value(float(srgb_to_linear(1)), 1, 1e-12))
        self.assertLess(float(srgb_to_linear(0.5)), 0.5)
        self.assertTrue(close_value(float(linear_to_srgb(srgb_to_linear(0.3))), 0.3))

    def test_yuv_roundtrip(self):
        rgb = rgb_pixel(0.25, 0.25, 0.25)
        back = yuv_to_rgb_709(rgb_to_yuv_709(rgb))
        self.assertTrue(close_picture(back, rgb, 1e-6))


class TestComparer(unittest.TestCase):
    def test_shift(self):
        a = pattern_16()
        b = roll_x(a, 2)
        r = compare(a, b)
        self.assertIn("shift", r["why"])

    def test_half_pixel(self):
        a = pattern_16()
        b = half_shift(a)
        r = compare(a, b)
        self.assertIn("half pixel", r["why"])

    def test_gamma(self):
        a = pattern_16()
        b = gamma_picture(a)
        r = compare(a, b)
        self.assertIn("gamma", r["why"])

    def test_range(self):
        a = pattern_16()
        b = range_picture(a)
        r = compare(a, b)
        self.assertIn("range", r["why"])

    def test_colour_matrix(self):
        a = pattern_16()
        b = reverse_channels(a)
        r = compare(a, b)
        self.assertIn("colour matrix", r["why"])

    def test_edge_halo(self):
        a = pattern_16()
        b = halo_picture(a)
        r = compare(a, b)
        self.assertIn("edge halo", r["why"])

    def test_same(self):
        a = pattern_16()
        r = compare(a, a.copy())
        self.assertEqual(r["why"], ["same"])

    def test_hostile_count(self):
        with open(os.path.join(ROOT, "hostile.json"), encoding="utf-8") as fh:
            rows = json.load(fh)
        self.assertEqual(len(rows), 100)


if __name__ == "__main__":
    unittest.main()
