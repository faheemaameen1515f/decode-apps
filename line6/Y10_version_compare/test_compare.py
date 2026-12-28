"""Hard-case tests for Y10 version compare. Standard library only."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import compare  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _words(items):
    out = []
    for w, a, b in items:
        out.append({"w": w, "a": a, "b": b, "line": 0, "conf": 0.9})
    return out


def _tone(sr, seconds, f=180.0, amp=0.2):
    n = int(sr * seconds)
    out = [0.0] * n
    for i in range(n):
        out[i] = amp * math.sin(2.0 * math.pi * f * i / sr)
    return out


def _frame(val, h=8, w=8):
    return [[[val, val, val] for _ in range(w)] for _ in range(h)]


def _kinds(result):
    return [c["kind"] for c in result["changes"]]


def _text(result):
    return " | ".join(c["text"] for c in result["changes"])


def test_added_removed_moved_changed():
    old = {
        "words": _words([("aaj", 0.0, 0.2), ("hum", 0.2, 0.4), ("baat", 0.4, 0.7)]),
        "sr": 16000,
    }
    new = {
        "words": _words([("aaj", 0.0, 0.2), ("hum", 0.5, 0.7), ("baatein", 0.7, 1.0), ("karenge", 1.0, 1.4)]),
        "sr": 16000,
    }
    r = compare.compare(old, new)
    kinds = set(_kinds(r))
    if "moved" not in kinds:
        _fail("moved word missed: %s" % r["changes"])
    if "changed" not in kinds and "removed" not in kinds:
        _fail("changed/removed word missed: %s" % r["changes"])
    if "added" not in kinds:
        _fail("added word missed: %s" % r["changes"])
    for c in r["changes"]:
        if "text" not in c or "why" not in c or "score" not in c:
            _fail("change missing text/why/score: %s" % c)
        if not c["text"]:
            _fail("empty human sentence")


def test_loudness_and_colour():
    sr = 16000
    old = {"words": _words([("haan", 0.0, 0.3)]), "audio": _tone(sr, 0.4, amp=0.1), "sr": sr, "colour": {"r": 1.0, "g": 1.0, "b": 1.0}}
    new = {"words": _words([("haan", 0.0, 0.3)]), "audio": _tone(sr, 0.4, amp=0.3), "sr": sr, "colour": {"r": 1.2, "g": 1.0, "b": 0.8}}
    r = compare.compare(old, new)
    kinds = set(_kinds(r))
    if "loudness" not in kinds:
        _fail("loudness change missed: %s" % r["changes"])
    if "colour" not in kinds:
        _fail("colour change missed: %s" % r["changes"])


def test_sound_and_picture_match():
    sr = 16000
    base = _tone(sr, 0.5, f=200.0, amp=0.2)
    late = [0.0] * int(0.1 * sr) + base
    old = {"words": [], "audio": base, "sr": sr, "frames": [_frame(40), _frame(80)]}
    new = {"words": [], "audio": late, "sr": sr, "frames": [_frame(40), _frame(200)]}
    r = compare.compare(old, new)
    if r.get("sound_offset_s") is None:
        _fail("sound offset missing")
    if abs(r["sound_offset_s"] - 0.1) > 0.02:
        _fail("sound offset wrong: %s" % r["sound_offset_s"])
    kinds = set(_kinds(r))
    if "picture" not in kinds:
        _fail("picture change missed: %s" % r["changes"])


def test_picture_layout_change():
    left = [[[200, 200, 200] for _ in range(4)] + [[20, 20, 20] for _ in range(4)] for _ in range(6)]
    right = [[[20, 20, 20] for _ in range(4)] + [[200, 200, 200] for _ in range(4)] for _ in range(6)]
    old = {"words": [], "sr": 16000, "frames": [left]}
    new = {"words": [], "sr": 16000, "frames": [right]}
    r = compare.compare(old, new)
    if "picture" not in _kinds(r):
        _fail("left/right swap with same mean missed: %s" % r["changes"])


def test_identical_is_quiet():
    cut = {
        "words": _words([("aaj", 0.0, 0.2), ("hum", 0.2, 0.4)]),
        "sr": 16000,
        "colour": {"r": 1.0, "g": 1.0, "b": 1.0},
    }
    r = compare.compare(cut, cut)
    bad = [c for c in r["changes"] if c["kind"] != "same"]
    if bad:
        _fail("identical cuts reported changes: %s" % bad)


def test_edges_and_determinism():
    r = compare.compare({}, {})
    if any(c["kind"] not in ("same",) for c in r["changes"]):
        _fail("empty cuts invented changes: %s" % r["changes"])
    old = {"words": _words([("haan", 0.0, 0.2)]), "sr": 16000}
    new = {"words": _words([("haan", 0.0, 0.2), ("ji", 0.2, 0.4)]), "sr": 16000}
    a = compare.compare(old, new)
    b = compare.compare(old, new)
    if a["changes"] != b["changes"]:
        _fail("not deterministic")
    wcopy = [dict(old["words"][0])]
    compare.compare(old, new)
    if old["words"] != wcopy:
        _fail("words mutated")


def test_precision_recall():
    old = {"words": _words([("dar", 0.0, 0.2), ("lagta", 0.2, 0.5)]), "sr": 16000}
    new = {"words": _words([("dar", 0.0, 0.2), ("lagta", 0.2, 0.5), ("hai", 0.5, 0.7)]), "sr": 16000}
    r = compare.compare(old, new)
    tp = 1 if any(c["kind"] == "added" and "hai" in c["text"] for c in r["changes"]) else 0
    fp = 1 if any(c["kind"] == "removed" for c in r["changes"]) else 0
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = float(tp)
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("precision/recall low: %s" % r["changes"])


def _run():
    tests = [
        test_added_removed_moved_changed,
        test_loudness_and_colour,
        test_sound_and_picture_match,
        test_picture_layout_change,
        test_identical_is_quiet,
        test_edges_and_determinism,
        test_precision_recall,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as exc:
            failed += 1
            print("FAIL", fn.__name__, ":", exc)
    if failed:
        print("%s failed" % failed)
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(_run())
