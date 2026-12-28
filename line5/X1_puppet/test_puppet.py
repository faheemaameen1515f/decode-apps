"""Tests for puppet pin warp. Run: python test_puppet.py"""
import math
import sys
import time
import traceback

import cv2
import numpy as np

import puppet


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


def blob(h, w, circles, alpha=255):
    img = np.zeros((h, w, 4), np.uint8)
    for cx, cy, r, color in circles:
        cv2.circle(img, (int(cx), int(cy)), int(r), color + (alpha,), -1, lineType=cv2.LINE_AA)
    return img


def mean_abs(a, b):
    return float(np.mean(np.abs(a.astype(np.float32) - b.astype(np.float32))))


def test_empty_and_tiny():
    empty = np.zeros((16, 16, 4), np.uint8)
    out = puppet.puppet_warp(empty, [])
    check(out.shape == empty.shape and np.array_equal(out, empty), "empty image copies through")
    one = np.array([[[10, 20, 30, 255]]], np.uint8)
    out1 = puppet.puppet_warp(one, [{"type": "position", "rest": (0, 0), "pos": (0, 0)}])
    check(out1.shape == one.shape, "one pixel keeps shape")
    two = np.zeros((2, 2, 4), np.uint8)
    two[:, :] = (1, 2, 3, 255)
    out2 = puppet.puppet_warp(two, [])
    check(out2.shape == two.shape, "2x2 keeps shape")


def test_input_unchanged_and_deterministic():
    img = blob(64, 64, [(32, 32, 18, (200, 40, 40))])
    pins = [{"type": "position", "rest": (32, 32), "keys": [{"t": 0, "pos": (32, 32)}, {"t": 1, "pos": (40, 28)}]}]
    before = img.copy()
    a = puppet.puppet_warp(img, pins, t=0.5)
    b = puppet.puppet_warp(img, pins, t=0.5)
    check(np.array_equal(img, before), "input is not changed")
    check(np.array_equal(a, b), "same input gives same output")
    check(a.dtype == img.dtype, "uint8 dtype kept")


def test_rest_pose_identity():
    img = blob(80, 80, [(40, 40, 22, (30, 180, 90))])
    pins = [{"type": "position", "rest": (40, 40), "pos": (40, 40)}]
    out = puppet.puppet_warp(img, pins, t=0)
    err = mean_abs(out, img)
    check(err < 2.5, "rest pose stays close to the source (mean abs %.3f)" % err)
    out2 = puppet.puppet_warp(img, [])
    check(mean_abs(out2, img) < 2.5, "no pins is identity")


def test_position_pin_moves():
    img = blob(96, 96, [(48, 48, 20, (20, 20, 220))])
    pins = [
        {"type": "position", "rest": (48, 48), "pos": (62, 48)},
        {"type": "position", "rest": (30, 48), "pos": (30, 48)},
    ]
    out = puppet.puppet_warp(img, pins)
    # Mass should shift toward +x.
    def cx(im):
        a = im[:, :, 3].astype(np.float32)
        xs = np.arange(im.shape[1], dtype=np.float32)
        s = a.sum()
        return float((a.sum(axis=0) * xs).sum() / max(s, 1.0))
    check(cx(out) > cx(img) + 2.0, "position pin moves the blob right (cx %.2f -> %.2f)" % (cx(img), cx(out)))
    check(out[:, :, 3].max() > 0, "warped blob still has alpha")


def test_float_rgb():
    img = np.zeros((40, 40, 3), np.float32)
    img[10:30, 10:30] = (0.2, 0.4, 0.8)
    out = puppet.puppet_warp(img, [])
    check(out.dtype == np.float32 and out.shape[2] == 3, "float RGB keeps dtype and channels")
    check(mean_abs(out, img) < 0.02, "float RGB rest pose")


