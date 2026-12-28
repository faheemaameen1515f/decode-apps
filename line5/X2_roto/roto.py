"""Stroke-based video roto: grid regions, random walk, flow carry, edge refine."""
from __future__ import annotations

import numpy as np
import cv2


def _as_bgr_f32(frame):
    src = np.asarray(frame)
    if src.ndim == 2:
        src = np.dstack([src, src, src])
    if src.ndim != 3:
        raise ValueError("frame must be HxW, HxWx3 or HxWx4")
    if src.shape[2] == 4:
        src = src[:, :, :3]
    if src.dtype == np.uint8:
        return src.astype(np.float32) / 255.0
    return np.clip(src.astype(np.float32), 0.0, 1.0)


def _paint_strokes(h, w, strokes):
    fg = np.zeros((h, w), np.uint8)
    bg = np.zeros((h, w), np.uint8)
    if not strokes:
        return fg, bg
    for s in strokes:
        label = s.get("label", "fg")
        pts = s.get("points") or []
        radius = max(1, int(round(float(s.get("radius", 4)))))
        canvas = fg if label == "fg" else bg
        if len(pts) == 0:
            continue
        if len(pts) == 1:
            x, y = int(round(pts[0][0])), int(round(pts[0][1]))
            cv2.circle(canvas, (x, y), radius, 1, -1)
            continue
        arr = np.array([[int(round(p[0])), int(round(p[1]))] for p in pts], np.int32)
        cv2.polylines(canvas, [arr], False, 1, thickness=max(1, radius * 2))
        for p in arr:
            cv2.circle(canvas, (int(p[0]), int(p[1])), radius, 1, -1)
    return fg, bg


def _cell_size(h, w):
    # About 8 px cells on 960x540, smaller on tiny frames.
    return int(np.clip(round(min(h, w) / 48.0), 2, 10))


def _region_stats(img, step):
    h, w = img.shape[:2]
    nh = (h + step - 1) // step
    nw = (w + step - 1) // step
    n = nh * nw
    means = np.zeros((n, 3), np.float32)
    counts = np.zeros(n, np.float32)
    labels = np.zeros((h, w), np.int32)
    for iy in range(nh):
        y0, y1 = iy * step, min(h, (iy + 1) * step)
        for ix in range(nw):
            x0, x1 = ix * step, min(w, (ix + 1) * step)
            idx = iy * nw + ix
            labels[y0:y1, x0:x1] = idx
            patch = img[y0:y1, x0:x1]
            means[idx] = patch.reshape(-1, 3).mean(axis=0)
            counts[idx] = float(patch.shape[0] * patch.shape[1])
    return labels, means, nh, nw


def _seed_regions(labels, mask, counts, frac=0.12):
    n = counts.shape[0]
    hit = np.zeros(n, np.float32)
    if mask.any():
        np.add.at(hit, labels[mask > 0], 1.0)
    return np.where(hit >= np.maximum(1.0, frac * counts))[0]


