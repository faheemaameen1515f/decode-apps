"""Tests for S1_pixels. Each C function is compared with a slow numpy reference."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pixels  # noqa: E402

ALPHA_EPS = 1.0e-8
SRGB_TAB = 8192
FLOAT_TOL = 1.0e-5
AVX_TOL = 1.0e-6


def build_lib(sanitize=False):
    src = HERE / "pixels.c"
    if sys.platform.startswith("win"):
        out = HERE / ("pixels_asan.dll" if sanitize else "pixels.dll")
    elif sys.platform == "darwin":
        out = HERE / ("pixels_asan.dylib" if sanitize else "pixels.dylib")
    else:
        out = HERE / ("pixels_asan.so" if sanitize else "pixels.so")
    gcc = os.environ.get("PIXELS_GCC", r"C:\Users\Docker\winlibs\mingw64\bin\gcc.exe" if sys.platform.startswith("win") else "gcc")
    if sanitize:
        clang = os.environ.get(
            "PIXELS_CLANG",
            r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe"
            if sys.platform.startswith("win")
            else "clang",
        )
        cmd = [clang, "-fsanitize=address,undefined", "-g", "-O1", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    else:
        cmd = [gcc, "-O3", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    if not sys.platform.startswith("win"):
        cmd.insert(-2, "-fPIC")
    print("build:", " ".join(cmd))
    subprocess.check_call(cmd)
    return out


# ---------- numpy references ----------

def ref_u8_to_f32(src):
    return src.astype(np.float32) * np.float32(1.0 / 255.0)


def ref_f32_to_u8(src):
    x = np.clip(src, 0.0, 1.0)
    v = np.floor(x * 255.0 + 0.5).astype(np.int32)
    return np.clip(v, 0, 255).astype(np.uint8)


def ref_premultiply(src):
    out = src.copy()
    a = out[:, :, 3:4]
    out[:, :, :3] = out[:, :, :3] * a
    return out


def ref_unpremultiply(src):
    out = src.copy()
    a = out[:, :, 3]
    mask = a > ALPHA_EPS
    ia = np.zeros_like(a)
    ia[mask] = 1.0 / a[mask]
    out[:, :, 0] = np.where(mask, out[:, :, 0] * ia, 0.0)
    out[:, :, 1] = np.where(mask, out[:, :, 1] * ia, 0.0)
    out[:, :, 2] = np.where(mask, out[:, :, 2] * ia, 0.0)
    return out


def srgb_to_lin_exact(c):
    c = np.asarray(c, dtype=np.float64)
    out = np.empty_like(c)
    lo = c <= 0.0
    hi = c >= 1.0
    mid = ~(lo | hi)
    knee = mid & (c <= 0.04045)
    rest = mid & (c > 0.04045)
    out[lo] = 0.0
    out[hi] = 1.0
    out[knee] = c[knee] / 12.92
    out[rest] = ((c[rest] + 0.055) / 1.055) ** 2.4
    return out


def lin_to_srgb_exact(c):
    c = np.asarray(c, dtype=np.float64)
    out = np.empty_like(c)
    lo = c <= 0.0
    hi = c >= 1.0
    mid = ~(lo | hi)
    knee = mid & (c <= 0.0031308)
    rest = mid & (c > 0.0031308)
    out[lo] = 0.0
    out[hi] = 1.0
    out[knee] = 12.92 * c[knee]
    out[rest] = 1.055 * np.power(c[rest], 1.0 / 2.4) - 0.055
    return out


def table_lerp_py(tab, x):
    x = np.asarray(x, dtype=np.float64)
    out = np.empty_like(x)
    out[x <= 0.0] = 0.0
    out[x >= 1.0] = 1.0
    mid = (x > 0.0) & (x < 1.0)
    t = x[mid] * SRGB_TAB
    i = np.floor(t).astype(np.int32)
    i = np.clip(i, 0, SRGB_TAB - 1)
    f = t - i
    out[mid] = tab[i] + (tab[i + 1] - tab[i]) * f
    return out


def make_tables():
    xs = np.arange(SRGB_TAB + 1, dtype=np.float64) / SRGB_TAB
    return srgb_to_lin_exact(xs), lin_to_srgb_exact(xs)


TAB_S2L, TAB_L2S = make_tables()


def srgb_to_lin_fast(c):
    c = np.asarray(c, dtype=np.float64)
    out = srgb_to_lin_exact(c)
    mid = (c > 0.0) & (c < 1.0)
    out[mid] = table_lerp_py(TAB_S2L, c[mid])
    return out


def lin_to_srgb_fast(c):
    c = np.asarray(c, dtype=np.float64)
    out = lin_to_srgb_exact(c)
    mid = (c > 0.0) & (c < 1.0)
    out[mid] = table_lerp_py(TAB_L2S, c[mid])
    return out


def ref_srgb_to_linear(src):
    straight = ref_unpremultiply(src)
    out = src.copy()
    a = straight[:, :, 3]
    out[:, :, 0] = (srgb_to_lin_fast(straight[:, :, 0]) * a).astype(np.float32)
    out[:, :, 1] = (srgb_to_lin_fast(straight[:, :, 1]) * a).astype(np.float32)
    out[:, :, 2] = (srgb_to_lin_fast(straight[:, :, 2]) * a).astype(np.float32)
    return out


def ref_linear_to_srgb(src):
    straight = ref_unpremultiply(src)
    out = src.copy()
    a = straight[:, :, 3]
    out[:, :, 0] = (lin_to_srgb_fast(straight[:, :, 0]) * a).astype(np.float32)
    out[:, :, 1] = (lin_to_srgb_fast(straight[:, :, 1]) * a).astype(np.float32)
    out[:, :, 2] = (lin_to_srgb_fast(straight[:, :, 2]) * a).astype(np.float32)
    return out


def lum3(rgb):
    return 0.30 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]


def clip_color_one(r, g, b):
    l = 0.30 * r + 0.59 * g + 0.11 * b
    n = min(r, g, b)
    x = max(r, g, b)
    if n < 0.0:
        d = l - n
        if d > 1.0e-12:
            r = l + (r - l) * l / d
            g = l + (g - l) * l / d
            b = l + (b - l) * l / d
        else:
            r = g = b = l
    if x > 1.0:
        d = x - l
        if d > 1.0e-12:
            r = l + (r - l) * (1.0 - l) / d
            g = l + (g - l) * (1.0 - l) / d
            b = l + (b - l) * (1.0 - l) / d
        else:
            r = g = b = l
    return r, g, b


def set_lum_one(r, g, b, l):
    d = l - (0.30 * r + 0.59 * g + 0.11 * b)
    return clip_color_one(r + d, g + d, b + d)


def sat_one(r, g, b):
    return max(r, g, b) - min(r, g, b)


def set_sat_one(r, g, b, s):
    vals = [r, g, b]
    order = sorted(range(3), key=lambda i: vals[i])
    lo, mid, hi = order
    out = [0.0, 0.0, 0.0]
    if vals[hi] > vals[lo]:
        out[mid] = (vals[mid] - vals[lo]) * s / (vals[hi] - vals[lo])
        out[hi] = s
    out[lo] = 0.0
    return out[0], out[1], out[2]


def color_burn(cb, cs):
    if cb >= 1.0:
        return 1.0
    if cs <= 0.0:
        return 0.0
    return 1.0 - min(1.0, (1.0 - cb) / cs)


def classic_color_burn(cb, cs):
    if cs <= 0.0:
        return 0.0
    v = 1.0 - (1.0 - cb) / cs
    return min(1.0, max(0.0, v))


def color_dodge(cb, cs):
    if cb <= 0.0:
        return 0.0
    if cs >= 1.0:
        return 1.0
    return min(1.0, cb / (1.0 - cs))


def classic_color_dodge(cb, cs):
    if cs >= 1.0:
        return 1.0
    v = cb / (1.0 - cs)
    return min(1.0, max(0.0, v))


def soft_light(cb, cs):
    if cs <= 0.5:
        return cb - (1.0 - 2.0 * cs) * cb * (1.0 - cb)
    d = ((16.0 * cb - 12.0) * cb + 4.0) * cb if cb <= 0.25 else cb ** 0.5
    return cb + (2.0 * cs - 1.0) * (d - cb)


def hard_light(cb, cs):
    if cs <= 0.5:
        return 2.0 * cb * cs
    return 1.0 - 2.0 * (1.0 - cb) * (1.0 - cs)


def vivid_light(cb, cs):
    if cs <= 0.5:
        return color_burn(cb, 2.0 * cs)
    return color_dodge(cb, 2.0 * (cs - 0.5))


def pin_light(cb, cs):
    if cs <= 0.5:
        return min(cb, 2.0 * cs)
    return max(cb, 2.0 * (cs - 0.5))


def blend_channel(mode, cb, cs):
    if mode == pixels.MODE_DARKEN:
        return min(cb, cs)
    if mode == pixels.MODE_MULTIPLY:
        return cb * cs
    if mode == pixels.MODE_COLOR_BURN:
        return color_burn(cb, cs)
    if mode == pixels.MODE_CLASSIC_COLOR_BURN:
        return classic_color_burn(cb, cs)
    if mode == pixels.MODE_LINEAR_BURN:
        return cb + cs - 1.0
    if mode == pixels.MODE_ADD:
        return cb + cs
    if mode == pixels.MODE_LIGHTEN:
        return max(cb, cs)
    if mode == pixels.MODE_SCREEN:
        return cb + cs - cb * cs
    if mode == pixels.MODE_COLOR_DODGE:
        return color_dodge(cb, cs)
    if mode == pixels.MODE_CLASSIC_COLOR_DODGE:
        return classic_color_dodge(cb, cs)
    if mode == pixels.MODE_LINEAR_DODGE:
        return min(1.0, cb + cs)
    if mode == pixels.MODE_OVERLAY:
        return hard_light(cs, cb)
    if mode == pixels.MODE_SOFT_LIGHT:
        return soft_light(cb, cs)
    if mode == pixels.MODE_HARD_LIGHT:
        return hard_light(cb, cs)
    if mode == pixels.MODE_LINEAR_LIGHT:
        return cb + 2.0 * cs - 1.0
    if mode == pixels.MODE_VIVID_LIGHT:
        return vivid_light(cb, cs)
    if mode == pixels.MODE_PIN_LIGHT:
        return pin_light(cb, cs)
    if mode == pixels.MODE_HARD_MIX:
        return 0.0 if vivid_light(cb, cs) < 0.5 else 1.0
    if mode == pixels.MODE_EXCLUSION:
        return cb + cs - 2.0 * cb * cs
    if mode == pixels.MODE_SUBTRACT:
        return cb - cs
    if mode == pixels.MODE_DIVIDE:
        if cs == 0.0:
            return 0.0 if cb == 0.0 else 1.0
        return cb / cs
    return cs


def blend_rgb(mode, cb, cs):
    if mode == pixels.MODE_DARKER_COLOR:
        return cs if lum3(cs) < lum3(cb) else cb
    if mode == pixels.MODE_LIGHTER_COLOR:
        return cs if lum3(cs) > lum3(cb) else cb
    if mode == pixels.MODE_HUE:
        r, g, b = set_sat_one(cs[0], cs[1], cs[2], sat_one(cb[0], cb[1], cb[2]))
        return np.array(set_lum_one(r, g, b, lum3(cb)), dtype=np.float64)
    if mode == pixels.MODE_SATURATION:
        r, g, b = set_sat_one(cb[0], cb[1], cb[2], sat_one(cs[0], cs[1], cs[2]))
        return np.array(set_lum_one(r, g, b, lum3(cb)), dtype=np.float64)
    if mode == pixels.MODE_COLOR:
        return np.array(set_lum_one(cs[0], cs[1], cs[2], lum3(cb)), dtype=np.float64)
    if mode == pixels.MODE_LUMINOSITY:
        return np.array(set_lum_one(cb[0], cb[1], cb[2], lum3(cs)), dtype=np.float64)
    if mode == pixels.MODE_CLASSIC_DIFFERENCE:
        return np.abs(cb - cs)
    if mode == pixels.MODE_DIFFERENCE:
        return np.abs(np.clip(cb, 0.0, 1.0) - np.clip(cs, 0.0, 1.0))
    return np.array(
        [blend_channel(mode, cb[0], cs[0]), blend_channel(mode, cb[1], cs[1]), blend_channel(mode, cb[2], cs[2])],
        dtype=np.float64,
    )


def unpremul_one(p):
    a = float(p[3])
    if a > ALPHA_EPS:
        return np.array([p[0] / a, p[1] / a, p[2] / a, a], dtype=np.float64)
    return np.array([0.0, 0.0, 0.0, a], dtype=np.float64)


def composite_over(dst_p, src_straight, src_a, blended):
    dst_s = unpremul_one(dst_p)
    ab = dst_s[3]
    ao = src_a + ab * (1.0 - src_a)
    out = np.zeros(4, dtype=np.float64)
    out[3] = ao
    if ao > ALPHA_EPS:
        for i in range(3):
            cs = src_straight[i]
            cb = dst_s[i]
            b = cs if blended is None else blended[i]
            out[i] = src_a * (1.0 - ab) * cs + src_a * ab * b + (1.0 - src_a) * ab * cb
    return out


def hash_u32(x):
    x = int(x) & 0xFFFFFFFF
    x ^= x >> 16
    x = (x * 0x7FEB352D) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 0x846CA68B) & 0xFFFFFFFF
    x ^= x >> 16
    return x


def hash01(x, y, seed):
    h = int(seed) & 0xFFFFFFFF
    h ^= ((int(x) & 0xFFFFFFFF) * 0x9E3779B9) & 0xFFFFFFFF
    h ^= ((int(y) & 0xFFFFFFFF) * 0x85EBCA6B) & 0xFFFFFFFF
    h = hash_u32(h)
    return float(h >> 8) * (1.0 / 16777216.0)


def ref_blend(dst, src, mode, opacity=1.0, matte=None, rect=None, dst_xy=(0, 0), seed=0, frame=0):
    dst = dst.copy()
    dst_h, dst_w = dst.shape[:2]
    src_h, src_w = src.shape[:2]
    dst_x, dst_y = dst_xy
    if rect is None:
        rx, ry, rw, rh = 0, 0, dst_w, dst_h
    else:
        rx, ry, rw, rh = rect
    x0, y0 = max(rx, 0), max(ry, 0)
    x1, y1 = min(rx + rw, dst_w), min(ry + rh, dst_h)
    if mode == pixels.MODE_DANCING_DISSOLVE:
        seed = hash_u32((int(seed) & 0xFFFFFFFF) ^ (((int(frame) & 0xFFFFFFFF) * 0x9E3779B9) & 0xFFFFFFFF))
    opacity = float(opacity)
    if opacity > 1.0:
        opacity = 1.0
    for y in range(y0, y1):
        for x in range(x0, x1):
            sx, sy = x - dst_x, y - dst_y
            if sx < 0 or sy < 0 or sx >= src_w or sy >= src_h:
                continue
            if not (opacity > 0.0):
                continue
            mat = 1.0
            if matte is not None:
                mat = float(matte[sy, sx])
                if not (mat > 0.0):
                    mat = 0.0
                if mat > 1.0:
                    mat = 1.0
            sp = src[sy, sx].astype(np.float64)
            src_p = sp * opacity * mat
            src_s = unpremul_one(src_p)
            as_ = src_s[3]
            dp = dst[y, x].astype(np.float64)
            if mode in (pixels.MODE_DISSOLVE, pixels.MODE_DANCING_DISSOLVE):
                if hash01(x, y, seed) >= as_:
                    continue
                if not (sp[3] > 0.0):
                    continue
                src_s = unpremul_one(sp)
                out = composite_over(dp, src_s, 1.0, None)
                dst[y, x] = out.astype(np.float32)
                continue
            if mode == pixels.MODE_STENCIL_ALPHA:
                dst[y, x] = (dp * as_).astype(np.float32)
                continue
            if mode == pixels.MODE_SILHOUETTE_ALPHA:
                dst[y, x] = (dp * (1.0 - as_)).astype(np.float32)
                continue
            if mode in (pixels.MODE_STENCIL_LUMA, pixels.MODE_SILHOUETTE_LUMA):
                luma = lum3(src_s) * as_
                f = luma if mode == pixels.MODE_STENCIL_LUMA else (1.0 - luma)
                dst[y, x] = (dp * f).astype(np.float32)
                continue
            if mode == pixels.MODE_ALPHA_ADD:
                a = dp[3] + src_p[3]
                out = dp.copy()
                out[0] += src_p[0]
                out[1] += src_p[1]
                out[2] += src_p[2]
                out[3] = 1.0 if a > 1.0 else a
                out[0] = min(out[0], out[3])
                out[1] = min(out[1], out[3])
                out[2] = min(out[2], out[3])
                dst[y, x] = out.astype(np.float32)
                continue
            if mode == pixels.MODE_LUMINESCENT_PREMUL:
                out = dp.copy()
                out[0] += src_p[0]
                out[1] += src_p[1]
                out[2] += src_p[2]
                out[3] += src_p[3]
                if out[3] > 1.0:
                    out[3] = 1.0
                dst[y, x] = out.astype(np.float32)
                continue
            if as_ <= 0.0:
                continue
            if mode == pixels.MODE_NORMAL:
                out = composite_over(dp, src_s, as_, None)
            else:
                dst_s = unpremul_one(dp)
                blended = blend_rgb(mode, dst_s[:3], src_s[:3])
                out = composite_over(dp, src_s, as_, blended)
            dst[y, x] = out.astype(np.float32)
    return dst


# ---------- helpers ----------

def rand_u8(h, w, rng):
    return rng.integers(0, 256, size=(h, w, 4), dtype=np.uint8)


def rand_premul(h, w, rng):
    straight = rng.random((h, w, 4), dtype=np.float32)
    straight[:, :, 3] = rng.random((h, w), dtype=np.float32)
    return ref_premultiply(straight)


def maxdiff(a, b):
    return float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64))))


def close_enough(a, b, atol=FLOAT_TOL, rtol=1.0e-5):
    return bool(np.allclose(a, b, atol=atol, rtol=rtol, equal_nan=False))


def sizes_200(rng):
    sizes = [(1, 1), (1, 7), (7, 1), (1, 33), (33, 1), (3, 5), (5, 3), (15, 17), (17, 15), (31, 9), (9, 31)]
    while len(sizes) < 200:
        sizes.append((int(rng.integers(1, 40)), int(rng.integers(1, 40))))
    return sizes


def unaligned_copy(arr, offset_bytes=4):
    raw = np.zeros(arr.nbytes + 64, dtype=np.uint8)
    start = offset_bytes
    raw[start:start + arr.nbytes] = np.frombuffer(np.ascontiguousarray(arr).tobytes(), dtype=np.uint8)
    view = np.ndarray(arr.shape, dtype=arr.dtype, buffer=raw, offset=start)
    return view, raw


# ---------- tests ----------

def test_srgb_table_error():
    xs = np.linspace(0.0, 1.0, 20001)
    e1 = np.max(np.abs(srgb_to_lin_fast(xs) - srgb_to_lin_exact(xs)))
    e2 = np.max(np.abs(lin_to_srgb_fast(xs) - lin_to_srgb_exact(xs)))
    print("sRGB table max error to-linear %.8g to-srgb %.8g limit %.8g" % (e1, e2, 1.0 / 4096.0))
    assert e1 < 1.0 / 4096.0
    assert e2 < 1.0 / 4096.0


def test_conversions_random(lib):
    rng = np.random.default_rng(1)
    for h, w in sizes_200(rng):
        u8 = rand_u8(h, w, rng)
        f = pixels.u8_to_f32(u8, threads=1, lib=lib)
        assert maxdiff(f, ref_u8_to_f32(u8)) <= AVX_TOL
        back = pixels.f32_to_u8(f, threads=1, lib=lib)
        assert np.array_equal(back, u8)
        prem = rand_premul(h, w, rng)
        straight = rng.random((h, w, 4), dtype=np.float32)
        got = pixels.premultiply(straight, lib=lib)
        assert maxdiff(got, ref_premultiply(straight)) <= AVX_TOL
        got = pixels.unpremultiply(prem, lib=lib)
        assert maxdiff(got, ref_unpremultiply(prem)) <= AVX_TOL
        got = pixels.srgb_to_linear(prem, lib=lib)
        assert maxdiff(got, ref_srgb_to_linear(prem)) <= FLOAT_TOL
        got = pixels.linear_to_srgb(prem, lib=lib)
        assert maxdiff(got, ref_linear_to_srgb(prem)) <= FLOAT_TOL


def test_unaligned_and_stride(lib):
    rng = np.random.default_rng(2)
    src = rand_premul(9, 7, rng)
    view, _raw = unaligned_copy(src, 4)
    got = pixels.unpremultiply(view, lib=lib)
    assert maxdiff(got, ref_unpremultiply(src)) <= AVX_TOL
    padded = np.zeros((9, 10, 4), dtype=np.float32)
    padded[:, :7] = src
    strided = padded[:, :7]
    got = pixels.premultiply(strided, lib=lib)
    assert maxdiff(got, ref_premultiply(src)) <= AVX_TOL
    fort = np.asfortranarray(src)
    got = pixels.srgb_to_linear(fort, lib=lib)
    assert maxdiff(got, ref_srgb_to_linear(src)) <= FLOAT_TOL


def test_alpha_edges(lib):
    src = np.zeros((2, 2, 4), dtype=np.float32)
    src[0, 0] = [0.2, 0.3, 0.4, 0.0]
    src[0, 1] = [0.2, 0.3, 0.4, 1.0e-9]
    src[1, 0] = [0.5, 0.25, 0.0, 0.5]
    src[1, 1] = [0.0, 0.0, 0.0, 0.0]
    out = pixels.unpremultiply(src, lib=lib)
    assert np.all(np.isfinite(out))
    assert np.allclose(out[0, 0, :3], 0.0)
    assert np.allclose(out[0, 1, :3], 0.0)
    assert np.allclose(out[1, 0, :3], [1.0, 0.5, 0.0], atol=1e-6)
    z = pixels.premultiply(src, lib=lib)
    assert np.allclose(z[0, 0], [0.0, 0.0, 0.0, 0.0])


def test_u8_roundtrip_limits(lib):
    src = np.array([[[0, 255, 1, 128], [10, 20, 30, 40]]], dtype=np.uint8)
    f = pixels.u8_to_f32(src, lib=lib)
    assert f[0, 0, 0] == 0.0
    assert abs(f[0, 0, 1] - 1.0) < 1e-7
    back = pixels.f32_to_u8(np.array([[[-1.0, 2.0, 0.5, 1.0]]], dtype=np.float32), lib=lib)
    assert back[0, 0, 0] == 0
    assert back[0, 0, 1] == 255
    assert back[0, 0, 2] == 128


def test_blend_all_modes(lib):
    rng = np.random.default_rng(3)
    dst0 = rand_premul(11, 13, rng)
    src = rand_premul(11, 13, rng)
    matte = rng.random((11, 13), dtype=np.float32)
    for mode in range(38):
        dst = dst0.copy()
        pixels.blend(dst, src, mode=mode, opacity=0.73, matte=matte, seed=99, frame=4, threads=1, lib=lib)
        ref = ref_blend(dst0, src, mode, opacity=0.73, matte=matte, seed=99, frame=4)
        if not close_enough(dst, ref):
            raise AssertionError("mode %s maxdiff %g" % (pixels.MODE_NAMES[mode], maxdiff(dst, ref)))


def test_blend_random_sizes(lib):
    rng = np.random.default_rng(4)
    for i, (h, w) in enumerate(sizes_200(rng)):
        dst0 = rand_premul(h, w, rng)
        src = rand_premul(h, w, rng)
        mode = i % 38
        dst = dst0.copy()
        pixels.blend(dst, src, mode=mode, opacity=0.6, seed=7, threads=1, lib=lib)
        ref = ref_blend(dst0, src, mode, opacity=0.6, seed=7)
        if not close_enough(dst, ref):
            raise AssertionError("size %dx%d mode %d maxdiff %g" % (h, w, mode, maxdiff(dst, ref)))


def test_rect_and_offset(lib):
    dst = np.zeros((8, 8, 4), dtype=np.float32)
    dst[:, :] = [0.1, 0.2, 0.3, 1.0]
    src = np.zeros((4, 4, 4), dtype=np.float32)
    src[:, :] = [0.8, 0.1, 0.1, 1.0]
    before = dst.copy()
    pixels.blend(dst, src, mode="normal", rect=(2, 3, 3, 2), dst_xy=(2, 3), lib=lib)
    assert np.array_equal(dst[0], before[0])
    assert np.array_equal(dst[3, 2], src[0, 0])
    assert np.array_equal(dst[3, 5], before[3, 5])
    dst2 = before.copy()
    pixels.blend(dst2, src, rect=(0, 0, 0, 4), lib=lib)
    assert np.array_equal(dst2, before)
    dst3 = before.copy()
    pixels.blend(dst3, src, rect=(20, 20, 4, 4), lib=lib)
    assert np.array_equal(dst3, before)
    dst4 = before.copy()
    pixels.blend(dst4, src, dst_xy=(-2, -1), rect=(0, 0, 8, 8), lib=lib)
    assert np.array_equal(dst4[0, 0], src[1, 2])


def test_opacity_matte(lib):
    dst = np.zeros((3, 3, 4), dtype=np.float32)
    dst[:] = [0.2, 0.2, 0.2, 1.0]
    src = np.zeros((3, 3, 4), dtype=np.float32)
    src[:] = [0.9, 0.1, 0.1, 1.0]
    keep = dst.copy()
    pixels.blend(dst, src, opacity=0.0, lib=lib)
    assert np.array_equal(dst, keep)
    matte = np.zeros((3, 3), dtype=np.float32)
    pixels.blend(dst, src, opacity=1.0, matte=matte, lib=lib)
    assert np.array_equal(dst, keep)
    matte[:] = 1.0
    pixels.blend(dst, src, opacity=1.0, matte=matte, lib=lib)
    assert np.allclose(dst, src, atol=1e-6)


def test_threads_match(lib):
    rng = np.random.default_rng(5)
    dst0 = rand_premul(40, 37, rng)
    src = rand_premul(40, 37, rng)
    results = []
    for t in (1, 2, 4):
        dst = dst0.copy()
        pixels.blend(dst, src, mode="overlay", opacity=0.8, threads=t, lib=lib)
        results.append(dst)
        f = pixels.u8_to_f32(pixels.f32_to_u8(src, threads=t, lib=lib), threads=t, lib=lib)
        if t == 1:
            f1 = f
        else:
            assert np.array_equal(f, f1)
    assert np.array_equal(results[0], results[1])
    assert np.array_equal(results[0], results[2])


def test_avx_vs_scalar(lib):
    rng = np.random.default_rng(6)
    src_u8 = rand_u8(21, 19, rng)
    prem = rand_premul(21, 19, rng)
    straight = rng.random((21, 19, 4), dtype=np.float32)
    pixels.force_scalar(False, lib=lib)
    a = pixels.u8_to_f32(src_u8, lib=lib)
    b = pixels.premultiply(straight, lib=lib)
    c = pixels.unpremultiply(prem, lib=lib)
    d = pixels.f32_to_u8(prem, lib=lib)
    pixels.force_scalar(True, lib=lib)
    a2 = pixels.u8_to_f32(src_u8, lib=lib)
    b2 = pixels.premultiply(straight, lib=lib)
    c2 = pixels.unpremultiply(prem, lib=lib)
    d2 = pixels.f32_to_u8(prem, lib=lib)
    pixels.force_scalar(False, lib=lib)
    assert maxdiff(a, a2) <= AVX_TOL
    assert maxdiff(b, b2) <= AVX_TOL
    assert maxdiff(c, c2) <= AVX_TOL
    assert np.array_equal(d, d2)


def test_dissolve_seed(lib):
    rng = np.random.default_rng(7)
    dst0 = rand_premul(16, 16, rng)
    src = rand_premul(16, 16, rng)
    a = dst0.copy()
    b = dst0.copy()
    c = dst0.copy()
    pixels.blend(a, src, mode="dissolve", opacity=0.5, seed=1, lib=lib)
    pixels.blend(b, src, mode="dissolve", opacity=0.5, seed=1, lib=lib)
    pixels.blend(c, src, mode="dissolve", opacity=0.5, seed=2, lib=lib)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
    d = dst0.copy()
    e = dst0.copy()
    pixels.blend(d, src, mode="dancing_dissolve", opacity=0.5, seed=1, frame=0, lib=lib)
    pixels.blend(e, src, mode="dancing_dissolve", opacity=0.5, seed=1, frame=1, lib=lib)
    assert not np.array_equal(d, e)


def test_special_modes(lib):
    dst = np.array([[[0.2, 0.4, 0.6, 1.0]]], dtype=np.float32)
    src = np.array([[[0.0, 0.0, 0.0, 0.0]]], dtype=np.float32)
    out = dst.copy()
    pixels.blend(out, src, mode="divide", lib=lib)
    assert np.allclose(out, dst)
    src2 = np.array([[[1.0, 1.0, 1.0, 1.0]]], dtype=np.float32)
    out = dst.copy()
    pixels.blend(out, src2, mode="stencil_alpha", lib=lib)
    assert np.allclose(out, dst)
    src3 = np.array([[[0.0, 0.0, 0.0, 0.5]]], dtype=np.float32)
    out = dst.copy()
    pixels.blend(out, src3, mode="silhouette_alpha", lib=lib)
    assert np.allclose(out, dst * 0.5, atol=1e-6)
    gray_d = np.array([[[0.4, 0.4, 0.4, 1.0]]], dtype=np.float32)
    gray_s = np.array([[[0.7, 0.2, 0.1, 1.0]]], dtype=np.float32)
    out = gray_d.copy()
    pixels.blend(out, gray_s, mode="hue", lib=lib)
    ref = ref_blend(gray_d, gray_s, pixels.MODE_HUE)
    assert maxdiff(out, ref) <= FLOAT_TOL
    hard = np.array([[[0.6, 0.6, 0.6, 1.0]]], dtype=np.float32)
    mix = np.array([[[0.6, 0.6, 0.6, 1.0]]], dtype=np.float32)
    out = hard.copy()
    pixels.blend(out, mix, mode="hard_mix", lib=lib)
    ref = ref_blend(hard, mix, pixels.MODE_HARD_MIX)
    assert maxdiff(out, ref) <= FLOAT_TOL
    add_d = np.array([[[0.6, 0.6, 0.6, 0.7]]], dtype=np.float32)
    add_s = np.array([[[0.5, 0.5, 0.5, 0.6]]], dtype=np.float32)
    out = add_d.copy()
    pixels.blend(out, add_s, mode="alpha_add", lib=lib)
    assert out[0, 0, 3] <= 1.0 + 1e-6
    assert np.all(out[0, 0, :3] <= out[0, 0, 3] + 1e-6)


def test_refuse_bad_input(lib):
    src = np.zeros((2, 2, 4), dtype=np.float32)
    try:
        pixels.u8_to_f32(src, lib=lib)
        raise AssertionError("expected dtype error")
    except pixels.PixelsError:
        pass
    try:
        pixels.blend(src, src, lib=lib)
        raise AssertionError("expected overlap error")
    except pixels.PixelsError:
        pass
    bad = np.zeros((2, 2, 3), dtype=np.float32)
    try:
        pixels.premultiply(bad, lib=lib)
        raise AssertionError("expected shape error")
    except pixels.PixelsError:
        pass


def test_inputs_unchanged(lib):
    rng = np.random.default_rng(8)
    src = rand_premul(5, 6, rng)
    dst = rand_premul(5, 6, rng)
    src_b = src.copy()
    dst_b = dst.copy()
    pixels.blend(dst, src, mode="multiply", lib=lib)
    assert np.array_equal(src, src_b)
    assert not np.array_equal(dst, dst_b)
    u8 = rand_u8(5, 6, rng)
    u8_b = u8.copy()
    pixels.u8_to_f32(u8, lib=lib)
    assert np.array_equal(u8, u8_b)


def bench(lib):
    h, w = 1080, 1920
    rng = np.random.default_rng(9)
    src_u8 = rand_u8(h, w, rng)
    prem = rand_premul(h, w, rng)
    dst = rand_premul(h, w, rng)
    src = rand_premul(h, w, rng)
    rows = []

    def time_ms(fn, n=5):
        fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        return (time.perf_counter() - t0) * 1000.0 / n

    for threads in (1, 2, 4):
        rows.append(("u8_to_f32", threads, time_ms(lambda: pixels.u8_to_f32(src_u8, threads=threads, lib=lib))))
        rows.append(("f32_to_u8", threads, time_ms(lambda: pixels.f32_to_u8(prem, threads=threads, lib=lib))))
        rows.append(("srgb_to_linear", threads, time_ms(lambda: pixels.srgb_to_linear(prem, threads=threads, lib=lib))))
        rows.append(("blend_normal", threads, time_ms(lambda t=threads: pixels.blend(dst.copy(), src, mode="normal", threads=t, lib=lib))))
        rows.append(("blend_overlay", threads, time_ms(lambda t=threads: pixels.blend(dst.copy(), src, mode="overlay", threads=t, lib=lib))))
        rows.append(("blend_hue", threads, time_ms(lambda t=threads: pixels.blend(dst.copy(), src, mode="hue", threads=t, lib=lib))))

    np_u8 = time_ms(lambda: src_u8.astype(np.float32) * (1.0 / 255.0), n=3)
    try:
        import cv2
        cv_u8 = time_ms(lambda: cv2.cvtColor(src_u8, cv2.COLOR_RGBA2BGRA).astype(np.float32) * (1.0 / 255.0), n=3)
    except Exception:
        cv_u8 = float("nan")
    def np_normal_over():
        sa = src[:, :, 3:4]
        da = dst[:, :, 3:4]
        out_a = sa + da * (1.0 - sa)
        out_rgb = src[:, :, :3] + dst[:, :, :3] * (1.0 - sa)
        return np.concatenate([out_rgb, out_a], axis=2)

    np_over = time_ms(np_normal_over, n=3)
    print("BENCH 1920x1080")
    for name, threads, ms in rows:
        print("  %s threads=%d  %.3f ms" % (name, threads, ms))
    print("  numpy u8_to_f32  %.3f ms" % np_u8)
    print("  cv2+numpy u8 path  %.3f ms" % cv_u8)
    print("  numpy ref blend normal  %.3f ms" % np_over)
    return rows, np_u8, cv_u8, np_over


def run_all(lib, do_bench=True):
    test_srgb_table_error()
    test_conversions_random(lib)
    test_unaligned_and_stride(lib)
    test_alpha_edges(lib)
    test_u8_roundtrip_limits(lib)
    test_blend_all_modes(lib)
    test_blend_random_sizes(lib)
    test_rect_and_offset(lib)
    test_opacity_matte(lib)
    test_threads_match(lib)
    test_avx_vs_scalar(lib)
    test_dissolve_seed(lib)
    test_special_modes(lib)
    test_refuse_bad_input(lib)
    test_inputs_unchanged(lib)
    print("all tests passed")
    if do_bench:
        return bench(lib)
    return None


def main():
    gcc = os.environ.get("PIXELS_GCC", "gcc")
    os.environ["PATH"] = os.environ.get("PATH", "")
    lib_path = build_lib(sanitize=False)
    lib = pixels.load_lib(lib_path)
    print("avx2", pixels.have_avx2(lib))
    bench_data = run_all(lib, do_bench=True)
    # sanitizer pass
    try:
        asan_path = build_lib(sanitize=True)
        if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
            clang_bin = Path(os.environ.get(
                "PIXELS_CLANG",
                r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe",
            )).parent
            if clang_bin.is_dir():
                os.add_dll_directory(str(clang_bin))
        asan = pixels.load_lib(asan_path)
        run_all(asan, do_bench=False)
        print("sanitizer tests passed")
    except Exception as exc:
        print("SANITIZER RUN FAILED:", exc)
        raise
    return bench_data


if __name__ == "__main__":
    main()
