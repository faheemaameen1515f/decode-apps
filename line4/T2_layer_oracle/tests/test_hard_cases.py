"""Hard-case tests for the T2 layer oracle. Expected values are computed by hand."""

from __future__ import annotations

import json
import math
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from blur import motion_blur_times
from interp import eval_keys, eval_spatial, roving_times
from layer import (
    adjustment_targets,
    layer_world_matrix,
    map_point,
    nested_point,
    track_matte_factor,
)
from timeops import source_time


class TestTransform(unittest.TestCase):
    def test_identity(self):
        layer = {"anchor": [0, 0], "position": [0, 0], "scale": [1, 1], "rotation": 0}
        x, y = map_point(layer, [3, 4], {})
        self.assertAlmostEqual(x, 3, places=12)
        self.assertAlmostEqual(y, 4, places=12)

    def test_anchor_position_scale(self):
        layer = {"anchor": [10, 0], "position": [100, 50], "scale": [2, 2], "rotation": 0}
        x, y = map_point(layer, [10, 0], {})
        self.assertAlmostEqual(x, 100, places=12)
        self.assertAlmostEqual(y, 50, places=12)
        x, y = map_point(layer, [11, 0], {})
        self.assertAlmostEqual(x, 102, places=12)

    def test_rotate_90(self):
        layer = {"anchor": [0, 0], "position": [0, 0], "scale": [1, 1], "rotation": 90}
        x, y = map_point(layer, [1, 0], {})
        self.assertAlmostEqual(x, 0, places=12)
        self.assertAlmostEqual(y, -1, places=12)

    def test_scale_zero(self):
        layer = {"anchor": [5, 5], "position": [20, 30], "scale": [0, 0], "rotation": 0}
        x, y = map_point(layer, [99, -4], {})
        self.assertAlmostEqual(x, 20, places=12)
        self.assertAlmostEqual(y, 30, places=12)

    def test_negative_scale(self):
        layer = {"anchor": [0, 0], "position": [0, 0], "scale": [-1, 1], "rotation": 0}
        x, y = map_point(layer, [4, 2], {})
        self.assertAlmostEqual(x, -4, places=12)
        self.assertAlmostEqual(y, 2, places=12)

    def test_parent_chain_20(self):
        layers = {}
        for i in range(20):
            layers["L%s" % i] = {
                "anchor": [0, 0],
                "position": [1, 0],
                "scale": [1, 1],
                "rotation": 0,
                "parent": None if i == 0 else "L%s" % (i - 1),
            }
        x, y = map_point(layers["L19"], [0, 0], layers)
        self.assertAlmostEqual(x, 20, places=9)
        self.assertAlmostEqual(y, 0, places=9)

    def test_3d_identity(self):
        from layer import map_point3
        layer = {
            "anchor": [0, 0, 0], "position": [0, 0, 0], "scale": [1, 1, 1],
            "rotation": [0, 0, 0], "orientation": [0, 0, 0],
        }
        x, y, z = map_point3(layer, [3, 4, 5], {})
        self.assertAlmostEqual(x, 3, places=12)
        self.assertAlmostEqual(y, 4, places=12)
        self.assertAlmostEqual(z, 5, places=12)

    def test_3d_rotate_z_90(self):
        from layer import map_point3
        layer = {
            "anchor": [0, 0, 0], "position": [0, 0, 0], "scale": [1, 1, 1],
            "rotation": [0, 0, 90], "orientation": [0, 0, 0],
        }
        x, y, z = map_point3(layer, [1, 0, 0], {})
        self.assertAlmostEqual(x, 0, places=12)
        self.assertAlmostEqual(y, -1, places=12)
        self.assertAlmostEqual(z, 0, places=12)

    def test_3d_position_and_parent(self):
        from layer import map_point3
        layers = {
            "P": {"id": "P", "anchor": [0, 0, 0], "position": [10, 0, 2], "scale": [1, 1, 1],
                  "rotation": [0, 0, 0], "orientation": [0, 0, 0], "parent": None},
            "C": {"id": "C", "anchor": [0, 0, 0], "position": [1, 0, 3], "scale": [1, 1, 1],
                  "rotation": [0, 0, 0], "orientation": [0, 0, 0], "parent": "P"},
        }
        x, y, z = map_point3(layers["C"], [0, 0, 0], layers)
        self.assertAlmostEqual(x, 11, places=12)
        self.assertAlmostEqual(y, 0, places=12)
        self.assertAlmostEqual(z, 5, places=12)

    def test_parent_scale_zero(self):
        layers = {
            "P": {"anchor": [0, 0], "position": [8, 9], "scale": [0, 0], "rotation": 0, "parent": None},
            "C": {"anchor": [0, 0], "position": [3, 4], "scale": [1, 1], "rotation": 0, "parent": "P"},
        }
        x, y = map_point(layers["C"], [1, 1], layers)
        self.assertAlmostEqual(x, 8, places=12)
        self.assertAlmostEqual(y, 9, places=12)


