"""100 hostile inputs for S2_warp. Each case must return a finite result or a clean error."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import warp  # noqa: E402


def lib():
    if sys.platform.startswith("win"):
        path = HERE / "warp.dll"
    elif sys.platform == "darwin":
        path = HERE / "warp.dylib"
    else:
        path = HERE / "warp.so"
    return warp.load_lib(path)


def finite_or_error(fn):
    try:
        out = fn()
    except (warp.WarpError, ValueError, TypeError, OverflowError):
        return
    arrays = out if isinstance(out, tuple) else (out,)
    for item in arrays:
        if isinstance(item, np.ndarray) and item.dtype == np.float32 and not np.isfinite(item).all():
            raise AssertionError("non-finite output")


def cases():
    L = lib()
    pic = np.zeros((2, 3, 4), np.float32)
    pic[:, :, 3] = 1
    eye = np.eye(3, dtype=np.float32)
    out = []

    def add(name, fn):
        out.append((name, fn))

    add("none src", lambda: warp.warp(None, eye, lib=L))
    add("list src", lambda: warp.warp([[0]], eye, lib=L))
    add("wrong dtype", lambda: warp.warp(pic.astype(np.float64), eye, lib=L))
    add("wrong ndim", lambda: warp.warp(np.zeros((4,), np.float32), eye, lib=L))
    add("zero height", lambda: warp.warp(np.zeros((0, 2, 4), np.float32), eye, lib=L))
    add("zero width", lambda: warp.warp(np.zeros((2, 0, 4), np.float32), eye, lib=L))
    add("threads 0", lambda: warp.warp(pic, eye, threads=0, lib=L))
    add("threads negative", lambda: warp.warp(pic, eye, threads=-2, lib=L))
    add("threads text", lambda: warp.warp(pic, eye, threads="चार", lib=L))
    add("one pixel", lambda: warp.warp(np.ones((1, 1, 4), np.float32), eye, lib=L))
    add("1xN", lambda: warp.warp(np.ones((1, 17, 4), np.float32), eye, lib=L))
    add("Nx1", lambda: warp.warp(np.ones((13, 1, 4), np.float32), eye, lib=L))
    nan = pic.copy(); nan[0, 0, 0] = np.nan
    add("nan pixel", lambda: warp.warp(nan, eye, lib=L))
    inf = pic.copy(); inf[0, 0, 1] = np.inf
    add("inf pixel", lambda: warp.warp(inf, eye, filter="bicubic", lib=L))
    add("filter hindi", lambda: warp.warp(pic, eye, filter="निकट", lib=L))
    add("filter emoji", lambda: warp.warp(pic, eye, filter="🙂", lib=L))
    add("filter 9", lambda: warp.warp(pic, eye, filter=9, lib=L))
    add("matrix none", lambda: warp.warp(pic, None, lib=L))
    add("matrix 2x2", lambda: warp.warp(pic, np.eye(2, dtype=np.float32), lib=L))
    badm = eye.copy(); badm[0, 0] = np.nan
    add("matrix nan", lambda: warp.warp(pic, badm, lib=L))
    add("singular", lambda: warp.warp(pic, np.zeros((3, 3), np.float32), lib=L))
    add("out shape negative", lambda: warp.warp(pic, eye, out_shape=(-1, 3, 4), lib=L))
    add("out shape huge", lambda: warp.warp(pic, eye, out_shape=(10**9, 10**9, 4), lib=L))
    add("out shape short", lambda: warp.warp(pic, eye, out_shape=(2, 3), lib=L))
    add("fortran", lambda: warp.warp(np.asfortranarray(pic), eye, lib=L))
    add("slice", lambda: warp.warp(np.zeros((2, 6, 4), np.float32)[:, ::2], eye, lib=L))
    raw = np.zeros(pic.nbytes + 8, np.uint8)
    view = np.ndarray(pic.shape, np.float32, buffer=raw, offset=4)
    view[:] = pic
    add("unaligned", lambda: warp.warp(view, eye, lib=L))
    add("dst same as src", lambda: warp.warp(pic, eye, dst=pic, lib=L))
    add("remap maps none", lambda: warp.remap(pic, None, None, lib=L))
    add("remap maps 1d", lambda: warp.remap(pic, np.zeros(3, np.float32), np.zeros(3, np.float32), lib=L))
    add("remap maps mismatch", lambda: warp.remap(pic, np.zeros((2, 3), np.float32), np.zeros((2, 2), np.float32), lib=L))
    mx = np.zeros((2, 3), np.float32); my = np.zeros((2, 3), np.float32)
    mx[0, 0] = np.nan
    add("remap nan map", lambda: warp.remap(pic, mx, my, lib=L))
    mx2 = np.full((2, 3), 1.0e30, np.float32); my2 = np.full((2, 3), -1.0e30, np.float32)
    add("remap huge map", lambda: warp.remap(pic, mx2, my2, lib=L))
    add("motion empty", lambda: warp.motion(pic, [], lib=L))
    add("motion none", lambda: warp.motion(pic, None, lib=L))
    add("motion one", lambda: warp.motion(pic, [eye], lib=L))
    add("perspective", lambda: warp.warp(pic, np.array([[1, 0, 0], [0, 1, 0], [0.01, 0, 1]], np.float32), lib=L))
    add("area shrink", lambda: warp.warp(pic, np.array([[2, 0, 0], [0, 2, 0], [0, 0, 1]], np.float32), out_shape=(1, 1, 4), filter="area", lib=L))

    filters = list(warp.FILTER_NAMES)
    k = 0
    while len(out) < 100:
        h = 1 + (k % 5)
        w = 1 + ((k * 3) % 7)
        src = np.full((h, w, 4), (k % 10) / 10.0, np.float32)
        src[:, :, 3] = 1.0
        if k % 13 == 0:
            src[0, 0, 0] = np.nan
        m = np.array([[1, 0, (k % 3) - 1], [0, 1, (k % 2)], [0, 0, 1]], np.float32)
        filt = filters[k % 4]
        add("warp %s %dx%d" % (filt, h, w), lambda src=src, m=m, filt=filt: warp.warp(src, m, filter=filt, lib=L))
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
