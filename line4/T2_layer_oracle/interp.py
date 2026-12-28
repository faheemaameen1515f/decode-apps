"""Keyframe interpolation. Slow solvers, no hidden caches."""

from __future__ import annotations

import math


def _as_list(v):
    if isinstance(v, (list, tuple)):
        return [float(x) for x in v]
    return [float(v)]


def _lerp(a, b, u):
    if isinstance(a, list):
        return [a[i] + (b[i] - a[i]) * u for i in range(len(a))]
    return a + (b - a) * u


def _cubic(p0, p1, p2, p3, u):
    omu = 1.0 - u
    return (omu ** 3) * p0 + 3 * (omu ** 2) * u * p1 + 3 * omu * (u ** 2) * p2 + (u ** 3) * p3


def _solve_u_for_x(x0, x1, x2, x3, x):
    # bisection on u in [0,1]; x is monotonic for AE-style time handles
    lo = 0.0
    hi = 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        xm = _cubic(x0, x1, x2, x3, mid)
        if xm < x:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _auto_speed(keys, i):
    if i <= 0 or i >= len(keys) - 1:
        return 0.0
    t0 = float(keys[i - 1]["t"])
    t1 = float(keys[i + 1]["t"])
    v0 = keys[i - 1]["v"]
    v1 = keys[i + 1]["v"]
    if t1 == t0:
        return 0.0
    if isinstance(v0, list):
        return 0.0
    return (float(v1) - float(v0)) / (t1 - t0)


def _prepare_temporal(keys):
    prepared = []
    for i, key in enumerate(keys):
        item = dict(key)
        kind = item.get("interp", "linear")
        if kind in ("auto", "continuous"):
            spd = _auto_speed(keys, i)
            item["in_speed"] = item.get("in_speed", spd)
            item["out_speed"] = item.get("out_speed", spd)
            item["in_influence"] = item.get("in_influence", 100.0 / 3.0)
            item["out_influence"] = item.get("out_influence", 100.0 / 3.0)
            if kind == "continuous":
                # keep in and out speeds equal
                avg = 0.5 * (float(item["in_speed"]) + float(item["out_speed"]))
                item["in_speed"] = avg
                item["out_speed"] = avg
        prepared.append(item)
    return prepared


def eval_keys(keys, t):
    if not keys:
        raise ValueError("no keys")
    keys = sorted(keys, key=lambda k: float(k["t"]))
    t = float(t)
    if t != t:
        raise ValueError("UNDEFINED nan time")
    if t <= float(keys[0]["t"]):
        v = keys[0]["v"]
        return list(v) if isinstance(v, list) else float(v)
    if t >= float(keys[-1]["t"]):
        v = keys[-1]["v"]
        return list(v) if isinstance(v, list) else float(v)
    keys = _prepare_temporal(keys)
    for i in range(len(keys) - 1):
        a = keys[i]
        b = keys[i + 1]
        t0 = float(a["t"])
        t1 = float(b["t"])
        if t0 <= t <= t1:
            if t == t1:
                v = b["v"]
                return list(v) if isinstance(v, list) else float(v)
            kind = a.get("interp", "linear")
            va = a["v"]
            vb = b["v"]
            if kind == "hold":
                return list(va) if isinstance(va, list) else float(va)
            if kind == "linear" or isinstance(va, list):
                u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                return _lerp(va if not isinstance(va, list) else [float(x) for x in va],
                             vb if not isinstance(vb, list) else [float(x) for x in vb], u)
            # bezier / auto / continuous on a scalar
            dt = t1 - t0
            out_inf = float(a.get("out_influence", 100.0 / 3.0)) / 100.0
            in_inf = float(b.get("in_influence", 100.0 / 3.0)) / 100.0
            out_spd = float(a.get("out_speed", 0.0))
            in_spd = float(b.get("in_speed", 0.0))
            x0 = t0
            x1 = t0 + out_inf * dt
            x2 = t1 - in_inf * dt
            x3 = t1
            y0 = float(va)
            y1 = float(va) + out_spd * out_inf * dt
            y2 = float(vb) - in_spd * in_inf * dt
            y3 = float(vb)
            u = _solve_u_for_x(x0, x1, x2, x3, t)
            return _cubic(y0, y1, y2, y3, u)
    v = keys[-1]["v"]
    return list(v) if isinstance(v, list) else float(v)


