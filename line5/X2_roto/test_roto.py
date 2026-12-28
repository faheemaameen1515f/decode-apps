"""Tests for stroke-based video roto. Run: python test_roto.py"""
import sys
import time
import traceback

import cv2
import numpy as np

import roto


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


def iou(a, b, thr=0.5):
    aa = a >= thr
    bb = b >= thr
    inter = np.logical_and(aa, bb).sum()
    union = np.logical_or(aa, bb).sum()
    return float(inter) / float(max(union, 1))


def make_frame(h, w, cx, cy, r, fg=(40, 180, 70), bg=(30, 40, 160), strand=True):
    img = np.zeros((h, w, 3), np.uint8)
    img[:, :] = bg
    # textured background
    yy, xx = np.mgrid[0:h, 0:w]
    img[:, :, 0] = np.clip(bg[0] + ((xx * 3 + yy * 5) % 17) - 8, 0, 255)
    img[:, :, 1] = np.clip(bg[1] + ((xx * 7 + yy * 2) % 13) - 6, 0, 255)
    cv2.circle(img, (int(cx), int(cy)), int(r), fg, -1, lineType=cv2.LINE_AA)
    truth = np.zeros((h, w), np.float32)
    cv2.circle(truth, (int(cx), int(cy)), int(r), 1.0, -1, lineType=cv2.LINE_AA)
    if strand:
        cv2.line(img, (int(cx), int(cy - r)), (int(cx + 8), int(cy - r - 18)), fg, 2, lineType=cv2.LINE_AA)
        cv2.line(truth, (int(cx), int(cy - r)), (int(cx + 8), int(cy - r - 18)), 1.0, 2, lineType=cv2.LINE_AA)
    return img, truth


def strokes_for(cx, cy, r):
    return [
        {"label": "fg", "points": [(cx, cy), (cx - 4, cy + 3)], "radius": 5},
        {"label": "bg", "points": [(4, 4), (8, 8)], "radius": 6},
        {"label": "bg", "points": [(cx + r + 16, cy)], "radius": 5},
    ]


def test_empty_and_tiny():
    empty = np.zeros((12, 12, 3), np.uint8)
    a = roto.seed_matte(empty, [])
    check(a.shape == (12, 12) and a.min() >= 0 and a.max() <= 1, "empty frame gives a valid matte")
    one = np.array([[[10, 20, 30]]], np.uint8)
    a1 = roto.seed_matte(one, [{"label": "fg", "points": [(0, 0)], "radius": 1}])
    check(a1.shape == (1, 1), "one pixel matte shape")


def test_input_unchanged_and_deterministic():
    img, _ = make_frame(64, 80, 40, 32, 14)
    strokes = strokes_for(40, 32, 14)
    before = img.copy()
    a = roto.seed_matte(img, strokes)
    b = roto.seed_matte(img, strokes)
    check(np.array_equal(img, before), "seed_matte does not change the frame")
    check(np.array_equal(a, b), "same strokes give the same matte")


def test_seed_overlap():
    img, truth = make_frame(96, 120, 60, 50, 22)
    alpha = roto.seed_matte(img, strokes_for(60, 50, 22))
    score = iou(alpha, truth)
    mae = float(np.mean(np.abs(alpha - truth)))
    print("seed IoU", round(score, 3), "MAE", round(mae, 3))
    check(score > 0.75, "seed matte overlaps the truth (IoU %.3f)" % score)
    check(mae < 0.18, "seed matte MAE %.3f" % mae)
    # soft edge exists
    check(np.any((alpha > 0.05) & (alpha < 0.95)), "seed matte has a soft edge")


def test_close_colours_and_hole():
    img, truth = make_frame(80, 80, 40, 40, 18, fg=(70, 80, 90), bg=(60, 70, 85), strand=False)
    cv2.circle(img, (40, 40), 7, (60, 70, 85), -1)
    cv2.circle(truth, (40, 40), 7, 0.0, -1)
    strokes = [
        {"label": "fg", "points": [(40, 28)], "radius": 3},
        {"label": "bg", "points": [(40, 40), (4, 4)], "radius": 3},
    ]
    alpha = roto.seed_matte(img, strokes)
    score = iou(alpha, truth)
    print("close colour IoU", round(score, 3))
    check(score > 0.45, "close colours still separate with a hole seed (IoU %.3f)" % score)
    check(alpha[40, 40] < 0.6, "hole centre stays nearer background")


