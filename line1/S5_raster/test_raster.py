"""Tests for S5_raster."""

from __future__ import annotations

import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import raster  # noqa: E402

FLOAT_TOL = 2.0e-4


def build(sanitize=False):
    src = HERE / "raster.c"
    out = HERE / (("raster_asan.dll" if sanitize else "raster.dll") if sys.platform.startswith("win") else ("raster_asan.so" if sanitize else "raster.so"))
    if sanitize:
        cc = r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe" if sys.platform.startswith("win") else "clang"
        cmd = [cc, "-fsanitize=address,undefined", "-g", "-O1", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    else:
        cc = r"C:\Users\Docker\winlibs\mingw64\bin\gcc.exe" if sys.platform.startswith("win") else "gcc"
        cmd = [cc, "-O3", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    subprocess.check_call(cmd)
    return out


def rect_cmds(x, y, w, h):
    return [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]


def blank(h, w):
    return np.zeros((h, w, 4), np.float32)


def test_rect(lib):
    dst = blank(8, 8)
    raster.fill(dst, rect_cmds(2, 2, 3, 3), [1, 0, 0, 1], lib=lib)
    assert abs(dst[3, 3, 3] - 1.0) < 1e-5
    assert dst[0, 0, 3] == 0
    dst = blank(8, 8)
    raster.fill(dst, rect_cmds(2.5, 2.0, 2.0, 2.0), [1, 1, 1, 1], lib=lib)
    if abs(dst[2, 2, 3] - 0.5) > 0.05:
        raise AssertionError("half pixel coverage %g" % dst[2, 2, 3])


def test_even_odd(lib):
    # five-point star: centre is filled by non-zero and empty by even-odd
    cmds = [("M", 4, 0.5), ("L", 5.2, 7.2), ("L", 0.4, 2.8), ("L", 7.6, 2.8), ("L", 1.8, 7.2), ("Z",)]
    a = blank(8, 8)
    b = blank(8, 8)
    raster.fill(a, cmds, [1, 1, 1, 1], even_odd=False, lib=lib)
    raster.fill(b, cmds, [1, 1, 1, 1], even_odd=True, lib=lib)
    if a[3, 3, 3] < 0.9:
        raise AssertionError("non-zero star centre %g" % a[3, 3, 3])
    if b[3, 3, 3] > 0.2:
        raise AssertionError("even-odd star centre %g" % b[3, 3, 3])


def test_hole(lib):
    cmds = rect_cmds(1, 1, 6, 6) + [("M", 3, 3), ("L", 3, 5), ("L", 5, 5), ("L", 5, 3), ("Z",)]
    dst = blank(8, 8)
    raster.fill(dst, cmds, [1, 1, 1, 1], even_odd=False, lib=lib)
    if dst[4, 4, 3] > 0.1:
        raise AssertionError("hole not empty %g" % dst[4, 4, 3])
    if dst[2, 2, 3] < 0.9:
        raise AssertionError("outer not filled")


def test_stroke_caps(lib):
    cmds = [("M", 2, 4), ("L", 6, 4)]
    butt = blank(8, 8)
    rnd = blank(8, 8)
    sq = blank(8, 8)
    raster.stroke(butt, cmds, [1, 1, 1, 1], 2.0, cap="butt", lib=lib)
    raster.stroke(rnd, cmds, [1, 1, 1, 1], 2.0, cap="round", lib=lib)
    raster.stroke(sq, cmds, [1, 1, 1, 1], 2.0, cap="square", lib=lib)
    if butt[4, 4, 3] < 0.5:
        raise AssertionError("butt stroke missed centre")
    if rnd[4, 1, 3] <= butt[4, 1, 3]:
        raise AssertionError("round cap should extend further than butt")
    if sq[4, 1, 3] <= butt[4, 1, 3]:
        raise AssertionError("square cap should extend further than butt")


def test_joins_dash_feather_grad_clip(lib):
    cmds = [("M", 2, 6), ("L", 4, 2), ("L", 6, 6)]
    miter = blank(8, 8)
    bevel = blank(8, 8)
    raster.stroke(miter, cmds, [1, 1, 1, 1], 2.0, join="miter", miter_limit=10, lib=lib)
    raster.stroke(bevel, cmds, [1, 1, 1, 1], 2.0, join="bevel", lib=lib)
    if np.allclose(miter, bevel):
        raise AssertionError("miter and bevel should differ")
    dashed = blank(10, 16)
    raster.stroke(dashed, [("M", 1, 5), ("L", 15, 5)], [1, 1, 1, 1], 2.0, dashes=[3, 3], lib=lib)
    if dashed[5, 2, 3] < 0.3:
        raise AssertionError("dash on missing")
    if dashed[5, 5, 3] > 0.3:
        raise AssertionError("dash gap filled")
    hard = blank(8, 8)
    soft = blank(8, 8)
    raster.fill(hard, rect_cmds(2, 2, 4, 4), [1, 1, 1, 1], feather=0, lib=lib)
    raster.fill(soft, rect_cmds(2, 2, 4, 4), [1, 1, 1, 1], feather=1.5, lib=lib)
    if soft[1, 3, 3] <= hard[1, 3, 3]:
        raise AssertionError("feather should spread coverage")
    grad = blank(8, 8)
    raster.fill(
        grad, rect_cmds(0, 0, 8, 8), [1, 1, 1, 1],
        gradient={"type": "linear", "p0": (0, 0), "p1": (8, 0), "c0": (1, 0, 0, 1), "c1": (0, 0, 1, 1)},
        lib=lib,
    )
    if not (grad[4, 1, 0] > grad[4, 6, 0] and grad[4, 6, 2] > grad[4, 1, 2]):
        raise AssertionError("linear gradient")
    clipd = blank(8, 8)
    clipd[:] = [0.1, 0.1, 0.1, 1]
    before = clipd.copy()
    raster.fill(clipd, rect_cmds(0, 0, 8, 8), [1, 0, 0, 1], clip=(2, 2, 3, 3), lib=lib)
    if not np.array_equal(clipd[0, 0], before[0, 0]):
        raise AssertionError("clip wrote outside")
    if clipd[3, 3, 0] < 0.9:
        raise AssertionError("clip inside not painted")


def test_threads(lib):
    a = blank(12, 11)
    b = blank(12, 11)
    cmds = rect_cmds(1.3, 1.7, 6.2, 5.1)
    raster.fill(a, cmds, [0.2, 0.4, 0.6, 0.8], threads=1, lib=lib)
    raster.fill(b, cmds, [0.2, 0.4, 0.6, 0.8], threads=4, lib=lib)
    if not np.array_equal(a, b):
        raise AssertionError("threads differ")


def ref_rect_coverage(h, w, x, y, rw, rh):
    cov = np.zeros((h, w), np.float32)
    for iy in range(h):
        for ix in range(w):
            x0 = max(float(ix), x)
            x1 = min(float(ix + 1), x + rw)
            y0 = max(float(iy), y)
            y1 = min(float(iy + 1), y + rh)
            if x1 > x0 and y1 > y0:
                cov[iy, ix] = (x1 - x0) * (y1 - y0)
    return cov


def test_ref_rect(lib):
    rng = np.random.default_rng(7)
    sizes = [(1, 1), (1, 9), (9, 1), (5, 7), (8, 8)]
    while len(sizes) < 200:
        sizes.append((int(rng.integers(1, 14)), int(rng.integers(1, 14))))
    for h, w in sizes:
        x = float(rng.random() * 0.6)
        y = float(rng.random() * 0.6)
        rw = max(w - 1.2, 0.3)
        rh = max(h - 1.2, 0.3)
        dst = blank(h, w)
        raster.fill(dst, rect_cmds(x, y, rw, rh), [1, 1, 1, 1], lib=lib)
        ref = ref_rect_coverage(h, w, x, y, rw, rh)
        if float(np.max(np.abs(dst[:, :, 3] - ref))) > 0.02:
            raise AssertionError("ref rect %dx%d max %g" % (h, w, float(np.max(np.abs(dst[:, :, 3] - ref)))))


def test_sizes(lib):
    rng = np.random.default_rng(1)
    sizes = [(1, 1), (1, 7), (7, 1), (3, 5), (9, 8)]
    while len(sizes) < 200:
        sizes.append((int(rng.integers(1, 16)), int(rng.integers(1, 16))))
    for h, w in sizes:
        dst = blank(h, w)
        before_cmds = rect_cmds(0.2, 0.2, max(w - 0.4, 0.2), max(h - 0.4, 0.2))
        raster.fill(dst, before_cmds, [1, 0.5, 0.25, 1], lib=lib)
        if dst[h // 2, w // 2, 3] <= 0:
            raise AssertionError("size %dx%d empty centre" % (h, w))


def test_unaligned(lib):
    src = blank(6, 5)
    raw = np.zeros(src.nbytes + 64, np.uint8)
    view = np.ndarray(src.shape, np.float32, buffer=raw, offset=4)
    raster.fill(view, rect_cmds(1, 1, 2, 2), [1, 1, 1, 1], lib=lib)
    if view[2, 2, 3] < 0.9:
        raise AssertionError("unaligned fill")


def bench(lib):
    dst = blank(1080, 1920)

    def time_ms(fn, n=2):
        fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        return (time.perf_counter() - t0) * 1000.0 / n

    def draw200(threads):
        dst[:] = 0
        for i in range(200):
            x = 10 + (i % 20) * 90
            y = 10 + (i // 20) * 100
            raster.fill(dst, rect_cmds(x + 0.3, y + 0.4, 40, 30), [0.8, 0.2, 0.1, 1], threads=threads, lib=lib)

    print("BENCH 1920x1080 raster")
    for th in (1, 2, 4):
        print("  200 rects threads=%d  %.3f ms" % (th, time_ms(lambda th=th: draw200(th), n=1)))
    one = blank(1080, 1920)
    print("  one big rect threads=1  %.3f ms" % time_ms(lambda: raster.fill(one, rect_cmds(10.5, 10.5, 800, 600), [1, 1, 1, 1], threads=1, lib=lib), n=1))
    try:
        import cv2
        img = np.zeros((1080, 1920, 4), np.uint8)
        def cv():
            img[:] = 0
            for i in range(200):
                x = 10 + (i % 20) * 90
                y = 10 + (i // 20) * 100
                cv2.rectangle(img, (x, y), (x + 40, y + 30), (255, 50, 25, 255), -1)
        print("  cv2 200 rects  %.3f ms" % time_ms(cv, n=1))
    except Exception as exc:
        print("  cv2 skipped", exc)


def run_all(lib, do_bench=True):
    test_rect(lib)
    test_even_odd(lib)
    test_hole(lib)
    test_stroke_caps(lib)
    test_joins_dash_feather_grad_clip(lib)
    test_threads(lib)
    test_ref_rect(lib)
    test_sizes(lib)
    test_unaligned(lib)
    print("all tests passed")
    if do_bench:
        bench(lib)


def main():
    lib = raster.load_lib(build(False))
    run_all(lib, True)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        p = Path(r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin")
        if p.is_dir():
            os.add_dll_directory(str(p))
    asan = raster.load_lib(build(True))
    run_all(asan, False)
    print("sanitizer tests passed")


if __name__ == "__main__":
    main()
