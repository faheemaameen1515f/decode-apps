"""Tests for S4_color. Each C function is compared with a slow numpy reference."""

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
import color  # noqa: E402

FLOAT_TOL = 2.0e-5
AVX_TOL = 1.0e-6


def build(sanitize=False):
    src = HERE / "color.c"
    out = HERE / (("color_asan.dll" if sanitize else "color.dll") if sys.platform.startswith("win") else ("color_asan.so" if sanitize else "color.so"))
    if sanitize:
        cc = r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe" if sys.platform.startswith("win") else "clang"
        cmd = [cc, "-fsanitize=address,undefined", "-g", "-O1", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    else:
        cc = r"C:\Users\Docker\winlibs\mingw64\bin\gcc.exe" if sys.platform.startswith("win") else "gcc"
        cmd = [cc, "-O3", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    subprocess.check_call(cmd)
    return out


def sizes_200(rng):
    sizes = [(1, 1), (1, 7), (7, 1), (1, 33), (33, 1), (3, 5), (5, 3), (15, 17), (17, 15), (31, 9), (9, 31)]
    while len(sizes) < 200:
        sizes.append((int(rng.integers(1, 24)), int(rng.integers(1, 24))))
    return sizes


def unaligned_copy(arr, offset_bytes=4):
    raw = np.zeros(arr.nbytes + 64, dtype=np.uint8)
    start = offset_bytes
    raw[start:start + arr.nbytes] = np.frombuffer(np.ascontiguousarray(arr).tobytes(), dtype=np.uint8)
    view = np.ndarray(arr.shape, dtype=arr.dtype, buffer=raw, offset=start)
    return view, raw


def identity_lut(n):
    lut = np.zeros((n, n, n, 3), np.float32)
    for b in range(n):
        for g in range(n):
            for r in range(n):
                lut[b, g, r] = [r / (n - 1), g / (n - 1), b / (n - 1)]
    return lut


def clampf(x, a, b):
    return a if x < a else b if x > b else x


def table256(tab, x):
    if tab is None:
        return x
    x = clampf(x, 0.0, 1.0)
    t = x * 255.0
    i = int(t)
    if i >= 255:
        return float(tab[255])
    return float(tab[i] + (tab[i + 1] - tab[i]) * (t - i))


def hash_u32(x):
    x &= 0xFFFFFFFF
    x ^= x >> 16
    x = (x * 0x7FEB352D) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 0x846CA68B) & 0xFFFFFFFF
    x ^= x >> 16
    return x


def hash01(x, y, seed):
    h = seed & 0xFFFFFFFF
    h ^= (x * 0x9E3779B9) & 0xFFFFFFFF
    h ^= (y * 0x85EBCA6B) & 0xFFFFFFFF
    return (hash_u32(h) >> 8) * (1.0 / 16777216.0)


def rgb_to_hsv(r, g, b):
    mx = max(r, g, b)
    mn = min(r, g, b)
    v = mx
    d = mx - mn
    s = d / mx if mx > 1.0e-8 else 0.0
    if d < 1.0e-8:
        return 0.0, s, v
    if mx == r:
        h = (g - b) / d + (6.0 if g < b else 0.0)
    elif mx == g:
        h = (b - r) / d + 2.0
    else:
        h = (r - g) / d + 4.0
    return h / 6.0, s, v


def hsv_to_rgb(h, s, v):
    c = v * s
    h = h - math.floor(h)
    h *= 6.0
    i = int(h)
    x = c * (1.0 - abs(math.fmod(h, 2.0) - 1.0))
    m = v - c
    if i == 0:
        r, g, b = c, x, 0.0
    elif i == 1:
        r, g, b = x, c, 0.0
    elif i == 2:
        r, g, b = 0.0, c, x
    elif i == 3:
        r, g, b = 0.0, x, c
    elif i == 4:
        r, g, b = x, 0.0, c
    else:
        r, g, b = c, 0.0, x
    return r + m, g + m, b + m


def lut_tetra(lut, r, g, b):
    n = lut.shape[0]
    r = clampf(r, 0.0, 1.0)
    g = clampf(g, 0.0, 1.0)
    b = clampf(b, 0.0, 1.0)
    sr, sg, sb = r * (n - 1), g * (n - 1), b * (n - 1)
    r0, g0, b0 = int(sr), int(sg), int(sb)
    if r0 > n - 2:
        r0 = n - 2
    if g0 > n - 2:
        g0 = n - 2
    if b0 > n - 2:
        b0 = n - 2
    fr, fg, fb = sr - r0, sg - g0, sb - b0
    c000 = lut[b0, g0, r0]
    c100 = lut[b0, g0, r0 + 1]
    c010 = lut[b0, g0 + 1, r0]
    c001 = lut[b0 + 1, g0, r0]
    c110 = lut[b0, g0 + 1, r0 + 1]
    c101 = lut[b0 + 1, g0, r0 + 1]
    c011 = lut[b0 + 1, g0 + 1, r0]
    c111 = lut[b0 + 1, g0 + 1, r0 + 1]
    out = np.zeros(3, np.float64)
    for i in range(3):
        if fr >= fg and fg >= fb:
            v = c000[i] + fr * (c100[i] - c000[i]) + fg * (c110[i] - c100[i]) + fb * (c111[i] - c110[i])
        elif fr >= fb and fb >= fg:
            v = c000[i] + fr * (c100[i] - c000[i]) + fb * (c101[i] - c100[i]) + fg * (c111[i] - c101[i])
        elif fb >= fr and fr >= fg:
            v = c000[i] + fb * (c001[i] - c000[i]) + fr * (c101[i] - c001[i]) + fg * (c111[i] - c101[i])
        elif fg >= fr and fr >= fb:
            v = c000[i] + fg * (c010[i] - c000[i]) + fr * (c110[i] - c010[i]) + fb * (c111[i] - c110[i])
        elif fg >= fb and fb >= fr:
            v = c000[i] + fg * (c010[i] - c000[i]) + fb * (c011[i] - c010[i]) + fr * (c111[i] - c011[i])
        else:
            v = c000[i] + fb * (c001[i] - c000[i]) + fg * (c011[i] - c001[i]) + fr * (c111[i] - c011[i])
        out[i] = v
    return out


def ref_grade(src, **kw):
    h, w = src.shape[:2]
    out = np.empty_like(src)
    exposure = float(kw.get("exposure", 0.0))
    wb_r = float(kw.get("wb_r", 1.0))
    wb_b = float(kw.get("wb_b", 1.0))
    contrast = float(kw.get("contrast", 1.0))
    highlights = float(kw.get("highlights", 0.0))
    shadows = float(kw.get("shadows", 0.0))
    whites = float(kw.get("whites", 0.0))
    blacks = float(kw.get("blacks", 0.0))
    saturation = float(kw.get("saturation", 1.0))
    vibrance = float(kw.get("vibrance", 0.0))
    lift = [float(kw.get("lift_r", 0.0)), float(kw.get("lift_g", 0.0)), float(kw.get("lift_b", 0.0))]
    gamma = [float(kw.get("gamma_r", 1.0)), float(kw.get("gamma_g", 1.0)), float(kw.get("gamma_b", 1.0))]
    gain = [float(kw.get("gain_r", 1.0)), float(kw.get("gain_g", 1.0)), float(kw.get("gain_b", 1.0))]
    lut = kw.get("lut")
    vignette = float(kw.get("vignette", 0.0))
    grain = float(kw.get("grain", 0.0))
    seed = int(kw.get("seed", 0)) & 0xFFFFFFFF
    e = math.pow(2.0, exposure)
    use_hue = kw.get("hue_hue") is not None or kw.get("hue_sat") is not None or kw.get("hue_lum") is not None
    for y in range(h):
        for x in range(w):
            pix = src[y, x]
            a = float(pix[3])
            out[y, x, 3] = pix[3]
            if a <= 1.0e-8:
                out[y, x, :3] = 0
                continue
            r, g, b = float(pix[0]) / a, float(pix[1]) / a, float(pix[2]) / a
            r *= e
            g *= e
            b *= e
            r *= wb_r
            b *= wb_b
            r = (r - 0.5) * contrast + 0.5
            g = (g - 0.5) * contrast + 0.5
            b = (b - 0.5) * contrast + 0.5
            lum = 0.30 * r + 0.59 * g + 0.11 * b
            add = (
                shadows * (1.0 - clampf(lum * 2.0, 0.0, 1.0))
                + highlights * clampf((lum - 0.5) * 2.0, 0.0, 1.0)
                + whites * clampf((lum - 0.75) * 4.0, 0.0, 1.0)
                + blacks * (1.0 - clampf(lum * 4.0, 0.0, 1.0))
            )
            r += add
            g += add
            b += add
            lum = 0.30 * r + 0.59 * g + 0.11 * b
            sat = saturation + vibrance * (1.0 - (max(r, g, b) - min(r, g, b)))
            r = lum + (r - lum) * sat
            g = lum + (g - lum) * sat
            b = lum + (b - lum) * sat
            r = table256(kw.get("curve_m"), r)
            g = table256(kw.get("curve_m"), g)
            b = table256(kw.get("curve_m"), b)
            r = table256(kw.get("curve_r"), r)
            g = table256(kw.get("curve_g"), g)
            b = table256(kw.get("curve_b"), b)
            if use_hue:
                hh, ss, vv = rgb_to_hsv(r, g, b)
                if kw.get("hue_hue") is not None:
                    hh = table256(kw.get("hue_hue"), hh)
                if kw.get("hue_sat") is not None:
                    ss = clampf(ss * table256(kw.get("hue_sat"), hh), 0.0, 4.0)
                if kw.get("hue_lum") is not None:
                    vv = vv * table256(kw.get("hue_lum"), hh)
                r, g, b = hsv_to_rgb(hh, ss, vv)
            ch = [r, g, b]
            for i in range(3):
                v = ch[i] + lift[i] * (1.0 - ch[i])
                if v < 0.0:
                    v = 0.0
                if gamma[i] > 1.0e-6 and gamma[i] != 1.0:
                    v = math.pow(v, 1.0 / gamma[i])
                ch[i] = v * gain[i]
            r, g, b = ch
            if lut is not None:
                o = lut_tetra(lut, r, g, b)
                r, g, b = float(o[0]), float(o[1]), float(o[2])
            if vignette != 0.0:
                nx = (x + 0.5) / w * 2.0 - 1.0
                ny = (y + 0.5) / h * 2.0 - 1.0
                d = math.sqrt(nx * nx + ny * ny) / 1.41421356
                f = 1.0 - vignette * d * d
                if f < 0.0:
                    f = 0.0
                r *= f
                g *= f
                b *= f
            if grain != 0.0:
                nse = hash01(x, y, seed) * 2.0 - 1.0
                r += nse * grain
                g += nse * grain
                b += nse * grain
            out[y, x, 0] = r * a
            out[y, x, 1] = g * a
            out[y, x, 2] = b * a
    return out


def kr_kb(matrix):
    if matrix == "bt601":
        return 0.299, 0.114
    if matrix == "bt2020":
        return 0.2627, 0.0593
    return 0.2126, 0.0722


def ref_rgb_to_yuv(src, fmt, matrix, yuv_range):
    h, w = src.shape[:2]
    kr, kb = kr_kb(matrix)
    kg = 1.0 - kr - kb
    p010 = fmt == "p010"
    if p010:
        out = np.zeros(w * h * 2 + w * (h // 2) * 2, np.uint8)
        yp = out.view(np.uint16)
    else:
        out = np.zeros(w * h + (w * h) // 2, np.uint8)
    for y in range(h):
        for x in range(w):
            a = float(src[y, x, 3])
            r = float(src[y, x, 0]) / a if a > 1e-8 else 0.0
            g = float(src[y, x, 1]) / a if a > 1e-8 else 0.0
            b = float(src[y, x, 2]) / a if a > 1e-8 else 0.0
            Y = kr * r + kg * g + kb * b
            if yuv_range == "limited":
                Y = 16.0 / 255.0 + Y * (219.0 / 255.0)
            if p010:
                yi = int(math.floor(clampf(Y, 0.0, 1.0) * 1023.0 + 0.5))
                yp[y * w + x] = yi << 6
            else:
                yi = int(math.floor(clampf(Y, 0.0, 1.0) * 255.0 + 0.5))
                out[y * w + x] = yi
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r = g = b = 0.0
            for j in range(2):
                for i in range(2):
                    a = float(src[y + j, x + i, 3])
                    r += float(src[y + j, x + i, 0]) / a if a > 1e-8 else 0.0
                    g += float(src[y + j, x + i, 1]) / a if a > 1e-8 else 0.0
                    b += float(src[y + j, x + i, 2]) / a if a > 1e-8 else 0.0
            r *= 0.25
            g *= 0.25
            b *= 0.25
            Y = kr * r + kg * g + kb * b
            U = (b - Y) / (2.0 * (1.0 - kb))
            V = (r - Y) / (2.0 * (1.0 - kr))
            if yuv_range == "limited":
                U *= 224.0 / 255.0
                V *= 224.0 / 255.0
            U += 0.5
            V += 0.5
            if p010:
                ui = int(math.floor(clampf(U, 0.0, 1.0) * 1023.0 + 0.5))
                vi = int(math.floor(clampf(V, 0.0, 1.0) * 1023.0 + 0.5))
                yp[w * h + (y // 2) * w + x] = ui << 6
                yp[w * h + (y // 2) * w + x + 1] = vi << 6
            elif fmt == "nv12":
                ui = int(math.floor(clampf(U, 0.0, 1.0) * 255.0 + 0.5))
                vi = int(math.floor(clampf(V, 0.0, 1.0) * 255.0 + 0.5))
                out[w * h + (y // 2) * w + x] = ui
                out[w * h + (y // 2) * w + x + 1] = vi
            else:
                ui = int(math.floor(clampf(U, 0.0, 1.0) * 255.0 + 0.5))
                vi = int(math.floor(clampf(V, 0.0, 1.0) * 255.0 + 0.5))
                out[w * h + (y // 2) * (w // 2) + (x // 2)] = ui
                out[w * h + (w // 2) * (h // 2) + (y // 2) * (w // 2) + (x // 2)] = vi
    return out


def ref_yuv_to_rgb(buf, w, h, fmt, matrix, yuv_range):
    kr, kb = kr_kb(matrix)
    kg = 1.0 - kr - kb
    dst = np.empty((h, w, 4), np.float32)
    p010 = fmt == "p010"
    yp = buf.view(np.uint16) if p010 else None
    for y in range(h):
        for x in range(w):
            cx = x & ~1
            if p010:
                Y = float(yp[y * w + x] >> 6) / 1023.0
                U = float(yp[w * h + (y // 2) * w + cx] >> 6) / 1023.0
                V = float(yp[w * h + (y // 2) * w + cx + 1] >> 6) / 1023.0
            elif fmt == "nv12":
                Y = float(buf[y * w + x]) / 255.0
                U = float(buf[w * h + (y // 2) * w + cx]) / 255.0
                V = float(buf[w * h + (y // 2) * w + cx + 1]) / 255.0
            else:
                Y = float(buf[y * w + x]) / 255.0
                U = float(buf[w * h + (y // 2) * (w // 2) + (x // 2)]) / 255.0
                V = float(buf[w * h + (w // 2) * (h // 2) + (y // 2) * (w // 2) + (x // 2)]) / 255.0
            if yuv_range == "limited":
                Y = (Y - 16.0 / 255.0) * (255.0 / 219.0)
                U = (U - 0.5) * (255.0 / 224.0)
                V = (V - 0.5) * (255.0 / 224.0)
            else:
                U -= 0.5
                V -= 0.5
            r = Y + 2.0 * (1.0 - kr) * V
            b = Y + 2.0 * (1.0 - kb) * U
            g = (Y - kr * r - kb * b) / kg
            dst[y, x] = [r, g, b, 1.0]
    return dst


def rand_premul(h, w, rng):
    src = rng.random((h, w, 4), dtype=np.float32)
    src[:, :, :3] *= src[:, :, 3:4]
    return src


def test_grade_ref(lib):
    rng = np.random.default_rng(1)
    lut = identity_lut(17)
    curve = np.linspace(0, 1, 256, dtype=np.float32)
    hue = np.linspace(0, 1, 256, dtype=np.float32)
    ones = np.ones(256, np.float32)
    kw = dict(
        exposure=0.25, wb_r=1.05, wb_b=0.95, contrast=1.1,
        highlights=-0.05, shadows=0.04, whites=0.02, blacks=-0.02,
        saturation=1.1, vibrance=0.1,
        curve_m=curve, hue_hue=hue, hue_sat=ones, hue_lum=ones,
        lift_r=0.01, gamma_g=1.05, gain_b=0.98,
        lut=lut, vignette=0.2, grain=0.01, seed=9,
    )
    for h, w in sizes_200(rng):
        src = rand_premul(h, w, rng)
        before = src.copy()
        got = color.grade(src, lib=lib, **kw)
        ref = ref_grade(src, **kw)
        if float(np.max(np.abs(got - ref))) > FLOAT_TOL:
            raise AssertionError("grade ref %dx%d max %g" % (h, w, float(np.max(np.abs(got - ref)))))
        if not np.array_equal(src, before):
            raise AssertionError("grade changed input")


def test_identity(lib):
    rng = np.random.default_rng(11)
    src = rand_premul(5, 7, rng)
    out = color.grade(src, lib=lib)
    if float(np.max(np.abs(out - src))) > 1e-5:
        raise AssertionError("identity")


def test_exposure(lib):
    src = np.array([[[0.2, 0.1, 0.05, 1.0]]], np.float32)
    out = color.grade(src, exposure=1.0, lib=lib)
    assert np.allclose(out[0, 0, :3], src[0, 0, :3] * 2.0, atol=1e-5)


def test_curve(lib):
    src = np.array([[[0.25, 0.5, 0.75, 1.0]]], np.float32)
    ident = np.linspace(0, 1, 256, dtype=np.float32)
    out = color.grade(src, curve_m=ident, lib=lib)
    assert np.allclose(out, src, atol=1e-5)
    zero = np.zeros(256, np.float32)
    out = color.grade(src, curve_r=zero, lib=lib)
    assert abs(out[0, 0, 0]) < 1e-6


def test_lut(lib):
    rng = np.random.default_rng(2)
    src = rng.random((6, 5, 4), dtype=np.float32)
    src[:, :, 3] = 1
    for n in (17, 33, 65):
        out = color.grade(src, lut=identity_lut(n), lib=lib)
        if float(np.max(np.abs(out - src))) > 2e-3:
            raise AssertionError("lut %d" % n)
    try:
        color.grade(src, lut=identity_lut(8), lib=lib)
        raise AssertionError("expected bad lut")
    except color.ColorError:
        pass


def test_grain_vignette(lib):
    src = np.ones((16, 16, 4), np.float32)
    a = color.grade(src, grain=0.05, seed=3, lib=lib)
    b = color.grade(src, grain=0.05, seed=3, lib=lib)
    c = color.grade(src, grain=0.05, seed=4, lib=lib)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
    v0 = color.grade(src, vignette=0.0, lib=lib)
    v1 = color.grade(src, vignette=1.0, lib=lib)
    assert np.allclose(v0, src)
    assert v1[0, 0, 0] < v1[8, 8, 0]


def test_yuv(lib):
    rng = np.random.default_rng(5)
    sizes = [(2, 2), (2, 8), (8, 2), (6, 10), (16, 18)]
    while len(sizes) < 40:
        sizes.append((int(rng.integers(1, 10)) * 2, int(rng.integers(1, 10)) * 2))
    for h, w in sizes:
        src = rand_premul(h, w, rng)
        src[:, :, 3] = np.maximum(src[:, :, 3], 0.2)
        src[:, :, :3] = np.minimum(src[:, :, :3], src[:, :, 3:4])
        before = src.copy()
        for fmt in ("nv12", "i420", "p010"):
            for matrix in ("bt601", "bt709", "bt2020"):
                for yuv_range in ("limited", "full"):
                    yuv = color.rgb_to_yuv(src, fmt=fmt, matrix=matrix, yuv_range=yuv_range, lib=lib)
                    ref = ref_rgb_to_yuv(src, fmt, matrix, yuv_range)
                    if not np.array_equal(yuv, ref):
                        raise AssertionError("yuv encode %s %s %s %dx%d" % (fmt, matrix, yuv_range, h, w))
                    back = color.yuv_to_rgb(yuv, w, h, fmt=fmt, matrix=matrix, yuv_range=yuv_range, lib=lib)
                    bref = ref_yuv_to_rgb(yuv, w, h, fmt, matrix, yuv_range)
                    if float(np.max(np.abs(back - bref))) > FLOAT_TOL:
                        raise AssertionError("yuv decode")
        if not np.array_equal(src, before):
            raise AssertionError("yuv changed input")
    src = np.zeros((16, 18, 4), np.float32)
    src[:, :, 3] = 1
    try:
        color.rgb_to_yuv(src[:, :17], lib=lib)
        raise AssertionError("expected odd refuse")
    except color.ColorError:
        pass


def test_threads_and_avx(lib):
    rng = np.random.default_rng(3)
    src = rand_premul(12, 11, rng)
    a = color.grade(src, exposure=0.3, saturation=1.2, threads=1, lib=lib)
    b = color.grade(src, exposure=0.3, saturation=1.2, threads=4, lib=lib)
    assert np.array_equal(a, b)
    color.force_scalar(True, lib=lib)
    s = color.grade(src, exposure=0.3, saturation=1.2, lut=identity_lut(17), threads=2, lib=lib)
    color.force_scalar(False, lib=lib)
    v = color.grade(src, exposure=0.3, saturation=1.2, lut=identity_lut(17), threads=2, lib=lib)
    if float(np.max(np.abs(s - v))) > AVX_TOL:
        raise AssertionError("avx vs scalar")
    src2 = rand_premul(8, 10, rng)
    color.force_scalar(True, lib=lib)
    y0 = color.rgb_to_yuv(src2, threads=1, lib=lib)
    color.force_scalar(False, lib=lib)
    y1 = color.rgb_to_yuv(src2, threads=4, lib=lib)
    assert np.array_equal(y0, y1)


def test_unaligned_and_stride(lib):
    rng = np.random.default_rng(2)
    src = rand_premul(9, 7, rng)
    view, _raw = unaligned_copy(src, 4)
    got = color.grade(view, exposure=0.2, lib=lib)
    ref = ref_grade(src, exposure=0.2)
    if float(np.max(np.abs(got - ref))) > FLOAT_TOL:
        raise AssertionError("unaligned")
    padded = np.zeros((9, 10, 4), dtype=np.float32)
    padded[:, :7] = src
    strided = padded[:, :7]
    got = color.grade(strided, exposure=0.2, lib=lib)
    if float(np.max(np.abs(got - ref))) > FLOAT_TOL:
        raise AssertionError("stride")


def test_alpha0(lib):
    src = np.zeros((2, 2, 4), np.float32)
    src[0, 0] = [0.2, 0.2, 0.2, 0.0]
    out = color.grade(src, exposure=1.0, lib=lib)
    assert np.allclose(out[0, 0], 0)


def bench(lib):
    rng = np.random.default_rng(4)
    src = rng.random((1080, 1920, 4), dtype=np.float32)
    src[:, :, 3] = 1

    def time_ms(fn, n=2):
        fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        return (time.perf_counter() - t0) * 1000.0 / n

    print("BENCH 1920x1080 color")
    lut = identity_lut(33)
    for th in (1, 2, 4):
        print("  grade threads=%d  %.3f ms" % (th, time_ms(lambda th=th: color.grade(src, exposure=0.2, saturation=1.1, lut=lut, threads=th, lib=lib))))
        print("  rgb_to_yuv threads=%d  %.3f ms" % (th, time_ms(lambda th=th: color.rgb_to_yuv(src, threads=th, lib=lib))))
    try:
        import cv2
        u8 = np.clip(src[:, :, :3] * 255, 0, 255).astype(np.uint8)
        ms = time_ms(lambda: cv2.cvtColor(u8, cv2.COLOR_RGB2YUV_I420))
        print("  cv2 RGB2YUV_I420  %.3f ms" % ms)
        t0 = time.perf_counter()
        ref_grade(src[:32, :32], exposure=0.2, saturation=1.1, lut=lut)
        print("  numpy grade 32x32  %.3f ms" % ((time.perf_counter() - t0) * 1000.0))
    except Exception as exc:
        print("  cv2 skipped", exc)


def run_all(lib, do_bench=True):
    test_identity(lib)
    test_exposure(lib)
    test_curve(lib)
    test_lut(lib)
    test_grain_vignette(lib)
    test_grade_ref(lib)
    test_yuv(lib)
    test_threads_and_avx(lib)
    test_unaligned_and_stride(lib)
    test_alpha0(lib)
    print("all tests passed")
    if do_bench:
        bench(lib)


def main():
    lib = color.load_lib(build(False))
    run_all(lib, True)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        p = Path(r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin")
        if p.is_dir():
            os.add_dll_directory(str(p))
    asan = color.load_lib(build(True))
    run_all(asan, False)
    print("sanitizer tests passed")


if __name__ == "__main__":
    main()
