"""Tests for maps and charts. Run: python test_maps_charts.py"""
import sys
import traceback

import numpy as np

import maps_charts as M


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


DATA = [
    {"label": "North", "value": 4},
    {"label": "South", "value": 7},
    {"label": "East", "value": 3},
    {"label": "West", "value": 5},
]


def test_types_and_aspect():
    kinds = ["bar", "line", "pie", "counter", "timeline", "comparison", "diagram", "route", "handwriting"]
    shapes = [{"label": "A", "points": [(0.2, 0.3), (0.4, 0.3), (0.3, 0.5)], "color": (0.8, 0.3, 0.3)}]
    path = [(0.1, 0.2), (0.4, 0.5), (0.8, 0.3)]
    pic = np.zeros((40, 60, 3), np.float32)
    pic[:, :] = (0.2, 0.3, 0.4)
    before = pic.copy()
    for aspect, wh in (("16:9", (960, 540)), ("9:16", (540, 960))):
        for kind in kinds:
            spec = {
                "type": kind,
                "aspect": aspect,
                "title": "Demo",
                "data": DATA,
                "value": 42,
                "left": {"label": "Old", "value": 3},
                "right": {"label": "New", "value": 8},
                "shapes": shapes,
                "path": path,
                "background": pic if kind == "route" else None,
            }
            img = M.render(spec, 1.0)
            check(img.shape == (wh[1], wh[0], 4) and img.dtype == np.float32, "%s %s shape" % (kind, aspect))
            check(np.isfinite(img).all(), "%s %s finite" % (kind, aspect))
            check(float(img[:, :, :3].std()) > 0.01, "%s %s draws something" % (kind, aspect))
    check(np.array_equal(pic, before), "route background is not changed")


def test_animation_and_text():
    spec = {"type": "bar", "aspect": "16:9", "title": "Sales", "data": DATA}
    a = M.render(spec, 0.0)
    b = M.render(spec, 1.0)
    c = M.render(spec, 1.0)
    check(float(np.mean(np.abs(a - b))) > 0.001, "bar animation changes from start to end")
    check(np.array_equal(b, c), "same time gives the same picture")

    long_title = "A very long title that must still fit inside the frame without leaving the picture " * 4
    img = M.render({"type": "counter", "title": long_title, "value": 9, "aspect": "9:16"}, 1.0)
    check(img.shape == (960, 540, 4) and np.isfinite(img).all(), "long title still renders")

    path = [(0.05, 0.5), (0.5, 0.2), (0.95, 0.6)]
    early = M.render({"type": "handwriting", "path": path}, 0.2)
    late = M.render({"type": "handwriting", "path": path}, 1.0)
    check(float(late[:, :, 0].sum()) > float(early[:, :, 0].sum()), "handwriting reveal grows")


def test_bad_values():
    img = M.render({"type": "pie", "data": [0, 0, float("nan")], "width": 64, "height": 36}, 0.5)
    check(np.isfinite(img).all(), "zero pie and NaN stay finite")
    img2 = M.render({"type": "bar", "data": [-3, 2, -1], "width": 80, "height": 40}, 1.0)
    check(np.isfinite(img2).all(), "negative bars stay finite")
    img3 = M.render({"type": "line", "data": [], "width": 1, "height": 1}, 1.0)
    check(img3.shape == (1, 1, 4) and np.isfinite(img3).all(), "empty one-pixel chart stays finite")
    img4 = M.render({"type": "diagram", "shapes": []}, 1.0)
    check(np.isfinite(img4).all(), "empty diagram stays finite")


def main():
    for fn in (test_types_and_aspect, test_animation_and_text, test_bad_values):
        try:
            fn()
        except Exception:
            FAILS.append(fn.__name__ + " raised")
            print("FAIL:", fn.__name__, "raised")
            traceback.print_exc()
    print("%d failed" % len(FAILS))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
