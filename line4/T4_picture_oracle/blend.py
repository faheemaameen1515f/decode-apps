"""38 blend modes on float RGBA pictures. Slow per-pixel maths."""

from __future__ import annotations

import numpy as np

MODES = [
    "normal", "dissolve", "dancing_dissolve",
    "darken", "multiply", "color_burn", "classic_color_burn", "linear_burn", "darker_color",
    "add", "lighten", "screen", "color_dodge", "classic_color_dodge", "linear_dodge", "lighter_color",
    "overlay", "soft_light", "hard_light", "linear_light", "vivid_light", "pin_light", "hard_mix",
    "difference", "classic_difference", "exclusion", "subtract", "divide",
    "hue", "saturation", "color", "luminosity",
    "stencil_alpha", "stencil_luma", "silhouette_alpha", "silhouette_luma",
    "alpha_add", "luminescent_premul",
]


def _clip(x):
    return np.minimum(1.0, np.maximum(0.0, x))


def _lum(rgb):
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def _sat(rgb):
    return np.max(rgb, axis=-1) - np.min(rgb, axis=-1)


def _set_lum(rgb, lum):
    d = lum - _lum(rgb)
    out = rgb + d[..., None]
    # clip by scaling toward lum
    l = lum
    n = np.min(out, axis=-1)
    x = np.max(out, axis=-1)
    out = np.where((n < 0)[..., None], l[..., None] + (out - l[..., None]) * (l / np.maximum(l - n, 1e-12))[..., None], out)
    out = np.where((x > 1)[..., None], l[..., None] + (out - l[..., None]) * ((1 - l) / np.maximum(x - l, 1e-12))[..., None], out)
    return _clip(out)


def _set_sat(rgb, sat):
    mn = np.min(rgb, axis=-1)
    mx = np.max(rgb, axis=-1)
    out = np.zeros_like(rgb)
    span = mx - mn
    for c in range(3):
        out[..., c] = np.where(span > 1e-12, (rgb[..., c] - mn) * sat / np.maximum(span, 1e-12), 0.0)
    return out


def _channel_blend(mode, b, s):
    if mode == "darken":
        return np.minimum(b, s)
    if mode == "multiply":
        return b * s
    if mode in ("color_burn", "classic_color_burn"):
        return np.where(s <= 1e-12, 0.0, 1.0 - np.minimum(1.0, (1.0 - b) / np.maximum(s, 1e-12)))
    if mode == "linear_burn":
        return b + s - 1.0
    if mode == "add" or mode == "linear_dodge":
        return b + s
    if mode == "lighten":
        return np.maximum(b, s)
    if mode == "screen":
        return b + s - b * s
    if mode in ("color_dodge", "classic_color_dodge"):
        return np.where(s >= 1.0 - 1e-12, 1.0, np.minimum(1.0, b / np.maximum(1.0 - s, 1e-12)))
    if mode == "overlay":
        return np.where(b < 0.5, 2 * b * s, 1 - 2 * (1 - b) * (1 - s))
    if mode == "soft_light":
        return np.where(s < 0.5, b - (1 - 2 * s) * b * (1 - b), b + (2 * s - 1) * (np.sqrt(np.maximum(b, 0)) - b))
    if mode == "hard_light":
        return np.where(s < 0.5, 2 * b * s, 1 - 2 * (1 - b) * (1 - s))
    if mode == "linear_light":
        return b + 2 * s - 1
    if mode == "vivid_light":
        low = np.where(s <= 1e-12, 0.0, 1.0 - np.minimum(1.0, (1.0 - b) / np.maximum(2 * s, 1e-12)))
        high = np.where(s >= 1.0 - 1e-12, 1.0, np.minimum(1.0, b / np.maximum(2 * (1 - s), 1e-12)))
        return np.where(s < 0.5, low, high)
    if mode == "pin_light":
        return np.where(s < 0.5, np.minimum(b, 2 * s), np.maximum(b, 2 * s - 1))
    if mode == "hard_mix":
        v = _channel_blend("vivid_light", b, s)
        return np.where(v < 0.5, 0.0, 1.0)
    if mode in ("difference", "classic_difference"):
        return np.abs(b - s)
    if mode == "exclusion":
        return b + s - 2 * b * s
    if mode == "subtract":
        return b - s
    if mode == "divide":
        return np.where(s <= 1e-12, 1.0, b / np.maximum(s, 1e-12))
    return s


