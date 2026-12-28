"""Tests for video object removal. Run: python test_fill.py"""
import sys
import time
import traceback

import cv2
import numpy as np

import fill_remove as fr


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


def textured(h, w, shift=0):
    img = np.zeros((h, w, 3), np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    img[:, :, 0] = ((xx + shift) * 5 + yy * 2) % 180 + 30
    img[:, :, 1] = ((xx + shift) * 3 + yy * 7) % 160 + 40
    img[:, :, 2] = ((xx + shift) * 2 + yy * 4) % 150 + 50
    return img


def test_empty_mask_and_tiny():
    img = textured(16, 20)
    mask = np.zeros((16, 20), np.uint8)
    out = fr.remove_object([img], [mask])[0]
    check(np.array_equal(out, img), "empty mask copies the frame")
    one = np.array([[[1, 2, 3]]], np.uint8)
    m = np.array([[1]], np.uint8)
    o = fr.remove_object([one], [m])[0]
    check(o.shape == one.shape, "one pixel frame works")


def test_input_unchanged_and_deterministic():
    frames = []
    masks = []
    for i in range(4):
        bg = textured(48, 64, shift=i)
        img = bg.copy()
        mask = np.zeros((48, 64), np.uint8)
        x = 10 + i * 6
        cv2.rectangle(img, (x, 16), (x + 12, 32), (0, 0, 255), -1)
        cv2.rectangle(mask, (x, 16), (x + 12, 32), 1, -1)
        frames.append(img)
        masks.append(mask)
    before = [f.copy() for f in frames]
    a = fr.remove_object(frames, masks)
    b = fr.remove_object(frames, masks)
    check(all(np.array_equal(frames[i], before[i]) for i in range(4)), "inputs are not changed")
    check(all(np.array_equal(a[i], b[i]) for i in range(4)), "same input gives same output")


def test_uncovered_background():
    # Object slides right and reveals the true background.
    frames = []
    masks = []
    truths = []
    for i in range(6):
        bg = textured(60, 90)
        img = bg.copy()
        mask = np.zeros((60, 90), np.uint8)
        x = 8 + i * 10
        cv2.rectangle(img, (x, 20), (x + 16, 40), (10, 10, 240), -1)
        cv2.rectangle(mask, (x, 20), (x + 16, 40), 1, -1)
        frames.append(img)
        masks.append(mask)
        truths.append(bg)
    outs = fr.remove_object(frames, masks)
    # First frame hole should be filled from later frames.
    hole = masks[0] > 0
    err = float(np.mean(np.abs(outs[0][hole].astype(np.float32) - truths[0][hole].astype(np.float32))))
    print("uncovered hole MAE", round(err, 2))
    check(err < 18.0, "hole filled from later frames (MAE %.2f)" % err)
    # Outside the mask the picture stays.
    keep = masks[0] == 0
    check(np.mean(np.abs(outs[0][keep].astype(np.int16) - frames[0][keep].astype(np.int16))) < 1.0,
          "unmasked pixels stay put")


def test_camera_pan():
    frames = []
    masks = []
    truths = []
    for i in range(5):
        bg = textured(50, 80, shift=i * 3)
        img = bg.copy()
        mask = np.zeros((50, 80), np.uint8)
        cv2.rectangle(img, (30, 16), (46, 34), (0, 255, 255), -1)
        cv2.rectangle(mask, (30, 16), (46, 34), 1, -1)
        frames.append(img)
        masks.append(mask)
        truths.append(bg)
    outs = fr.remove_object(frames, masks)
    hole = masks[2] > 0
    err = float(np.mean(np.abs(outs[2][hole].astype(np.float32) - truths[2][hole].astype(np.float32))))
    print("pan hole MAE", round(err, 2))
    check(err < 28.0, "panned background is recovered (MAE %.2f)" % err)


def test_never_seen_patch_fill():
    bg = textured(40, 40)
    img = bg.copy()
    mask = np.zeros((40, 40), np.uint8)
    cv2.rectangle(img, (12, 12), (28, 28), (255, 0, 0), -1)
    cv2.rectangle(mask, (12, 12), (28, 28), 1, -1)
    out = fr.remove_object([img], [mask])[0]
    hole = mask > 0
    # Should not stay blue.
    check(float(out[hole][:, 0].mean()) < 200, "never-seen hole is not left as the object colour")
    check(out.shape == img.shape, "patch fill keeps shape")


def test_temporal_stable():
    frames = []
    masks = []
    for i in range(4):
        bg = textured(40, 50)
        img = bg.copy()
        mask = np.zeros((40, 50), np.uint8)
        cv2.rectangle(img, (16, 12), (30, 28), (0, 0, 255), -1)
        cv2.rectangle(mask, (16, 12), (30, 28), 1, -1)
        frames.append(img)
        masks.append(mask)
    outs = fr.remove_object(frames, masks)
    d = float(np.mean(np.abs(outs[1].astype(np.float32) - outs[2].astype(np.float32))))
    check(d < 4.0, "still scene fill does not flicker (mean delta %.3f)" % d)


def test_float_and_border():
    img = textured(24, 24).astype(np.float32) / 255.0
    mask = np.zeros((24, 24), np.float32)
    mask[:, :4] = 1.0
    out = fr.remove_object([img], [mask])[0]
    check(out.dtype == np.float32 and out.shape == img.shape, "float frame and border mask work")


def test_speed():
    frames = []
    masks = []
    for i in range(3):
        bg = textured(540, 960, shift=i)
        img = bg.copy()
        mask = np.zeros((540, 960), np.uint8)
        cv2.rectangle(img, (400, 200), (520, 320), (0, 0, 255), -1)
        cv2.rectangle(mask, (400, 200), (520, 320), 1, -1)
        frames.append(img)
        masks.append(mask)
    t0 = time.perf_counter()
    fr.remove_object(frames, masks)
    ms = (time.perf_counter() - t0) * 1000.0
    print("remove 3 frames 960x540 ms", round(ms, 1))
    check(ms < 8000.0, "three 960x540 frames finish under 8 s (got %.1f)" % ms)
    return ms


def main():
    tests = [
        test_empty_mask_and_tiny,
        test_input_unchanged_and_deterministic,
        test_uncovered_background,
        test_camera_pan,
        test_never_seen_patch_fill,
        test_temporal_stable,
        test_float_and_border,
        test_speed,
    ]
    for fn in tests:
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