def test_sequence_flow_and_correction():
    frames = []
    truths = []
    for i in range(5):
        img, truth = make_frame(72, 96, 30 + i * 6, 36, 14)
        frames.append(img)
        truths.append(truth)
    seeds = {0: strokes_for(30, 36, 14)}
    mattes = roto.roto_sequence(frames, seeds)
    check(len(mattes) == 5, "one matte per frame")
    scores = [iou(mattes[i], truths[i]) for i in range(5)]
    print("sequence IoU", [round(s, 3) for s in scores])
    check(scores[0] > 0.7, "first frame IoU %.3f" % scores[0])
    check(scores[-1] > 0.45, "carried matte still overlaps last frame (IoU %.3f)" % scores[-1])

    # Drifted carry plus a correction stroke on the last frame.
    bad = roto.roto_sequence(frames, {0: [{"label": "fg", "points": [(30, 36)], "radius": 3}]})
    corr = {4: strokes_for(30 + 4 * 6, 36, 14)}
    fixed = roto.roto_sequence(frames, {0: [{"label": "fg", "points": [(30, 36)], "radius": 3}]}, corrections=corr)
    check(iou(fixed[4], truths[4]) >= iou(bad[4], truths[4]) - 0.02,
          "correction strokes do not make the last frame worse")


def test_flicker_still_object():
    frames = []
    for _ in range(4):
        img, _ = make_frame(64, 64, 32, 32, 14, strand=False)
        frames.append(img)
    mattes = roto.roto_sequence(frames, {0: strokes_for(32, 32, 14)})
    d = float(np.mean(np.abs(mattes[1] - mattes[2])))
    check(d < 0.04, "still object matte does not flicker (mean delta %.4f)" % d)


def test_colour_clean_and_float():
    img, truth = make_frame(64, 80, 40, 32, 14)
    alpha = roto.seed_matte(img, strokes_for(40, 32, 14))
    clean = roto.clean_edge_color(img, alpha)
    check(clean.shape == img.shape, "clean colour keeps shape")
    f = img.astype(np.float32) / 255.0
    a = roto.seed_matte(f, strokes_for(40, 32, 14))
    check(a.dtype == np.float32 and a.shape == (64, 80), "float frame works")


def test_speed():
    img, _ = make_frame(540, 960, 480, 270, 120)
    strokes = strokes_for(480, 270, 120)
    roto.seed_matte(img, strokes)
    t0 = time.perf_counter()
    roto.seed_matte(img, strokes)
    seed_ms = (time.perf_counter() - t0) * 1000.0
    frames = [img, img.copy()]
    t0 = time.perf_counter()
    roto.roto_sequence(frames, {0: strokes})
    seq_ms = (time.perf_counter() - t0) * 1000.0
    print("seed 960x540 ms", round(seed_ms, 1), "two-frame seq ms", round(seq_ms, 1))
    check(seed_ms < 400.0, "seed matte under 400 ms at 960x540 (got %.1f)" % seed_ms)
    return seed_ms, seq_ms


def test_hard_synthetic_report():
    frames = []
    truths = []
    for i in range(6):
        img, truth = make_frame(90, 140, 40 + i * 8, 48, 16, fg=(50, 90, 70), bg=(40, 70, 90), strand=True)
        frames.append(img)
        truths.append(truth)
    mattes = roto.roto_sequence(frames, {0: strokes_for(40, 48, 16)})
    scores = [iou(mattes[i], truths[i]) for i in range(6)]
    mean_iou = float(np.mean(scores))
    print("HARD_SYNTH_IOU", [round(s, 3) for s in scores], "MEAN", round(mean_iou, 3))
    check(mean_iou > 0.40, "hard synthetic mean IoU %.3f" % mean_iou)
    return mean_iou, scores


def main():
    tests = [
        test_empty_and_tiny,
        test_input_unchanged_and_deterministic,
        test_seed_overlap,
        test_close_colours_and_hole,
        test_sequence_flow_and_correction,
        test_flicker_still_object,
        test_colour_clean_and_float,
        test_speed,
        test_hard_synthetic_report,
    ]
    extra = {}
    for fn in tests:
        try:
            r = fn()
            if r is not None:
                extra[fn.__name__] = r
        except Exception:
            FAILS.append(fn.__name__ + " raised")
            print("FAIL:", fn.__name__, "raised")
            traceback.print_exc()
    print("%d failed" % len(FAILS))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
