"""100 hostile inputs for S3_blur. Each case must return a finite result or a clean error."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blur  # noqa: E402


def lib():
    if sys.platform.startswith("win"):
        path = HERE / "blur.dll"
    elif sys.platform == "darwin":
        path = HERE / "blur.dylib"
    else:
        path = HERE / "blur.so"
    return blur.load_lib(path)


def finite_or_error(fn):
    try:
        out = fn()
    except (blur.BlurError, ValueError, TypeError, OverflowError):
        return
    if isinstance(out, np.ndarray) and out.dtype == np.float32 and not np.isfinite(out).all():
        raise AssertionError("non-finite output")


def cases():
    L = lib()
    pic = np.zeros((2, 3, 4), np.float32)
    pic[:, :, 3] = 1
    out = []

    def add(name, fn):
        out.append((name, fn))

    add("none", lambda: blur.gaussian(None, 1.0, lib=L))
    add("list", lambda: blur.box([[0]], 1.0, lib=L))
    add("dtype", lambda: blur.gaussian(pic.astype(np.float64), 1.0, lib=L))
    add("ndim", lambda: blur.median(np.zeros((4,), np.float32), 3, lib=L))
    add("empty", lambda: blur.box(np.zeros((0, 2, 4), np.float32), 1.0, lib=L))
    add("threads 0", lambda: blur.gaussian(pic, 1.0, threads=0, lib=L))
    add("threads text", lambda: blur.box(pic, 1.0, threads="चार", lib=L))
    add("one pixel", lambda: blur.gaussian(np.ones((1, 1, 4), np.float32), 1.5, lib=L))
    add("1xN", lambda: blur.box(np.ones((1, 17, 4), np.float32), 2.0, lib=L))
    add("Nx1", lambda: blur.median(np.ones((13, 1, 4), np.float32), 3, lib=L))
    nan = pic.copy(); nan[0, 0, 0] = np.nan
    add("nan", lambda: blur.gaussian(nan, 1.0, lib=L))
    inf = pic.copy(); inf[0, 0, 1] = np.inf
    add("inf", lambda: blur.box(inf, 1.0, lib=L))
    add("radius nan", lambda: blur.gaussian(pic, float("nan"), lib=L))
    add("radius inf", lambda: blur.box(pic, float("inf"), lib=L))
    add("radius huge", lambda: blur.gaussian(pic, 1.0e9, lib=L))
    add("radius neg", lambda: blur.box(pic, -1.0, lib=L))
    add("radius zero gauss", lambda: blur.gaussian(pic, 0.0, lib=L))
    add("edge hindi", lambda: blur.gaussian(pic, 1.0, edge="दोहरा", lib=L))
    add("edge emoji", lambda: blur.box(pic, 1.0, edge="🙂", lib=L))
    add("median 4", lambda: blur.median(pic, 4, lib=L))
    add("median text", lambda: blur.median(pic, "पाँच", lib=L))
    add("angle nan", lambda: blur.directional(pic, 2.0, float("nan"), lib=L))
    add("radial nan centre", lambda: blur.radial(pic, 0.2, float("nan"), 1.0, lib=L))
    add("zoom huge", lambda: blur.zoom(pic, 1.0e20, 1.0, 1.0, lib=L))
    add("unsharp amount inf", lambda: blur.unsharp(pic, 1.0, float("inf"), lib=L))
    add("glow radius huge", lambda: blur.glow(pic, 0.5, 400.0, 1.0, lib=L))
    add("fortran", lambda: blur.gaussian(np.asfortranarray(pic), 1.0, lib=L))
    add("slice", lambda: blur.box(np.zeros((2, 6, 4), np.float32)[:, ::2], 1.0, lib=L))
    raw = np.zeros(pic.nbytes + 8, np.uint8)
    view = np.ndarray(pic.shape, np.float32, buffer=raw, offset=4)
    view[:] = pic
    add("unaligned", lambda: blur.median(view, 3, lib=L))
    add("transparent edge", lambda: blur.gaussian(pic, 1.0, edge="transparent", lib=L))
    add("box radius 0", lambda: blur.box(pic, 0.0, lib=L))

    k = 0
    ops = ("gaussian", "box", "median", "directional", "radial", "zoom", "unsharp", "glow")
    while len(out) < 100:
        h = 1 + (k % 4)
        w = 1 + ((k * 3) % 6)
        src = np.full((h, w, 4), (k % 10) / 10.0, np.float32)
        src[:, :, 3] = 1.0
        if k % 11 == 0:
            src[0, 0, 2] = np.nan
        op = ops[k % len(ops)]
        if op == "gaussian":
            add("g %dx%d" % (h, w), lambda src=src: blur.gaussian(src, 1.2, lib=L))
        elif op == "box":
            add("b %dx%d" % (h, w), lambda src=src: blur.box(src, 1.0, edge="transparent", lib=L))
        elif op == "median":
            add("m %dx%d" % (h, w), lambda src=src: blur.median(src, 3 if k % 2 == 0 else 5, lib=L))
        elif op == "directional":
            add("d %dx%d" % (h, w), lambda src=src: blur.directional(src, 2.0, 30.0, lib=L))
        elif op == "radial":
            add("r %dx%d" % (h, w), lambda src=src: blur.radial(src, 0.3, 0.5, 0.5, lib=L))
        elif op == "zoom":
            add("z %dx%d" % (h, w), lambda src=src: blur.zoom(src, 0.2, 0.5, 0.5, lib=L))
        elif op == "unsharp":
            add("u %dx%d" % (h, w), lambda src=src: blur.unsharp(src, 1.0, 0.5, lib=L))
        else:
            add("glow %dx%d" % (h, w), lambda src=src: blur.glow(src, 0.2, 1.0, 0.8, lib=L))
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
