"""Animated explainers: charts, diagrams, routes, and handwriting reveal."""
from __future__ import annotations

import math
import numpy as np
import cv2


PALETTE = [
    (0.20, 0.55, 0.86),
    (0.90, 0.45, 0.22),
    (0.25, 0.70, 0.45),
    (0.85, 0.70, 0.20),
    (0.62, 0.38, 0.78),
    (0.20, 0.70, 0.72),
]


def _f(v, fallback=0.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return float(fallback)
    return x if math.isfinite(x) else float(fallback)


def _clamp01(t):
    return float(np.clip(_f(t, 0.0), 0.0, 1.0))


def _size(aspect, width=None, height=None):
    if width and height:
        return max(1, int(width)), max(1, int(height))
    if aspect == "9:16":
        return 540, 960
    return 960, 540


def _canvas(w, h, bg=(0.08, 0.09, 0.11)):
    img = np.zeros((h, w, 4), np.float32)
    img[:, :, 0] = bg[0]
    img[:, :, 1] = bg[1]
    img[:, :, 2] = bg[2]
    img[:, :, 3] = 1.0
    return img


def _fit_text(text, max_w, max_h, start=28):
    text = "" if text is None else str(text)
    scale = start / 30.0
    thick = 1
    while scale > 0.25:
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
        if tw <= max_w and th <= max_h:
            return text, scale, thick, tw, th
        scale *= 0.86
    # Still too wide: keep the shrunk size. The caller clips the draw box.
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
    return text, scale, thick, tw, th


def _draw_text(img, text, x, y, max_w, max_h, color=(0.95, 0.95, 0.93), start=28):
    text, scale, thick, tw, th = _fit_text(text, max_w, max_h, start)
    px = int(np.clip(x, 0, max(0, img.shape[1] - 1)))
    py = int(np.clip(y + th, th, img.shape[0] - 1))
    x0 = max(0, px - 1)
    y0 = max(0, py - th - 2)
    x1 = min(img.shape[1], px + tw + 2)
    y1 = min(img.shape[0], py + 4)
    if x1 <= x0 or y1 <= y0:
        return th
    mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.putText(mask, text, (px - x0, py - y0), cv2.FONT_HERSHEY_SIMPLEX, scale, 255, thick, cv2.LINE_AA)
    a = mask.astype(np.float32) / 255.0
    roi = img[y0:y1, x0:x1]
    for ch in range(3):
        roi[:, :, ch] = roi[:, :, ch] * (1.0 - a) + float(color[ch]) * a
    roi[:, :, 3] = np.maximum(roi[:, :, 3], a)
    return th


def _values(data):
    vals = []
    for v in data or []:
        if isinstance(v, dict):
            vals.append(_f(v.get("value", 0.0), 0.0))
        else:
            vals.append(_f(v, 0.0))
    return vals


def _labels(data):
    out = []
    for i, v in enumerate(data or []):
        if isinstance(v, dict):
            out.append(str(v.get("label", i)))
        else:
            out.append(str(i))
    return out


def _ease(t):
    t = _clamp01(t)
    return t * t * (3.0 - 2.0 * t)


def render(spec, t=1.0):
    """Render one explainer frame. spec is a dict. Returns float32 HxWx4."""
    spec = spec or {}
    w, h = _size(spec.get("aspect", "16:9"), spec.get("width"), spec.get("height"))
    kind = str(spec.get("type", "bar"))
    t = _ease(t)
    bg = spec.get("background")
    if bg is not None:
        pic = np.asarray(bg)
        if pic.dtype == np.uint8:
            pic = pic.astype(np.float32) / 255.0
        if pic.ndim == 2:
            pic = np.dstack([pic, pic, pic])
        if pic.shape[2] == 3:
            pic = np.concatenate([pic, np.ones(pic.shape[:2] + (1,), np.float32)], axis=2)
        img = cv2.resize(pic.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
        img = np.clip(img, 0.0, 1.0)
    else:
        img = _canvas(w, h)
    title = spec.get("title", "")
    top = 8
    if title:
        top = 12 + _draw_text(img, title, 16, 8, w - 32, 36, start=26)
    if kind == "bar":
        _bars(img, spec, t, top)
    elif kind == "line":
        _line(img, spec, t, top)
    elif kind == "pie":
        _pie(img, spec, t, top)
    elif kind == "counter":
        _counter(img, spec, t, top)
    elif kind == "timeline":
        _timeline(img, spec, t, top)
    elif kind == "comparison":
        _comparison(img, spec, t, top)
    elif kind == "diagram":
        _diagram(img, spec, t, top)
    elif kind == "route":
        _route(img, spec, t, top)
    elif kind == "handwriting":
        _hand(img, spec, t, top)
    else:
        _draw_text(img, "unknown chart", 16, h // 2, w - 32, 30)
    np.clip(img, 0.0, 1.0, out=img)
    return img.astype(np.float32, copy=False)


def _plot_box(img, top):
    h, w = img.shape[:2]
    return 48, top + 16, w - 24, h - 36


def _bars(img, spec, t, top):
    vals = _values(spec.get("data"))
    labels = _labels(spec.get("data"))
    x0, y0, x1, y1 = _plot_box(img, top)
    if not vals:
        _draw_text(img, "no data", x0, (y0 + y1) // 2, x1 - x0, 24)
        return
    lo = min(0.0, min(vals))
    hi = max(0.0, max(vals))
    span = max(hi - lo, 1e-6)
    n = len(vals)
    gap = 8
    bw = max(2, int((x1 - x0 - gap * (n + 1)) / n))
    base = y1 - int((0.0 - lo) / span * (y1 - y0))
    for i, v in enumerate(vals):
        x = x0 + gap + i * (bw + gap)
        yv = y1 - int((v - lo) / span * (y1 - y0))
        ya = int(base + (yv - base) * t)
        color = PALETTE[i % len(PALETTE)]
        y_a, y_b = sorted((ya, base))
        cv2.rectangle(img, (x, y_a), (x + bw, y_b), color + (1.0,), -1)
        if labels:
            _draw_text(img, labels[i], x, y1 + 2, bw + gap, 18, start=14)


def _line(img, spec, t, top):
    vals = _values(spec.get("data"))
    x0, y0, x1, y1 = _plot_box(img, top)
    if len(vals) < 1:
        return
    lo, hi = min(vals), max(vals)
    span = max(hi - lo, 1e-6)
    pts = []
    for i, v in enumerate(vals):
        x = x0 if len(vals) == 1 else int(x0 + i * (x1 - x0) / (len(vals) - 1))
        y = int(y1 - (v - lo) / span * (y1 - y0))
        pts.append((x, y))
    nshow = max(1, int(math.ceil(len(pts) * max(t, 1e-3))))
    for i in range(1, nshow):
        cv2.line(img, pts[i - 1], pts[i], (0.35, 0.75, 0.95, 1.0), 2, cv2.LINE_AA)
    for p in pts[:nshow]:
        cv2.circle(img, p, 3, (0.95, 0.85, 0.35, 1.0), -1, cv2.LINE_AA)


def _pie(img, spec, t, top):
    vals = [max(0.0, v) for v in _values(spec.get("data"))]
    labels = _labels(spec.get("data"))
    h, w = img.shape[:2]
    total = sum(vals)
    cx, cy = w // 2, (top + h) // 2
    rad = max(8, min(w, h - top) // 3)
    if total <= 1e-9:
        cv2.circle(img, (cx, cy), rad, (0.3, 0.3, 0.32, 1.0), 2, cv2.LINE_AA)
        return
    ang = -90.0
    sweep_left = 360.0 * t
    for i, v in enumerate(vals):
        sweep = 360.0 * (v / total)
        use = min(sweep, max(0.0, sweep_left))
        if use > 0.2:
            cv2.ellipse(img, (cx, cy), (rad, rad), 0, ang, ang + use, PALETTE[i % len(PALETTE)] + (1.0,), -1, cv2.LINE_AA)
        ang += sweep
        sweep_left -= sweep
        if i < len(labels):
            _draw_text(img, labels[i], 16, top + 8 + i * 18, w // 3, 16, start=14)


def _counter(img, spec, t, top):
    target = _f(spec.get("value", 0.0), 0.0)
    shown = target * t
    text = spec.get("format", "{:.0f}").format(shown) if isinstance(spec.get("format", "{:.0f}"), str) else str(int(shown))
    h, w = img.shape[:2]
    _draw_text(img, text, w // 6, h // 2 - 10, 2 * w // 3, h // 3, start=64)


def _timeline(img, spec, t, top):
    items = spec.get("data") or []
    h, w = img.shape[:2]
    y = (top + h) // 2
    cv2.line(img, (40, y), (w - 40, y), (0.7, 0.72, 0.75, 1.0), 2, cv2.LINE_AA)
    n = max(len(items), 1)
    shown = t * max(n - 1, 1)
    for i, item in enumerate(items):
        x = 40 if n == 1 else int(40 + i * (w - 80) / (n - 1))
        on = i <= shown + 1e-6
        col = (0.95, 0.75, 0.25, 1.0) if on else (0.35, 0.36, 0.38, 1.0)
        cv2.circle(img, (x, y), 7, col, -1, cv2.LINE_AA)
        label = item.get("label", str(i)) if isinstance(item, dict) else str(item)
        _draw_text(img, label, max(8, x - 30), y + 14, 80, 18, start=14)


def _comparison(img, spec, t, top):
    left = spec.get("left", {"label": "A", "value": 0})
    right = spec.get("right", {"label": "B", "value": 0})
    data = [left, right]
    spec2 = dict(spec)
    spec2["data"] = data
    _bars(img, spec2, t, top)


def _diagram(img, spec, t, top):
    shapes = spec.get("shapes") or []
    h, w = img.shape[:2]
    nshow = int(math.ceil(len(shapes) * max(t, 0.0)))
    for i, sh in enumerate(shapes[:nshow]):
        pts = np.array(sh.get("points", []), np.float32)
        if pts.size < 4:
            continue
        pts = pts.reshape(-1, 2)
        # Points are 0..1 of the frame.
        poly = np.stack([pts[:, 0] * (w - 1), pts[:, 1] * (h - 1)], axis=1).astype(np.int32)
        col = tuple(sh.get("color", PALETTE[i % len(PALETTE)])) + (1.0,)
        cv2.fillPoly(img, [poly], col, cv2.LINE_AA)
        if sh.get("label"):
            cx, cy = int(poly[:, 0].mean()), int(poly[:, 1].mean())
            _draw_text(img, sh.get("label"), cx - 20, cy, 80, 18, start=14)


def _route(img, spec, t, top):
    pts = np.array(spec.get("path") or [], np.float32)
    if pts.size < 4:
        return
    pts = pts.reshape(-1, 2)
    h, w = img.shape[:2]
    poly = np.stack([pts[:, 0] * (w - 1), pts[:, 1] * (h - 1)], axis=1)
    # Reveal by length.
    seg = np.sqrt(((poly[1:] - poly[:-1]) ** 2).sum(axis=1))
    total = float(seg.sum())
    want = total * t
    drawn = [poly[0]]
    acc = 0.0
    for i, length in enumerate(seg):
        if acc + length <= want or length < 1e-6:
            drawn.append(poly[i + 1])
            acc += length
        else:
            u = (want - acc) / max(length, 1e-6)
            drawn.append(poly[i] + (poly[i + 1] - poly[i]) * u)
            break
    arr = np.array(drawn, np.int32)
    if len(arr) >= 2:
        cv2.polylines(img, [arr], False, (0.95, 0.35, 0.2, 1.0), 3, cv2.LINE_AA)
    cv2.circle(img, tuple(np.int32(poly[0])), 5, (0.2, 0.8, 0.4, 1.0), -1)
    cv2.circle(img, tuple(np.int32(drawn[-1])), 5, (0.95, 0.8, 0.2, 1.0), -1)


def _hand(img, spec, t, top):
    _route(img, spec, t, top)
