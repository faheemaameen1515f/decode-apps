"""Hard-case tests for Y9 thumbnail lab. Standard library only."""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import thumbs  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _frame(w, h, rgb, face=None, face_rgb=(196, 142, 110), noise=0):
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            pix = list(rgb)
            if face:
                fx, fy, fw, fh = face
                if fx <= x < fx + fw and fy <= y < fy + fh:
                    pix = list(face_rgb)
            if noise and ((x * 13 + y * 7) % 5 == 0):
                pix = [min(255, c + noise) for c in pix]
            row.append(pix)
        rows.append(row)
    return rows


def _blurry(w, h):
    # Soft gradient, low edge energy.
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            v = 80 + (x * 20) // max(1, w)
            row.append([v, v, v])
        rows.append(row)
    return rows


def test_best_frame_prefers_sharp_face():
    sharp = _frame(64, 36, (30, 30, 40), face=(22, 6, 18, 22), noise=18)
    dark = _frame(64, 36, (8, 8, 10), face=(22, 6, 18, 22))
    blur = _blurry(64, 36)
    faces = [
        [{"x": 22, "y": 6, "w": 18, "h": 22}],
        [{"x": 22, "y": 6, "w": 18, "h": 22}],
        [],
    ]
    r = thumbs.lab([blur, dark, sharp], faces, text="DAR KYUN")
    best = r["best_frames"]
    if not best:
        _fail("no best frames")
    if best[0]["index"] != 2:
        _fail("sharp face not ranked first: %s" % best)
    if "why" not in best[0] or "score" not in best[0]:
        _fail("best frame missing why/score")


def test_twelve_layouts_and_text_off_face():
    frame = _frame(80, 45, (24, 28, 40), face=(8, 6, 20, 28))
    faces = [[{"x": 8, "y": 6, "w": 20, "h": 28}]]
    r = thumbs.lab([frame], faces, text="KYUN DAR")
    layouts = r["layouts"]
    if len(layouts) != 12:
        _fail("need 12 layouts, got %s" % len(layouts))
    names = [L["name"] for L in layouts]
    if len(set(names)) != 12:
        _fail("layout names not unique")
    face = faces[0][0]
    for L in layouts:
        tp = L["text"]
        # Text box must not sit fully on the face.
        overlap_w = min(tp["x"] + tp["w"], face["x"] + face["w"]) - max(tp["x"], face["x"])
        overlap_h = min(tp["y"] + tp["h"], face["y"] + face["h"]) - max(tp["y"], face["y"])
        if overlap_w > 0 and overlap_h > 0:
            area = overlap_w * overlap_h
            if area > 0.35 * tp["w"] * tp["h"]:
                _fail("layout %s covers the face: %s" % (L["name"], L))
        if "why" not in L or "score" not in L:
            _fail("layout missing why/score")


def test_contrast_and_small_size():
    dark = _frame(80, 45, (12, 12, 14))
    light = _frame(80, 45, (230, 230, 232))
    bad = thumbs.check_text(dark, {"x": 4, "y": 4, "w": 40, "h": 12}, colour=(20, 20, 20), text="HI")
    good = thumbs.check_text(dark, {"x": 4, "y": 4, "w": 40, "h": 12}, colour=(250, 250, 250), text="HI")
    if bad["contrast_ok"]:
        _fail("dark on dark passed contrast")
    if not good["contrast_ok"]:
        _fail("light on dark failed contrast: %s" % good)
    tiny = thumbs.check_text(light, {"x": 2, "y": 2, "w": 10, "h": 3}, colour=(10, 10, 10), text="LONG TITLE HERE")
    if tiny["small_ok"]:
        _fail("tiny text passed small-size check: %s" % tiny)
    big = thumbs.check_text(light, {"x": 4, "y": 4, "w": 60, "h": 16}, colour=(10, 10, 10), text="DAR")
    if not big["small_ok"]:
        _fail("readable text failed small-size check: %s" % big)


def test_time_label_warning():
    frame = _frame(80, 45, (40, 40, 50), face=(60, 30, 16, 12))
    faces = [[{"x": 60, "y": 30, "w": 16, "h": 12}]]
    r = thumbs.lab([frame], faces, text="OK")
    warns = r["warnings"]
    if not any(w["kind"] == "time_label" for w in warns):
        _fail("time label cover missed: %s" % warns)
    # Face on the left should not warn for the time label.
    frame2 = _frame(80, 45, (40, 40, 50), face=(6, 6, 16, 20))
    faces2 = [[{"x": 6, "y": 6, "w": 16, "h": 20}]]
    r2 = thumbs.lab([frame2], faces2, text="OK")
    face_warn = [w for w in r2["warnings"] if w["kind"] == "time_label" and "face" in w["why"]]
    if face_warn:
        _fail("left face warned for time label: %s" % face_warn)


def test_cutout_proposal():
    frame = _frame(80, 45, (30, 30, 36), face=(20, 8, 18, 24))
    faces = [[{"x": 20, "y": 8, "w": 18, "h": 24}]]
    r = thumbs.lab([frame], faces, text="BAAT")
    if not r["cutouts"]:
        _fail("no cut-out proposal")
    c = r["cutouts"][0]
    if c["w"] <= 0 or c["h"] <= 0:
        _fail("bad cut-out: %s" % c)
    if "why" not in c or "score" not in c:
        _fail("cut-out missing why/score")


def test_edges_and_determinism():
    r = thumbs.lab([], [], text="")
    if r["best_frames"] or r["layouts"]:
        _fail("empty input invented work")
    frame = _frame(32, 18, (50, 50, 60), face=(8, 3, 10, 12))
    faces = [[{"x": 8, "y": 3, "w": 10, "h": 12}]]
    a = thumbs.lab([frame], faces, text="HAAN")
    b = thumbs.lab([frame], faces, text="HAAN")
    if a["best_frames"] != b["best_frames"] or a["layouts"] != b["layouts"]:
        _fail("not deterministic")
    before = [row[:] for row in frame]
    thumbs.lab([frame], faces, text="HAAN")
    if frame != before:
        _fail("frame mutated")


def test_precision_recall():
    sharp = _frame(48, 27, (40, 40, 50), face=(16, 4, 14, 18), noise=20)
    blur = _blurry(48, 27)
    r = thumbs.lab([blur, sharp], [[], [{"x": 16, "y": 4, "w": 14, "h": 18}]], text="DAR")
    tp = 1 if r["best_frames"] and r["best_frames"][0]["index"] == 1 else 0
    fp = 0 if tp else 1
    prec = tp / float(tp + fp)
    rec = float(tp)
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("best frame precision/recall low")


def _run():
    tests = [
        test_best_frame_prefers_sharp_face,
        test_twelve_layouts_and_text_off_face,
        test_contrast_and_small_size,
        test_time_label_warning,
        test_cutout_proposal,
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
