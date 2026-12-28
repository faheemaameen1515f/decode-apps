"""Build 500 fixed compositor cases."""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from evaluate import evaluate_case


def add(cases, kind, args, why, certainty="exact"):
    case = {"kind": kind, "args": args, "why": why, "certainty": certainty}
    got = evaluate_case(case)
    case["expected"] = got
    cases.append(case)


def build():
    cases = []
    # transforms
    for i in range(40):
        layer = {
            "anchor": [i % 5, (i * 2) % 5],
            "position": [10 + i, 20 - i],
            "scale": [1 + (i % 3) * 0.5, 1 - (i % 2) * 0.25],
            "rotation": (i * 15) % 360,
        }
        add(cases, "map_point", {"layer": layer, "point": [i % 7, (i * 3) % 7], "layers": {}}, "transform #%s" % i)

    add(cases, "map_point", {
        "layer": {"anchor": [0, 0], "position": [3, 4], "scale": [0, 0], "rotation": 25},
        "point": [9, 9], "layers": {},
    }, "scale 0")
    add(cases, "map_point", {
        "layer": {"anchor": [0, 0], "position": [0, 0], "scale": [-2, 3], "rotation": 0},
        "point": [4, 5], "layers": {},
    }, "negative scale")

    layers = {}
    for i in range(20):
        layers["L%s" % i] = {
            "id": "L%s" % i,
            "anchor": [0, 0],
            "position": [1, 0.5],
            "scale": [1, 1],
            "rotation": 0,
            "parent": None if i == 0 else "L%s" % (i - 1),
        }
    add(cases, "map_point", {"layer": layers["L19"], "point": [0, 0], "layers": layers}, "parent chain 20")

    # keyframes
    for i in range(40):
        keys = [
            {"t": 0, "v": 0, "interp": "linear"},
            {"t": 2, "v": 8 + i * 0.1, "interp": "linear"},
        ]
        add(cases, "eval_keys", {"keys": keys, "t": (i % 20) * 0.1}, "linear #%s" % i)
    for i in range(20):
        keys = [
            {"t": 0, "v": 1, "interp": "hold"},
            {"t": 1, "v": 4, "interp": "hold"},
            {"t": 2, "v": 9, "interp": "linear"},
        ]
        add(cases, "eval_keys", {"keys": keys, "t": i * 0.1}, "hold #%s" % i)
    for i in range(30):
        keys = [
            {"t": 0, "v": 0, "interp": "bezier", "out_speed": 0, "out_influence": 20 + i},
            {"t": 1, "v": 10, "interp": "bezier", "in_speed": 0, "in_influence": 20 + (i % 10)},
        ]
        add(cases, "eval_keys", {"keys": keys, "t": 0.05 * i}, "bezier #%s" % i)
    for i in range(20):
        keys = [
            {"t": 0, "v": 0, "interp": "auto"},
            {"t": 1, "v": 6, "interp": "auto"},
            {"t": 2, "v": 1, "interp": "auto"},
        ]
        add(cases, "eval_keys", {"keys": keys, "t": i * 0.1}, "auto #%s" % i)
    for i in range(20):
        keys = [
            {"t": 0, "v": 0, "interp": "continuous"},
            {"t": 1, "v": 4, "interp": "continuous"},
            {"t": 3, "v": 8, "interp": "continuous"},
        ]
        add(cases, "eval_keys", {"keys": keys, "t": i * 0.15}, "continuous #%s" % i)

    for i in range(30):
        keys = [
            {"t": 0, "v": [0, 0], "interp": "linear", "spatial": "bezier", "out_tangent": [0, 8], "in_tangent": [0, 0]},
            {"t": 1, "v": [10, 0], "interp": "linear", "spatial": "bezier", "in_tangent": [0, 8], "out_tangent": [0, 0]},
        ]
        add(cases, "eval_spatial", {"keys": keys, "t": i / 29.0}, "spatial bezier #%s" % i)

    for i in range(10):
        keys = [
            {"t": 0, "v": [0, 0], "roving": False},
            {"t": 0.2, "v": [3, 0], "roving": True},
            {"t": 0.3, "v": [7, 0], "roving": True},
            {"t": 2, "v": [10, 0], "roving": False},
        ]
        add(cases, "roving_times", {"keys": keys}, "roving #%s" % i)

    for i in range(20):
        layer = {"start": 0, "in_point": 0, "stretch": 50 + i * 10, "time_remap": None}
        add(cases, "source_time", {"layer": layer, "t": 1.5}, "stretch #%s" % i)
    for i in range(15):
        layer = {
            "start": 0, "in_point": 0, "stretch": 100,
            "time_remap": [{"t": 0, "v": 0, "interp": "linear"}, {"t": 2, "v": 4, "interp": "linear"}],
        }
        add(cases, "source_time", {"layer": layer, "t": i * 0.1}, "remap #%s" % i)

    nested = {
        "width": 100, "height": 100,
        "layers": {"C": {"id": "C", "anchor": [0, 0], "position": [4, 2], "scale": [1.5, 1.5], "rotation": 0, "parent": None}},
    }
    for i in range(15):
        pre = {"anchor": [0, 0], "position": [i, 0], "scale": [1, 1], "rotation": 10 * i, "parent": None, "collapse": False}
        add(cases, "nested_point", {"nested": nested, "child_id": "C", "point": [1, 1], "precomp": pre, "parents": {}}, "nest no collapse #%s" % i)
        pre2 = dict(pre)
        pre2["collapse"] = True
        add(cases, "nested_point", {"nested": nested, "child_id": "C", "point": [1, 1], "precomp": pre2, "parents": {}}, "nest collapse #%s" % i)

    for i in range(10):
        add(cases, "matte", {"mode": "alpha", "rgba": [0.1, 0.2, 0.3, i / 10.0]}, "matte alpha #%s" % i)
        add(cases, "matte", {"mode": "luma", "rgba": [i / 10.0, 0.2, 0.3, 1]}, "matte luma #%s" % i)
        add(cases, "matte", {"mode": "alpha_inv", "rgba": [0, 0, 0, i / 10.0]}, "matte alpha inv #%s" % i)
        add(cases, "matte", {"mode": "luma_inv", "rgba": [i / 10.0, 0, 0, 1]}, "matte luma inv #%s" % i)

    layers_adj = [
        {"id": "A", "adjustment": True, "index": 0, "enabled": True},
        {"id": "B", "adjustment": False, "index": 1, "enabled": True},
        {"id": "C", "adjustment": False, "index": 2, "enabled": False},
        {"id": "D", "adjustment": False, "index": 3, "enabled": True},
    ]
    for i in range(10):
        add(cases, "adjustment", {"layers": layers_adj, "id": "A"}, "adjustment #%s" % i)
        add(cases, "draw_order", {"layers": layers_adj}, "draw order #%s" % i)

    for i in range(20):
        add(cases, "blur_times", {
            "t": 1.0 + i * 0.01, "fps": 24, "shutter_angle": 180, "shutter_phase": -90, "samples": 4,
        }, "blur #%s" % i)

    add(cases, "source_time", {"layer": {"start": 0, "in_point": 0, "stretch": 0, "time_remap": None}, "t": 1}, "stretch 0", certainty="undefined")

    n = 0
    while len(cases) < 500:
        layer = {
            "anchor": [0, 0],
            "position": [n, n * 0.5],
            "scale": [1, 1],
            "rotation": n % 360,
        }
        add(cases, "map_point", {"layer": layer, "point": [1, 0], "layers": {}}, "fill rotate #%s" % n)
        n += 1

    if len(cases) > 500:
        cases = cases[:500]
    if len(cases) != 500:
        raise RuntimeError("got %s cases" % len(cases))
    return cases


def main():
    cases = build()
    path = os.path.join(ROOT, "cases.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(cases, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("wrote", path, len(cases))


if __name__ == "__main__":
    main()
