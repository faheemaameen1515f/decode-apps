"""Thumbnail frame choice, layouts, and checks. Inputs are never changed."""

from __future__ import annotations

import math

import numpy as np

PARAM_LIMITS = {
    "small_width": (168.0, 120.0, 320.0),
    "min_small_text": (8.0, 5.0, 16.0),
    "min_contrast": (3.0, 1.5, 7.0),
    "time_w": (0.22, 0.12, 0.35),
    "time_h": (0.16, 0.08, 0.28),
}

LAYOUTS = [
    "face_left_text_right",
    "face_right_text_left",
    "face_left_text_top",
    "face_right_text_top",
    "text_top_face_low",
    "text_bottom_face_high",
    "split_left_text",
    "split_right_text",
    "banner_top",
    "banner_bottom",
    "corner_text",
    "wide_title",
]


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


def _as_image(frame):
    arr = np.array(frame, dtype=np.float64, copy=True)
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr], axis=2)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError("frame must be HxWx3 or HxW")
    return arr[:, :, :3]


def _luma(img):
    return 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]


def _sharpness(img):
    y = _luma(img)
    if y.shape[0] < 3 or y.shape[1] < 3:
        return 0.0
    gx = np.abs(y[:, 1:] - y[:, :-1])
    gy = np.abs(y[1:, :] - y[:-1, :])
    return float(np.mean(gx) + np.mean(gy))


def _brightness(img):
    return float(np.mean(_luma(img)))


def _copy_faces(faces):
    out = []
    for group in faces or []:
        row = []
        for f in group or []:
            row.append(
                {
                    "x": float(f.get("x", 0.0)),
                    "y": float(f.get("y", 0.0)),
                    "w": float(f.get("w", 0.0)),
                    "h": float(f.get("h", 0.0)),
                }
            )
        out.append(row)
    return out


def _time_box(w, h, params):
    tw = w * params["time_w"]
    th = h * params["time_h"]
    return {"x": w - tw, "y": h - th, "w": tw, "h": th}


def _overlap(a, b):
    ow = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    oh = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    if ow <= 0 or oh <= 0:
        return 0.0
    return ow * oh