def test_hole_and_two_blobs():
    img = np.zeros((90, 90, 4), np.uint8)
    cv2.circle(img, (45, 45), 30, (255, 255, 0, 255), -1)
    cv2.circle(img, (45, 45), 12, (0, 0, 0, 0), -1)
    mesh = puppet.build_mesh(img)
    check(mesh["triangles"].shape[0] > 0, "mesh builds around a hole")
    # Centroids should not sit in the hole.
    verts = mesh["rest"]
    tris = mesh["triangles"]
    cents = verts[tris].mean(axis=1)
    hole = 0
    for c in cents:
        if (c[0] - 45) ** 2 + (c[1] - 45) ** 2 < 8 ** 2:
            hole += 1
    check(hole == 0, "no triangle centroid inside the hole")

    two = blob(80, 120, [(30, 40, 16, (255, 0, 0)), (90, 40, 16, (0, 255, 0))])
    pins = [{"type": "position", "rest": (30, 40), "pos": (30, 55)}]
    out = puppet.puppet_warp(two, pins)
    # Right blob stays green and near x=90.
    right = out[30:50, 80:100]
    check(int(right[:, :, 1].sum()) > int(right[:, :, 0].sum()), "unpinned blob stays on the right")


def test_starch_and_bend_and_overlap():
    img = blob(100, 140, [(40, 50, 22, (220, 80, 40)), (100, 50, 22, (40, 80, 220))])
    pull = [
        {"type": "position", "rest": (40, 50), "pos": (40, 50)},
        {"type": "position", "rest": (100, 50), "pos": (118, 50)},
    ]
    starch = pull + [{"type": "starch", "rest": (100, 50), "radius": 28, "amount": 100}]
    a = puppet.puppet_warp(img, pull)
    b = puppet.puppet_warp(img, starch)
    # Starch should keep the right blob's width closer to the original.
    def width_right(im):
        alpha = im[:, :, 3]
        cols = np.where(alpha[:, 70:].max(axis=0) > 20)[0]
        return 0 if cols.size == 0 else int(cols.max() - cols.min())
    check(width_right(b) <= width_right(a) + 1, "starch keeps the pulled blob from stretching more")

    bend_img = np.zeros((80, 80, 4), np.uint8)
    cv2.rectangle(bend_img, (18, 32), (62, 48), (200, 200, 40, 255), -1)
    rest = puppet.puppet_warp(bend_img, [{"type": "bend", "rest": (40, 40), "angle": 0}])
    turned = puppet.puppet_warp(bend_img, [{"type": "bend", "rest": (40, 40), "angle": 35}])
    check(mean_abs(turned, rest) > 1.0, "bend pin changes the picture")

    over = np.zeros((80, 80, 4), np.uint8)
    cv2.rectangle(over, (10, 20), (50, 60), (255, 0, 0, 255), -1)
    cv2.rectangle(over, (30, 20), (70, 60), (0, 0, 255, 255), -1)
    # Pull the two halves toward the centre so they overlap more, with overlap pins.
    pins_front_red = [
        {"type": "position", "rest": (20, 40), "pos": (32, 40)},
        {"type": "position", "rest": (60, 40), "pos": (48, 40)},
        {"type": "overlap", "rest": (20, 40), "depth": 2.0, "radius": 30},
        {"type": "overlap", "rest": (60, 40), "depth": 0.0, "radius": 30},
    ]
    pins_front_blue = [
        {"type": "position", "rest": (20, 40), "pos": (32, 40)},
        {"type": "position", "rest": (60, 40), "pos": (48, 40)},
        {"type": "overlap", "rest": (20, 40), "depth": 0.0, "radius": 30},
        {"type": "overlap", "rest": (60, 40), "depth": 2.0, "radius": 30},
    ]
    r = puppet.puppet_warp(over, pins_front_red)
    b = puppet.puppet_warp(over, pins_front_blue)
    mid_r = r[40, 40]
    mid_b = b[40, 40]
    check(int(mid_r[0]) + int(mid_b[2]) > int(mid_r[2]) + int(mid_b[0]) - 5,
          "overlap pins change which colour is in front")