class TestKeys(unittest.TestCase):
    def test_linear_mid(self):
        keys = [
            {"t": 0, "v": 0, "interp": "linear"},
            {"t": 2, "v": 10, "interp": "linear"},
        ]
        self.assertAlmostEqual(eval_keys(keys, 1), 5, places=12)

    def test_hold(self):
        keys = [
            {"t": 0, "v": 3, "interp": "hold"},
            {"t": 2, "v": 9, "interp": "linear"},
        ]
        self.assertAlmostEqual(eval_keys(keys, 1.9), 3, places=12)
        self.assertAlmostEqual(eval_keys(keys, 2), 9, places=12)

    def test_ends_hold(self):
        keys = [{"t": 1, "v": 4, "interp": "linear"}, {"t": 3, "v": 8, "interp": "linear"}]
        self.assertAlmostEqual(eval_keys(keys, 0), 4, places=12)
        self.assertAlmostEqual(eval_keys(keys, 9), 8, places=12)

    def test_bezier_influence_speed(self):
        keys = [
            {"t": 0, "v": 0, "interp": "bezier", "out_speed": 0, "out_influence": 50},
            {"t": 1, "v": 10, "interp": "bezier", "in_speed": 0, "in_influence": 50},
        ]
        mid = eval_keys(keys, 0.5)
        self.assertGreater(mid, 0)
        self.assertLess(mid, 10)
        # ease in-out with zero end speeds stays near the middle at t=0.5
        self.assertAlmostEqual(mid, 5, places=6)

    def test_auto_and_continuous(self):
        keys = [
            {"t": 0, "v": 0, "interp": "auto"},
            {"t": 1, "v": 10, "interp": "auto"},
            {"t": 2, "v": 0, "interp": "auto"},
        ]
        v = eval_keys(keys, 1)
        self.assertAlmostEqual(v, 10, places=12)
        keys2 = [
            {"t": 0, "v": 0, "interp": "continuous"},
            {"t": 1, "v": 5, "interp": "continuous"},
            {"t": 2, "v": 10, "interp": "continuous"},
        ]
        self.assertAlmostEqual(eval_keys(keys2, 1), 5, places=12)

    def test_spatial_not_chord(self):
        keys = [
            {"t": 0, "v": [0, 0], "interp": "linear", "spatial": "bezier",
             "out_tangent": [0, 10], "in_tangent": [0, 0]},
            {"t": 1, "v": [10, 0], "interp": "linear", "spatial": "bezier",
             "in_tangent": [0, 10], "out_tangent": [0, 0]},
        ]
        x, y = eval_spatial(keys, 0.5)
        self.assertGreater(y, 1.0)

    def test_spatial_arc_length_mid(self):
        keys = [
            {"t": 0, "v": [0, 0], "interp": "linear", "spatial": "linear"},
            {"t": 2, "v": [10, 0], "interp": "linear", "spatial": "linear"},
        ]
        x, y = eval_spatial(keys, 1)
        self.assertAlmostEqual(x, 5, places=9)
        self.assertAlmostEqual(y, 0, places=9)

    def test_roving(self):
        keys = [
            {"t": 0, "v": [0, 0], "roving": False},
            {"t": 0.1, "v": [5, 0], "roving": True},
            {"t": 2, "v": [10, 0], "roving": False},
        ]
        times = roving_times(keys)
        self.assertAlmostEqual(times[0], 0, places=12)
        self.assertAlmostEqual(times[2], 2, places=12)
        self.assertAlmostEqual(times[1], 1, places=9)


