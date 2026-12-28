"""Small picture helpers so tests can stay on the standard library."""

from __future__ import annotations

import numpy as np


def solid_rgba(h, w, rgba):
    img = np.zeros((int(h), int(w), 4), dtype=np.float64)
    if img.size:
        img[...] = rgba
    return img


def pixel(img, y, x):
    return [float(v) for v in img[y, x]]


def finite_picture(img):
    arr = np.asarray(img)
    return bool(arr.size == 0 or np.isfinite(arr).all())


def close_value(a, b, atol=1e-9):
    return abs(float(a) - float(b)) <= atol


def close_picture(a, b, atol=1e-9):
    return bool(np.allclose(a, b, atol=atol))


def pattern_16():
    img = np.zeros((16, 16, 3), dtype=np.float64)
    img[4:12, 4:12] = [0.8, 0.2, 0.1]
    img[0, :] = 0.1
    return img


def roll_x(img, n):
    return np.roll(img, int(n), axis=1)


def half_shift(img):
    return 0.5 * (img + np.roll(img, 1, axis=1))


def gamma_picture(img, g=2.2):
    return np.clip(img, 0, 1) ** g


def range_picture(img):
    return img * (219 / 255) + 16 / 255


def reverse_channels(img):
    return img[..., ::-1]


def halo_picture(img):
    out = img.copy()
    out[3, 4:12] = 1.0
    out[12, 4:12] = 1.0
    return out


def checker_2():
    img = np.zeros((2, 2, 1), dtype=np.float64)
    img[0, 1] = 1
    img[1, 0] = 1
    return img


def const_rgb(h, w, value):
    return np.ones((int(h), int(w), 3), dtype=np.float64) * float(value)


def rgb_pixel(r, g, b):
    return np.array([[[r, g, b]]], dtype=np.float64)
