"""Say where and why two pictures differ."""

from __future__ import annotations

import numpy as np

from color import linear_to_srgb, srgb_to_linear


def _rgb(img):
    img = np.asarray(img, dtype=np.float64)
    if img.ndim == 2:
        img = img[..., None]
    return img[..., :3] if img.shape[-1] >= 3 else img


def compare(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    report = {"where": [], "why": [], "max_abs": 0.0}
    if a.shape != b.shape:
        report["why"].append("size")
        report["where"].append("shape %s vs %s" % (a.shape, b.shape))
        return report
    if (a.size and not np.isfinite(a).all()) or (b.size and not np.isfinite(b).all()):
        report["why"].append("nan")
        report["where"].append("non-finite pixel")
        report["max_abs"] = float("inf")
        return report
    diff = np.abs(a - b)
    report["max_abs"] = float(diff.max()) if diff.size else 0.0
    if report["max_abs"] < 1e-9:
        report["why"].append("same")
        return report
    # where: bounding box of pixels that differ
    mag = diff.mean(axis=-1) if diff.ndim == 3 else diff
    ys, xs = np.where(mag > 1e-6)
    if len(xs):
        report["where"].append({
            "x0": int(xs.min()), "x1": int(xs.max()),
            "y0": int(ys.min()), "y1": int(ys.max()),
            "count": int(len(xs)),
        })
    ar = _rgb(a)
    br = _rgb(b)
    # shift: try integer rolls
    best = None
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            if dx == 0 and dy == 0:
                continue
            rolled = np.roll(np.roll(ar, dy, axis=0), dx, axis=1)
            err = float(np.mean(np.abs(rolled - br)))
            if best is None or err < best[0]:
                best = (err, dx, dy)
    base = float(np.mean(np.abs(ar - br)))
    if best and best[0] < base * 0.35 and best[0] < 0.05:
        report["why"].append("shift")
        report["shift"] = [best[1], best[2]]
    # half pixel: average of shift 1 and 0 closer than either?
    rolled = 0.5 * (ar + np.roll(ar, 1, axis=1))
    if float(np.mean(np.abs(rolled - br))) < base * 0.6:
        report["why"].append("half pixel")
    # colour matrix: channel swap
    swapped = ar[..., ::-1]
    if float(np.mean(np.abs(swapped - br))) < base * 0.4:
        report["why"].append("colour matrix")
    # range: linear fit b ~ s*a + o
    aa = ar.reshape(-1)
    bb = br.reshape(-1)
    if aa.std() > 1e-9:
        s = float(np.dot(aa - aa.mean(), bb - bb.mean()) / np.dot(aa - aa.mean(), aa - aa.mean()))
        o = float(bb.mean() - s * aa.mean())
        if abs(s - 1) > 0.05 or abs(o) > 0.02:
            fit = s * ar + o
            if float(np.mean(np.abs(fit - br))) < base * 0.4:
                report["why"].append("range")
                report["range"] = [s, o]
    # gamma: compare after srgb/linear
    g1 = linear_to_srgb(np.clip(ar, 0, 1))
    g2 = srgb_to_linear(np.clip(ar, 0, 1))
    if float(np.mean(np.abs(g1 - br))) < base * 0.4 or float(np.mean(np.abs(g2 - br))) < base * 0.4:
        report["why"].append("gamma")
    # edge halo: difference concentrated near edges of a
    if ar.ndim == 3:
        gy = np.abs(np.diff(ar.mean(axis=-1), axis=0, prepend=ar.mean(axis=-1)[:1]))
        gx = np.abs(np.diff(ar.mean(axis=-1), axis=1, prepend=ar.mean(axis=-1)[:, :1]))
        edge = (gx + gy) > 0.05
        if edge.any() and (~edge).any():
            e1 = float(mag[edge].mean()) if mag.ndim == 2 else 0
            e0 = float(mag[~edge].mean()) if mag.ndim == 2 else 0
            if e1 > e0 * 2 and e1 > 0.01:
                report["why"].append("edge halo")
    if not report["why"]:
        report["why"].append("unknown")
    return report