class TestTimeNestMatteBlur(unittest.TestCase):
    def test_time_stretch(self):
        layer = {"start": 0, "in_point": 0, "stretch": 200, "time_remap": None}
        self.assertAlmostEqual(source_time(layer, 2), 1, places=12)

    def test_time_remap(self):
        layer = {
            "start": 0,
            "in_point": 0,
            "stretch": 100,
            "time_remap": [
                {"t": 0, "v": 5, "interp": "linear"},
                {"t": 2, "v": 7, "interp": "linear"},
            ],
        }
        self.assertAlmostEqual(source_time(layer, 1), 6, places=12)

    def test_nested_no_collapse(self):
        nested = {
            "width": 100,
            "height": 100,
            "layers": {
                "C": {"anchor": [0, 0], "position": [10, 0], "scale": [1, 1], "rotation": 0, "parent": None}
            },
        }
        pre = {"anchor": [0, 0], "position": [5, 0], "scale": [1, 1], "rotation": 0, "parent": None, "collapse": False}
        x, y = nested_point(nested, "C", [0, 0], pre, {})
        self.assertAlmostEqual(x, 15, places=12)
        self.assertAlmostEqual(y, 0, places=12)

    def test_nested_collapse(self):
        nested = {
            "width": 100,
            "height": 100,
            "layers": {
                "C": {"anchor": [0, 0], "position": [10, 0], "scale": [2, 2], "rotation": 0, "parent": None}
            },
        }
        pre = {"anchor": [0, 0], "position": [0, 0], "scale": [3, 3], "rotation": 0, "parent": None, "collapse": True}
        x, y = nested_point(nested, "C", [1, 0], pre, {})
        # child scale 2 then precomp scale 3: (1*2+10)*3 = 36
        self.assertAlmostEqual(x, 36, places=12)

    def test_layer_order(self):
        layers = [
            {"id": "top", "index": 0},
            {"id": "bottom", "index": 1},
        ]
        order = sorted(layers, key=lambda L: -L["index"])
        self.assertEqual([L["id"] for L in order], ["bottom", "top"])

    def test_track_mattes(self):
        self.assertAlmostEqual(track_matte_factor("alpha", [0.2, 0.2, 0.2, 0.4]), 0.4, places=12)
        self.assertAlmostEqual(track_matte_factor("alpha_inv", [0.2, 0.2, 0.2, 0.4]), 0.6, places=12)
        luma = 0.2126 * 1 + 0.7152 * 0 + 0.0722 * 0
        self.assertAlmostEqual(track_matte_factor("luma", [1, 0, 0, 1]), luma, places=12)
        self.assertAlmostEqual(track_matte_factor("luma_inv", [1, 0, 0, 1]), 1 - luma, places=12)

    def test_adjustment(self):
        layers = [
            {"id": "A", "adjustment": True, "index": 0, "enabled": True},
            {"id": "B", "adjustment": False, "index": 1, "enabled": True},
            {"id": "C", "adjustment": False, "index": 2, "enabled": True},
        ]
        self.assertEqual(adjustment_targets(layers, "A"), ["B", "C"])

    def test_motion_blur_times(self):
        times = motion_blur_times(t=1.0, fps=10, shutter_angle=180, shutter_phase=-90, samples=3)
        # frame = 0.1, phase -90 -> open at 1.0 - 0.025 = 0.975, length 0.05, close 1.025
        self.assertEqual(len(times), 3)
        self.assertAlmostEqual(times[0], 0.975, places=12)
        self.assertAlmostEqual(times[1], 1.0, places=12)
        self.assertAlmostEqual(times[2], 1.025, places=12)

    def test_five_hundred_cases(self):
        path = os.path.join(ROOT, "cases.json")
        self.assertTrue(os.path.isfile(path))
        with open(path, "r", encoding="utf-8") as fh:
            cases = json.load(fh)
        self.assertEqual(len(cases), 500)
        from evaluate import evaluate_case
        for i, case in enumerate(cases):
            got = evaluate_case(case)
            exp = case["expected"]
            self.assertEqual(case["certainty"] in ("exact", "undefined"), True)
            if case["certainty"] == "undefined":
                self.assertEqual(got, "UNDEFINED")
                continue
            if isinstance(exp, list):
                self.assertEqual(len(got), len(exp))
                for a, b in zip(got, exp):
                    if isinstance(b, str):
                        self.assertEqual(a, b)
                    else:
                        self.assertLessEqual(abs(a - b), 1e-9, msg="case %s %s" % (i, case["why"]))
            elif isinstance(exp, str):
                self.assertEqual(got, exp)
            else:
                self.assertLessEqual(abs(got - exp), 1e-9, msg="case %s %s" % (i, case["why"]))


if __name__ == "__main__":
    unittest.main()
