"""100 hostile inputs for S1_pixels. Each case must return a finite result or a clean error."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pixels  # noqa: E402


def lib():
    if sys.platform.startswith("win"):
        path = HERE / "pixels.dll"
    elif sys.platform == "darwin":
        path = HERE / "pixels.dylib"
    else:
        path = HERE / "pixels.so"
    return pixels.load_lib(path)


def finite_or_error(fn):
    try:
        out = fn()
    except (pixels.PixelsError, ValueError, TypeError, OverflowError):
        return
    if isinstance(out, np.ndarray):
        if out.dtype == np.float32 and not np.isfinite(out).all():
            raise AssertionError("non-finite output")


def cases():
    L = lib()
    pic = np.zeros((2, 3, 4), np.float32)
    pic[:, :, 3] = 1
    u8 = np.zeros((2, 3, 4), np.uint8)
    out = []

    def add(name, fn):
        out.append((name, fn))

    add("none src", lambda: pixels.u8_to_f32(None, lib=L))
    add("list src", lambda: pixels.u8_to_f32([[0, 0, 0, 0]], lib=L))
    add("wrong dtype", lambda: pixels.u8_to_f32(pic, lib=L))
    add("wrong ndim", lambda: pixels.premultiply(np.zeros((4,), np.float32), lib=L))
    add("zero height", lambda: pixels.premultiply(np.zeros((0, 2, 4), np.float32), lib=L))
    add("zero width", lambda: pixels.premultiply(np.zeros((2, 0, 4), np.float32), lib=L))
    add("threads 0", lambda: pixels.premultiply(pic, threads=0, lib=L))
    add("threads negative", lambda: pixels.premultiply(pic, threads=-3, lib=L))
    add("threads text", lambda: pixels.premultiply(pic, threads="चार", lib=L))
    add("one pixel", lambda: pixels.u8_to_f32(np.array([[[255, 0, 128, 255]]], np.uint8), lib=L))
    add("1xN", lambda: pixels.premultiply(np.ones((1, 17, 4), np.float32), lib=L))
    add("Nx1", lambda: pixels.unpremultiply(np.ones((13, 1, 4), np.float32), lib=L))
    nan = pic.copy(); nan[0, 0, 0] = np.nan
    add("nan pixel", lambda: pixels.srgb_to_linear(nan, lib=L))
    inf = pic.copy(); inf[0, 0, 1] = np.inf
    add("inf pixel", lambda: pixels.linear_to_srgb(inf, lib=L))
    ninf = pic.copy(); ninf[0, 0, 2] = -np.inf
    add("neg inf", lambda: pixels.f32_to_u8(ninf, lib=L))
    neg = pic.copy(); neg[0, 0] = [-0.2, 1.4, 0.1, 1.0]
    add("out of range", lambda: pixels.f32_to_u8(neg, lib=L))
    add("alpha 0 leftover", lambda: pixels.unpremultiply(np.array([[[0.2, 0.2, 0.2, 0.0]]], np.float32), lib=L))
    add("fortran", lambda: pixels.premultiply(np.asfortranarray(pic), lib=L))
    add("slice", lambda: pixels.premultiply(np.zeros((2, 6, 4), np.float32)[:, ::2], lib=L))
    raw = np.zeros(pic.nbytes + 8, np.uint8)
    view = np.ndarray(pic.shape, np.float32, buffer=raw, offset=4)
    view[:] = pic
    add("unaligned", lambda: pixels.srgb_to_linear(view, lib=L))
    add("u8 one word", lambda: pixels.f32_to_u8(np.zeros((1, 1, 4), np.float32), lib=L))
    add("blend unknown mode", lambda: pixels.blend(pic.copy(), pic, mode="नो मोड", lib=L))
    add("blend emoji mode", lambda: pixels.blend(pic.copy(), pic, mode="🙂", lib=L))
    add("blend mode 99", lambda: pixels.blend(pic.copy(), pic, mode=99, lib=L))
    add("blend mode -1", lambda: pixels.blend(pic.copy(), pic, mode=-1, lib=L))
    add("opacity nan", lambda: pixels.blend(pic.copy(), pic, opacity=float("nan"), lib=L))
    add("opacity inf", lambda: pixels.blend(pic.copy(), pic, opacity=float("inf"), lib=L))
    add("opacity negative", lambda: pixels.blend(pic.copy(), pic, opacity=-1.0, lib=L))
    add("rect negative", lambda: pixels.blend(pic.copy(), pic, rect=(0, 0, -1, 2), lib=L))
    add("rect short", lambda: pixels.blend(pic.copy(), pic, rect=(0, 0, 1), lib=L))
    add("rect outside", lambda: pixels.blend(pic.copy(), pic, rect=(50, 50, 2, 2), lib=L))
    add("dst_xy negative", lambda: pixels.blend(pic.copy(), pic, dst_xy=(-4, -2), lib=L))
    add("matte wrong size", lambda: pixels.blend(pic.copy(), pic, matte=np.ones((1, 1), np.float32), lib=L))
    add("matte nan", lambda: pixels.blend(pic.copy(), pic, matte=np.full((2, 3), np.nan, np.float32), lib=L))
    add("src dst same", lambda: pixels.blend(pic, pic, lib=L))
    add("seed huge", lambda: pixels.blend(pic.copy(), pic, mode="dissolve", seed=2**40, lib=L))
    add("frame negative", lambda: pixels.blend(pic.copy(), pic, mode="dancing_dissolve", frame=-9, lib=L))
    add("empty blend rect", lambda: pixels.blend(pic.copy(), pic, rect=(0, 0, 0, 0), lib=L))

    # fill to 100 with size, mode, and value variants
    modes = list(pixels.MODE_NAMES)
    k = 0
    while len(out) < 100:
        h = 1 + (k % 5)
        w = 1 + ((k * 3) % 7)
        src = np.full((h, w, 4), (k % 10) / 10.0, np.float32)
        src[:, :, 3] = 0.0 if k % 11 == 0 else 1.0
        if k % 13 == 0:
            src[0, 0, 0] = np.nan
        dst = np.zeros((h + 1, w + 1, 4), np.float32)
        mode = modes[k % len(modes)]
        add("blend %s %dx%d" % (mode, h, w), lambda dst=dst, src=src, mode=mode: pixels.blend(dst, src, mode=mode, opacity=0.5, lib=L))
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
