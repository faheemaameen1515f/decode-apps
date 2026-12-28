"""Hard-case tests for expression cases."""

from __future__ import annotations

import json
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import Engine, ExprError


def scene(**kwargs):
    base = {
        "time": 0.5,
        "value": 3,
        "keys": [{"t": 0, "v": 0}, {"t": 1, "v": 10}, {"t": 2, "v": 0}],
        "comp": {"width": 1920, "height": 1080, "fps": 24},
        "layer": {"position": [100, 50], "index": 1, "name": "Layer 1"},
        "source": {"width": 200, "height": 80, "left": 0, "top": 0},
        "text": "Hello",
        "wiggle_seed": 7,
    }
    base.update(kwargs)
    return base


class TestEngine(unittest.TestCase):
    def test_linear(self):
        self.assertAlmostEqual(Engine(scene(time=0.5)).eval("linear(time, 0, 1, 0, 10)"), 5, places=9)

    def test_clamp(self):
        self.assertEqual(Engine(scene(value=-2)).eval("clamp(value, 0, 1)"), 0)
        self.assertEqual(Engine(scene(value=4)).eval("clamp(value, 0, 1)"), 1)

    def test_ease_ends(self):
        self.assertAlmostEqual(Engine(scene()).eval("ease(0, 0, 1, 0, 10)"), 0, places=9)
        self.assertAlmostEqual(Engine(scene()).eval("ease(1, 0, 1, 0, 10)"), 10, places=9)

    def test_loop_cycle(self):
        v = Engine(scene(time=2.5)).eval('loopOut("cycle")')
        self.assertAlmostEqual(v, 5, places=9)

    def test_value_at_time(self):
        self.assertAlmostEqual(Engine(scene()).eval("valueAtTime(1)"), 10, places=9)

    def test_seed_repeat(self):
        a = Engine(scene()).eval("seedRandom(1, true); random()")
        b = Engine(scene()).eval("seedRandom(1, true); random()")
        self.assertEqual(a, b)

    def test_wiggle_repeat_and_range(self):
        a = Engine(scene(time=0.3, value=0)).eval("wiggle(2, 10)")
        b = Engine(scene(time=0.3, value=0)).eval("wiggle(2, 10)")
        self.assertEqual(a, b)
        self.assertLessEqual(abs(a), 10)

    def test_to_from_comp(self):
        p = Engine(scene()).eval("thisLayer.toComp([1, 2])")
        self.assertEqual(p, [101, 52])
        q = Engine(scene()).eval("thisLayer.fromComp([101, 52])")
        self.assertEqual(q, [1, 2])

    def test_source_rect(self):
        r = Engine(scene()).eval("thisLayer.sourceRectAtTime(time)")
        self.assertEqual(r["width"], 200)

    def test_key_nearest(self):
        self.assertEqual(Engine(scene()).eval("key(1).time"), 0)
        self.assertEqual(Engine(scene(time=0.9)).eval("nearestKey(time).time"), 1)

    def test_text_and_array(self):
        self.assertEqual(Engine(scene()).eval("text.sourceText.length"), 5)
        self.assertEqual(Engine(scene()).eval("[1, 2] + [3, 4]"), [4, 6])

    def test_loop_offset_array(self):
        sc = scene(time=2.5, keys=[{"t": 0, "v": [0, 0]}, {"t": 1, "v": [10, 4]}, {"t": 2, "v": [0, 0]}])
        # span 2, at 2.5 local time is 0.5, n = 1, delta = [0,0] - wait last-first is [0,0]
        sc = scene(time=2.5, keys=[{"t": 0, "v": [0, 0]}, {"t": 2, "v": [10, 4]}])
        got = Engine(sc).eval('loopOut("offset")')
        # at 2.5, n=1, local=0.5, value_at 0.5 = [2.5, 1], plus delta [10,4] -> [12.5, 5]
        self.assertAlmostEqual(got[0], 12.5, places=9)
        self.assertAlmostEqual(got[1], 5.0, places=9)

    def test_layer_index(self):
        self.assertEqual(Engine(scene()).eval("thisLayer.index"), 1)

    def test_unknown(self):
        with self.assertRaises(ExprError) as ctx:
            Engine(scene()).eval("notAName")
        self.assertEqual(ctx.exception.kind, "NameError")

    def test_eight_hundred(self):
        path = os.path.join(ROOT, "cases.json")
        with open(path, encoding="utf-8") as fh:
            cases = json.load(fh)
        self.assertEqual(len(cases), 800)
        for i, case in enumerate(cases):
            self.assertIn("expression", case)
            self.assertIn("scene", case)
            self.assertIn("source", case)
            self.assertIn("certainty", case)
            try:
                got = Engine(case["scene"]).eval(case["expression"])
                err = None
            except ExprError as exc:
                got = None
                err = exc.kind
            if "expected_error" in case:
                self.assertEqual(err, case["expected_error"], msg="case %s" % i)
            else:
                self.assertIsNone(err, msg="case %s %s" % (i, err))
                exp = case["expected"]
                if isinstance(exp, float) or isinstance(exp, int):
                    self.assertAlmostEqual(got, exp, places=9)
                else:
                    self.assertEqual(got, exp)


if __name__ == "__main__":
    unittest.main()
