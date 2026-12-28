"""100 hostile inputs for S5_raster. Each case must return a finite result or a clean error."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import raster  # noqa: E402


def lib():
    if sys.platform.startswith("win"):
        path = HERE / "raster.dll"
    elif sys.platform == "darwin":
        path = HERE / "raster.dylib"
    else:
        path = HERE / "raster.so"
    return raster.load_lib(path)


def rect(x, y, w, h):
    return [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]


def finite_or_error(fn):
    try:
        out = fn()
    except (raster.RasterError, ValueError, TypeError, OverflowError):
        return
    if isinstance(out, np.ndarray) and out.dtype == np.float32 and not np.isfinite(out).all():
        raise AssertionError("non-finite output")


def cases():
    L = lib()
    color = [1, 0, 0, 1]
    out = []

    def add(name, fn):
        out.append((name, fn))

    add("none dst", lambda: raster.fill(None, rect(0, 0, 1, 1), color, lib=L))
    add("list dst", lambda: raster.fill([[0]], rect(0, 0, 1, 1), color, lib=L))
    add("dtype", lambda: raster.fill(np.zeros((2, 2, 4), np.float64), rect(0, 0, 1, 1), color, lib=L))
    add("empty", lambda: raster.fill(np.zeros((0, 2, 4), np.float32), rect(0, 0, 1, 1), color, lib=L))
    add("threads 0", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), rect(0, 0, 1, 1), color, threads=0, lib=L))
    add("threads text", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), rect(0, 0, 1, 1), color, threads="चार", lib=L))
    add("one pixel", lambda: raster.fill(np.zeros((1, 1, 4), np.float32), rect(0, 0, 1, 1), color, lib=L))
    add("1xN", lambda: raster.fill(np.zeros((1, 17, 4), np.float32), rect(0, 0, 8, 1), color, lib=L))
    add("Nx1", lambda: raster.stroke(np.zeros((13, 1, 4), np.float32), [("M", 0, 0), ("L", 0, 12)], color, 1.0, lib=L))
    add("path none", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), None, color, lib=L))
    add("path empty", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), [], color, lib=L))
    add("hindi cmd", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), [("रेखा", 0, 0)], color, lib=L))
    add("emoji cmd", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), [("🙂", 0, 0)], color, lib=L))
    add("short move", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), [("M", 1)], color, lib=L))
    add("nan point", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), [("M", float("nan"), 0), ("L", 1, 1), ("Z",)], color, lib=L))
    add("huge point", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), rect(1.0e20, 0, 1, 1), color, lib=L))
    add("color short", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), rect(0, 0, 1, 1), [1, 0], lib=L))
    add("color nan", lambda: raster.fill(np.zeros((2, 2, 4), np.float32), rect(0, 0, 1, 1), [float("nan"), 0, 0, 1], lib=L))
    nan_dst = np.zeros((2, 2, 4), np.float32); nan_dst[0, 0, 0] = np.nan
    add("nan dst", lambda: raster.fill(nan_dst, rect(0, 0, 1, 1), color, lib=L))
    add("feather nan", lambda: raster.fill(np.zeros((3, 3, 4), np.float32), rect(0, 0, 2, 2), color, feather=float("nan"), lib=L))
    add("feather huge", lambda: raster.fill(np.zeros((3, 3, 4), np.float32), rect(0, 0, 2, 2), color, feather=1000, lib=L))
    add("clip short", lambda: raster.fill(np.zeros((3, 3, 4), np.float32), rect(0, 0, 2, 2), color, clip=(0, 0), lib=L))
    add("grad hindi", lambda: raster.fill(np.zeros((3, 3, 4), np.float32), rect(0, 0, 2, 2), color, gradient={"type": "रैखिक"}, lib=L))
    add("grad missing", lambda: raster.fill(np.zeros((3, 3, 4), np.float32), rect(0, 0, 2, 2), color, gradient={"type": "linear"}, lib=L))
    add("width nan", lambda: raster.stroke(np.zeros((3, 3, 4), np.float32), [("M", 0, 0), ("L", 2, 2)], color, float("nan"), lib=L))
    add("width huge", lambda: raster.stroke(np.zeros((3, 3, 4), np.float32), [("M", 0, 0), ("L", 2, 2)], color, 1.0e9, lib=L))
    add("cap hindi", lambda: raster.stroke(np.zeros((3, 3, 4), np.float32), [("M", 0, 0), ("L", 2, 2)], color, 1.0, cap="गोल", lib=L))
    add("join emoji", lambda: raster.stroke(np.zeros((3, 3, 4), np.float32), [("M", 0, 1), ("L", 1, 0), ("L", 2, 1)], color, 1.0, join="🙂", lib=L))
    add("dash nan", lambda: raster.stroke(np.zeros((3, 3, 4), np.float32), [("M", 0, 0), ("L", 2, 0)], color, 1.0, dashes=[1, float("nan")], lib=L))
    add("dash empty", lambda: raster.stroke(np.zeros((3, 3, 4), np.float32), [("M", 0, 0), ("L", 2, 0)], color, 1.0, dashes=[], lib=L))
    add("even odd", lambda: raster.fill(np.zeros((4, 4, 4), np.float32), rect(0.5, 0.5, 2, 2), color, even_odd=True, lib=L))
    add("cubic", lambda: raster.fill(np.zeros((4, 4, 4), np.float32), [("M", 0, 0), ("C", 1, 0, 2, 1, 3, 3), ("Z",)], color, lib=L))
    add("fortran", lambda: raster.fill(np.asfortranarray(np.zeros((3, 3, 4), np.float32)), rect(0, 0, 2, 2), color, lib=L))
    raw = np.zeros(3 * 3 * 4 * 4 + 8, np.uint8)
    view = np.ndarray((3, 3, 4), np.float32, buffer=raw, offset=4)
    view[:] = 0
    add("unaligned", lambda: raster.fill(view, rect(0, 0, 2, 2), color, lib=L))
    add("linear grad", lambda: raster.fill(np.zeros((4, 4, 4), np.float32), rect(0, 0, 3, 3), color, gradient={"type": "linear", "p0": (0, 0), "p1": (3, 0), "c0": (1, 0, 0, 1), "c1": (0, 0, 1, 1)}, lib=L))
    add("radial grad", lambda: raster.fill(np.zeros((4, 4, 4), np.float32), rect(0, 0, 3, 3), color, gradient={"type": "radial", "cx": 2, "cy": 2, "r": 2, "c0": (1, 1, 1, 1), "c1": (0, 0, 0, 0)}, lib=L))

    k = 0
    while len(out) < 100:
        h = 1 + (k % 5)
        w = 1 + ((k * 3) % 6)
        dst = np.zeros((h, w, 4), np.float32)
        if k % 2 == 0:
            add("fill %dx%d" % (h, w), lambda dst=dst, w=w, h=h: raster.fill(dst, rect(0, 0, max(w - 0.25, 0.25), max(h - 0.25, 0.25)), color, lib=L))
        else:
            add("stroke %dx%d" % (h, w), lambda dst=dst, w=w, h=h: raster.stroke(dst, [("M", 0, 0), ("L", w, h)], color, 1.0, cap="round", lib=L))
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
