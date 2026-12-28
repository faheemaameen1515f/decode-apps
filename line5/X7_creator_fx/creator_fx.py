"""Twenty creator effects for a compositor. Premultiplied RGBA in and out."""
from __future__ import annotations

import math
import numpy as np
import cv2


def _f(v, fallback=0.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return float(fallback)
    return x if math.isfinite(x) else float(fallback)


def _ctx(ctx, img):
    h, w = img.shape[:2]
    ctx = ctx or {}
    s = max(_f(ctx.get("s", 1.0), 1.0), 1e-4)
    return {
        "s": s,
        "ox": _f(ctx.get("ox", 0.0), 0.0),
        "oy": _f(ctx.get("oy", 0.0), 0.0),
        "t": _f(ctx.get("t", 0.0), 0.0),
        "fps": max(_f(ctx.get("fps", 25.0), 25.0), 1.0),
        "h": h,
        "w": w,
    }


def _frame(c):
    return int(math.floor(c["t"] * c["fps"] + 1e-6))


def _copy(img):
    return np.array(img, dtype=np.float32, copy=True)


def _straight(img):
    a = img[:, :, 3]
    inv = 1.0 / np.maximum(a, 1e-6)
    rgb = np.empty(img.shape[:2] + (3,), np.float32)
    for ch in range(3):
        rgb[:, :, ch] = np.clip(img[:, :, ch] * inv, 0.0, 1.0)
    return rgb, a


def _premult(rgb, alpha):
    out = np.empty(rgb.shape[:2] + (4,), np.float32)
    a = np.clip(alpha, 0.0, 1.0)
    for ch in range(3):
        out[:, :, ch] = np.clip(rgb[:, :, ch], 0.0, 1.0) * a
    out[:, :, 3] = a
    return out


def _finish(out):
    np.clip(out, 0.0, 1.0, out=out)
    a = out[:, :, 3]
    for ch in range(3):
        out[:, :, ch] = np.minimum(out[:, :, ch], a)
    return out


def _mix(base, styled, amount):
    a = float(np.clip(amount, 0.0, 1.0))
    if a <= 1e-6:
        return _copy(base)
    if a >= 0.999:
        return _finish(styled)
    out = styled * a
    out += base * (1.0 - a)
    return _finish(out)


def _layer_xy(c):
    ys = c["oy"] + (np.arange(c["h"], dtype=np.float32) + 0.5) / c["s"]
    xs = c["ox"] + (np.arange(c["w"], dtype=np.float32) + 0.5) / c["s"]
    return xs, ys


def _hash2(ix, iy, seed, frame):
    x = (ix.astype(np.uint64) * np.uint64(374761393)
         + iy.astype(np.uint64) * np.uint64(668265263)
         + np.uint64(int(seed) & 0xFFFFFFFF) * np.uint64(1274126177)
         + np.uint64(int(frame) & 0xFFFFFFFF) * np.uint64(2246822519))
    x = x & np.uint64(0xFFFFFFFF)
    x = x ^ (x >> np.uint64(13))
    x = (x * np.uint64(1274126177)) & np.uint64(0xFFFFFFFF)
    x = x ^ (x >> np.uint64(16))
    return (x & np.uint64(0xFFFFFF)).astype(np.float32) / np.float32(16777215.0)


def _noise(c, seed, frame, cell):
    # cell is in layer pixels. A small hashed grid is resized to the buffer.
    cell_buf = max(float(cell) * c["s"], 1.0)
    gh = int(math.ceil(c["h"] / cell_buf)) + 2
    gw = int(math.ceil(c["w"] / cell_buf)) + 2
    iy = np.arange(gh, dtype=np.int32) + int(math.floor(c["oy"] / max(cell, 1.0)))
    ix = np.arange(gw, dtype=np.int32) + int(math.floor(c["ox"] / max(cell, 1.0)))
    grid = _hash2(ix[None, :], iy[:, None], seed, frame)
    return cv2.resize(grid, (c["w"], c["h"]), interpolation=cv2.INTER_LINEAR)


def _luma(rgb):
    return rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114


def fx_film_burn(img, p, ctx):
    """Warm film burn creeping in from the edges."""
    src = _copy(img)
    amt = _f(p.get("amount", 60.0), 60.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    n = _noise(c, int(_f(p.get("seed", 1), 1)), _frame(c), 18.0)
    xs, ys = _layer_xy(c)
    # Edge distance in layer pixels, normalised by a soft width.
    # Use buffer edges mapped back so the burn stays on the picture border.
    yy = (np.arange(c["h"], dtype=np.float32) + 0.5) / max(c["h"], 1)
    xx = (np.arange(c["w"], dtype=np.float32) + 0.5) / max(c["w"], 1)
    edge = np.minimum(np.minimum(xx[None, :], 1.0 - xx[None, :]),
                      np.minimum(yy[:, None], 1.0 - yy[:, None]))
    burn = np.clip((0.22 + 0.18 * n - edge) * 3.2, 0.0, 1.0)
    burn *= 0.65 + 0.35 * math.sin(_frame(c) * 0.37)
    col = np.array(p.get("color", [1.0, 0.45, 0.12]), np.float32)
    out_rgb = rgb * (1.0 - burn[:, :, None] * 0.85) + col.reshape(1, 1, 3) * burn[:, :, None]
    return _mix(src, _premult(out_rgb, alpha), amt)


def fx_halation(img, p, ctx):
    """Red-orange glow that bleeds out of bright areas."""
    src = _copy(img)
    amt = _f(p.get("amount", 55.0), 55.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    y = _luma(rgb)
    hi = np.clip((y - 0.62) / 0.38, 0.0, 1.0) * alpha
    rad = max(_f(p.get("radius", 8.0), 8.0), 0.4)
    glow = cv2.GaussianBlur(hi, (0, 0), rad)
    col = np.array(p.get("color", [1.0, 0.35, 0.12]), np.float32)
    out_rgb = np.clip(rgb + glow[:, :, None] * col.reshape(1, 1, 3) * 0.85, 0.0, 1.0)
    return _mix(src, _premult(out_rgb, alpha), amt)


def fx_super8(img, p, ctx):
    """Warm super-8 grade with grain, vignette, and a small gate weave."""
    src = _copy(img)
    amt = _f(p.get("amount", 70.0), 70.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    fr = _frame(c)
    seed = int(_f(p.get("seed", 8), 8))
    alpha = src[:, :, 3]
    grain = _noise(c, seed, fr, 1.6) - 0.5
    yy = np.linspace(-1.0, 1.0, c["h"], dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, c["w"], dtype=np.float32)[None, :]
    vig = np.clip(1.0 - 0.45 * (xx * xx + yy * yy), 0.35, 1.0)
    styled = src.copy()
    styled[:, :, 0] = np.clip(styled[:, :, 0] * 1.08 + 0.03 * alpha, 0, 1)
    styled[:, :, 2] = styled[:, :, 2] * 0.86
    for ch in range(3):
        styled[:, :, ch] = np.clip(styled[:, :, ch] * vig + grain * 0.08 * alpha, 0, 1)
    return _mix(src, styled, amt)


def fx_datamosh(img, p, ctx):
    """Block smear that drags picture chunks sideways like a broken frame."""
    src = _copy(img)
    amt = _f(p.get("amount", 60.0), 60.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    block = max(4, int(round(_f(p.get("block", 16.0), 16.0))))
    fr = _frame(c)
    seed = int(_f(p.get("seed", 3), 3))
    h, w = c["h"], c["w"]
    by = (np.arange(h) // block).astype(np.int32)
    bx = (np.arange(w) // block).astype(np.int32)
    hv = _hash2(bx[None, :], by[:, None], seed, fr)
    shift = np.where(hv < 0.55, 0, ((hv - 0.55) * 36.0).astype(np.int32) * np.where(hv > 0.75, 1, -1))
    xs = np.clip(np.arange(w)[None, :] + shift, 0, w - 1)
    rows = np.arange(h)[:, None]
    out = src[rows, xs]
    return _mix(src, _finish(out), amt)


def fx_pixel_sort(img, p, ctx):
    """Sort bright runs of pixels along each row."""
    src = _copy(img)
    amt = _f(p.get("amount", 70.0), 70.0) / 100.0
    if amt <= 1e-6:
        return src
    rgb, alpha = _straight(src)
    y = _luma(rgb)
    thr = _f(p.get("threshold", 45.0), 45.0) / 100.0
    out = src.copy()
    h, w = src.shape[:2]
    for row in range(h):
        mask = y[row] >= thr
        if not np.any(mask):
            continue
        idx = np.where(mask)[0]
        order = idx[np.argsort(y[row, idx], kind="mergesort")]
        out[row, idx] = src[row, order]
    return _mix(src, out, amt)


def fx_halftone(img, p, ctx):
    """Print-like halftone dots sized by darkness."""
    src = _copy(img)
    amt = _f(p.get("amount", 80.0), 80.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    cell = max(_f(p.get("cell", 6.0), 6.0), 1.0)
    # cell is already in buffer pixels.
    xs = np.arange(c["w"], dtype=np.float32) + 0.5
    ys = np.arange(c["h"], dtype=np.float32) + 0.5
    lx = np.mod(xs, cell) - 0.5 * cell
    ly = np.mod(ys, cell) - 0.5 * cell
    dist = np.sqrt(lx[None, :] ** 2 + ly[:, None] ** 2)
    y = _luma(rgb)
    radius = (1.0 - y) * 0.48 * cell
    dot = np.clip((radius - dist) / max(cell * 0.28, 0.45) + 0.5, 0.0, 1.0)
    ink = np.array(p.get("color", [0.08, 0.08, 0.1]), np.float32)
    paper = np.array([0.93, 0.91, 0.86], np.float32)
    out_rgb = np.empty_like(rgb)
    for ch in range(3):
        out_rgb[:, :, ch] = paper[ch] * (1.0 - dot) + ink[ch] * dot
    return _mix(src, _premult(out_rgb, alpha), amt)


def fx_paper_cut(img, p, ctx):
    """Cut-paper edge: posterised fill with a pale rim."""
    src = _copy(img)
    amt = _f(p.get("amount", 75.0), 75.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    levels = max(2, int(_f(p.get("levels", 4), 4)))
    post = np.round(rgb * (levels - 1)) / float(levels - 1)
    edge = cv2.Canny((alpha * 255).astype(np.uint8), 40, 120)
    k = max(1, int(round(2 * c["s"])))
    edge = cv2.dilate(edge, np.ones((k, k), np.uint8))
    rim = (edge > 0).astype(np.float32)
    out_rgb = post * (1.0 - 0.65 * rim[:, :, None]) + 0.95 * rim[:, :, None]
    return _mix(src, _premult(out_rgb, alpha), amt)


def fx_collage_tear(img, p, ctx):
    """Torn paper strip that shifts a band of the picture."""
    src = _copy(img)
    amt = _f(p.get("amount", 70.0), 70.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    yy = (np.arange(c["h"], dtype=np.float32) + 0.5) / max(c["h"], 1)
    xx = (np.arange(c["w"], dtype=np.float32) + 0.5) / max(c["w"], 1)
    tear = np.abs(yy[:, None] - (0.48 + 0.04 * np.sin(xx[None, :] * 18.0))) < 0.045
    shift = int(round(10 * c["s"]))
    torn = src.copy()
    torn[:, shift:] = src[:, :-shift]
    torn[:, :shift] = src[:, :1]
    paper = np.array([0.92, 0.9, 0.84], np.float32)
    rgb_t, a_t = _straight(torn)
    rgb_t = np.where(tear[:, :, None], paper.reshape(1, 1, 3), rgb_t)
    return _mix(src, _premult(rgb_t, np.maximum(a_t, tear.astype(np.float32))), amt)


def fx_scribble(img, p, ctx):
    """Moving scribble outline drawn from the picture edges."""
    src = _copy(img)
    amt = _f(p.get("amount", 80.0), 80.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    gray = (_luma(rgb) * 255).astype(np.uint8)
    edges = cv2.Canny(gray, 60, 140).astype(np.float32) / 255.0
    fr = _frame(c)
    shift = int(round(math.sin(fr * 0.7) * 2.0 * c["s"]))
    wobble = np.roll(edges, shift, axis=1)
    col = np.array(p.get("color", [0.1, 0.1, 0.12]), np.float32)
    out_rgb = rgb * (1.0 - wobble[:, :, None]) + col.reshape(1, 1, 3) * wobble[:, :, None]
    return _mix(src, _premult(out_rgb, np.maximum(alpha, wobble)), amt)


def fx_ink_reveal(img, p, ctx):
    """Ink wash that reveals the picture from a moving blot."""
    src = _copy(img)
    amt = _f(p.get("amount", 70.0), 70.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    n = _noise(c, int(_f(p.get("seed", 5), 5)), 0, 28.0)
    phase = 0.5 + 0.5 * math.sin(c["t"] * 1.4)
    mask = np.clip((n - (0.25 + 0.4 * (1.0 - phase))) * 3.0, 0.0, 1.0)
    ink = np.array([0.07, 0.07, 0.09], np.float32)
    out_rgb = ink.reshape(1, 1, 3) * (1.0 - mask[:, :, None]) + rgb * mask[:, :, None]
    return _mix(src, _premult(out_rgb, alpha), amt)


def fx_glass(img, p, ctx):
    """Glass refraction that bends the picture through a noise field."""
    src = _copy(img)
    amt = _f(p.get("amount", 60.0), 60.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    n1 = _noise(c, int(_f(p.get("seed", 2), 2)), 0, 16.0)
    n2 = _noise(c, int(_f(p.get("seed", 2), 2)) + 17, 0, 16.0)
    strength = _f(p.get("strength", 8.0), 8.0)
    map_x = np.arange(c["w"], dtype=np.float32)[None, :] + (n1 - 0.5) * 2.0 * strength
    map_y = np.arange(c["h"], dtype=np.float32)[:, None] + (n2 - 0.5) * 2.0 * strength
    map_x = np.broadcast_to(map_x, (c["h"], c["w"])).astype(np.float32).copy()
    map_y = np.broadcast_to(map_y, (c["h"], c["w"])).astype(np.float32).copy()
    warped = cv2.remap(src, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return _mix(src, _finish(warped), amt)


def fx_liquid(img, p, ctx):
    """Liquid warp that ripples the picture over time."""
    src = _copy(img)
    amt = _f(p.get("amount", 65.0), 65.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    xs, ys = _layer_xy(c)
    amp = _f(p.get("strength", 6.0), 6.0)
    wave = np.sin(ys[:, None] * 0.08 + c["t"] * 3.0) * amp
    wave2 = np.cos(xs[None, :] * 0.07 - c["t"] * 2.4) * amp
    map_x = np.arange(c["w"], dtype=np.float32)[None, :] + wave
    map_y = np.arange(c["h"], dtype=np.float32)[:, None] + wave2
    map_x = np.broadcast_to(map_x, (c["h"], c["w"])).astype(np.float32)
    map_y = np.broadcast_to(map_y, (c["h"], c["w"])).astype(np.float32)
    warped = cv2.remap(src, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return _mix(src, _finish(warped), amt)


def fx_speed_blur(img, p, ctx):
    """Horizontal speed-ramp blur."""
    src = _copy(img)
    amt = _f(p.get("amount", 60.0), 60.0) / 100.0
    if amt <= 1e-6:
        return src
    length = max(1, int(round(_f(p.get("length", 12.0), 12.0))))
    k = np.zeros((1, length * 2 + 1), np.float32)
    k[0, :] = 1.0 / k.size
    blurred = cv2.filter2D(src, -1, k, borderType=cv2.BORDER_REFLECT)
    return _mix(src, _finish(blurred), amt)


def fx_shake(img, p, ctx):
    """Camera shake from a hashed offset for this frame."""
    src = _copy(img)
    amt = _f(p.get("amount", 50.0), 50.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    fr = _frame(c)
    seed = int(_f(p.get("seed", 6), 6))
    hx = float(_hash2(np.array([fr]), np.array([1]), seed, fr)[0])
    hy = float(_hash2(np.array([fr]), np.array([2]), seed, fr)[0])
    mag = _f(p.get("strength", 6.0), 6.0) * amt
    dx = (hx - 0.5) * 2.0 * mag
    dy = (hy - 0.5) * 2.0 * mag
    M = np.array([[1, 0, dx], [0, 1, dy]], np.float32)
    moved = cv2.warpAffine(src, M, (c["w"], c["h"]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return _finish(moved)


def fx_zoom_echo(img, p, ctx):
    """Zoom echo that stacks scaled copies of the picture."""
    src = _copy(img)
    amt = _f(p.get("amount", 55.0), 55.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    acc = src.astype(np.float32) * 0.55
    for i, scale in enumerate((1.06, 1.12, 1.20)):
        M = cv2.getRotationMatrix2D((c["w"] * 0.5, c["h"] * 0.5), 0.0, scale)
        layer = cv2.warpAffine(src, M, (c["w"], c["h"]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        acc += layer * (0.22 - 0.04 * i)
    return _mix(src, _finish(acc), amt)


def fx_light_sweep(img, p, ctx):
    """Bright diagonal sweep that travels across the picture."""
    src = _copy(img)
    amt = _f(p.get("amount", 60.0), 60.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    xs, ys = _layer_xy(c)
    span = float(xs.max() - xs.min() + 80.0)
    pos = float(xs.min()) - 20.0 + (c["t"] * 90.0) % max(span, 1.0)
    band = np.exp(-0.5 * ((xs[None, :] + ys[:, None] * 0.35 - pos) / 48.0) ** 2)
    col = np.array(p.get("color", [1.0, 0.95, 0.8]), np.float32)
    out_rgb = np.clip(rgb + band[:, :, None] * col.reshape(1, 1, 3) * 0.7, 0, 1)
    return _mix(src, _premult(out_rgb, alpha), amt)


def fx_neon(img, p, ctx):
    """Neon edge glow in a chosen colour."""
    src = _copy(img)
    amt = _f(p.get("amount", 75.0), 75.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    gray = (_luma(rgb) * 255).astype(np.uint8)
    edges = cv2.Canny(gray, 50, 130).astype(np.float32) / 255.0
    glow = cv2.GaussianBlur(edges, (0, 0), max(1.2, 2.5 * c["s"]))
    col = np.array(p.get("color", [0.2, 0.9, 1.0]), np.float32)
    out_rgb = np.clip(rgb * 0.35 + glow[:, :, None] * col.reshape(1, 1, 3) * 1.4, 0, 1)
    return _mix(src, _premult(out_rgb, np.maximum(alpha, glow)), amt)


def fx_dot_matrix(img, p, ctx):
    """Dot-matrix screen made of round lamps."""
    src = _copy(img)
    amt = _f(p.get("amount", 85.0), 85.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    cell = max(_f(p.get("cell", 5.0), 5.0), 1.0)
    xs = np.arange(c["w"], dtype=np.float32) + 0.5
    ys = np.arange(c["h"], dtype=np.float32) + 0.5
    lx = np.mod(xs, cell) - 0.5 * cell
    ly = np.mod(ys, cell) - 0.5 * cell
    dist = np.sqrt(lx[None, :] ** 2 + ly[:, None] ** 2)
    lamp = np.clip(1.0 - dist / (0.38 * cell), 0.0, 1.0)
    y = _luma(rgb)
    col = np.array(p.get("color", [0.3, 1.0, 0.45]), np.float32)
    out_rgb = col.reshape(1, 1, 3) * (lamp * y)[:, :, None]
    return _mix(src, _premult(out_rgb, alpha), amt)


def fx_blueprint(img, p, ctx):
    """Blueprint look: blue paper with pale drawn edges."""
    src = _copy(img)
    amt = _f(p.get("amount", 85.0), 85.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rgb, alpha = _straight(src)
    y = _luma(rgb)
    gx = cv2.Sobel(y, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(y, cv2.CV_32F, 0, 1, ksize=3)
    edges = np.clip((np.abs(gx) + np.abs(gy)) * 1.2, 0.0, 1.0)
    paper = np.array([0.08, 0.22, 0.48], np.float32)
    line = np.array([0.75, 0.88, 1.0], np.float32)
    out_rgb = paper.reshape(1, 1, 3) * (1.0 - edges[:, :, None]) + line.reshape(1, 1, 3) * edges[:, :, None]
    return _mix(src, _premult(out_rgb, np.maximum(alpha, edges * 0.0 + alpha)), amt)


def fx_dream(img, p, ctx):
    """Soft dream glow: blurred highlights lifted over the picture."""
    src = _copy(img)
    amt = _f(p.get("amount", 55.0), 55.0) / 100.0
    if amt <= 1e-6:
        return src
    c = _ctx(ctx, src)
    rad = max(_f(p.get("radius", 6.0), 6.0), 0.5)
    blur = cv2.GaussianBlur(src, (0, 0), rad)
    glow = np.clip(src + blur * 0.45, 0.0, 1.0)
    return _mix(src, _finish(glow), amt)


def _entry(label, fn, defaults, px=(), grainy=False):
    return {
        "label": label,
        "group": "Creator",
        "fn": fn,
        "defaults": defaults,
        "px": px,
        "off": {"amount": 0.0},
        "grainy": grainy,
    }


EFFECTS = {
    "film_burn": _entry("Film Burn", fx_film_burn,
                        {"amount": 60.0, "color": [1.0, 0.45, 0.12], "seed": 1}, grainy=True),
    "halation": _entry("Halation", fx_halation,
                       {"amount": 55.0, "radius": 8.0, "color": [1.0, 0.35, 0.12]}, px=("radius",)),
    "super8": _entry("Super 8", fx_super8,
                     {"amount": 70.0, "seed": 8}, grainy=True),
    "datamosh": _entry("Datamosh Smear", fx_datamosh,
                       {"amount": 60.0, "block": 16.0, "seed": 3}, px=("block",), grainy=True),
    "pixel_sort": _entry("Pixel Sort", fx_pixel_sort,
                         {"amount": 70.0, "threshold": 45.0}, grainy=True),
    "halftone": _entry("Halftone Print", fx_halftone,
                       {"amount": 80.0, "cell": 6.0, "color": [0.08, 0.08, 0.1]}, px=("cell",), grainy=True),
    "paper_cut": _entry("Paper Cut-out", fx_paper_cut,
                        {"amount": 75.0, "levels": 4.0}),
    "collage_tear": _entry("Collage Tear", fx_collage_tear,
                           {"amount": 70.0, "seed": 4}, grainy=True),
    "scribble": _entry("Scribble Outline", fx_scribble,
                       {"amount": 80.0, "color": [0.1, 0.1, 0.12], "seed": 9}, grainy=True),
    "ink_reveal": _entry("Ink Reveal", fx_ink_reveal,
                         {"amount": 70.0, "seed": 5}),
    "glass": _entry("Glass Refraction", fx_glass,
                    {"amount": 60.0, "strength": 8.0, "seed": 2}, px=("strength",)),
    "liquid": _entry("Liquid Warp", fx_liquid,
                     {"amount": 65.0, "strength": 6.0}, px=("strength",)),
    "speed_blur": _entry("Speed Ramp Blur", fx_speed_blur,
                         {"amount": 60.0, "length": 12.0}, px=("length",)),
    "shake": _entry("Camera Shake", fx_shake,
                    {"amount": 50.0, "strength": 6.0, "seed": 6}, px=("strength",)),
    "zoom_echo": _entry("Zoom Echo", fx_zoom_echo, {"amount": 55.0}),
    "light_sweep": _entry("Light Sweep", fx_light_sweep,
                          {"amount": 60.0, "color": [1.0, 0.95, 0.8]}),
    "neon": _entry("Neon Edge", fx_neon,
                   {"amount": 75.0, "color": [0.2, 0.9, 1.0]}),
    "dot_matrix": _entry("Dot Matrix", fx_dot_matrix,
                         {"amount": 85.0, "cell": 5.0, "color": [0.3, 1.0, 0.45]}, px=("cell",), grainy=True),
    "blueprint": _entry("Blueprint", fx_blueprint, {"amount": 85.0}, grainy=True),
    "dream": _entry("Soft Dream Glow", fx_dream,
                    {"amount": 55.0, "radius": 6.0}, px=("radius",)),
}