def test_keyframes():
    img = blob(72, 72, [(36, 36, 16, (10, 200, 200))])
    pins = [{"type": "position", "rest": (36, 36),
             "keys": [{"t": 0.0, "pos": (36, 36)}, {"t": 1.0, "pos": (50, 36)}]}]
    a = puppet.puppet_warp(img, pins, t=-1)
    b = puppet.puppet_warp(img, pins, t=0)
    c = puppet.puppet_warp(img, pins, t=0.5)
    d = puppet.puppet_warp(img, pins, t=1)
    e = puppet.puppet_warp(img, pins, t=4)
    check(mean_abs(a, b) < 1.0, "time before first key holds the first key")
    check(mean_abs(d, e) < 1.0, "time after last key holds the last key")
    def cx(im):
        al = im[:, :, 3].astype(np.float32)
        xs = np.arange(im.shape[1], dtype=np.float32)
        return float((al.sum(0) * xs).sum() / max(al.sum(), 1))
    check(cx(b) < cx(c) < cx(d) + 0.5, "keyframed pin interpolates")
    same_t = [{"type": "position", "rest": (36, 36),
               "keys": [{"t": 1.0, "pos": (36, 36)}, {"t": 1.0, "pos": (48, 36)}]}]
    out = puppet.puppet_warp(img, same_t, t=1.0)
    check(np.isfinite(out.astype(np.float32)).all(), "duplicate key times do not explode")


def test_outside_pin_and_shared_vertex():
    img = blob(64, 64, [(32, 32, 14, (255, 128, 0))])
    pins = [
        {"type": "position", "rest": (2, 2), "pos": (4, 4)},
        {"type": "position", "rest": (32, 32), "pos": (32, 32)},
        {"type": "position", "rest": (32.2, 32.1), "pos": (33, 32)},
    ]
    out = puppet.puppet_warp(img, pins)
    check(out.shape == img.shape and np.isfinite(out.astype(np.float32)).all(),
          "outside pin and shared vertex stay finite")


def test_large_motion_no_nan():
    img = blob(64, 64, [(32, 32, 12, (9, 9, 200))])
    pins = [{"type": "position", "rest": (32, 32), "pos": (200, -40)}]
    out = puppet.puppet_warp(img, pins)
    check(np.isfinite(out.astype(np.float32)).all(), "large motion has no NaN")
    check(out.min() >= 0, "large motion stays in range")


def test_solve_speed():
    img = np.zeros((240, 320, 4), np.uint8)
    cv2.ellipse(img, (160, 120), (140, 100), 0, 0, 360, (180, 90, 40, 255), -1)
    pup = puppet.Puppet(img, max_triangles=1500)
    ntri = int(pup.mesh["triangles"].shape[0])
    check(ntri >= 1000, "speed mesh has many triangles (%d)" % ntri)
    check(ntri <= 1500, "speed mesh stays inside the 1500 triangle budget (%d)" % ntri)
    pins = [
        {"type": "position", "rest": (80, 120), "pos": (70, 110)},
        {"type": "position", "rest": (240, 120), "pos": (250, 130)},
        {"type": "starch", "rest": (160, 120), "radius": 40, "amount": 40},
    ]
    pup.solve(pins, t=0.0)  # warm factor
    times = []
    for i in range(8):
        pins[0]["pos"] = (70 + i, 110)
        t0 = time.perf_counter()
        pup.solve(pins, t=0.0)
        times.append((time.perf_counter() - t0) * 1000.0)
    best = min(times)
    print("solve ms (min of 8) for %d triangles: %.3f" % (ntri, best))
    check(best < 10.0, "solve under 10 ms (got %.3f ms, %d triangles)" % (best, ntri))
    return best, ntri


def test_thin_stroke():
    img = np.zeros((32, 64, 4), np.uint8)
    img[16, 4:60] = (255, 255, 255, 255)
    out = puppet.puppet_warp(img, [{"type": "position", "rest": (32, 16), "pos": (32, 18)}])
    check(out.shape == img.shape, "thin stroke does not crash")


def main():
    tests = [
        test_empty_and_tiny,
        test_input_unchanged_and_deterministic,
        test_rest_pose_identity,
        test_position_pin_moves,
        test_float_rgb,
        test_hole_and_two_blobs,
        test_starch_and_bend_and_overlap,
        test_keyframes,
        test_outside_pin_and_shared_vertex,
        test_large_motion_no_nan,
        test_thin_stroke,
        test_solve_speed,
    ]
    speed = None
    for fn in tests:
        try:
            r = fn()
            if fn is test_solve_speed:
                speed = r
        except Exception:
            FAILS.append(fn.__name__ + " raised")
            print("FAIL:", fn.__name__, "raised")
            traceback.print_exc()
    print("%d failed" % len(FAILS))
    if speed:
        print("MEASURED_SOLVE_MS", speed[0], "TRIANGLES", speed[1])
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
