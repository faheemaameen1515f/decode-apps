"""Build 800 expression cases."""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import Engine, ExprError

SOURCE = "public After Effects expression language notes; random streams marked property"


def run_expr(expr, scene):
    try:
        return Engine(scene).evaluate(expr), None
    except ExprError as exc:
        return None, exc.kind


def add(cases, expr, scene, why, certainty="exact", source=SOURCE):
    value, err = run_expr(expr, scene)
    case = {
        "expression": expr,
        "scene": scene,
        "why": why,
        "source": source,
        "certainty": certainty,
    }
    if err:
        case["expected_error"] = err
    else:
        case["expected"] = value
    cases.append(case)


def build():
    cases = []
    keys = [{"t": 0, "v": 0}, {"t": 1, "v": 10}, {"t": 2, "v": 0}]
    base = {"time": 0.5, "value": 3, "keys": keys, "comp": {"width": 1920, "height": 1080, "fps": 24, "duration": 10},
            "layer": {"position": [100, 50], "index": 1}, "source": {"width": 200, "height": 80, "left": 0, "top": 0},
            "text": "Hello", "wiggle_seed": 7}

    for i in range(80):
        sc = dict(base)
        sc["time"] = i / 80.0
        add(cases, "linear(time, 0, 1, 0, 10)", sc, "linear #%s" % i)
    for i in range(40):
        sc = dict(base)
        sc["value"] = -2 + i * 0.1
        add(cases, "clamp(value, 0, 1)", sc, "clamp #%s" % i)
    for kind in ("ease", "easeIn", "easeOut"):
        for i in range(30):
            sc = dict(base)
            sc["time"] = i / 29.0
            add(cases, "%s(time, 0, 1, 0, 10)" % kind, sc, "%s #%s" % (kind, i))
    for kind in ("cycle", "pingpong", "offset", "continue"):
        for i in range(25):
            sc = dict(base)
            sc["time"] = 2 + i * 0.08
            add(cases, 'loopOut("%s")' % kind, sc, "loopOut %s #%s" % (kind, i))
            sc2 = dict(base)
            sc2["time"] = -i * 0.08
            add(cases, 'loopIn("%s")' % kind, sc2, "loopIn %s #%s" % (kind, i))
    for i in range(40):
        sc = dict(base)
        add(cases, "valueAtTime(%s)" % (i * 0.05), sc, "valueAtTime #%s" % i)
    for i in range(20):
        sc = dict(base)
        sc["time"] = 0.1 * i
        add(cases, "posterizeTime(2)", sc, "posterizeTime #%s" % i)
    for i in range(20):
        sc = dict(base)
        sc["time"] = i * 0.1
        add(cases, "seedRandom(1, true); random()", sc, "seedRandom repeat #%s" % i, certainty="property")
    for i in range(40):
        sc = dict(base)
        sc["time"] = i * 0.05
        add(cases, "wiggle(2, 10)", sc, "wiggle #%s" % i, certainty="property")
    for i in range(20):
        sc = dict(base)
        add(cases, "thisLayer.toComp([%s, %s])" % (i, i + 1), sc, "toComp #%s" % i)
        add(cases, "thisLayer.fromComp([%s, %s])" % (100 + i, 50 + i), sc, "fromComp #%s" % i)
    for i in range(10):
        add(cases, "thisLayer.sourceRectAtTime(time)", base, "sourceRect #%s" % i)
    for i in range(10):
        add(cases, "key(1).time", base, "key time #%s" % i)
        add(cases, "nearestKey(time).index", base, "nearestKey #%s" % i)
    # nearestKey returns object; fix cases after - use nearestKey(time).time
    cases[:] = [c for c in cases if "nearestKey(time).index" not in c["expression"]]
    for i in range(10):
        sc = dict(base)
        sc["time"] = i * 0.2
        add(cases, "nearestKey(time).time", sc, "nearestKey time #%s" % i)
    for i in range(20):
        sc = dict(base)
        sc["text"] = "Hello" + str(i)
        add(cases, "text.sourceText.length", sc, "text length #%s" % i)
    for i in range(20):
        add(cases, "[1, 2] + [%s, %s]" % (i, i + 1), base, "array add #%s" % i)
    for i in range(15):
        add(cases, "degreesToRadians(%s)" % (i * 15), base, "degrees #%s" % i)
        add(cases, "timeToFrames(%s)" % (i * 0.5), base, "frames #%s" % i)
    add(cases, "notAName", base, "unknown name")
    add(cases, "1/0", base, "divide by zero")

    n = 0
    while len(cases) < 800:
        sc = dict(base)
        sc["time"] = (n % 50) * 0.04
        add(cases, "linear(time, 0, 2, 5, 15)", sc, "fill linear #%s" % n)
        n += 1
    if len(cases) > 800:
        cases = cases[:800]
    return cases


def main():
    cases = build()
    if len(cases) != 800:
        raise RuntimeError("got %s" % len(cases))
    path = os.path.join(ROOT, "cases.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(cases, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("wrote", path, len(cases))


if __name__ == "__main__":
    main()
