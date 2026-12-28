"""Caption animations as data, plus a preview renderer. Inputs stay unchanged."""

from __future__ import annotations

import math

import cv2
import numpy as np

PARAM_LIMITS = {
    "min_size": (48.0, 42.0, 96.0),
    "line_gap": (12.0, 4.0, 40.0),
    "hold_opacity": (1.0, 0.85, 1.0),
}

SAFE = {
    "shorts": {"top": 180, "bottom": 320, "left": 64, "right": 148},
    "reels": {"top": 160, "bottom": 340, "left": 60, "right": 156},
    "tiktok": {"top": 150, "bottom": 300, "left": 56, "right": 168},
}


def _curve(pairs):
    return [[float(a), float(b)] for a, b in pairs]


def _style(name, level, unit, enter_ms, dx, dy, scale, rot, opacity, blur, colour, box):
    return {
        "name": name,
        "level": int(level),
        "unit": unit,
        "enter_ms": float(enter_ms),
        "dx": _curve(dx),
        "dy": _curve(dy),
        "scale": _curve(scale),
        "rot": _curve(rot),
        "opacity": _curve(opacity),
        "blur": _curve(blur),
        "colour": colour,
        "box": box,
    }


# 40 styles, calm (level 1) to strong (level 10). Curves are [progress 0..1, value].
STYLES = [
    _style("still", 1, "line", 80, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("line_fade", 1, "line", 160, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("word_fade", 2, "word", 140, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("fade_up", 2, "word", 180, [(0, 0), (1, 0)], [(0, 18), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("fade_down", 2, "word", 180, [(0, 0), (1, 0)], [(0, -16), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("soft_scale", 2, "word", 160, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 0.94), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("soft_box", 3, "line", 180, [(0, 0), (1, 0)], [(0, 8), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "soft"),
    _style("word_up", 3, "word", 170, [(0, 0), (1, 0)], [(0, 22), (1, 0)], [(0, 0.98), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("word_left", 3, "word", 170, [(0, -16), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("word_right", 3, "word", 170, [(0, 16), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("letter_fade", 3, "letter", 120, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("letter_rise", 4, "letter", 140, [(0, 0), (1, 0)], [(0, 14), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("blur_in", 4, "word", 200, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 4), (1, 0)], "white", "none"),
    _style("warm_fade", 4, "word", 160, [(0, 0), (1, 0)], [(0, 10), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "warm", "none"),
    _style("cool_fade", 4, "word", 160, [(0, 0), (1, 0)], [(0, 10), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "cool", "none"),
    _style("box_rise", 4, "line", 190, [(0, 0), (1, 0)], [(0, 20), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "solid"),
    _style("underline", 5, "word", 150, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "underline"),
    _style("pop_scale", 5, "word", 160, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 0.82), (0.7, 1.06), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("pop_word", 5, "word", 150, [(0, 0), (1, 0)], [(0, 12), (1, 0)], [(0, 0.78), (0.65, 1.08), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "accent", "none"),
    _style("tilt_in", 5, "word", 180, [(0, 0), (1, 0)], [(0, 8), (1, 0)], [(0, 1), (1, 1)], [(0, -6), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("letter_pop", 6, "letter", 130, [(0, 0), (1, 0)], [(0, 8), (1, 0)], [(0, 0.7), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("slide_box", 6, "line", 200, [(0, -24), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "solid"),
    _style("bounce", 6, "word", 220, [(0, 0), (1, 0)], [(0, 28), (0.6, -6), (1, 0)], [(0, 0.9), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("flip_soft", 6, "word", 200, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 0.86), (1, 1)], [(0, 12), (1, 0)], [(0, 0), (1, 1)], [(0, 1), (1, 0)], "white", "none"),
    _style("glow_in", 6, "word", 180, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 0.92), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 3), (1, 0)], "accent", "soft"),
    _style("karaoke", 7, "word", 90, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1.04), (1, 1)], [(0, 0), (1, 0)], [(0, 0.35), (1, 1)], [(0, 0), (1, 0)], "accent", "none"),
    _style("stamp", 7, "word", 140, [(0, 0), (1, 0)], [(0, -10), (1, 0)], [(0, 1.18), (1, 1)], [(0, -4), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "solid"),
    _style("shake_soft", 7, "word", 180, [(0, -8), (0.4, 6), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("spin_in", 7, "word", 220, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 0.8), (1, 1)], [(0, -18), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("drop", 8, "word", 200, [(0, 0), (1, 0)], [(0, -36), (0.7, 6), (1, 0)], [(0, 1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("slam", 8, "word", 120, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1.28), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 2), (1, 0)], "accent", "solid"),
    _style("whip", 8, "line", 180, [(0, -40), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, 8), (1, 0)], [(0, 0), (1, 1)], [(0, 2), (1, 0)], "white", "none"),
    _style("letter_spin", 8, "letter", 160, [(0, 0), (1, 0)], [(0, 10), (1, 0)], [(0, 0.75), (1, 1)], [(0, 16), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("flash_box", 8, "word", 140, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1.1), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "accent", "solid"),
    _style("jitter", 9, "letter", 160, [(0, -6), (0.5, 6), (1, 0)], [(0, 4), (0.5, -4), (1, 0)], [(0, 1), (1, 1)], [(0, 4), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "none"),
    _style("explode", 9, "letter", 200, [(0, -18), (1, 0)], [(0, 18), (1, 0)], [(0, 0.6), (1, 1)], [(0, -10), (1, 0)], [(0, 0), (1, 1)], [(0, 1), (1, 0)], "accent", "none"),
    _style("punch", 9, "word", 110, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1.35), (0.5, 0.96), (1, 1)], [(0, 0), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "accent", "solid"),
    _style("swing", 9, "line", 220, [(0, 0), (1, 0)], [(0, 0), (1, 0)], [(0, 1), (1, 1)], [(0, -14), (0.55, 8), (1, 0)], [(0, 0), (1, 1)], [(0, 0), (1, 0)], "white", "soft"),
    _style("rush", 10, "word", 100, [(0, 36), (1, 0)], [(0, 0), (1, 0)], [(0, 0.7), (1, 1)], [(0, 10), (1, 0)], [(0, 0), (1, 1)], [(0, 3), (1, 0)], "accent", "none"),
    _style("impact", 10, "line", 130, [(0, 0), (1, 0)], [(0, -20), (1, 0)], [(0, 1.4), (1, 1)], [(0, -6), (1, 0)], [(0, 0), (1, 1)], [(0, 2), (1, 0)], "accent", "solid"),
]

STYLE_MAP = {s["name"]: s for s in STYLES}

COLOURS = {
    "white": (255, 255, 255),
    "warm": (255, 214, 170),
    "cool": (186, 220, 255),
    "accent": (255, 220, 64),
}


def clamp_params(params):
    src = params or {}
    out = {}
    for name, (default, lo, hi) in PARAM_LIMITS.items():
        v = src.get(name, default)
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = default
        if not math.isfinite(v):
            v = default
        if v < lo:
            v = lo
        if v > hi:
            v = hi
        out[name] = v
    return out


def styles():
    return [{"name": s["name"], "level": s["level"], "unit": s["unit"]} for s in STYLES]


def style_data(name):
    if name not in STYLE_MAP:
        raise ValueError("unknown style")
    s = STYLE_MAP[name]
    return {
        "name": s["name"],
        "level": s["level"],
        "unit": s["unit"],
        "enter_ms": s["enter_ms"],
        "dx": [list(p) for p in s["dx"]],
        "dy": [list(p) for p in s["dy"]],
        "scale": [list(p) for p in s["scale"]],
        "rot": [list(p) for p in s["rot"]],
        "opacity": [list(p) for p in s["opacity"]],
        "blur": [list(p) for p in s["blur"]],
        "colour": s["colour"],
        "box": s["box"],
    }


def safe_rect(platform, width, height):
    if platform not in SAFE:
        raise ValueError("platform must be shorts, reels, or tiktok")
    m = SAFE[platform]
    sx = width / 1080.0
    sy = height / 1920.0
    x = m["left"] * sx
    y = m["top"] * sy
    w = width - (m["left"] + m["right"]) * sx
    h = height - (m["top"] + m["bottom"]) * sy
    return {"x": x, "y": y, "w": w, "h": h}


def _lerp_curve(curve, u):
    if u <= curve[0][0]:
        return curve[0][1]
    if u >= curve[-1][0]:
        return curve[-1][1]
    for i in range(len(curve) - 1):
        a, va = curve[i]
        b, vb = curve[i + 1]
        if a <= u <= b:
            if b <= a:
                return vb
            p = (u - a) / (b - a)
            return va + (vb - va) * p
    return curve[-1][1]


def _safe_float(v, default=0.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(x):
        return default
    return x


def _copy_words(words):
    out = []
    for item in words or []:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "w": str(item.get("w", "")),
                "a": _safe_float(item.get("a", 0.0)),
                "b": _safe_float(item.get("b", 0.0)),
                "line": item.get("line", 0),
                "conf": _safe_float(item.get("conf", 1.0), 1.0),
            }
        )
    return out


def _units(words, unit):
    if unit == "line":
        groups = {}
        order = []
        for w in words:
            if w["line"] not in groups:
                groups[w["line"]] = []
                order.append(w["line"])
            groups[w["line"]].append(w)
        rows = []
        for line in order:
            ws = groups[line]
            rows.append(
                {
                    "text": " ".join(w["w"] for w in ws),
                    "a": ws[0]["a"],
                    "b": ws[-1]["b"],
                    "line": line,
                }
            )
        return rows
    if unit == "letter":
        rows = []
        for w in words:
            text = w["w"]
            n = max(1, len(text))
            dur = max(0.04, w["b"] - w["a"])
            for i, ch in enumerate(text):
                a = w["a"] + dur * i / float(n)
                b = w["a"] + dur * (i + 1) / float(n)
                rows.append({"text": ch, "a": a, "b": b, "line": w["line"]})
        return rows
    return [{"text": w["w"], "a": w["a"], "b": w["b"], "line": w["line"]} for w in words]


def layout(words, style, t, platform="shorts", width=1080, height=1920, params=None):
    if style not in STYLE_MAP:
        raise ValueError("unknown style")
    params = clamp_params(params)
    data = STYLE_MAP[style]
    safe = safe_rect(platform, width, height)
    wds = _copy_words(words)
    units = _units(wds, data["unit"])
    size = params["min_size"] * (width / 1080.0)
    if size < 42.0 * (width / 1080.0):
        size = 42.0 * (width / 1080.0)
    items = []
    # Stack lines from the lower third of the safe area, growing upward.
    base_y = safe["y"] + safe["h"] - size * 1.6
    x_cursor = safe["x"] + 8.0
    line_y = {}
    next_line_y = base_y
    for u in units:
        if u["line"] not in line_y:
            line_y[u["line"]] = next_line_y
            next_line_y -= size + params["line_gap"]
        enter = data["enter_ms"] / 1000.0
        if t < u["a"]:
            progress = 0.0
            opacity_gate = 0.0
        elif t >= u["a"] + enter:
            progress = 1.0
            opacity_gate = 1.0
        else:
            progress = (t - u["a"]) / enter if enter > 0 else 1.0
            opacity_gate = 1.0
        # After the unit ends, keep it readable until the line ends.
        if t > u["b"] + 0.35:
            opacity_gate = 0.0
        scale = _lerp_curve(data["scale"], progress)
        dx = _lerp_curve(data["dx"], progress)
        dy = _lerp_curve(data["dy"], progress)
        rot = _lerp_curve(data["rot"], progress)
        opacity = _lerp_curve(data["opacity"], progress) * opacity_gate
        # Once a word is underway, keep it readable even if the enter is still easing.
        if u["a"] <= t <= u["b"] and progress >= 0.50:
            opacity = max(opacity, params["hold_opacity"])
        blur = _lerp_curve(data["blur"], progress)
        tw = max(size * 0.55 * max(1, len(u["text"])), size * 0.6) * scale
        th = size * 1.15 * scale
        x = x_cursor + dx
        y = line_y[u["line"]] + dy
        # Keep the box inside the safe rectangle.
        if x < safe["x"]:
            x = safe["x"]
        if y < safe["y"]:
            y = safe["y"]
        if x + tw > safe["x"] + safe["w"]:
            x = safe["x"] + safe["w"] - tw
        if y + th > safe["y"] + safe["h"]:
            y = safe["y"] + safe["h"] - th
        if x < safe["x"]:
            x = safe["x"]
            tw = min(tw, safe["w"])
        colour = COLOURS.get(data["colour"], COLOURS["white"])
        items.append(
            {
                "text": u["text"],
                "x": float(x),
                "y": float(y),
                "w": float(tw),
                "h": float(th),
                "size": float(size * scale),
                "scale": float(scale),
                "rot": float(rot),
                "opacity": float(opacity),
                "blur": float(blur),
                "colour": colour,
                "box": data["box"],
                "score": 0.80,
                "why": "style %s at t=%.2f progress %.2f" % (style, t, progress),
            }
        )
        if data["unit"] != "line":
            x_cursor += tw + size * 0.28
            if x_cursor > safe["x"] + safe["w"] - size:
                x_cursor = safe["x"] + 8.0
    return items


def render(words, style, t, platform="shorts", width=1080, height=1920, params=None):
    items = layout(words, style, t, platform=platform, width=width, height=height, params=params)
    img = np.zeros((int(height), int(width), 3), dtype=np.uint8)
    img[:, :] = (18, 18, 22)
    safe = safe_rect(platform, width, height)
    cv2.rectangle(
        img,
        (int(safe["x"]), int(safe["y"])),
        (int(safe["x"] + safe["w"]), int(safe["y"] + safe["h"])),
        (40, 40, 48),
        1,
    )
    for it in items:
        if it["opacity"] <= 0.01:
            continue
        x = int(round(it["x"]))
        y = int(round(it["y"]))
        w = max(1, int(round(it["w"])))
        h = max(1, int(round(it["h"])))
        colour = tuple(int(c * it["opacity"]) for c in it["colour"])
        if it["box"] in ("solid", "soft"):
            shade = (36, 36, 42) if it["box"] == "soft" else (28, 28, 32)
            cv2.rectangle(img, (x, y), (x + w, y + h), shade, -1)
        if it["box"] == "underline":
            cv2.line(img, (x, y + h - 2), (x + w, y + h - 2), colour, 2)
        font_scale = max(0.4, it["size"] / 32.0)
        layer = np.zeros_like(img)
        cv2.putText(
            layer,
            it["text"],
            (x, y + int(h * 0.78)),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            colour,
            2,
            cv2.LINE_AA,
        )
        if abs(it["rot"]) >= 0.4:
            cx = x + w * 0.5
            cy = y + h * 0.5
            mat = cv2.getRotationMatrix2D((cx, cy), float(it["rot"]), 1.0)
            layer = cv2.warpAffine(layer, mat, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR)
        if it["blur"] >= 0.6:
            k = int(max(1, round(it["blur"]))) * 2 + 1
            layer = cv2.GaussianBlur(layer, (k, k), 0)
        mask = np.any(layer > 0, axis=2)
        img[mask] = layer[mask]
    # Return nested lists so tests can stay on the standard library.
    return img.tolist()
