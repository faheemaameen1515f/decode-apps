"""Remove a masked object: align other frames, copy revealed background, patch-fill the rest."""
from __future__ import annotations

import numpy as np
import cv2


def _as_f32(frame):
    src = np.asarray(frame)
    if src.ndim == 2:
        src = np.dstack([src, src, src])
    if src.shape[2] == 4:
        src = src[:, :, :3]
    if src.dtype == np.uint8:
        return src.astype(np.float32) / 255.0
    return np.clip(src.astype(np.float32), 0.0, 1.0)


def _as_mask(mask, h, w):
    m = np.asarray(mask)
    if m.ndim == 3:
        m = m[:, :, 0]
    if m.shape[0] != h or m.shape[1] != w:
        m = cv2.resize(m.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    m = m.astype(np.float32)
    if m.max() > 1.5:
        m = m / 255.0
    return np.clip(m, 0.0, 1.0)


def _from_f32(img, like):
    like = np.asarray(like)
    if like.dtype == np.uint8:
        out = cv2.convertScaleAbs(img, alpha=255.0)
        if like.ndim == 2:
            return cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
        if like.shape[2] == 4:
            a = np.full(out.shape[:2] + (1,), 255, np.uint8)
            return np.concatenate([out, a], axis=2)
        return out
    f = img.astype(np.float32)
    if like.ndim == 2:
        return f[:, :, 0]
    if like.shape[2] == 4:
        a = np.ones(f.shape[:2] + (1,), np.float32)
        return np.concatenate([f, a], axis=2)
    return f


def _estimate_shift(prev, curr, prev_mask, curr_mask):
    """Phase correlation on background pixels. Returns dx, dy to warp curr toward prev."""
    h, w = prev.shape[:2]
    a = cv2.cvtColor((prev * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
    b = cv2.cvtColor((curr * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
    known = (prev_mask < 0.5) & (curr_mask < 0.5)
    if known.sum() < 32:
        known = np.ones((h, w), bool)
    a = a.copy()
    b = b.copy()
    fill_a = float(a[known].mean()) if known.any() else 0.0
    fill_b = float(b[known].mean()) if known.any() else 0.0
    a[~known] = fill_a
    b[~known] = fill_b
    shift, _ = cv2.phaseCorrelate(a, b)
    # shift is how much b moved relative to a? phaseCorrelate(src1, src2) returns
    # the shift to apply to src1 to align with src2? OpenCV: returns translational
    # shift from src1 to src2. We want curr aligned to prev, so invert.
    dx, dy = -float(shift[0]), -float(shift[1])
    return dx, dy


def _warp_shift(img, dx, dy):
    h, w = img.shape[:2]
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)


def _accumulate_shifts(frames, masks):
    n = len(frames)
    # shifts[i] maps frame i into frame 0 coordinates: warp(frame_i, shift_i)
    shifts = [(0.0, 0.0)]
    for i in range(1, n):
        dx, dy = _estimate_shift(frames[i - 1], frames[i], masks[i - 1], masks[i])
        px, py = shifts[-1]
        shifts.append((px + dx, py + dy))
    return shifts


def _temporal_fill(frames, masks, shifts):
    n = len(frames)
    h, w = frames[0].shape[:2]
    aligned = []
    aligned_m = []
    for i in range(n):
        dx, dy = shifts[i]
        aligned.append(_warp_shift(frames[i], dx, dy))
        aligned_m.append(_warp_shift(masks[i], dx, dy))

    filled = []
    known_maps = []
    for i in range(n):
        acc = np.zeros((h, w, 3), np.float32)
        wgt = np.zeros((h, w), np.float32)
        for j in range(n):
            vis = aligned_m[j] < 0.35
            acc[vis] += aligned[j][vis]
            wgt[vis] += 1.0
        out = aligned[i].copy()
        hole = aligned_m[i] >= 0.35
        ok = hole & (wgt > 0)
        out[ok] = acc[ok] / wgt[ok, None]
        filled.append(out)
        known_maps.append((~hole) | ok)
    return aligned, aligned_m, filled, known_maps


def _patch_fill(img, known, patch=5):
    """Fill unknown pixels from the nearest known patch, then refine the hole."""
    h, w = img.shape[:2]
    out = img.copy()
    known = known.astype(bool)
    if known.all():
        return out
    if not known.any():
        out[:] = 0.5
        return out
    missing = (~known).astype(np.uint8)
    _, labels = cv2.distanceTransformWithLabels(missing, cv2.DIST_L2, 5,
                                                labelType=cv2.DIST_LABEL_PIXEL)
    # labels number the zero pixels of `missing`, i.e. known pixels.
    maxlab = int(labels.max())
    lut = np.zeros((maxlab + 1, 3), np.float32)
    known_labels = labels[known]
    lut[known_labels] = out[known]
    filled = lut[labels]
    out[~known] = filled[~known]
    # A few patch-like smooth steps inside the hole so the copy is not a Voronoi stamp.
    hole = ~known
    for _ in range(3):
        blur = cv2.blur(out, (patch, patch))
        out[hole] = 0.65 * out[hole] + 0.35 * blur[hole]
    return out


def _blend_edge(orig, filled, mask):
    soft = cv2.GaussianBlur(mask, (0, 0), 1.2)
    soft = np.clip(soft, 0.0, 1.0)[:, :, None]
    return orig * (1.0 - soft) + filled * soft


def remove_object(frames, masks):
    """Remove the masked object from every frame. Inputs are not modified."""
    if len(frames) == 0:
        return []
    likes = [np.asarray(f) for f in frames]
    f32 = [_as_f32(f) for f in frames]
    h, w = f32[0].shape[:2]
    ms = [_as_mask(m, h, w) for m in masks]
    if all(float(m.max()) < 1e-6 for m in ms):
        return [np.array(f, copy=True) for f in likes]

    shifts = _accumulate_shifts(f32, ms)
    aligned, aligned_m, filled, known_maps = _temporal_fill(f32, ms, shifts)

    out_frames = []
    prev_filled = None
    for i in range(len(f32)):
        img = filled[i]
        known = known_maps[i]
        if not known.all():
            img = _patch_fill(img, known)
        # Temporal stabilise in aligned space.
        if prev_filled is not None:
            hole = aligned_m[i] >= 0.35
            img = img.copy()
            img[hole] = 0.65 * img[hole] + 0.35 * prev_filled[hole]
        prev_filled = img
        # Warp back to this frame's camera.
        dx, dy = shifts[i]
        back = _warp_shift(img, -dx, -dy)
        blended = _blend_edge(f32[i], back, ms[i])
        # Keep unmasked pixels exact.
        keep = ms[i] < 1e-4
        blended[keep] = f32[i][keep]
        out_frames.append(_from_f32(blended, likes[i]))
    return out_frames
