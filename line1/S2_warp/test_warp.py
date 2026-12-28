"""Tests for S2_warp."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import warp  # noqa: E402

TOL = 1.0e-5


def build(sanitize=False):
    src = HERE / "warp.c"
    out = HERE / ("warp_asan.dll" if sanitize and sys.platform.startswith("win") else
                  "warp.dll" if sys.platform.startswith("win") else
                  "warp_asan.so" if sanitize else "warp.so")
    if sanitize:
        clang = os.environ.get("WARP_CLANG", r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe" if sys.platform.startswith("win") else "clang")
        cmd = [clang, "-fsanitize=address,undefined", "-g", "-O1", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    else:
        gcc = os.environ.get("WARP_GCC", r"C:\Users\Docker\winlibs\mingw64\bin\gcc.exe" if sys.platform.startswith("win") else "gcc")
        cmd = [gcc, "-O3", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    if not sys.platform.startswith("win"):
        cmd.insert(-2, "-fPIC")
    subprocess.check_call(cmd)
    return out


def load_px(src, x, y):
    h, w = src.shape[:2]
    if x < 0 or y < 0 or x >= w or y >= h:
        return np.zeros(4, np.float64)
    return src[y, x].astype(np.float64)


def sample_nearest(src, sx, sy):
    return load_px(src, int(np.floor(sx)), int(np.floor(sy)))


def sample_bilinear(src, sx, sy):
    fx, fy = sx - 0.5, sy - 0.5
    x0, y0 = int(np.floor(fx)), int(np.floor(fy))
    tx, ty = fx - x0, fy - y0
    p00 = load_px(src, x0, y0)
    p10 = load_px(src, x0 + 1, y0)
    p01 = load_px(src, x0, y0 + 1)
    p11 = load_px(src, x0 + 1, y0 + 1)
    a = p00 + (p10 - p00) * tx
    b = p01 + (p11 - p01) * tx
    return a + (b - a) * ty


def catrom(t):
    at = abs(t)
    if at < 1.0:
        return 1.5 * at * at * at - 2.5 * at * at + 1.0
    if at < 2.0:
        return -0.5 * at * at * at + 2.5 * at * at - 4.0 * at + 2.0
    return 0.0


def sample_bicubic(src, sx, sy):
    fx, fy = sx - 0.5, sy - 0.5
    x1, y1 = int(np.floor(fx)), int(np.floor(fy))
    tx, ty = fx - x1, fy - y1
    wx = [catrom(tx + 1), catrom(tx), catrom(tx - 1), catrom(tx - 2)]
    wy = [catrom(ty + 1), catrom(ty), catrom(ty - 1), catrom(ty - 2)]
    o = np.zeros(4)
    for j in range(4):
        for i in range(4):
            o += load_px(src, x1 - 1 + i, y1 - 1 + j) * wx[i] * wy[j]
    return o


def sample_area(src, sx, sy, j00, j01, j10, j11):
    ax = 0.5 * (abs(j00) + abs(j01))
    ay = 0.5 * (abs(j10) + abs(j11))
    if ax < 0.5:
        ax = 0.5
    if ay < 0.5:
        ay = 0.5
    if ax <= 0.5001 and ay <= 0.5001:
        return sample_bilinear(src, sx, sy)
    x0, y0, x1, y1 = sx - ax, sy - ay, sx + ax, sy + ay
    ix0, iy0 = int(np.floor(x0)), int(np.floor(y0))
    ix1, iy1 = int(np.ceil(x1)), int(np.ceil(y1))
    acc = np.zeros(4)
    area = 0.0
    for y in range(iy0, iy1):
        cy0, cy1 = max(y, y0), min(y + 1, y1)
        hy = cy1 - cy0
        if hy <= 0:
            continue
        for x in range(ix0, ix1):
            cx0, cx1 = max(x, x0), min(x + 1, x1)
            hx = cx1 - cx0
            if hx <= 0:
                continue
            a = hx * hy
            acc += load_px(src, x, y) * a
            area += a
    if area > 1e-12:
        return acc / area
    return np.zeros(4)


def invert3(m):
    return np.linalg.inv(np.asarray(m, dtype=np.float64))


def map_point(inv, x, y):
    X = inv[0, 0] * x + inv[0, 1] * y + inv[0, 2]
    Y = inv[1, 0] * x + inv[1, 1] * y + inv[1, 2]
    W = inv[2, 0] * x + inv[2, 1] * y + inv[2, 2]
    if abs(W) < 1e-12:
        return -1e30, -1e30
    return X / W, Y / W


def ref_warp(src, matrix, dst_h, dst_w, filt):
    m = np.asarray(matrix, dtype=np.float64)
    if m.shape == (2, 3):
        mm = np.eye(3)
        mm[:2] = m
        m = mm
    inv = invert3(m)
    dst = np.zeros((dst_h, dst_w, 4), np.float32)
    # match C: only touched bbox is written; we compute full image for the reference
    # of pixels that C writes. Caller compares inside the returned bbox.
    for y in range(dst_h):
        for x in range(dst_w):
            sx, sy = map_point(inv, x + 0.5, y + 0.5)
            sx1, sy1 = map_point(inv, x + 1.5, y + 0.5)
            sx2, sy2 = map_point(inv, x + 0.5, y + 1.5)
            j00, j10 = sx1 - sx, sy1 - sy
            j01, j11 = sx2 - sx, sy2 - sy
            if filt == 0:
                o = sample_nearest(src, sx, sy)
            elif filt == 2:
                o = sample_bicubic(src, sx, sy)
            elif filt == 3:
                o = sample_area(src, sx, sy, j00, j01, j10, j11)
            else:
                o = sample_bilinear(src, sx, sy)
            dst[y, x] = o.astype(np.float32)
    return dst


def rand_img(h, w, rng):
    a = rng.random((h, w, 4), dtype=np.float32)
    a[:, :, :3] *= a[:, :, 3:4]
    return a


def maxdiff(a, b):
    return float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64))))


def test_identity(lib):
    rng = np.random.default_rng(1)
    src = rand_img(9, 11, rng)
    eye = np.eye(3, dtype=np.float32)
    for filt in ("nearest", "bilinear", "area"):
        dst, box = warp.warp(src, eye, filter=filt, lib=lib)
        assert maxdiff(dst, src) < 2e-5, filt
    dst, box = warp.warp(src, eye, filter="bicubic", lib=lib)
    # interior of bicubic identity is exact; border mixes with transparent
    assert maxdiff(dst[2:-2, 2:-2], src[2:-2, 2:-2]) < 2e-5


def test_translate(lib):
    src = np.zeros((5, 5, 4), np.float32)
    src[2, 2] = [1, 0, 0, 1]
    m = np.array([[1, 0, 1], [0, 1, 0], [0, 0, 1]], np.float32)
    dst, _ = warp.warp(src, m, filter="nearest", lib=lib)
    assert np.allclose(dst[2, 3], [1, 0, 0, 1])
    assert np.allclose(dst[2, 2], 0)


def test_half_pixel(lib):
    src = np.zeros((1, 2, 4), np.float32)
    src[0, 0] = [1, 0, 0, 1]
    src[0, 1] = [0, 1, 0, 1]
    # dest = source shifted by +0.5 in x: dest centre maps to src x-0.5
    m = np.array([[1, 0, 0.5], [0, 1, 0], [0, 0, 1]], np.float32)
    dst, _ = warp.warp(src, m, out_shape=(1, 2, 4), filter="bilinear", lib=lib)
    ref = ref_warp(src, m, 1, 2, 1)
    assert maxdiff(dst, ref) < TOL


def test_random_sizes(lib):
    rng = np.random.default_rng(2)
    sizes = [(1, 1), (1, 8), (8, 1), (3, 5), (7, 9), (15, 4)]
    while len(sizes) < 200:
        sizes.append((int(rng.integers(1, 16)), int(rng.integers(1, 16))))
    eye = np.eye(3, dtype=np.float32)
    for h, w in sizes:
        src = rand_img(h, w, rng)
        ang = float(rng.normal() * 0.2)
        sc = float(0.7 + rng.random() * 0.6)
        m = np.array([
            [sc * np.cos(ang), -sc * np.sin(ang), 0.3],
            [sc * np.sin(ang), sc * np.cos(ang), -0.2],
            [0.001, -0.001, 1.0],
        ], np.float32)
        for filt in (0, 1, 2, 3):
            dst, box = warp.warp(src, m, out_shape=(h, w, 4), filter=filt, lib=lib)
            ref = ref_warp(src, m, h, w, filt)
            x0, y0, x1, y1 = box
            if x1 > x0 and y1 > y0:
                d = maxdiff(dst[y0:y1, x0:x1], ref[y0:y1, x0:x1])
                if d > 2e-4:
                    raise AssertionError("size %dx%d filter %d diff %g" % (h, w, filt, d))
            # outside bbox stays zero because we started from zeros
            if y0 > 0:
                assert np.all(dst[:y0] == 0)


def test_outside_transparent(lib):
    src = np.ones((3, 3, 4), np.float32)
    m = np.array([[1, 0, 50], [0, 1, 50], [0, 0, 1]], np.float32)
    dst, box = warp.warp(src, m, out_shape=(8, 8, 4), filter="bilinear", lib=lib)
    assert np.all(dst == 0)


def test_singular(lib):
    src = np.ones((2, 2, 4), np.float32)
    m = np.zeros((3, 3), np.float32)
    try:
        warp.warp(src, m, lib=lib)
        raise AssertionError("expected singular")
    except warp.WarpError:
        pass


def test_remap(lib):
    rng = np.random.default_rng(3)
    src = rand_img(6, 7, rng)
    yy, xx = np.mgrid[0:6, 0:7]
    map_x = (xx + 0.5).astype(np.float32)
    map_y = (yy + 0.5).astype(np.float32)
    dst = warp.remap(src, map_x, map_y, filter="bilinear", lib=lib)
    assert maxdiff(dst, src) < 2e-5
    dst2 = warp.remap(src, map_x + 100, map_y, filter="nearest", lib=lib)
    assert np.all(dst2 == 0)


def test_motion(lib):
    rng = np.random.default_rng(4)
    src = rand_img(8, 8, rng)
    eye = np.eye(3, dtype=np.float32)
    a = warp.motion(src, [eye, eye, eye], filter="bilinear", lib=lib)
    b, _ = warp.warp(src, eye, filter="bilinear", lib=lib)
    assert maxdiff(a, b) < 2e-5
    try:
        warp.motion(src, [], lib=lib)
        raise AssertionError("expected empty")
    except warp.WarpError:
        pass


def test_threads(lib):
    rng = np.random.default_rng(5)
    src = rand_img(20, 18, rng)
    m = np.array([[0.9, 0.1, 1.0], [-0.05, 1.0, 0.5], [0, 0, 1]], np.float32)
    a, _ = warp.warp(src, m, filter="bicubic", threads=1, lib=lib)
    b, _ = warp.warp(src, m, filter="bicubic", threads=4, lib=lib)
    assert np.array_equal(a, b)


def test_area_shrink(lib):
    src = np.zeros((4, 4, 4), np.float32)
    src[:, :] = [0.2, 0.4, 0.6, 1.0]
    src[0, 0] = [1, 1, 1, 1]
    m = np.array([[0.5, 0, 0], [0, 0.5, 0], [0, 0, 1]], np.float32)
    dst, box = warp.warp(src, m, out_shape=(2, 2, 4), filter="area", lib=lib)
    ref = ref_warp(src, m, 2, 2, 3)
    x0, y0, x1, y1 = box
    assert maxdiff(dst[y0:y1, x0:x1], ref[y0:y1, x0:x1]) < 2e-4
    const = np.ones((8, 8, 4), np.float32)
    dst, _ = warp.warp(const, m, out_shape=(4, 4, 4), filter="area", lib=lib)
    assert np.allclose(dst[1:-1, 1:-1], 1.0, atol=1e-5)


def test_inputs_unchanged(lib):
    src = np.ones((3, 3, 4), np.float32)
    before = src.copy()
    warp.warp(src, np.eye(3), lib=lib)
    assert np.array_equal(src, before)


def bench(lib):
    rng = np.random.default_rng(6)
    src = rand_img(1080, 1920, rng)
    m = np.array([[0.98, 0.02, 3.0], [-0.01, 1.01, -2.0], [0, 0, 1]], np.float32)

    def time_ms(fn, n=3):
        fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        return (time.perf_counter() - t0) * 1000.0 / n

    print("BENCH 1920x1080 warp")
    for th in (1, 2, 4):
        for filt in ("nearest", "bilinear", "bicubic", "area"):
            ms = time_ms(lambda th=th, filt=filt: warp.warp(src, m, filter=filt, threads=th, lib=lib))
            print("  %s threads=%d  %.3f ms" % (filt, th, ms))
    try:
        import cv2
        src_cv = src
        M = m[:2].astype(np.float32)
        ms = time_ms(lambda: cv2.warpAffine(src_cv, M, (1920, 1080), flags=cv2.INTER_LINEAR))
        print("  cv2.warpAffine bilinear  %.3f ms" % ms)
        ms = time_ms(lambda: cv2.warpAffine(src_cv, M, (1920, 1080), flags=cv2.INTER_NEAREST))
        print("  cv2.warpAffine nearest  %.3f ms" % ms)
    except Exception as exc:
        print("  cv2 bench skipped", exc)


def run_all(lib, do_bench=True):
    test_identity(lib)
    test_translate(lib)
    test_half_pixel(lib)
    test_random_sizes(lib)
    test_outside_transparent(lib)
    test_singular(lib)
    test_remap(lib)
    test_motion(lib)
    test_threads(lib)
    test_area_shrink(lib)
    test_inputs_unchanged(lib)
    print("all tests passed")
    if do_bench:
        bench(lib)


def main():
    lib = warp.load_lib(build(False))
    run_all(lib, True)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        p = Path(r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin")
        if p.is_dir():
            os.add_dll_directory(str(p))
    asan = warp.load_lib(build(True))
    run_all(asan, False)
    print("sanitizer tests passed")


if __name__ == "__main__":
    main()
