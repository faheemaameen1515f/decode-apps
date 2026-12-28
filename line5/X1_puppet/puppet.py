"""Puppet pin warp: mesh from alpha, ARAP solve, pin types, keyframes."""
from __future__ import annotations

import math
import numpy as np
import cv2


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------

def _as_rgba_f32(image):
    src = np.asarray(image)
    if src.ndim == 2:
        src = src[:, :, None]
    if src.ndim != 3:
        raise ValueError("image must be HxW, HxWx3 or HxWx4")
    h, w, c = src.shape
    out = np.zeros((h, w, 4), np.float32)
    if src.dtype == np.uint8:
        scale = 1.0 / 255.0
        if c == 1:
            v = src[:, :, 0].astype(np.float32) * scale
            out[:, :, 0] = v
            out[:, :, 1] = v
            out[:, :, 2] = v
            out[:, :, 3] = 1.0
        elif c == 3:
            out[:, :, :3] = src.astype(np.float32) * scale
            out[:, :, 3] = 1.0
        else:
            out[:] = src[:, :, :4].astype(np.float32) * scale
    else:
        f = src.astype(np.float32)
        if c == 1:
            out[:, :, 0] = f[:, :, 0]
            out[:, :, 1] = f[:, :, 0]
            out[:, :, 2] = f[:, :, 0]
            out[:, :, 3] = 1.0
        elif c == 3:
            out[:, :, :3] = f
            out[:, :, 3] = 1.0
        else:
            out[:] = f[:, :, :4]
    return out


def _from_rgba_f32(rgba, like):
    like = np.asarray(like)
    c = 1 if like.ndim == 2 else like.shape[2]
    if like.dtype == np.uint8:
        q = cv2.convertScaleAbs(rgba, alpha=255.0)
        if like.ndim == 2:
            return q[:, :, 0]
        if c == 1:
            return q[:, :, :1]
        if c == 3:
            return q[:, :, :3]
        return q
    f = rgba.astype(np.float32)
    if like.ndim == 2:
        return f[:, :, 0]
    if c == 1:
        return f[:, :, :1]
    if c == 3:
        return f[:, :, :3]
    return f


def _alpha_mask(rgba, thresh=0.02):
    return rgba[:, :, 3] > thresh


# ---------------------------------------------------------------------------
# Own Delaunay triangulation (Bowyer-Watson)
# ---------------------------------------------------------------------------

