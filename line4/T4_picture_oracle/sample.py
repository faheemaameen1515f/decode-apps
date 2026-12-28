"""Area-exact sampling and gaussian blur."""

from __future__ import annotations

import math

import numpy as np


def scale_area(img, new_w, new_h):
    img = np.asarray(img, dtype=np.float64)
    h, w = img.shape[:2]
    new_w = int(new_w)
    new_h = int(new_h)
    out = np.zeros((new_h, new_w) + img.shape[2:], dtype=np.float64)
    for y in range(new_h):
        y0 = y * h / new_h
        y1 = (y + 1) * h / new_h
        for x in range(new_w):
            x0 = x * w / new_w
            x1 = (x + 1) * w / new_w
            acc = np.zeros(img.shape[2:], dtype=np.float64)
            area = 0.0
            iy0 = int(math.floor(y0))
            iy1 = int(math.ceil(y1))
            ix0 = int(math.floor(x0))
            ix1 = int(math.ceil(x1))
            for iy in range(iy0, iy1):
                if iy < 0 or iy >= h:
                    continue
                yy0 = max(y0, iy)
                yy1 = min(y1, iy + 1)
                if yy1 <= yy0:
                    continue
                for ix in range(ix0, ix1):
                    if ix < 0 or ix >= w:
                        continue
                    xx0 = max(x0, ix)
                    xx1 = min(x1, ix + 1)
                    if xx1 <= xx0:
                        continue
                    a = (xx1 - xx0) * (yy1 - yy0)
                    acc += img[iy, ix] * a
                    area += a
            out[y, x] = acc / area if area > 0 else 0
    return out


def gaussian_blur(img, sigma):
    img = np.asarray(img, dtype=np.float64)
    sigma = float(sigma)
    if sigma <= 0:
        return img.copy()
    radius = max(1, int(math.ceil(3 * sigma)))
    xs = np.arange(-radius, radius + 1, dtype=np.float64)
    k = np.exp(-(xs ** 2) / (2 * sigma * sigma))
    k /= k.sum()
    # separable, edge clamp
    tmp = np.zeros_like(img)
    h, w = img.shape[:2]
    for y in range(h):
        for x in range(w):
            acc = 0
            for i, kv in enumerate(k):
                xx = min(w - 1, max(0, x + i - radius))
                acc = acc + img[y, xx] * kv
            tmp[y, x] = acc
    out = np.zeros_like(img)
    for y in range(h):
        for x in range(w):
            acc = 0
            for i, kv in enumerate(k):
                yy = min(h - 1, max(0, y + i - radius))
                acc = acc + tmp[yy, x] * kv
            out[y, x] = acc
    return out
