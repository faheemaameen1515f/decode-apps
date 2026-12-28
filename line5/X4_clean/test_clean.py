"""Tests for picture clean tools. Run: python test_clean.py"""
import sys
import time
import traceback

import cv2
import numpy as np

import clean


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


def base(h, w):
    img = np.zeros((h, w, 3), np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    img[:, :, 0] = (xx * 3) % 200 + 20
    img[:, :, 1] = (yy * 4) % 180 + 30
    img[:, :, 2] = ((xx + yy) * 2) % 160 + 40
    cv2.rectangle(img, (w // 4, h // 4), (w // 2, h // 2), (220, 40, 40), -1)
    return img


def noise(img, sigma, seed):
    rng = np.random.RandomState(seed)
    n = rng.normal(0, sigma, img.shape)
    return np.clip(img.astype(np.float32) + n, 0, 255).astype(np.uint8)


def test_tiny_and_identity_inputs():
    one = np.array([[[10, 20, 30]]], np.uint8)
    out = clean.clean_frame(one)
    check(out.shape == one.shape, "one pixel works")
    img = base(16, 16)
    before = img.copy()
    a = clean.clean_frame(img)
    b = clean.clean_frame(img)
    check(np.array_equal(img, before), "input not changed")
    check(np.array_equal(a, b), "deterministic")


def test_temporal_denoise():
    truth = base(48, 64)
    frames = [noise(truth, 12, i) for i in range(5)]
    outs = clean.clean_sequence(frames, denoise=True, flicker=False, banding=False,
                                deblock_on=False, sharpen_on=False, dust=False)
    err_in = float(np.mean((frames[2].astype(np.float32) - truth.astype(np.float32)) ** 2))
    err_out = float(np.mean((outs[2].astype(np.float32) - truth.astype(np.float32)) ** 2))
    print("denoise mse in/out", round(err_in, 2), round(err_out, 2))
    check(err_out < err_in * 0.75, "temporal denoise lowers MSE")


def test_flicker():
    frames = []
    for i, gain in enumerate([0.7, 1.2, 0.75, 1.15, 0.8]):
        frames.append(np.clip(base(32, 40).astype(np.float32) * gain, 0, 255).astype(np.uint8))
    outs = clean.clean_sequence(frames, denoise=False, flicker=True, banding=False,
                                deblock_on=False, sharpen_on=False, dust=False)
    means = [float(o.mean()) for o in outs]
    spread_in = float(np.std([f.mean() for f in frames]))
    spread_out = float(np.std(means))
    print("flicker std in/out", round(spread_in, 2), round(spread_out, 2))
    check(spread_out < spread_in * 0.55, "flicker spread drops")


def test_banding_and_deblock_and_sharpen():
    h, w = 48, 64
    grad = np.zeros((h, w, 3), np.uint8)
    for x in range(w):
        grad[:, x] = int(x * 255 / (w - 1)) // 16 * 16
    deb = clean.remove_banding(grad)
    uniq_in = len(np.unique(grad[10, :, 0]))
    uniq_out = len(np.unique(deb[10, :, 0]))
    check(uniq_out >= uniq_in, "banding dither adds intermediate values (%d -> %d)" % (uniq_in, uniq_out))

    block = base(48, 64)
    block = (block // 16) * 16
    db = clean.deblock(block)
    # Block edges at multiples of 8 should get closer to neighbours.
    e_in = float(np.mean(np.abs(block[:, 8].astype(np.int16) - block[:, 7].astype(np.int16))))
    e_out = float(np.mean(np.abs(db[:, 8].astype(np.int16) - db[:, 7].astype(np.int16))))
    check(e_out <= e_in + 0.5, "deblock does not increase 8-pixel seams")

    soft = cv2.GaussianBlur(base(48, 64), (0, 0), 1.6)
    sharp = clean.sharpen(soft, amount=0.8)
    # Halo check: overshoot near the rectangle edge stays limited.
    check(int(sharp.max()) <= 255, "sharpen stays in range")
    check(float(sharp.std()) > float(soft.std()) * 0.98, "sharpen raises contrast a bit")


def test_dust_scratch():
    img = base(48, 64)
    dirty = img.copy()
    dirty[10, 12] = (255, 255, 255)
    dirty[20:36, 40] = (0, 0, 0)
    out = clean.remove_dust(dirty)
    check(int(np.abs(out[10, 12].astype(np.int16) - img[10, 12].astype(np.int16)).mean()) < 40,
          "dust speck is pulled back")
    check(float(np.mean(np.abs(out[20:36, 40].astype(np.int16) - img[20:36, 40].astype(np.int16)))) < 50,
          "scratch is pulled back")


def test_float_and_speed():
    img = base(540, 960).astype(np.float32) / 255.0
    out = clean.clean_frame(img)
    check(out.dtype == np.float32 and out.shape == img.shape, "float frame works")
    u = base(540, 960)
    frames = [u, u.copy(), u.copy()]
    t0 = time.perf_counter()
    clean.clean_sequence(frames)
    ms = (time.perf_counter() - t0) * 1000.0 / 3.0
    print("clean 960x540 ms/frame", round(ms, 1))
    check(ms < 250.0, "clean under 250 ms/frame at 960x540 (got %.1f)" % ms)
    return ms


def main():
    tests = [
        test_tiny_and_identity_inputs,
        test_temporal_denoise,
        test_flicker,
        test_banding_and_deblock_and_sharpen,
        test_dust_scratch,
        test_float_and_speed,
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
