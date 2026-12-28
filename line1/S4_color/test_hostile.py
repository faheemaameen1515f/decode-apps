"""100 hostile inputs for S4_color. Each case must return a finite result or a clean error."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import color  # noqa: E402


def lib():
    if sys.platform.startswith("win"):
        path = HERE / "color.dll"
    elif sys.platform == "darwin":
        path = HERE / "color.dylib"
    else:
        path = HERE / "color.so"
    return color.load_lib(path)


def finite_or_error(fn):
    try:
        out = fn()
    except (color.ColorError, ValueError, TypeError, OverflowError):
        return
    if isinstance(out, np.ndarray) and out.dtype == np.float32 and not np.isfinite(out).all():
        raise AssertionError("non-finite output")


def cases():
    L = lib()
    pic = np.zeros((2, 4, 4), np.float32)
    pic[:, :, :3] = 0.4
    pic[:, :, 3] = 1
    out = []

    def add(name, fn):
        out.append((name, fn))

    add("none", lambda: color.grade(None, lib=L))
    add("list", lambda: color.grade([[0]], lib=L))
    add("dtype", lambda: color.grade(pic.astype(np.float64), lib=L))
    add("ndim", lambda: color.grade(np.zeros((4,), np.float32), lib=L))
    add("empty", lambda: color.grade(np.zeros((0, 2, 4), np.float32), lib=L))
    add("threads 0", lambda: color.grade(pic, threads=0, lib=L))
    add("threads text", lambda: color.grade(pic, threads="चार", lib=L))
    add("one pixel", lambda: color.grade(np.ones((1, 1, 4), np.float32), lib=L))
    add("1xN odd yuv", lambda: color.rgb_to_yuv(np.ones((1, 8, 4), np.float32), lib=L))
    nan = pic.copy(); nan[0, 0, 0] = np.nan
    add("nan pixel", lambda: color.grade(nan, exposure=1.0, lib=L))
    inf = pic.copy(); inf[0, 0, 1] = np.inf
    add("inf pixel", lambda: color.rgb_to_yuv(np.pad(inf, ((0, 0), (0, 0), (0, 0))), lib=L))
    add("exposure nan", lambda: color.grade(pic, exposure=float("nan"), lib=L))
    add("exposure inf", lambda: color.grade(pic, exposure=float("inf"), lib=L))
    add("gamma text", lambda: color.grade(pic, gamma_r="एक", lib=L))
    add("curve short", lambda: color.grade(pic, curve_m=np.zeros(10, np.float32), lib=L))
    curve = np.linspace(0, 1, 256).astype(np.float32); curve[3] = np.nan
    add("curve nan", lambda: color.grade(pic, curve_r=curve, lib=L))
    add("lut size 8", lambda: color.grade(pic, lut=np.zeros((8, 8, 8, 3), np.float32), lib=L))
    lut = np.zeros((17, 17, 17, 3), np.float32); lut[0, 0, 0, 0] = np.nan
    add("lut nan", lambda: color.grade(pic, lut=lut, lib=L))
    add("lut none shape", lambda: color.grade(pic, lut=np.zeros((17, 17, 3), np.float32), lib=L))
    add("yuv odd", lambda: color.rgb_to_yuv(pic[:, :3], lib=L))
    add("yuv hindi fmt", lambda: color.rgb_to_yuv(pic, fmt="एनवी", lib=L))
    add("yuv emoji matrix", lambda: color.rgb_to_yuv(pic, matrix="🙂", lib=L))
    add("yuv buf none", lambda: color.yuv_to_rgb(None, 4, 2, lib=L))
    add("yuv buf short", lambda: color.yuv_to_rgb(np.zeros(3, np.uint8), 4, 2, lib=L))
    add("yuv huge", lambda: color.yuv_to_rgb(np.zeros(16, np.uint8), 10**9, 10**9, lib=L))
    add("yuv text size", lambda: color.yuv_to_rgb(np.zeros(16, np.uint8), "चार", 2, lib=L))
    add("fortran", lambda: color.grade(np.asfortranarray(pic), lib=L))
    add("slice", lambda: color.grade(np.zeros((2, 8, 4), np.float32)[:, ::2], lib=L))
    raw = np.zeros(pic.nbytes + 8, np.uint8)
    view = np.ndarray(pic.shape, np.float32, buffer=raw, offset=4)
    view[:] = pic
    add("unaligned", lambda: color.grade(view, saturation=0.5, lib=L))
    add("alpha 0", lambda: color.grade(np.array([[[0.2, 0.2, 0.2, 0.0]]], np.float32), exposure=2.0, lib=L))
    add("seed huge", lambda: color.grade(pic, grain=0.1, seed=2**40, lib=L))
    yuv = color.rgb_to_yuv(pic, lib=L)
    add("yuv roundtrip", lambda: color.yuv_to_rgb(yuv, 4, 2, lib=L))
    add("p010", lambda: color.yuv_to_rgb(color.rgb_to_yuv(pic, fmt="p010", lib=L), 4, 2, fmt="p010", lib=L))
    add("i420 full", lambda: color.rgb_to_yuv(pic, fmt="i420", yuv_range="full", matrix="bt601", lib=L))

    k = 0
    while len(out) < 100:
        h = 2 + 2 * (k % 3)
        w = 2 + 2 * ((k * 2) % 4)
        src = np.full((h, w, 4), (k % 10) / 10.0, np.float32)
        src[:, :, 3] = 1.0
        if k % 9 == 0:
            src[0, 0, 0] = np.nan
        if k % 3 == 0:
            add("grade %dx%d" % (h, w), lambda src=src, k=k: color.grade(src, exposure=(k % 5) - 2, saturation=0.8, lib=L))
        elif k % 3 == 1:
            add("yuv %dx%d" % (h, w), lambda src=src: color.rgb_to_yuv(src, lib=L))
        else:
            add("back %dx%d" % (h, w), lambda src=src, w=w, h=h: color.yuv_to_rgb(color.rgb_to_yuv(src, lib=L), w, h, lib=L))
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
