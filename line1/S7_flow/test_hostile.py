"""100 hostile inputs for S7_flow. Each case must return a finite result or a clean error."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flow  # noqa: E402


def lib():
    if sys.platform.startswith("win"):
        path = HERE / "flow.dll"
    elif sys.platform == "darwin":
        path = HERE / "flow.dylib"
    else:
        path = HERE / "flow.so"
    return flow.load_lib(path)


def frame(h, w, shift=0):
    img = np.zeros((h, w, 4), np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    img[:, :, 0] = ((xx + shift) % 8) / 8.0
    img[:, :, 1] = (yy % 8) / 8.0
    img[:, :, 3] = 1
    return img


def finite_or_error(fn):
    try:
        out = fn()
    except (flow.FlowError, ValueError, TypeError, OverflowError):
        return
    items = out if isinstance(out, tuple) else (out,)
    for item in items:
        if isinstance(item, np.ndarray) and item.dtype == np.float32 and not np.isfinite(item).all():
            raise AssertionError("non-finite output")
        if isinstance(item, float) and not np.isfinite(item):
            raise AssertionError("non-finite score")


def cases():
    L = lib()
    a = frame(4, 6)
    b = frame(4, 6, 1)
    z = np.zeros((4, 6), np.float32)
    out = []

    def add(name, fn):
        out.append((name, fn))

    add("none", lambda: flow.dense(None, b, lib=L))
    add("list", lambda: flow.warp([[0]], z, z, lib=L))
    add("dtype", lambda: flow.dense(a.astype(np.float64), b, lib=L))
    add("ndim", lambda: flow.block_score(np.zeros((4,), np.float32), a, lib=L))
    add("empty", lambda: flow.dense(np.zeros((0, 2, 4), np.float32), np.zeros((0, 2, 4), np.float32), lib=L))
    add("mismatch", lambda: flow.dense(a, frame(3, 6), lib=L))
    add("threads 0", lambda: flow.dense(a, b, threads=0, lib=L))
    add("threads text", lambda: flow.dense(a, b, threads="चार", lib=L))
    add("one pixel", lambda: flow.dense(frame(1, 1), frame(1, 1), lib=L))
    add("1xN", lambda: flow.block_score(frame(1, 17), frame(1, 17, 1), lib=L))
    add("Nx1", lambda: flow.inbetween(frame(13, 1), frame(13, 1, 1), 0.5, lib=L))
    nan = a.copy(); nan[0, 0, 0] = np.nan
    add("nan frame", lambda: flow.dense(nan, b, lib=L))
    inf = a.copy(); inf[0, 0, 1] = np.inf
    add("inf frame", lambda: flow.warp(inf, z, z, lib=L))
    add("flow none", lambda: flow.warp(a, None, z, lib=L))
    add("flow shape", lambda: flow.warp(a, np.zeros((2, 2), np.float32), z, lib=L))
    un = z.copy(); un[0, 0] = np.nan
    add("flow nan", lambda: flow.warp(a, un, z, lib=L))
    uh = np.full((4, 6), 1.0e30, np.float32)
    add("flow huge", lambda: flow.warp(a, uh, uh, lib=L))
    add("occ 1d", lambda: flow.occlusion(np.zeros(4, np.float32), z, z, z, lib=L))
    add("occ mismatch", lambda: flow.occlusion(z, z, np.zeros((2, 2), np.float32), z, lib=L))
    add("t nan", lambda: flow.inbetween(a, b, float("nan"), lib=L))
    add("t text", lambda: flow.inbetween(a, b, "आधा", lib=L))
    add("t outside", lambda: flow.inbetween(a, b, 1.5, lib=L))
    add("block 0", lambda: flow.block_score(a, b, block=0, lib=L))
    add("block text", lambda: flow.block_score(a, b, block="🙂", lib=L))
    add("block huge", lambda: flow.block_score(a, b, block=10**9, lib=L))
    add("fortran", lambda: flow.dense(np.asfortranarray(a), np.asfortranarray(b), lib=L))
    raw = np.zeros(a.nbytes + 8, np.uint8)
    view = np.ndarray(a.shape, np.float32, buffer=raw, offset=4)
    view[:] = a
    add("unaligned", lambda: flow.dense(view, b, lib=L))
    add("same frames", lambda: flow.block_score(a, a, lib=L))
    add("occlusion zero", lambda: flow.occlusion(z, z, z, z, lib=L))
    add("inbetween match", lambda: flow.inbetween(a, frame(3, 3), 0.5, lib=L))
    add("warp identity", lambda: flow.warp(a, z, z, lib=L))

    k = 0
    while len(out) < 100:
        h = 1 + (k % 5)
        w = 1 + ((k * 3) % 7)
        fa = frame(h, w)
        fb = frame(h, w, k % 3)
        if k % 9 == 0:
            fa[0, 0, 2] = np.nan
        op = k % 4
        if op == 0:
            add("dense %dx%d" % (h, w), lambda fa=fa, fb=fb: flow.dense(fa, fb, lib=L))
        elif op == 1:
            add("score %dx%d" % (h, w), lambda fa=fa, fb=fb: flow.block_score(fa, fb, block=3, lib=L))
        elif op == 2:
            add("mid %dx%d" % (h, w), lambda fa=fa, fb=fb: flow.inbetween(fa, fb, 0.5, lib=L))
        else:
            zz = np.zeros((h, w), np.float32)
            add("warp %dx%d" % (h, w), lambda fa=fa, zz=zz: flow.warp(fa, zz, zz, lib=L))
        k += 1
    return out[:100]


def main():
    items = cases()
    if len(items) != 100:
        raise AssertionError("expected 100 hostile inputs, got %d" % len(items))
    for name, fn in items:
        try:
            finite_or_error(fn)
        except Exception as exc:
            raise AssertionError("%s crashed: %s" % (name, exc))
    print("100 hostile inputs passed")


if __name__ == "__main__":
    main()