def blend(base, src, mode, seed=0):
    if mode not in MODES:
        raise ValueError("unknown mode %s" % mode)
    base = np.asarray(base, dtype=np.float64)
    src = np.asarray(src, dtype=np.float64)
    if base.size and not np.isfinite(base).all():
        raise ValueError("base has NaN or Inf")
    if src.size and not np.isfinite(src).all():
        raise ValueError("source has NaN or Inf")
    if base.shape != src.shape:
        raise ValueError("picture size mismatch")
    b = base[..., :3]
    s = src[..., :3]
    ba = base[..., 3]
    sa = src[..., 3]
    out = np.zeros_like(base)

    if mode in ("dissolve", "dancing_dissolve"):
        rng = np.random.RandomState(int(seed) + (1 if mode == "dancing_dissolve" else 0))
        pick = rng.rand(*sa.shape) < sa
        out[..., :3] = np.where(pick[..., None], s, b)
        out[..., 3] = np.where(pick, 1.0, ba)
        return out

    if mode == "darker_color":
        use_s = _lum(s) < _lum(b)
        rgb = np.where(use_s[..., None], s, b)
    elif mode == "lighter_color":
        use_s = _lum(s) > _lum(b)
        rgb = np.where(use_s[..., None], s, b)
    elif mode == "hue":
        rgb = _set_lum(_set_sat(s, _sat(b)), _lum(b))
    elif mode == "saturation":
        rgb = _set_lum(_set_sat(b, _sat(s)), _lum(b))
    elif mode == "color":
        rgb = _set_lum(s, _lum(b))
    elif mode == "luminosity":
        rgb = _set_lum(b, _lum(s))
    elif mode == "stencil_alpha":
        out[..., :3] = b
        out[..., 3] = ba * sa
        return out
    elif mode == "stencil_luma":
        out[..., :3] = b
        out[..., 3] = ba * _lum(s) * sa
        return out
    elif mode == "silhouette_alpha":
        out[..., :3] = b
        out[..., 3] = ba * (1.0 - sa)
        return out
    elif mode == "silhouette_luma":
        out[..., :3] = b
        out[..., 3] = ba * (1.0 - _lum(s) * sa)
        return out
    elif mode == "alpha_add":
        out[..., :3] = _clip(b + s)
        out[..., 3] = _clip(ba + sa)
        return out
    elif mode == "luminescent_premul":
        out[..., :3] = _clip(b + s * sa[..., None])
        out[..., 3] = _clip(ba + sa)
        return out
    elif mode == "normal":
        rgb = s
    else:
        rgb = _channel_blend(mode, b, s)

    rgb = _clip(rgb)
    # Porter-Duff over with blended colour as source
    oa = sa + ba * (1.0 - sa)
    out_rgb = np.zeros_like(b)
    for c in range(3):
        out_rgb[..., c] = np.where(oa > 1e-12, (rgb[..., c] * sa + b[..., c] * ba * (1.0 - sa)) / np.maximum(oa, 1e-12), 0.0)
    out[..., :3] = out_rgb
    out[..., 3] = oa
    return out


def premultiply(img):
    img = np.asarray(img, dtype=np.float64).copy()
    img[..., :3] *= img[..., 3:4]
    return img


def unpremultiply(img):
    img = np.asarray(img, dtype=np.float64).copy()
    a = img[..., 3:4]
    img[..., :3] = np.where(a > 1e-12, img[..., :3] / np.maximum(a, 1e-12), 0.0)
    return img