def _random_walk_grid(means, nh, nw, fg_ids, bg_ids, iters=80, init=None):
    n = nh * nw
    if init is None:
        p = np.full((nh, nw), 0.5, np.float32)
    else:
        p = np.asarray(init, np.float32).reshape(nh, nw).copy()
    seed = np.zeros((nh, nw), np.uint8)
    m = means.reshape(nh, nw, 3)
    for i in fg_ids:
        seed[i // nw, i % nw] = 1
        p[i // nw, i % nw] = 1.0
    for i in bg_ids:
        # FG wins if a cell is marked both ways.
        if seed[i // nw, i % nw] == 0:
            seed[i // nw, i % nw] = 1
            p[i // nw, i % nw] = 0.0
    if len(fg_ids) == 0 and len(bg_ids) == 0:
        return p.reshape(-1)
    if len(fg_ids) == 0:
        p[:, :] = 0.0
        return p.reshape(-1)
    if len(bg_ids) == 0:
        # Keep the colour init, force seed cells to FG.
        for i in fg_ids:
            p[i // nw, i % nw] = 1.0

    def edge_w(a, b):
        d = a - b
        dd = (d * d).sum(axis=2)
        return np.exp(-dd / 0.015).astype(np.float32) + 1e-4

    w_r = edge_w(m[:, :-1], m[:, 1:])
    w_d = edge_w(m[:-1, :], m[1:, :])
    free = seed == 0
    for _ in range(iters):
        num = np.zeros_like(p)
        den = np.zeros_like(p)
        num[:, :-1] += w_r * p[:, 1:]
        den[:, :-1] += w_r
        num[:, 1:] += w_r * p[:, :-1]
        den[:, 1:] += w_r
        num[:-1, :] += w_d * p[1:, :]
        den[:-1, :] += w_d
        num[1:, :] += w_d * p[:-1, :]
        den[1:, :] += w_d
        nxt = p.copy()
        nxt[free] = num[free] / np.maximum(den[free], 1e-6)
        p = nxt
    return p.reshape(-1)


def _color_score(img, fg_mask, bg_mask):
    """Per-pixel FG likelihood from stroke colour samples."""
    h, w = img.shape[:2]
    if not fg_mask.any():
        return np.zeros((h, w), np.float32)
    fg_cols = img[fg_mask > 0]
    bg_cols = img[bg_mask > 0] if bg_mask.any() else None
    fg_mean = fg_cols.mean(axis=0)
    fg_std = fg_cols.std(axis=0) + 0.04
    d_fg = ((img - fg_mean) / fg_std) ** 2
    d_fg = d_fg.sum(axis=2)
    if bg_cols is None or len(bg_cols) == 0:
        return np.exp(-0.5 * d_fg).astype(np.float32)
    bg_mean = bg_cols.mean(axis=0)
    bg_std = bg_cols.std(axis=0) + 0.04
    d_bg = ((img - bg_mean) / bg_std) ** 2
    d_bg = d_bg.sum(axis=2)
    score = d_bg / (d_fg + d_bg + 1e-6)
    return score.astype(np.float32)


def _soft_edge(img, alpha, radius=4):
    hard = (alpha >= 0.5).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1, radius * 2 + 1))
    dil = cv2.dilate(hard, k)
    ero = cv2.erode(hard, k)
    band = (dil > 0) & (ero == 0)
    if not np.any(band):
        return alpha
    sure_fg = (ero > 0).astype(np.float32)
    sure_bg = (dil == 0).astype(np.float32)

    def local_mean(mask):
        m = mask[:, :, None]
        num = cv2.blur(img * m, (radius * 2 + 1, radius * 2 + 1))
        den = np.maximum(cv2.blur(mask, (radius * 2 + 1, radius * 2 + 1)), 1e-4)
        return num / den[:, :, None]

    fg_m = local_mean(sure_fg)
    bg_m = local_mean(sure_bg)
    diff = fg_m - bg_m
    denom = (diff * diff).sum(axis=2) + 1e-6
    a = ((img - bg_m) * diff).sum(axis=2) / denom
    a = np.clip(a, 0.0, 1.0)
    out = alpha.copy()
    out[band] = 0.40 * alpha[band] + 0.60 * a[band]
    out[ero > 0] = np.maximum(out[ero > 0], 0.90)
    out[dil == 0] = np.minimum(out[dil == 0], 0.10)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def seed_matte(frame, strokes, n_sp=None):
    """Matte one frame from seed strokes. Returns float32 alpha 0..1."""
    img = _as_bgr_f32(frame)
    h, w = img.shape[:2]
    if h == 0 or w == 0:
        return np.zeros((max(h, 0), max(w, 0)), np.float32)
    fg, bg = _paint_strokes(h, w, strokes or [])
    if not fg.any() and not bg.any():
        return np.zeros((h, w), np.float32)

    step = _cell_size(h, w)
    labels, means, nh, nw = _region_stats(img, step)
    counts = np.zeros(nh * nw, np.float32)
    np.add.at(counts, labels.reshape(-1), 1.0)
    fg_ids = _seed_regions(labels, fg, counts, frac=0.08)
    bg_ids = _seed_regions(labels, bg, counts, frac=0.08)
    color = _color_score(img, fg, bg)
    cell_init = np.zeros(nh * nw, np.float32)
    np.add.at(cell_init, labels.reshape(-1), color.reshape(-1))
    cell_init /= np.maximum(counts, 1.0)
    p = _random_walk_grid(means, nh, nw, fg_ids, bg_ids, iters=50, init=cell_init)
    walk = p[labels]
    alpha = 0.40 * walk + 0.60 * color
    # Keep only FG that can reach a FG stroke through mid/high alpha.
    if fg.any():
        gate = (alpha >= 0.38).astype(np.uint8)
        gate[fg > 0] = 1
        nlab, cc = cv2.connectedComponents(gate, connectivity=8)
        keep = np.zeros(nlab, np.uint8)
        for lab in np.unique(cc[fg > 0]):
            if lab > 0:
                keep[lab] = 1
        reach = keep[cc] > 0
        alpha = np.where(reach, alpha, np.minimum(alpha, 0.15))
    alpha[fg > 0] = 1.0
    alpha[bg > 0] = 0.0
    alpha = cv2.GaussianBlur(alpha, (0, 0), 0.7)
    alpha = _soft_edge(img, alpha, radius=3)
    alpha[fg > 0] = 1.0
    alpha[bg > 0] = 0.0
    return np.clip(alpha, 0.0, 1.0).astype(np.float32)


def _flow(prev, curr):
    p = (np.clip(prev, 0, 1) * 255.0).astype(np.uint8)
    c = (np.clip(curr, 0, 1) * 255.0).astype(np.uint8)
    pg = cv2.cvtColor(p, cv2.COLOR_BGR2GRAY)
    cg = cv2.cvtColor(c, cv2.COLOR_BGR2GRAY)
    return cv2.calcOpticalFlowFarneback(pg, cg, None, 0.5, 4, 21, 3, 7, 1.5, 0)


def _shift_alpha(alpha, dx, dy):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    h, w = alpha.shape
    return cv2.warpAffine(alpha, M, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def _best_shift(prev, curr, alpha, max_shift=20):
    """Integer shift of the previous FG that best matches the current frame."""
    hard = alpha >= 0.5
    if not np.any(hard):
        return 0, 0, 1e9
    ys, xs = np.where(hard)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    templ = cv2.cvtColor((np.clip(prev[y0:y1, x0:x1], 0, 1) * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    mask = (hard[y0:y1, x0:x1].astype(np.uint8) * 255)
    h, w = curr.shape[:2]
    sy0 = max(0, y0 - max_shift)
    sx0 = max(0, x0 - max_shift)
    sy1 = min(h, y1 + max_shift)
    sx1 = min(w, x1 + max_shift)
    search = cv2.cvtColor((np.clip(curr[sy0:sy1, sx0:sx1], 0, 1) * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    if search.shape[0] < templ.shape[0] or search.shape[1] < templ.shape[1]:
        return 0, 0, 1e9
    try:
        score = cv2.matchTemplate(search, templ, cv2.TM_SQDIFF, mask=mask)
    except cv2.error:
        score = cv2.matchTemplate(search, templ, cv2.TM_SQDIFF)
    min_val, _, min_loc, _ = cv2.minMaxLoc(score)
    dx = (sx0 + min_loc[0]) - x0
    dy = (sy0 + min_loc[1]) - y0
    err = float(min_val) / max(float(mask.sum() / 255.0), 1.0)
    return int(dx), int(dy), err


def _carry_alpha(prev_img, curr_img, prev_a):
    flow = _flow(prev_img, curr_img)
    flowed = _warp_alpha(prev_a, flow)
    dx, dy, shift_err = _best_shift(prev_img, curr_img, prev_a, max_shift=18)
    shifted = _shift_alpha(prev_a, dx, dy)
    # Compare photometric error of the two warps on the previous FG colours.
    def warp_err(carried):
        hard = carried >= 0.5
        if not np.any(hard):
            return 1e9
        # Colours under the carried matte should look like the previous FG.
        prev_hard = prev_a >= 0.5
        if not np.any(prev_hard):
            return 1e9
        prev_mean = prev_img[prev_hard].mean(axis=0)
        return float(np.mean(np.abs(curr_img[hard] - prev_mean)))

    if warp_err(shifted) + 1e-4 < warp_err(flowed):
        return shifted
    return flowed


def _warp_alpha(alpha, flow):
    h, w = alpha.shape
    grid_x, grid_y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    map_x = grid_x - flow[:, :, 0]
    map_y = grid_y - flow[:, :, 1]
    return cv2.remap(alpha, map_x, map_y, interpolation=cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def clean_edge_color(frame, alpha):
    """Pull background colour out of semi-transparent edge pixels."""
    img = _as_bgr_f32(frame)
    a = np.clip(alpha.astype(np.float32), 0.0, 1.0)
    hard = (a >= 0.85).astype(np.float32)
    k = 9
    num = cv2.blur(img * hard[:, :, None], (k, k))
    den = np.maximum(cv2.blur(hard, (k, k)), 1e-4)
    bg_m = (a <= 0.15).astype(np.float32)
    num_b = cv2.blur(img * bg_m[:, :, None], (k, k))
    den_b = np.maximum(cv2.blur(bg_m, (k, k)), 1e-4)
    bg = num_b / den_b[:, :, None]
    edge = (a > 0.05) & (a < 0.95)
    out = img.copy()
    aa = np.maximum(a, 0.08)
    cleaned = (img - (1.0 - a)[:, :, None] * bg) / aa[:, :, None]
    cleaned = np.clip(cleaned, 0.0, 1.0)
    out[edge] = cleaned[edge]
    src = np.asarray(frame)
    if src.dtype == np.uint8:
        return cv2.convertScaleAbs(out, alpha=255.0)
    if src.ndim == 2:
        return out[:, :, 0]
    if src.shape[2] == 4:
        rgba = np.dstack([out, a])
        return rgba.astype(np.float32)
    return out.astype(np.float32)


def roto_sequence(frames, seeds, corrections=None):
    """Carry a matte through a list of frames."""
    corrections = corrections or {}
    seeds = seeds or {}
    n = len(frames)
    mattes = [None] * n
    prev_img = None
    prev_a = None
    last_strokes = []
    for i, fr in enumerate(frames):
        img = _as_bgr_f32(fr)
        strokes = []
        if i in seeds:
            strokes.extend(seeds[i])
            last_strokes = list(seeds[i])
        if i in corrections:
            strokes.extend(corrections[i])
        if prev_a is None:
            alpha = seed_matte(fr, strokes)
        else:
            carried = _carry_alpha(prev_img, img, prev_a)
            sure_fg = (carried >= 0.75).astype(np.uint8)
            sure_bg = (carried <= 0.20).astype(np.uint8)
            if sure_fg.any():
                color = _color_score(img, sure_fg, sure_bg)
                alpha = 0.55 * carried + 0.45 * color
            else:
                alpha = carried
            if strokes:
                guided = seed_matte(fr, strokes)
                fg, bg = _paint_strokes(img.shape[0], img.shape[1], strokes)
                stroke = ((fg > 0) | (bg > 0)).astype(np.uint8)
                if stroke.any():
                    dist = cv2.distanceTransform(1 - stroke, cv2.DIST_L2, 3)
                    w = np.clip(1.0 - dist / 22.0, 0.0, 1.0)
                    alpha = alpha * (1.0 - w) + guided * w
                    alpha[fg > 0] = 1.0
                    alpha[bg > 0] = 0.0
            alpha = _soft_edge(img, alpha, radius=3)
            alpha = 0.80 * alpha + 0.20 * carried
            alpha = np.clip(alpha, 0.0, 1.0)
        mattes[i] = alpha.astype(np.float32)
        prev_img = img
        prev_a = mattes[i]
    return mattes
