"""Hard-case tests for the picture oracle."""

from __future__ import annotations

import os
import sys
import unittest

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from blend import MODES, blend, premultiply, unpremultiply
from color import apply_lut3d, identity_lut, linear_to_srgb, rgb_to_yuv_709, srgb_to_linear, yuv_to_rgb_709
from compare import compare
from sample import gaussian_blur, scale_area


def solid(h, w, rgba):
    img = np.zeros((h, w, 4), dtype=np.float64)
    img[...] = rgba
    return img


class TestBlendAndColor(unittest.TestCase):
    def test_mode_count(self):
        self.assertEqual(len(MODES), 38)

    def test_multiply_screen(self):
        a = solid(2, 2, [0.5, 0.5, 0.5, 1])
        b = solid(2, 2, [0.5, 0.5, 0.5, 1])
        m = blend(a, b, "multiply")
        s = blend(a, b, "screen")
        self.assertAlmostEqual(m[0, 0, 0], 0.25, places=9)
        self.assertAlmostEqual(s[0, 0, 0], 0.75, places=9)

    def test_normal_alpha(self):
        bg = solid(1, 1, [0, 0, 1, 1])
        fg0 = solid(1, 1, [1, 0, 0, 0])
        fg1 = solid(1, 1, [1, 0, 0, 1])
        self.assertAlmostEqual(blend(bg, fg0, "normal")[0, 0, 2], 1, places=9)
        self.assertAlmostEqual(blend(bg, fg1, "normal")[0, 0, 0], 1, places=9)

    def test_premul_edge(self):
        img = solid(1, 1, [1, 0, 0, 0.5])
        p = premultiply(img)
        self.assertAlmostEqual(p[0, 0, 0], 0.5, places=9)
        u = unpremultiply(p)
        self.assertAlmostEqual(u[0, 0, 0], 1.0, places=9)

    def test_all_modes_finite(self):
        a = solid(3, 3, [0.2, 0.4, 0.6, 1])
        b = solid(3, 3, [0.7, 0.3, 0.1, 0.8])
        for mode in MODES:
            out = blend(a, b, mode, seed=1)
            self.assertEqual(out.shape, a.shape)
            self.assertTrue(np.isfinite(out).all(), mode)

    def test_area_scale(self):
        img = np.zeros((2, 2, 1), dtype=np.float64)
        img[0, 0] = 0
        img[0, 1] = 1
        img[1, 0] = 1
        img[1, 1] = 0
        out = scale_area(img, 1, 1)
        self.assertAlmostEqual(out[0, 0, 0], 0.5, places=9)

    def test_blur_constant(self):
        img = np.ones((6, 6, 3), dtype=np.float64) * 0.3
        out = gaussian_blur(img, 1.2)
        self.assertTrue(np.allclose(out, 0.3, atol=1e-9))

    def test_identity_lut(self):
        rgb = np.array([[[0.2, 0.4, 0.6]]], dtype=np.float64)
        out = apply_lut3d(rgb, identity_lut(5))
        self.assertTrue(np.allclose(out, rgb, atol=1e-9))

    def test_srgb_ends(self):
        self.assertAlmostEqual(float(srgb_to_linear(0)), 0, places=12)
        self.assertAlmostEqual(float(srgb_to_linear(1)), 1, places=12)
        self.assertLess(float(srgb_to_linear(0.5)), 0.5)
        self.assertAlmostEqual(float(linear_to_srgb(srgb_to_linear(0.3))), 0.3, places=9)

    def test_yuv_roundtrip(self):
        rgb = np.array([[[0.25, 0.25, 0.25]]], dtype=np.float64)
        back = yuv_to_rgb_709(rgb_to_yuv_709(rgb))
        self.assertTrue(np.allclose(back, rgb, atol=1e-6))


class TestComparer(unittest.TestCase):
    def _pattern(self):
        img = np.zeros((16, 16, 3), dtype=np.float64)
        img[4:12, 4:12] = [0.8, 0.2, 0.1]
        img[0, :] = 0.1
        return img

    def test_shift(self):
        a = self._pattern()
        b = np.roll(a, 2, axis=1)
        r = compare(a, b)
        self.assertIn("shift", r["why"])

    def test_half_pixel(self):
        a = self._pattern()
        b = 0.5 * (a + np.roll(a, 1, axis=1))
        r = compare(a, b)
        self.assertIn("half pixel", r["why"])

    def test_gamma(self):
        a = self._pattern()
        b = np.clip(a, 0, 1) ** 2.2
        r = compare(a, b)
        self.assertIn("gamma", r["why"])

    def test_range(self):
        a = self._pattern()
        b = a * (219 / 255) + 16 / 255
        r = compare(a, b)
        self.assertIn("range", r["why"])

    def test_colour_matrix(self):
        a = self._pattern()
        b = a[..., ::-1]
        r = compare(a, b)
        self.assertIn("colour matrix", r["why"])

    def test_edge_halo(self):
        a = self._pattern()
        b = a.copy()
        b[3, 4:12] = 1.0
        b[12, 4:12] = 1.0
        r = compare(a, b)
        self.assertIn("edge halo", r["why"])

    def test_same(self):
        a = self._pattern()
        r = compare(a, a.copy())
        self.assertEqual(r["why"], ["same"])


if __name__ == "__main__":
    unittest.main()