def _spatial_point(a, b, u):
    p0 = [float(a["v"][0]), float(a["v"][1])]
    p3 = [float(b["v"][0]), float(b["v"][1])]
    if a.get("spatial", "linear") == "linear" and b.get("spatial", "linear") == "linear":
        return [p0[0] + (p3[0] - p0[0]) * u, p0[1] + (p3[1] - p0[1]) * u]
    ot = a.get("out_tangent", [0, 0])
    it = b.get("in_tangent", [0, 0])
    p1 = [p0[0] + float(ot[0]), p0[1] + float(ot[1])]
    p2 = [p3[0] + float(it[0]), p3[1] + float(it[1])]
    return [
        _cubic(p0[0], p1[0], p2[0], p3[0], u),
        _cubic(p0[1], p1[1], p2[1], p3[1], u),
    ]


def _arc_table(a, b, steps=400):
    pts = [_spatial_point(a, b, i / steps) for i in range(steps + 1)]
    dist = [0.0]
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        dist.append(dist[-1] + math.hypot(dx, dy))
    return pts, dist


def _point_at_arc(a, b, frac):
    pts, dist = _arc_table(a, b)
    total = dist[-1]
    if total == 0:
        return pts[0]
    target = max(0.0, min(1.0, frac)) * total
    for i in range(1, len(dist)):
        if dist[i] >= target:
            span = dist[i] - dist[i - 1]
            u = 0.0 if span == 0 else (target - dist[i - 1]) / span
            return [
                pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u,
                pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u,
            ]
    return pts[-1]


def eval_spatial(keys, t):
    keys = sorted(keys, key=lambda k: float(k["t"]))
    t = float(t)
    if t <= float(keys[0]["t"]):
        return [float(keys[0]["v"][0]), float(keys[0]["v"][1])]
    if t >= float(keys[-1]["t"]):
        return [float(keys[-1]["v"][0]), float(keys[-1]["v"][1])]
    for i in range(len(keys) - 1):
        a = keys[i]
        b = keys[i + 1]
        t0 = float(a["t"])
        t1 = float(b["t"])
        if t0 <= t <= t1:
            if a.get("interp") == "hold":
                return [float(a["v"][0]), float(a["v"][1])]
            # temporal ease gives a fraction along the path by arc length
            if a.get("interp", "linear") == "linear":
                frac = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            else:
                # reuse scalar ease on a 0..1 channel
                ease_keys = [
                    {"t": t0, "v": 0.0, "interp": a.get("interp", "linear"),
                     "out_speed": a.get("out_speed", 0), "out_influence": a.get("out_influence", 100.0 / 3.0)},
                    {"t": t1, "v": 1.0, "interp": b.get("interp", "linear"),
                     "in_speed": b.get("in_speed", 0), "in_influence": b.get("in_influence", 100.0 / 3.0)},
                ]
                frac = eval_keys(ease_keys, t)
            return _point_at_arc(a, b, frac)
    return [float(keys[-1]["v"][0]), float(keys[-1]["v"][1])]


def roving_times(keys):
    keys = [dict(k) for k in keys]
    n = len(keys)
    times = [float(k["t"]) for k in keys]
    i = 0
    while i < n:
        if not keys[i].get("roving"):
            i += 1
            continue
        start = i - 1
        j = i
        while j < n and keys[j].get("roving"):
            j += 1
        end = j
        if start < 0 or end >= n:
            i = j
            continue
        # arc lengths from start to end through the roving keys
        lengths = [0.0]
        for k in range(start, end):
            _, dist = _arc_table(keys[k], keys[k + 1])
            lengths.append(lengths[-1] + dist[-1])
        total = lengths[-1]
        t0 = times[start]
        t1 = times[end]
        for k in range(start + 1, end):
            frac = 0.0 if total == 0 else lengths[k - start] / total
            times[k] = t0 + (t1 - t0) * frac
        i = end
    return times
