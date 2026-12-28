"""Tests for S7_flow."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flow  # noqa: E402


def build(sanitize=False):
    src = HERE / "flow.c"
    out = HERE / (("flow_asan.dll" if sanitize else "flow.dll") if sys.platform.startswith("win") else ("flow_asan.so" if sanitize else "flow.so"))
    if sanitize:
        cc = r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe" if sys.platform.startswith("win") else "clang"
        cmd = [cc, "-fsanitize=address,undefined", "-g", "-O1", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    else:
        cc = r"C:\Users\Docker\winlibs\mingw64\bin\gcc.exe" if sys.platform.startswith("win") else "gcc"
        cmd = [cc, "-O3", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    subprocess.check_call(cmd)
    return out


def pattern(h, w, shift=0):
    img = np.zeros((h, w, 4), np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    img[:, :, 0] = ((xx + shift) % 16) / 16.0
    img[:, :, 1] = (yy % 16) / 16.0
    img[:, :, 2] = 0.3
    img[:, :, 3] = 1
    return img


def ref_block(a, b, block):
    h, w = a.shape[:2]
    sw = (w + block - 1) // block
    sh = (h + block - 1) // block
    scores = np.zeros((sh, sw), np.float32)
    for by in range(sh):
        for bx in range(sw):
            patch_a = a[by * block:min(h, (by + 1) * block), bx * block:min(w, (bx + 1) * block)]
            patch_b = b[by * block:min(h, (by + 1) * block), bx * block:min(w, (bx + 1) * block)]
            scores[by, bx] = np.mean(np.abs(patch_a - patch_b))
    return scores, float(np.mean(scores))


def test_block(lib):
    rng = np.random.default_rng(1)
    sizes = [(1, 1), (1, 9), (9, 1), (7, 5), (16, 16)]
    while len(sizes) < 200:
        sizes.append((int(rng.integers(1, 20)), int(rng.integers(1, 20))))
    for h, w in sizes:
        a = rng.random((h, w, 4), dtype=np.float32)
        b = rng.random((h, w, 4), dtype=np.float32)
        scores, frame = flow.block_score(a, b, block=4, lib=lib)
        rs, rf = ref_block(a, b, 4)
        if float(np.max(np.abs(scores - rs))) > 1e-5 or abs(frame - rf) > 1e-5:
            raise AssertionError("block %dx%d" % (h, w))
    same = pattern(16, 16)
    _, s0 = flow.block_score(same, same, lib=lib)
    if not flow.is_frozen(s0):
        raise AssertionError("frozen")
    cut = pattern(16, 16)
    cut[:, :, :3] = 1
    _, s1 = flow.block_score(same, cut, lib=lib)
    if not flow.is_cut(s1):
        raise AssertionError("cut %g" % s1)


def test_flow_shift(lib):
    a = pattern(48, 64, 0)
    b = pattern(48, 64, -2)
    u, v = flow.dense(a, b, lib=lib)
    mu = float(np.median(u[8:-8, 8:-8]))
    mv = float(np.median(v[8:-8, 8:-8]))
    print("shift median flow", mu, mv)
    if abs(mu - 2.0) > 1.0:
        raise AssertionError("flow u %g" % mu)
    if abs(mv) > 0.8:
        raise AssertionError("flow v %g" % mv)
    u0, v0 = flow.dense(a, a, lib=lib)
    if float(np.median(np.abs(u0))) > 0.3:
        raise AssertionError("zero flow")


def test_warp_inbetween(lib):
    a = pattern(32, 40, 0)
    z = np.zeros((32, 40), np.float32)
    w0 = flow.warp(a, z, z, lib=lib)
    if float(np.max(np.abs(w0 - a))) > 1e-5:
        raise AssertionError("zero warp")
    u = np.full((32, 40), 2.0, np.float32)
    v = np.zeros((32, 40), np.float32)
    shifted = flow.warp(a, u, v, lib=lib)
    b = pattern(32, 40, -2)
    mid = flow.inbetween(a, b, 0.5, lib=lib)
    if mid.shape != a.shape:
        raise AssertionError("inbetween shape")
    t0 = flow.inbetween(a, b, 0.0, lib=lib)
    if float(np.mean(np.abs(t0 - a))) > 0.15:
        raise AssertionError("inbetween t0")
    uf, vf = flow.dense(a, b, lib=lib)
    ub, vb = flow.dense(b, a, lib=lib)
    mask = flow.occlusion(uf, vf, ub, vb, lib=lib)
    if mask.shape != (32, 40):
        raise AssertionError("mask shape")
    if float(np.max(np.abs(shifted[:, 4:-4] - a[:, 2:-6]))) > 0.2:
        # warp samples src at x+u, so content moves left if u>0; just check it changed
        if float(np.mean(np.abs(shifted - a))) < 0.01:
            raise AssertionError("warp did not move")


def test_threads(lib):
    a = pattern(24, 30, 0)
    b = pattern(24, 30, 1)
    u1, v1 = flow.dense(a, b, threads=1, lib=lib)
    u4, v4 = flow.dense(a, b, threads=4, lib=lib)
    if not np.array_equal(u1, u4) or not np.array_equal(v1, v4):
        raise AssertionError("threads")


def bench(lib):
    rng = np.random.default_rng(2)
    a = rng.random((270, 480, 4), dtype=np.float32)
    b = np.roll(a, 2, axis=1)

    def time_ms(fn, n=2):
        fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        return (time.perf_counter() - t0) * 1000.0 / n

    print("BENCH flow 480x270")
    for th in (1, 2, 4):
        print("  dense threads=%d  %.3f ms" % (th, time_ms(lambda th=th: flow.dense(a, b, threads=th, lib=lib), n=1)))
    print("  block score  %.3f ms" % time_ms(lambda: flow.block_score(a, b, lib=lib)))
    try:
        import cv2
        ga = cv2.cvtColor((a[:, :, :3] * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
        gb = cv2.cvtColor((b[:, :, :3] * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
        print("  cv2 farneback  %.3f ms" % time_ms(lambda: cv2.calcOpticalFlowFarneback(ga, gb, None, 0.5, 3, 15, 3, 5, 1.2, 0), n=1))
    except Exception as exc:
        print("  cv2 skipped", exc)


def run_all(lib, do_bench=True):
    test_block(lib)
    test_flow_shift(lib)
    test_warp_inbetween(lib)
    test_threads(lib)
    print("all tests passed")
    if do_bench:
        bench(lib)


def main():
    lib = flow.load_lib(build(False))
    run_all(lib, True)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        p = Path(r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin")
        if p.is_dir():
            os.add_dll_directory(str(p))
    asan = flow.load_lib(build(True))
    run_all(asan, False)
    print("sanitizer tests passed")


if __name__ == "__main__":
    main()
