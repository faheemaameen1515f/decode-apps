"""sRGB, linear, YUV matrices, 3D LUT."""

from __future__ import annotations

import numpy as np


def srgb_to_linear(x):
    x = np.asarray(x, dtype=np.float64)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x):
    x = np.asarray(x, dtype=np.float64)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 0), 1 / 2.4) - 0.055)


# BT.709 full range
def rgb_to_yuv_709(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    u = (b - y) / 1.8556
    v = (r - y) / 1.5748
    return np.stack([y, u, v], axis=-1)


def yuv_to_rgb_709(yuv):
    y, u, v = yuv[..., 0], yuv[..., 1], yuv[..., 2]
    r = y + 1.5748 * v
    b = y + 1.8556 * u
    g = (y - 0.2126 * r - 0.0722 * b) / 0.7152
    return np.stack([r, g, b], axis=-1)


def rgb_to_yuv_601(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    u = (b - y) / 1.772
    v = (r - y) / 1.402
    return np.stack([y, u, v], axis=-1)


def yuv_to_rgb_601(yuv):
    y, u, v = yuv[..., 0], yuv[..., 1], yuv[..., 2]
    r = y + 1.402 * v
    b = y + 1.772 * u
    g = (y - 0.299 * r - 0.114 * b) / 0.587
    return np.stack([r, g, b], axis=-1)


def apply_lut3d(rgb, lut):
    """lut shape (N,N,N,3), values 0..1. Trilinear."""
    rgb = np.asarray(rgb, dtype=np.float64)
    lut = np.asarray(lut, dtype=np.float64)
    n = lut.shape[0]
    x = np.clip(rgb, 0, 1) * (n - 1)
    i0 = np.floor(x).astype(np.int32)
    i1 = np.minimum(i0 + 1, n - 1)
    f = x - i0
    c000 = lut[i0[..., 0], i0[..., 1], i0[..., 2]]
    c100 = lut[i1[..., 0], i0[..., 1], i0[..., 2]]
    c010 = lut[i0[..., 0], i1[..., 1], i0[..., 2]]
    c110 = lut[i1[..., 0], i1[..., 1], i0[..., 2]]
    c001 = lut[i0[..., 0], i0[..., 1], i1[..., 2]]
    c101 = lut[i1[..., 0], i0[..., 1], i1[..., 2]]
    c011 = lut[i0[..., 0], i1[..., 1], i1[..., 2]]
    c111 = lut[i1[..., 0], i1[..., 1], i1[..., 2]]
    c00 = c000 * (1 - f[..., 0:1]) + c100 * f[..., 0:1]
    c10 = c010 * (1 - f[..., 0:1]) + c110 * f[..., 0:1]
    c01 = c001 * (1 - f[..., 0:1]) + c101 * f[..., 0:1]
    c11 = c011 * (1 - f[..., 0:1]) + c111 * f[..., 0:1]
    c0 = c00 * (1 - f[..., 1:2]) + c10 * f[..., 1:2]
    c1 = c01 * (1 - f[..., 1:2]) + c11 * f[..., 1:2]
    return c0 * (1 - f[..., 2:3]) + c1 * f[..., 2:3]


def identity_lut(n=5):
    lut = np.zeros((n, n, n, 3), dtype=np.float64)
    for r in range(n):
        for g in range(n):
            for b in range(n):
                lut[r, g, b] = [r / (n - 1), g / (n - 1), b / (n - 1)]
    return lut