def _orient(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _incircle(ax, ay, bx, by, cx, cy, dx, dy):
    adx = ax - dx
    ady = ay - dy
    bdx = bx - dx
    bdy = by - dy
    cdx = cx - dx
    cdy = cy - dy
    abdet = adx * bdy - bdx * ady
    bcdet = bdx * cdy - cdx * bdy
    cadet = cdx * ady - adx * cdy
    alift = adx * adx + ady * ady
    blift = bdx * bdx + bdy * bdy
    clift = cdx * cdx + cdy * cdy
    return alift * bcdet + blift * cadet + clift * abdet


def delaunay(points):
    """Triangulate 2D points. points: (n, 2) float. Returns (m, 3) int32."""
    pts = np.asarray(points, np.float64)
    n = pts.shape[0]
    if n < 3:
        return np.zeros((0, 3), np.int32)

    minx = float(pts[:, 0].min())
    miny = float(pts[:, 1].min())
    maxx = float(pts[:, 0].max())
    maxy = float(pts[:, 1].max())
    dx = max(maxx - minx, 1.0)
    dy = max(maxy - miny, 1.0)
    d = max(dx, dy) * 20.0
    mx = 0.5 * (minx + maxx)
    my = 0.5 * (miny + maxy)
    super_pts = np.array([
        [mx - d, my - d],
        [mx + d, my - d],
        [mx, my + d],
    ], np.float64)
    allp = np.vstack([pts, super_pts])
    s0, s1, s2 = n, n + 1, n + 2

    # triangles as (m, 3) CCW
    tris = np.array([[s0, s1, s2]], np.int32)

    order = np.lexsort((pts[:, 1], pts[:, 0]))
    for pi in order:
        px = float(pts[pi, 0])
        py = float(pts[pi, 1])
        i = tris[:, 0]
        j = tris[:, 1]
        k = tris[:, 2]
        ax, ay = allp[i, 0], allp[i, 1]
        bx, by = allp[j, 0], allp[j, 1]
        cx, cy = allp[k, 0], allp[k, 1]
        adx, ady = ax - px, ay - py
        bdx, bdy = bx - px, by - py
        cdx, cdy = cx - px, cy - py
        abdet = adx * bdy - bdx * ady
        bcdet = bdx * cdy - cdx * bdy
        cadet = cdx * ady - adx * cdy
        alift = adx * adx + ady * ady
        blift = bdx * bdx + bdy * bdy
        clift = cdx * cdx + cdy * cdy
        bad = (alift * bcdet + blift * cadet + clift * abdet) > 0
        if not np.any(bad):
            continue
        bad_tris = tris[bad]
        edge_count = {}
        for t0, t1, t2 in bad_tris:
            for e in ((int(t0), int(t1)), (int(t1), int(t2)), (int(t2), int(t0))):
                a, b = (e[0], e[1]) if e[0] < e[1] else (e[1], e[0])
                edge_count[(a, b)] = edge_count.get((a, b), 0) + 1
        new_tris = []
        for t0, t1, t2 in bad_tris:
            for e in ((int(t0), int(t1)), (int(t1), int(t2)), (int(t2), int(t0))):
                a, b = (e[0], e[1]) if e[0] < e[1] else (e[1], e[0])
                if edge_count[(a, b)] != 1:
                    continue
                i0, j0 = e
                if _orient(allp[i0, 0], allp[i0, 1], allp[j0, 0], allp[j0, 1], px, py) > 0:
                    new_tris.append((i0, j0, int(pi)))
                else:
                    new_tris.append((j0, i0, int(pi)))
        tris = tris[~bad]
        if new_tris:
            add = np.asarray(new_tris, np.int32)
            tris = add if tris.size == 0 else np.vstack([tris, add])

    if tris.size == 0:
        return np.zeros((0, 3), np.int32)
    keep = (tris[:, 0] < n) & (tris[:, 1] < n) & (tris[:, 2] < n)
    tris = tris[keep]
    if tris.shape[0] == 0:
        return np.zeros((0, 3), np.int32)
    i, j, k = tris[:, 0], tris[:, 1], tris[:, 2]
    area = (pts[j, 0] - pts[i, 0]) * (pts[k, 1] - pts[i, 1]) - (pts[j, 1] - pts[i, 1]) * (pts[k, 0] - pts[i, 0])
    flip = area < 0
    if np.any(flip):
        tmp = tris[flip, 1].copy()
        tris[flip, 1] = tris[flip, 2]
        tris[flip, 2] = tmp
        area = np.abs(area)
    tris = tris[np.abs(area) >= 1e-10]
    return tris.astype(np.int32)


# ---------------------------------------------------------------------------
# Mesh from alpha
# ---------------------------------------------------------------------------

def _unique_points(pts, tol=0.35):
    if len(pts) == 0:
        return np.zeros((0, 2), np.float64)
    arr = np.asarray(pts, np.float64)
    # Grid hash for near-duplicates, deterministic.
    keys = np.round(arr / tol).astype(np.int64)
    seen = {}
    keep = []
    for i, k in enumerate(keys):
        key = (int(k[0]), int(k[1]))
        if key in seen:
            continue
        seen[key] = i
        keep.append(i)
    return arr[np.array(keep, np.int32)]


def _sample_contour(cnt, step):
    pts = cnt.reshape(-1, 2).astype(np.float64)
    if pts.shape[0] == 0:
        return []
    closed = np.vstack([pts, pts[0]])
    seg = np.sqrt(((closed[1:] - closed[:-1]) ** 2).sum(axis=1))
    dist = np.concatenate([[0.0], np.cumsum(seg)])
    total = float(dist[-1])
    if total < 1e-6:
        return [pts[0]]
    n = max(3, int(math.ceil(total / max(step, 1.0))))
    samples = []
    for i in range(n):
        d = (i / n) * total
        j = int(np.searchsorted(dist, d, side="right") - 1)
        j = min(max(j, 0), len(seg) - 1)
        span = seg[j] if seg[j] > 1e-9 else 1.0
        u = (d - dist[j]) / span
        p = closed[j] * (1 - u) + closed[j + 1] * u
        samples.append(p)
    return samples


def _point_in_mask(mask, x, y):
    h, w = mask.shape
    ix = int(round(x))
    iy = int(round(y))
    if ix < 0 or iy < 0 or ix >= w or iy >= h:
        return False
    return bool(mask[iy, ix])


def build_mesh(image, max_triangles=1500, extra_points=None):
    """Build a triangle mesh that covers the opaque part of the image."""
    rgba = _as_rgba_f32(image)
    mask = _alpha_mask(rgba)
    h, w = mask.shape
    empty = {
        "rest": np.zeros((0, 2), np.float64),
        "triangles": np.zeros((0, 3), np.int32),
        "width": w,
        "height": h,
        "mask": mask,
    }
    if not mask.any():
        return empty

    mask_u8 = (mask.astype(np.uint8) * 255)
    contours, _ = cv2.findContours(mask_u8, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    area = float(mask.sum())
    # Choose a sample step so triangle count lands near the budget.
    step = max(3.0, math.sqrt(max(area, 1.0) / max(max_triangles * 0.55, 8.0)))

    def make(step_now):
        pts = []
        for cnt in contours:
            if cv2.contourArea(cnt) < 0.5 and len(cnt) < 3:
                x, y = cnt.reshape(-1, 2)[0]
                pts.append((float(x), float(y)))
                continue
            pts.extend(_sample_contour(cnt, step_now))
        ys, xs = np.where(mask)
        if xs.size:
            x0, x1 = int(xs.min()), int(xs.max())
            y0, y1 = int(ys.min()), int(ys.max())
            gy = np.arange(y0 + step_now * 0.5, y1 + 0.1, step_now)
            gx = np.arange(x0 + step_now * 0.5, x1 + 0.1, step_now)
            row = 0
            for y in gy:
                ox = (step_now * 0.5) if (row % 2) else 0.0
                for x in gx:
                    xx = x + ox
                    if _point_in_mask(mask, xx, y):
                        pts.append((float(xx), float(y)))
                row += 1
        if extra_points is not None:
            for p in extra_points:
                pts.append((float(p[0]), float(p[1])))
        if len(pts) < 3:
            # Tiny shape: use mask pixels.
            for y, x in zip(*np.where(mask)):
                pts.append((float(x), float(y)))
        uniq = _unique_points(pts)
        if uniq.shape[0] < 3:
            return uniq, np.zeros((0, 3), np.int32)
        tris = delaunay(uniq)
        if tris.shape[0] == 0:
            return uniq, tris
        cents = uniq[tris].mean(axis=1)
        ix = np.clip(np.rint(cents[:, 0]).astype(np.int32), 0, w - 1)
        iy = np.clip(np.rint(cents[:, 1]).astype(np.int32), 0, h - 1)
        keep = mask[iy, ix]
        if not np.any(keep):
            return uniq, np.zeros((0, 3), np.int32)
        return uniq, tris[keep]

    verts, tris = make(step)
    # Adapt step to the triangle budget. One rebuild is enough if the first guess is close.
    ntri = int(tris.shape[0])
    if ntri > 0 and (ntri > max_triangles or ntri < int(max_triangles * 0.7)) and area > 40:
        scale = math.sqrt(max(ntri, 1) / float(max_triangles))
        step = min(max(step * scale, 2.2), float(max(h, w)))
        verts, tris = make(step)
        if tris.shape[0] > max_triangles:
            step *= 1.12
            verts, tris = make(step)
    if tris.shape[0] > max_triangles:
        # Last resort: keep a spatially even subset by dropping the longest triangles.
        v = verts[tris]
        e0 = ((v[:, 1] - v[:, 0]) ** 2).sum(1)
        e1 = ((v[:, 2] - v[:, 1]) ** 2).sum(1)
        e2 = ((v[:, 0] - v[:, 2]) ** 2).sum(1)
        longest = np.maximum(e0, np.maximum(e1, e2))
        order = np.argsort(longest)
        tris = tris[order[:max_triangles]]

    used = np.unique(tris.reshape(-1)) if tris.size else np.zeros((0,), np.int32)
    if used.size and used.size < verts.shape[0]:
        remap = -np.ones(verts.shape[0], np.int32)
        remap[used] = np.arange(used.size, dtype=np.int32)
        verts = verts[used]
        tris = remap[tris]

    return {
        "rest": verts.astype(np.float64),
        "triangles": tris.astype(np.int32),
        "width": w,
        "height": h,
        "mask": mask,
    }


# ---------------------------------------------------------------------------
# Pins and keyframes
# ---------------------------------------------------------------------------

def _lerp(a, b, u):
    return a + (b - a) * u


def _lerp_angle(a, b, u):
    d = (b - a + 180.0) % 360.0 - 180.0
    return a + d * u


def _keys_sorted(keys):
    return sorted(keys, key=lambda k: float(k.get("t", 0.0)))


def eval_pin(pin, t):
    """Return a pin dict with values resolved at time t."""
    out = dict(pin)
    keys = pin.get("keys")
    if not keys:
        if "pos" not in out and "rest" in out:
            out["pos"] = tuple(out["rest"])
        if "angle" not in out:
            out["angle"] = float(out.get("angle", 0.0))
        return out
    ks = _keys_sorted(keys)
    t = float(t)
    if t <= float(ks[0].get("t", 0.0)):
        src = ks[0]
    elif t >= float(ks[-1].get("t", 0.0)):
        src = ks[-1]
    else:
        src = ks[-1]
        for i in range(len(ks) - 1):
            t0 = float(ks[i].get("t", 0.0))
            t1 = float(ks[i + 1].get("t", 0.0))
            if t0 <= t <= t1:
                if abs(t1 - t0) < 1e-12:
                    src = ks[i + 1]
                else:
                    u = (t - t0) / (t1 - t0)
                    a, b = ks[i], ks[i + 1]
                    src = dict(a)
                    if "pos" in a or "pos" in b or "rest" in pin:
                        pa = a.get("pos", pin.get("rest", (0, 0)))
                        pb = b.get("pos", pin.get("rest", (0, 0)))
                        src["pos"] = (_lerp(float(pa[0]), float(pb[0]), u),
                                      _lerp(float(pa[1]), float(pb[1]), u))
                    if "angle" in a or "angle" in b:
                        src["angle"] = _lerp_angle(float(a.get("angle", 0.0)),
                                                   float(b.get("angle", 0.0)), u)
                    if "amount" in a or "amount" in b:
                        src["amount"] = _lerp(float(a.get("amount", pin.get("amount", 0.0))),
                                              float(b.get("amount", pin.get("amount", 0.0))), u)
                    if "radius" in a or "radius" in b:
                        src["radius"] = _lerp(float(a.get("radius", pin.get("radius", 0.0))),
                                              float(b.get("radius", pin.get("radius", 0.0))), u)
                    if "depth" in a or "depth" in b:
                        src["depth"] = _lerp(float(a.get("depth", pin.get("depth", 0.0))),
                                             float(b.get("depth", pin.get("depth", 0.0))), u)
                break
    if "pos" in src:
        out["pos"] = (float(src["pos"][0]), float(src["pos"][1]))
    elif "pos" not in out and "rest" in out:
        out["pos"] = tuple(out["rest"])
    if "angle" in src:
        out["angle"] = float(src["angle"])
    if "amount" in src:
        out["amount"] = float(src["amount"])
    if "radius" in src:
        out["radius"] = float(src["radius"])
    if "depth" in src:
        out["depth"] = float(src["depth"])
    if "angle" not in out:
        out["angle"] = 0.0
    return out


def _nearest_vertex(rest, x, y):
    if rest.shape[0] == 0:
        return -1
    d = (rest[:, 0] - x) ** 2 + (rest[:, 1] - y) ** 2
    return int(np.argmin(d))


# ---------------------------------------------------------------------------
# ARAP
# ---------------------------------------------------------------------------

def _build_neighbors(n, triangles):
    neigh = [[] for _ in range(n)]
    edges = set()
    for i, j, k in triangles:
        for a, b in ((i, j), (j, k), (k, i)):
            if a > b:
                a, b = b, a
            edges.add((int(a), int(b)))
    for a, b in edges:
        neigh[a].append(b)
        neigh[b].append(a)
    for i in range(n):
        neigh[i] = sorted(set(neigh[i]))
    return neigh, edges


def _cotangent_weights(rest, triangles):
    w = {}
    for i, j, k in triangles:
        pts = rest[[i, j, k]]
        # cot at each vertex
        def cot(a, b, c):
            u = b - a
            v = c - a
            cross = abs(u[0] * v[1] - u[1] * v[0])
            dot = u[0] * v[0] + u[1] * v[1]
            return dot / max(cross, 1e-12)
        ci = cot(pts[0], pts[1], pts[2])
        cj = cot(pts[1], pts[2], pts[0])
        ck = cot(pts[2], pts[0], pts[1])
        pairs = [((j, k), ci), ((k, i), cj), ((i, j), ck)]
        for (a, b), cval in pairs:
            if a > b:
                a, b = b, a
            w[(int(a), int(b))] = w.get((int(a), int(b)), 0.0) + 0.5 * max(cval, 0.05)
    return w


def _pad_graph(n, neigh, weights, starch_mul):
    maxd = 1
    for i in range(n):
        maxd = max(maxd, len(neigh[i]))
    idx = np.full((n, maxd), -1, np.int32)
    ww = np.zeros((n, maxd), np.float64)
    for i in range(n):
        for k, j in enumerate(neigh[i]):
            a, b = (i, j) if i < j else (j, i)
            base = weights.get((a, b), 1.0)
            ww[i, k] = base * starch_mul[i] * starch_mul[j]
            idx[i, k] = j
    return idx, ww


def _laplacian_dense(n, idx, ww):
    L = np.zeros((n, n), np.float64)
    for i in range(n):
        for k in range(idx.shape[1]):
            j = int(idx[i, k])
            if j < 0:
                continue
            w = ww[i, k]
            L[i, i] += w
            L[i, j] -= w
    # Symmetry fix for numeric drift.
    L = 0.5 * (L + L.T)
    return L


def _rotations_2d(rest, deformed, idx, ww):
    n = rest.shape[0]
    R = np.zeros((n, 2, 2), np.float64)
    maxd = idx.shape[1]
    # Gather neighbour rest/def offsets.
    valid = idx >= 0
    j = np.clip(idx, 0, n - 1)
    rest_e = rest[:, None, :] - rest[j]          # (n, d, 2)  p_i - p_j
    def_e = deformed[:, None, :] - deformed[j]
    w = ww * valid
    # Covariance S = sum w * rest_e^T wait: S = sum w * e_rest * e_def^T
    # We want R such that R * rest ~= def, S = sum w * def * rest^T, then polar.
    rx = rest_e[:, :, 0]
    ry = rest_e[:, :, 1]
    dx = def_e[:, :, 0]
    dy = def_e[:, :, 1]
    s00 = (w * dx * rx).sum(axis=1)
    s01 = (w * dx * ry).sum(axis=1)
    s10 = (w * dy * rx).sum(axis=1)
    s11 = (w * dy * ry).sum(axis=1)
    # Optimal rotation angle for 2D: atan2(s10-s01, s00+s11) if S = def * rest^T
    ang = np.arctan2(s10 - s01, s00 + s11)
    c = np.cos(ang)
    s = np.sin(ang)
    R[:, 0, 0] = c
    R[:, 0, 1] = -s
    R[:, 1, 0] = s
    R[:, 1, 1] = c
    return R


def _arap_rhs(rest, R, idx, ww):
    n = rest.shape[0]
    b = np.zeros((n, 2), np.float64)
    valid = idx >= 0
    j = np.clip(idx, 0, n - 1)
    rest_e = rest[:, None, :] - rest[j]  # e_ij = p_i - p_j
    # b_i += (w/2) * (R_i + R_j) * e_ij
    Ri = R[:, None, :, :]
    Rj = R[j]
    Rsum = Ri + Rj
    # rotate rest_e
    ex = rest_e[:, :, 0]
    ey = rest_e[:, :, 1]
    rx = Rsum[:, :, 0, 0] * ex + Rsum[:, :, 0, 1] * ey
    ry = Rsum[:, :, 1, 0] * ex + Rsum[:, :, 1, 1] * ey
    w = 0.5 * ww * valid
    b[:, 0] = (w * rx).sum(axis=1)
    b[:, 1] = (w * ry).sum(axis=1)
    return b


class Solver:
    def __init__(self, mesh):
        self.mesh = mesh
        self.rest = mesh["rest"]
        self.tris = mesh["triangles"]
        self.n = int(self.rest.shape[0])
        self.neigh, self.edges = _build_neighbors(self.n, self.tris) if self.n else ([], set())
        self.weights = _cotangent_weights(self.rest, self.tris) if self.n else {}
        self._factor_key = None
        self._L = None
        self._inv = None
        self._Lfp = None
        self._free = None
        self._pin = None
        self.idx = None
        self.ww = None

    def _starch_mul(self, pins_t):
        mul = np.ones(self.n, np.float64)
        for p in pins_t:
            if p.get("type") != "starch":
                continue
            rest = p.get("rest", (0, 0))
            radius = float(p.get("radius", 30.0))
            amount = float(p.get("amount", 100.0)) / 100.0
            if radius <= 0 or amount <= 0:
                continue
            d = np.sqrt((self.rest[:, 0] - rest[0]) ** 2 + (self.rest[:, 1] - rest[1]) ** 2)
            fall = np.clip(1.0 - d / radius, 0.0, 1.0)
            mul *= 1.0 + 12.0 * amount * fall
        return mul

    def _prepare_matrix(self, pin_vertices, pins_t):
        starch = self._starch_mul(pins_t)
        key = (tuple(sorted(pin_vertices)), tuple(np.round(starch, 5)))
        if key == self._factor_key and (self._inv is not None or (self._free is not None and self._free.size == 0)):
            return
        self.idx, self.ww = _pad_graph(self.n, self.neigh, self.weights, starch)
        L = _laplacian_dense(self.n, self.idx, self.ww)
        pin = np.array(sorted(set(pin_vertices)), np.int32)
        free_mask = np.ones(self.n, bool)
        if pin.size:
            free_mask[pin] = False
        # Anchor one vertex of any free component that has no pin: handled by
        # pinning isolated leftovers later. If nothing is free, skip factor.
        free = np.where(free_mask)[0]
        if free.size == 0:
            self._inv = None
            self._Lfp = None
            self._free = free
            self._pin = pin
            self._L = L
            self._factor_key = key
            return
        Lff = L[np.ix_(free, free)].copy()
        # Tiny ridge so a free component with no pin stays near rest if we
        # also add a rest-pose RHS later. Without pins the caller returns rest.
        Lff.flat[:: Lff.shape[0] + 1] += 1e-8
        try:
            inv = np.linalg.inv(Lff)
        except np.linalg.LinAlgError:
            Lff.flat[:: Lff.shape[0] + 1] += 1e-4
            inv = np.linalg.inv(Lff)
        self._inv = inv
        self._Lfp = L[np.ix_(free, pin)] if pin.size else None
        self._free = free
        self._pin = pin
        self._L = L
        self._factor_key = key

    def _solve_free(self, rhs, pin_pos):
        n = self.n
        out = np.zeros((n, 2), np.float64)
        if self._pin is not None and self._pin.size:
            out[self._pin] = pin_pos
        if self._free is None or self._free.size == 0:
            return out
        free = self._free
        b = rhs[free].copy()
        if self._pin is not None and self._pin.size and self._Lfp is not None:
            b = b - self._Lfp.dot(pin_pos)
        out[free] = self._inv.dot(b)
        return out

    def solve(self, pins, t=0.0, iterations=3):
        rest = self.rest
        n = self.n
        if n == 0 or self.tris.shape[0] == 0:
            return rest.copy()
        pins_t = [eval_pin(p, t) for p in (pins or [])]

        pin_map = {}  # vertex -> list of target positions
        bend_targets = []
        for p in pins_t:
            kind = p.get("type", "position")
            if kind not in ("position", "bend"):
                continue
            rx, ry = p.get("rest", (0.0, 0.0))
            vi = _nearest_vertex(rest, float(rx), float(ry))
            if vi < 0:
                continue
            pos = p.get("pos", (rx, ry))
            pin_map.setdefault(vi, []).append((float(pos[0]), float(pos[1])))
            if kind == "bend":
                bend_targets.append((vi, float(p.get("angle", 0.0)), pos))

        # Bend pins also hold the 1-ring in the rotated rest pose.
        for p in pins_t:
            if p.get("type") != "bend":
                continue
            rx, ry = p.get("rest", (0.0, 0.0))
            vi = _nearest_vertex(rest, float(rx), float(ry))
            if vi < 0:
                continue
            pos = p.get("pos", (rx, ry))
            angle = float(p.get("angle", 0.0))
            rad = math.radians(angle)
            c, s = math.cos(rad), math.sin(rad)
            R = np.array([[c, -s], [s, c]], np.float64)
            target_pin = np.array(pos, np.float64)
            for j in self.neigh[vi]:
                if j in pin_map:
                    continue
                off = rest[j] - rest[vi]
                tgt = target_pin + R.dot(off)
                pin_map[j] = [(float(tgt[0]), float(tgt[1]))]

        # Components with no pin: pin one vertex to rest so they stay put.
        if n:
            parent = np.arange(n)

            def find(a):
                while parent[a] != a:
                    parent[a] = parent[parent[a]]
                    a = parent[a]
                return a

            for a, b in self.edges:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[rb] = ra
            roots = {}
            for i in range(n):
                r = find(i)
                roots.setdefault(r, []).append(i)
            pinned_roots = set(find(v) for v in pin_map)
            for r, members in roots.items():
                if r not in pinned_roots:
                    v0 = members[0]
                    pin_map[v0] = [(float(rest[v0, 0]), float(rest[v0, 1]))]

        pin_vertices = list(pin_map.keys())
        pin_pos_map = {v: np.mean(np.array(pin_map[v], np.float64), axis=0) for v in pin_vertices}

        self._prepare_matrix(pin_vertices, pins_t)

        pin_arr = np.zeros((len(self._pin) if self._pin is not None else 0, 2), np.float64)
        if self._pin is not None:
            for i, v in enumerate(self._pin):
                pin_arr[i] = pin_pos_map.get(int(v), rest[v])

        if self.idx is None:
            starch = self._starch_mul(pins_t)
            self.idx, self.ww = _pad_graph(n, self.neigh, self.weights, starch)

        # Always start from the same harmonic guess so the same pins give the same mesh.
        rhs0 = _arap_rhs(rest, np.tile(np.eye(2), (n, 1, 1)), self.idx, self.ww)
        deformed = self._solve_free(rhs0, pin_arr)
        for v in pin_vertices:
            deformed[v] = pin_pos_map[v]

        for _ in range(max(1, int(iterations))):
            R = _rotations_2d(rest, deformed, self.idx, self.ww)
            # Bend pins override local rotation.
            for vi, angle, pos in bend_targets:
                rad = math.radians(angle)
                c, s = math.cos(rad), math.sin(rad)
                R[vi] = np.array([[c, -s], [s, c]], np.float64)
            rhs = _arap_rhs(rest, R, self.idx, self.ww)
            deformed = self._solve_free(rhs, pin_arr)
            for v in pin_vertices:
                deformed[v] = pin_pos_map[v]

        if not np.isfinite(deformed).all():
            return rest.copy()
        return deformed


def _vertex_depth(rest, pins_t):
    n = rest.shape[0]
    depth = np.zeros(n, np.float64)
    weight = np.zeros(n, np.float64)
    any_overlap = False
    for p in pins_t:
        if p.get("type") != "overlap":
            continue
        any_overlap = True
        rx, ry = p.get("rest", (0.0, 0.0))
        radius = float(p.get("radius", 40.0))
        dval = float(p.get("depth", 0.0))
        dist = np.sqrt((rest[:, 0] - rx) ** 2 + (rest[:, 1] - ry) ** 2)
        fall = np.clip(1.0 - dist / max(radius, 1e-6), 0.0, 1.0)
        depth += fall * dval
        weight += fall
    if any_overlap:
        m = weight > 1e-8
        out = np.zeros(n, np.float64)
        out[m] = depth[m] / weight[m]
        return out
    return depth


def _rasterize(src_rgba, rest, deformed, triangles, depth):
    h, w = src_rgba.shape[:2]
    out = np.zeros_like(src_rgba)
    if triangles.shape[0] == 0 or rest.shape[0] == 0:
        return out
    tri_depth = depth[triangles].mean(axis=1)
    order = np.argsort(tri_depth)
    tri_id = np.full((h, w), -1, np.int32)
    # Integer fill is fast; cracks are patched below.
    for ti in order:
        pts = np.rint(deformed[triangles[ti]]).astype(np.int32)
        cv2.fillConvexPoly(tri_id, pts, int(ti), lineType=cv2.LINE_8)

    cover = tri_id >= 0
    map_x = np.zeros((h, w), np.float32)
    map_y = np.zeros((h, w), np.float32)
    if cover.any():
        # Affine map from deformed triangle back to rest, for every triangle.
        d = deformed[triangles]
        r = rest[triangles]
        x0, y0 = d[:, 0, 0], d[:, 0, 1]
        x1, y1 = d[:, 1, 0], d[:, 1, 1]
        x2, y2 = d[:, 2, 0], d[:, 2, 1]
        den = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        # Inverse of [[x0,y0,1],[x1,y1,1],[x2,y2,1]] times rest coords.
        inv00 = (y1 - y2) / den
        inv01 = (y2 - y0) / den
        inv02 = (y0 - y1) / den
        inv10 = (x2 - x1) / den
        inv11 = (x0 - x2) / den
        inv12 = (x1 - x0) / den
        inv20 = (x1 * y2 - x2 * y1) / den
        inv21 = (x2 * y0 - x0 * y2) / den
        inv22 = (x0 * y1 - x1 * y0) / den
        rx0, ry0 = r[:, 0, 0], r[:, 0, 1]
        rx1, ry1 = r[:, 1, 0], r[:, 1, 1]
        rx2, ry2 = r[:, 2, 0], r[:, 2, 1]
        # M maps (x, y, 1) to rest (sx, sy). Store rows as coeffs of x, y, 1.
        mx0 = inv00 * rx0 + inv01 * rx1 + inv02 * rx2
        mx1 = inv10 * rx0 + inv11 * rx1 + inv12 * rx2
        mx2 = inv20 * rx0 + inv21 * rx1 + inv22 * rx2
        my0 = inv00 * ry0 + inv01 * ry1 + inv02 * ry2
        my1 = inv10 * ry0 + inv11 * ry1 + inv12 * ry2
        my2 = inv20 * ry0 + inv21 * ry1 + inv22 * ry2
        ys, xs = np.where(cover)
        ids = tri_id[ys, xs]
        px = xs.astype(np.float32)
        py = ys.astype(np.float32)
        mx0 = mx0.astype(np.float32)
        mx1 = mx1.astype(np.float32)
        mx2 = mx2.astype(np.float32)
        my0 = my0.astype(np.float32)
        my1 = my1.astype(np.float32)
        my2 = my2.astype(np.float32)
        map_x[ys, xs] = mx0[ids] * px + mx1[ids] * py + mx2[ids]
        map_y[ys, xs] = my0[ids] * px + my1[ids] * py + my2[ids]

    cover_u8 = cover.astype(np.uint8)
    # Fill 1-pixel cracks from integer triangle fill, only inside the source alpha.
    if cover_u8.any():
        alpha = src_rgba[:, :, 3]
        take = (cover_u8[:, 1:] == 0) & (cover_u8[:, :-1] > 0) & (alpha[:, 1:] > 0.02)
        map_x[:, 1:][take] = map_x[:, :-1][take]
        map_y[:, 1:][take] = map_y[:, :-1][take]
        cover_u8[:, 1:][take] = 1
        take = (cover_u8[:, :-1] == 0) & (cover_u8[:, 1:] > 0) & (alpha[:, :-1] > 0.02)
        map_x[:, :-1][take] = map_x[:, 1:][take]
        map_y[:, :-1][take] = map_y[:, 1:][take]
        cover_u8[:, :-1][take] = 1
        take = (cover_u8[1:, :] == 0) & (cover_u8[:-1, :] > 0) & (alpha[1:, :] > 0.02)
        map_x[1:, :][take] = map_x[:-1, :][take]
        map_y[1:, :][take] = map_y[:-1, :][take]
        cover_u8[1:, :][take] = 1
        take = (cover_u8[:-1, :] == 0) & (cover_u8[1:, :] > 0) & (alpha[:-1, :] > 0.02)
        map_x[:-1, :][take] = map_x[1:, :][take]
        map_y[:-1, :][take] = map_y[1:, :][take]
        cover_u8[:-1, :][take] = 1
        take = (cover_u8[:, 1:] == 0) & (cover_u8[:, :-1] > 0) & (alpha[:, 1:] > 0.02)
        map_x[:, 1:][take] = map_x[:, :-1][take]
        map_y[:, 1:][take] = map_y[:, :-1][take]
        cover_u8[:, 1:][take] = 1
        take = (cover_u8[1:, :] == 0) & (cover_u8[:-1, :] > 0) & (alpha[1:, :] > 0.02)
        map_x[1:, :][take] = map_x[:-1, :][take]
        map_y[1:, :][take] = map_y[:-1, :][take]
        cover_u8[1:, :][take] = 1

    sampled = cv2.remap(src_rgba, map_x, map_y, interpolation=cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    out[cover_u8 > 0] = sampled[cover_u8 > 0]
    return out


class Puppet:
    def __init__(self, image, max_triangles=1500):
        self.image_like = np.array(image, copy=True)
        self.rgba = _as_rgba_f32(image)
        self.mesh = build_mesh(self.rgba, max_triangles=max_triangles)
        self.solver = Solver(self.mesh)

    def solve(self, pins, t=0.0, iterations=3):
        return self.solver.solve(pins, t=t, iterations=iterations)

    def warp(self, image=None, pins=None, t=0.0, iterations=3):
        src = self.rgba if image is None else _as_rgba_f32(image)
        pins = pins or []
        if self.mesh["triangles"].shape[0] == 0:
            like = self.image_like if image is None else image
            return np.array(like, copy=True)
        deformed = self.solve(pins, t=t, iterations=iterations)
        if np.allclose(deformed, self.mesh["rest"], atol=1e-6):
            like = self.image_like if image is None else np.asarray(image)
            return np.array(like, copy=True)
        pins_t = [eval_pin(p, t) for p in pins]
        depth = _vertex_depth(self.mesh["rest"], pins_t)
        warped = _rasterize(src, self.mesh["rest"], deformed, self.mesh["triangles"], depth)
        like = self.image_like if image is None else np.asarray(image)
        return _from_rgba_f32(warped, like)


def puppet_warp(image, pins, t=0.0, max_triangles=1500, iterations=3):
    """Warp an image with puppet pins. The input is not modified."""
    pup = Puppet(image, max_triangles=max_triangles)
    return pup.warp(None, pins, t=t, iterations=iterations)
