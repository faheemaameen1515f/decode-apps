"""Tests for S3_blur."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blur  # noqa: E402


def build(sanitize=False):
    src = HERE / "blur.c"
    if sys.platform.startswith("win"):
        out = HERE / ("blur_asan.dll" if sanitize else "blur.dll")
    else:
        out = HERE / ("blur_asan.so" if sanitize else "blur.so")
    if sanitize:
        cc = r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe" if sys.platform.startswith("win") else "clang"
        cmd = [cc, "-fsanitize=address,undefined", "-g", "-O1", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    else:
        cc = r"C:\Users\Docker\winlibs\mingw64\bin\gcc.exe" if sys.platform.startswith("win") else "gcc"
        cmd = [cc, "-O3", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    subprocess.check_call(cmd)
    return out


def fetch(img, x, y, edge):
    h, w = img.shape[:2]
    if edge == "repeat":
        x = min(max(x, 0), w - 1)
        y = min(max(y, 0), h - 1)
    elif x < 0 or y < 0 or x >= w or y >= h:
        return np.zeros(4)
    return img[y, x].astype(np.float64)


def ref_box(src, radius, edge):
    r = int(np.floor(radius + 0.5))
    h, w = src.shape[:2]
    if r < 1:
        return src.copy()
    tmp = np.zeros_like(src, dtype=np.float64)
    dst = np.zeros_like(src, dtype=np.float64)
    inv = 1.0 / (2 * r + 1)
    for y in range(h):
        for x in range(w):
            acc = np.zeros(4)
            for k in range(-r, r + 1):
                acc += fetch(src, x + k, y, edge)
            tmp[y, x] = acc * inv
    for y in range(h):
        for x in range(w):
            acc = np.zeros(4)
            for k in range(-r, r + 1):
                acc += fetch(tmp, x, y + k, edge)
            dst[y, x] = acc * inv
    return dst.astype(np.float32)


def true_gaussian_1d(sigma, n=None):
    if n is None:
        n = int(np.ceil(sigma * 6)) * 2 + 1
    x = np.arange(n) - n // 2
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    return k


def apply_true_gauss(src, sigma, edge):
    k = true_gaussian_1d(sigma)
    r = len(k) // 2
    h, w = src.shape[:2]
    tmp = np.zeros_like(src, dtype=np.float64)
    dst = np.zeros_like(src, dtype=np.float64)
    for y in range(h):
        for x in range(w):
            acc = np.zeros(4)
            for i, kv in enumerate(k):
                acc += fetch(src, x + i - r, y, edge) * kv
            tmp[y, x] = acc
    for y in range(h):
        for x in range(w):
            acc = np.zeros(4)
            for i, kv in enumerate(k):
                acc += fetch(tmp, x, y + i - r, edge) * kv
            dst[y, x] = acc
    return dst.astype(np.float32)


def ref_median(src, ksize, edge):
    r = ksize // 2
    h, w = src.shape[:2]
    dst = np.zeros_like(src)
    for y in range(h):
        for x in range(w):
            vals = []
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    vals.append(fetch(src, x + dx, y + dy, edge))
            dst[y, x] = np.median(np.stack(vals, axis=0), axis=0)
    return dst


def maxdiff(a, b):
    return float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64))))


def test_box_ref(lib):
    rng = np.random.default_rng(1)
    sizes = [(1, 1), (1, 9), (7, 1), (5, 5), (8, 3)]
    while len(sizes) < 200:
        sizes.append((int(rng.integers(1, 12)), int(rng.integers(1, 12))))
    for h, w in sizes:
        src = rng.random((h, w, 4), dtype=np.float32)
        for edge in ("repeat", "transparent"):
            got = blur.box(src, 1.0, edge=edge, lib=lib)
            ref = ref_box(src, 1.0, edge)
            if maxdiff(got, ref) > 1e-5:
                raise AssertionError("box %dx%d %s" % (h, w, edge))


def test_gaussian_error(lib):
    # impulse response vs true gaussian, repeated edges, large enough canvas
    sigma = 2.0
    src = np.zeros((31, 31, 4), np.float32)
    src[15, 15] = [1, 1, 1, 1]
    got = blur.gaussian(src, sigma, edge="repeat", lib=lib)
    ref = apply_true_gauss(src, sigma, "repeat")
    peak = float(np.max(ref[:, :, 0]))
    err = maxdiff(got, ref) / peak
    print("gaussian impulse relative error", err)
    if err >= 0.005:
        raise AssertionError("gaussian error %g >= 0.5%%" % err)
    for radius in (0.1, 1.0, 2.5, 10.0):
        out = blur.gaussian(src, radius, edge="repeat", lib=lib)
        assert np.all(np.isfinite(out))
    for sigma, n in ((16.0, 129), (32.0, 193)):
        big = np.zeros((n, n, 4), np.float32)
        big[n // 2, n // 2] = [1, 1, 1, 1]
        got = blur.gaussian(big, sigma, edge="repeat", lib=lib)
        ref = apply_true_gauss(big, sigma, "repeat")
        peak = float(np.max(ref[:, :, 0]))
        err = maxdiff(got, ref) / peak
        print("gaussian impulse relative error sigma", sigma, err)
        if err >= 0.005:
            raise AssertionError("gaussian error %g >= 0.5%% at sigma %g" % (err, sigma))


def test_edges_constant(lib):
    src = np.ones((32, 32, 4), np.float32)
    rep = blur.gaussian(src, 2.0, edge="repeat", lib=lib)
    assert np.allclose(rep, 1.0, atol=1e-5)
    tr = blur.gaussian(src, 2.0, edge="transparent", lib=lib)
    assert tr[0, 0, 0] < 0.99
    assert abs(tr[16, 16, 0] - 1.0) < 0.01


def test_unsharp_zero(lib):
    rng = np.random.default_rng(2)
    src = rng.random((6, 7, 4), dtype=np.float32)
    out = blur.unsharp(src, 1.5, 0.0, lib=lib)
    assert maxdiff(out, src) < 1e-5


def test_median(lib):
    src = np.zeros((7, 7, 4), np.float32)
    src[:] = [0.2, 0.2, 0.2, 1]
    src[3, 3] = [1, 1, 1, 1]
    out = blur.median(src, 3, edge="repeat", lib=lib)
    ref = ref_median(src, 3, "repeat")
    assert maxdiff(out, ref) < 1e-6
    assert np.allclose(out[3, 3], [0.2, 0.2, 0.2, 1], atol=1e-6)
    out5 = blur.median(src, 5, edge="repeat", lib=lib)
    ref5 = ref_median(src, 5, "repeat")
    assert maxdiff(out5, ref5) < 1e-6


def test_glow_and_dir(lib):
    dark = np.zeros((9, 9, 4), np.float32)
    g = blur.glow(dark, 0.5, 1.5, 1.0, lib=lib)
    assert np.all(g == 0)
    src = np.zeros((9, 9, 4), np.float32)
    src[4, 4] = [1, 1, 1, 1]
    g = blur.glow(src, 0.5, 1.5, 1.0, lib=lib)
    assert g[4, 5, 0] > src[4, 5, 0]
    d = blur.directional(src, 2.0, 0.0, edge="repeat", lib=lib)
    assert np.all(np.isfinite(d))
    r = blur.radial(np.ones((9, 9, 4), np.float32), 0.2, 4.5, 4.5, edge="repeat", lib=lib)
    assert np.allclose(r[3:6, 3:6], 1.0, atol=1e-4)
    z = blur.zoom(np.ones((9, 9, 4), np.float32), 0.2, 4.5, 4.5, edge="repeat", lib=lib)
    assert np.allclose(z[3:6, 3:6], 1.0, atol=1e-4)


def test_threads(lib):
    rng = np.random.default_rng(3)
    src = rng.random((16, 15, 4), dtype=np.float32)
    a = blur.gaussian(src, 2.0, threads=1, lib=lib)
    b = blur.gaussian(src, 2.0, threads=4, lib=lib)
    assert np.array_equal(a, b)


def test_refuse(lib):
    src = np.ones((2, 2, 4), np.float32)
    try:
        blur.gaussian(src, 0.01, lib=lib)
        raise AssertionError("expected refuse")
    except blur.BlurError:
        pass


def test_unchanged(lib):
    src = np.ones((3, 3, 4), np.float32)
    before = src.copy()
    blur.box(src, 1.0, lib=lib)
    assert np.array_equal(src, before)


def bench(lib):
    rng = np.random.default_rng(4)
    src = rng.random((1080, 1920, 4), dtype=np.float32)

    def time_ms(fn, n=2):
        fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        return (time.perf_counter() - t0) * 1000.0 / n

    print("BENCH 1920x1080 blur")
    for th in (1, 2, 4):
        print("  gaussian r=5 threads=%d  %.3f ms" % (th, time_ms(lambda th=th: blur.gaussian(src, 5.0, threads=th, lib=lib))))
        print("  box r=5 threads=%d  %.3f ms" % (th, time_ms(lambda th=th: blur.box(src, 5.0, threads=th, lib=lib))))
        print("  median3 threads=%d  %.3f ms" % (th, time_ms(lambda th=th: blur.median(src, 3, threads=th, lib=lib))))
    try:
        import cv2
        ms = time_ms(lambda: cv2.GaussianBlur(src, (0, 0), 5.0))
        print("  cv2.GaussianBlur sigma=5  %.3f ms" % ms)
        ms = time_ms(lambda: cv2.blur(src, (11, 11)))
        print("  cv2.blur 11x11  %.3f ms" % ms)
    except Exception as exc:
        print("  cv2 skipped", exc)


def run_all(lib, do_bench=True):
    test_box_ref(lib)
    test_gaussian_error(lib)
    test_edges_constant(lib)
    test_unsharp_zero(lib)
    test_median(lib)
    test_glow_and_dir(lib)
    test_threads(lib)
    test_refuse(lib)
    test_unchanged(lib)
    print("all tests passed")
    if do_bench:
        bench(lib)


def main():
    lib = blur.load_lib(build(False))
    run_all(lib, True)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        p = Path(r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin")
        if p.is_dir():
            os.add_dll_directory(str(p))
    asan = blur.load_lib(build(True))
    run_all(asan, False)
    print("sanitizer tests passed")


if __name__ == "__main__":
    main()