def _rel_luma(rgb):
    def f(c):
        c = c / 255.0
        if c <= 0.03928:
            return c / 12.92
        return ((c + 0.055) / 1.055) ** 2.4

    r, g, b = f(rgb[0]), f(rgb[1]), f(rgb[2])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast_ratio(c1, c2):
    l1 = _rel_luma(c1)
    l2 = _rel_luma(c2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def check_text(frame, box, colour, text, params=None):
    params = clamp_params(params)
    img = _as_image(frame)
    h, w = img.shape[:2]
    x0 = max(0, int(box["x"]))
    y0 = max(0, int(box["y"]))
    x1 = min(w, int(box["x"] + box["w"]))
    y1 = min(h, int(box["y"] + box["h"]))
    if x1 <= x0 or y1 <= y0:
        bg = (0, 0, 0)
    else:
        patch = img[y0:y1, x0:x1]
        bg = tuple(float(np.mean(patch[:, :, i])) for i in range(3))
    ratio = _contrast_ratio(colour, bg)
    scale = params["small_width"] / float(max(1, w))
    small_h = float(box["h"]) * scale
    # Longer text needs a wider box at small size.
    need_w = max(1.0, len(str(text)) * small_h * 0.45)
    small_w = float(box["w"]) * scale
    contrast_ok = ratio >= params["min_contrast"]
    small_ok = small_h >= params["min_small_text"] and small_w >= need_w * 0.55
    return {
        "contrast": float(ratio),
        "contrast_ok": bool(contrast_ok),
        "small_text_h": float(small_h),
        "small_ok": bool(small_ok),
        "why": "contrast %.2f, small height %.1f px" % (ratio, small_h),
        "score": 0.85 if contrast_ok and small_ok else 0.40,
    }


def _score_frame(img, faces):
    sharp = _sharpness(img)
    bright = _brightness(img)
    face_score = 0.0
    if faces:
        h, w = img.shape[:2]
        area = 0.0
        for f in faces:
            area += max(0.0, f["w"] * f["h"])
        face_score = min(1.0, area / float(max(1.0, w * h)) * 6.0)
    bright_score = 1.0 - min(1.0, abs(bright - 118.0) / 118.0)
    score = 0.45 * min(1.0, sharp / 18.0) + 0.25 * bright_score + 0.30 * face_score
    why = "sharp %.1f, bright %.0f, face %.2f" % (sharp, bright, face_score)
    return score, why, sharp, bright


def _text_place(name, w, h, face):
    # Default text boxes. If a face sits on the left, keep text on the right, and the reverse.
    left_face = face is not None and (face["x"] + face["w"] * 0.5) < w * 0.5
    if name == "face_left_text_right" or (name == "corner_text" and left_face):
        box = {"x": w * 0.48, "y": h * 0.28, "w": w * 0.46, "h": h * 0.36}
    elif name == "face_right_text_left" or (name == "corner_text" and not left_face):
        box = {"x": w * 0.06, "y": h * 0.28, "w": w * 0.46, "h": h * 0.36}
    elif name in ("face_left_text_top", "face_right_text_top", "banner_top", "text_top_face_low"):
        box = {"x": w * 0.08, "y": h * 0.06, "w": w * 0.84, "h": h * 0.22}
    elif name in ("text_bottom_face_high", "banner_bottom"):
        box = {"x": w * 0.08, "y": h * 0.70, "w": w * 0.62, "h": h * 0.22}
    elif name == "split_left_text":
        box = {"x": w * 0.05, "y": h * 0.30, "w": w * 0.40, "h": h * 0.34}
    elif name == "split_right_text":
        box = {"x": w * 0.55, "y": h * 0.30, "w": w * 0.40, "h": h * 0.34}
    else:
        box = {"x": w * 0.10, "y": h * 0.38, "w": w * 0.80, "h": h * 0.24}
    # If the chosen box covers the face, move text to the other side.
    if face is not None and _overlap(box, face) > 0.35 * box["w"] * box["h"]:
        if left_face:
            box = {"x": w * 0.50, "y": h * 0.22, "w": w * 0.44, "h": h * 0.34}
        else:
            box = {"x": w * 0.06, "y": h * 0.22, "w": w * 0.44, "h": h * 0.34}
    return box


def lab(frames, faces, text="", params=None):
    params = clamp_params(params)
    face_groups = _copy_faces(faces)
    if not frames:
        return {
            "best_frames": [],
            "cutouts": [],
            "layouts": [],
            "warnings": [],
            "params": params,
        }
    scored = []
    images = []
    for i, fr in enumerate(frames):
        img = _as_image(fr)
        images.append(img)
        group = face_groups[i] if i < len(face_groups) else []
        score, why, sharp, bright = _score_frame(img, group)
        scored.append(
            {
                "index": i,
                "score": float(score),
                "why": why,
                "sharp": float(sharp),
                "bright": float(bright),
                "faces": len(group),
            }
        )
    scored.sort(key=lambda r: (-r["score"], r["index"]))
    best = scored[0]
    img = images[best["index"]]
    h, w = img.shape[:2]
    group = face_groups[best["index"]] if best["index"] < len(face_groups) else []
    face = group[0] if group else None

    cutouts = []
    if face is not None:
        pad_x = face["w"] * 0.35
        pad_y = face["h"] * 0.45
        x = max(0.0, face["x"] - pad_x)
        y = max(0.0, face["y"] - pad_y)
        cw = min(w - x, face["w"] + 2 * pad_x)
        ch = min(h - y, face["h"] + 2 * pad_y)
        cutouts.append(
            {
                "x": float(x),
                "y": float(y),
                "w": float(cw),
                "h": float(ch),
                "score": 0.84,
                "why": "crop around the face with a margin",
            }
        )
    else:
        cutouts.append(
            {
                "x": 0.0,
                "y": 0.0,
                "w": float(w),
                "h": float(h),
                "score": 0.55,
                "why": "no face box, keep the full frame",
            }
        )

    layouts = []
    for name in LAYOUTS:
        box = _text_place(name, w, h, face)
        colour = (255, 255, 255) if _brightness(img) < 140 else (16, 16, 16)
        chk = check_text(img, box, colour, text, params)
        layouts.append(
            {
                "name": name,
                "frame": best["index"],
                "crop": cutouts[0],
                "text": box,
                "colour": colour,
                "contrast_ok": chk["contrast_ok"],
                "small_ok": chk["small_ok"],
                "score": float(0.55 + 0.25 * (1.0 if chk["contrast_ok"] else 0.0) + 0.20 * best["score"]),
                "why": "layout %s, %s" % (name, chk["why"]),
            }
        )

    warnings = []
    tb = _time_box(w, h, params)
    if face is not None and _overlap(tb, face) > 0:
        warnings.append(
            {
                "kind": "time_label",
                "score": 0.88,
                "why": "YouTube time label covers the face",
                "box": tb,
            }
        )
    for lay in layouts:
        if _overlap(tb, lay["text"]) > 0.15 * lay["text"]["w"] * lay["text"]["h"]:
            warnings.append(
                {
                    "kind": "time_label",
                    "score": 0.80,
                    "why": "YouTube time label covers text in %s" % lay["name"],
                    "box": tb,
                }
            )
            break

    return {
        "best_frames": scored,
        "cutouts": cutouts,
        "layouts": layouts,
        "warnings": warnings,
        "params": params,
    }
