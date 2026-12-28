"""Deterministic particle engine and 24 compositing presets."""
from __future__ import annotations

import math
import numpy as np
import cv2


def _hash_u32(i, seed, salt):
    x = (i.astype(np.uint64) * np.uint64(374761393)
         + np.uint64(int(seed) & 0xFFFFFFFF) * np.uint64(668265263)
         + np.uint64(int(salt) & 0xFFFFFFFF) * np.uint64(1274126177))
    x = x & np.uint64(0xFFFFFFFF)
    x = x ^ (x >> np.uint64(13))
    x = (x * np.uint64(1274126177)) & np.uint64(0xFFFFFFFF)
    x = x ^ (x >> np.uint64(16))
    return x.astype(np.uint32)


def _hash01(i, seed, salt):
    return (_hash_u32(i, seed, salt) & np.uint32(0xFFFFFF)).astype(np.float32) / np.float32(16777215.0)


def _as_count(n):
    try:
        v = int(n)
    except (TypeError, ValueError):
        v = 0
    return max(0, min(v, 20000))


def _finite(v, fallback):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return float(fallback)
    return x if math.isfinite(x) else float(fallback)


class ParticleEngine:
    """Birth, forces, bounce, trails, and checkpoint seek."""

    def __init__(self, spec):
        self.spec = dict(spec)
        self.count = _as_count(self.spec.get("count", 0))
        self.seed = int(_finite(self.spec.get("seed", 0), 0)) & 0x7FFFFFFF
        self.life = max(_finite(self.spec.get("life", 1.0), 1.0), 1e-3)
        self.dt = 1.0 / max(_finite(self.spec.get("fps", 30.0), 30.0), 1.0)
        self.checkpoints = {}
        self._ids = np.arange(self.count, dtype=np.int32)

    def _birth_phase(self):
        # Each particle repeats on a life-long cycle with a hashed phase.
        return _hash01(self._ids, self.seed, 1) * self.life

    def _emit(self, rect, img=None):
        n = self.count
        ids = self._ids
        seed = self.seed
        x0, y0, w, h = rect
        kind = self.spec.get("emitter", "box")
        u = _hash01(ids, seed, 2)
        v = _hash01(ids, seed, 3)
        if kind == "point":
            px = np.full(n, x0 + 0.5 * w, np.float32)
            py = np.full(n, y0 + 0.5 * h, np.float32)
            j = _finite(self.spec.get("jitter", 0.0), 0.0)
            px = px + (u - 0.5) * j
            py = py + (v - 0.5) * j
        elif kind == "line":
            px = x0 + u * w
            py = np.full(n, y0 + _finite(self.spec.get("line_y", 0.08), 0.08) * h, np.float32)
        elif kind == "alpha" and img is not None:
            px, py = self._emit_alpha(img, rect, u, v)
        else:
            px = x0 + u * w
            py = y0 + v * h
        return px.astype(np.float32), py.astype(np.float32)

    def _emit_alpha(self, img, rect, u, v):
        h, w = img.shape[:2]
        x0, y0, rw, rh = [int(round(c)) for c in rect]
        x0 = max(0, min(w - 1, x0))
        y0 = max(0, min(h - 1, y0))
        x1 = max(x0 + 1, min(w, x0 + max(rw, 1)))
        y1 = max(y0 + 1, min(h, y0 + max(rh, 1)))
        roi = img[y0:y1, x0:x1, 3]
        ys, xs = np.where(roi > 0.2)
        n = self.count
        if len(xs) == 0:
            return (x0 + u * (x1 - x0)).astype(np.float32), (y0 + v * (y1 - y0)).astype(np.float32)
        pick = (_hash_u32(self._ids, self.seed, 9) % np.uint32(len(xs))).astype(np.int32)
        return (x0 + xs[pick]).astype(np.float32), (y0 + ys[pick]).astype(np.float32)

    def _forces(self):
        g = _finite(self.spec.get("gravity", 0.0), 0.0)
        wx = _finite(self.spec.get("wind", 0.0), 0.0)
        wy = _finite(self.spec.get("wind_y", 0.0), 0.0)
        drag = max(_finite(self.spec.get("drag", 0.0), 0.0), 0.0)
        turb = _finite(self.spec.get("turbulence", 0.0), 0.0)
        return g, wx, wy, drag, turb

    def _speed(self):
        spd = _finite(self.spec.get("speed", 40.0), 40.0)
        spread = _finite(self.spec.get("spread", 25.0), 25.0)
        ang0 = math.radians(_finite(self.spec.get("angle", -90.0), -90.0))
        ids = self._ids
        a = ang0 + (_hash01(ids, self.seed, 4) - 0.5) * math.radians(spread)
        s = spd * (0.55 + 0.9 * _hash01(ids, self.seed, 5))
        return (np.cos(a) * s).astype(np.float32), (np.sin(a) * s).astype(np.float32)

    def _state0(self, rect, img):
        px, py = self._emit(rect, img)
        vx, vy = self._speed()
        return {
            "x": px, "y": py, "vx": vx, "vy": vy,
            "phase": self._birth_phase(),
        }

    def _step_arrays(self, st, t, rect):
        g, wx, wy, drag, turb = self._forces()
        x, y, vx, vy = st["x"], st["y"], st["vx"], st["vy"]
        # Turbulence is a hashed curl-like offset, same every run.
        if turb:
            tx = np.sin(x * 0.035 + t * 2.1 + self.seed) * turb
            ty = np.cos(y * 0.031 - t * 1.7 + self.seed * 0.1) * turb
        else:
            tx = 0.0
            ty = 0.0
        vx = vx + (wx + tx - drag * vx) * self.dt
        vy = vy + (g + wy + ty - drag * vy) * self.dt
        x = x + vx * self.dt
        y = y + vy * self.dt
        if self.spec.get("bounce"):
            floor = rect[1] + rect[3] * _finite(self.spec.get("floor", 0.92), 0.92)
            hit = y > floor
            y = np.where(hit, floor - (y - floor), y)
            vy = np.where(hit, -np.abs(vy) * _finite(self.spec.get("bounce_keep", 0.55), 0.55), vy)
        st = {"x": x.astype(np.float32), "y": y.astype(np.float32),
              "vx": vx.astype(np.float32), "vy": vy.astype(np.float32),
              "phase": st["phase"]}
        return st

    def seek(self, t, rect, img=None):
        """Return particle arrays at time t. Checkpoints store earlier frames."""
        t = max(_finite(t, 0.0), 0.0)
        if self.count == 0:
            z = np.zeros(0, np.float32)
            return {"x": z, "y": z, "vx": z, "vy": z, "age": z, "alive": z.astype(bool)}
        frame = int(math.floor(t / self.dt + 1e-6))
        if self.spec.get("bounce"):
            start = 0
            st = self._world0(rect, img)
            if self.checkpoints:
                keys = [k for k in self.checkpoints if k <= frame]
                if keys:
                    start = max(keys)
                    prev = self.checkpoints[start]
                    st = {k: prev[k].copy() for k in ("x", "y", "vx", "vy", "age")}
                    st["phase"] = st["age"]
            for f in range(start, frame):
                st = self._world_step(st, (f + 1) * self.dt, rect, img)
                if (f + 1) % 8 == 0:
                    self.checkpoints[f + 1] = {k: np.array(st[k], copy=True) for k in ("x", "y", "vx", "vy", "age")}
        else:
            st = self._closed_form(t, rect, img)
            if frame >= 8:
                self.checkpoints[(frame // 8) * 8] = {k: np.array(st[k], copy=True) for k in ("x", "y", "vx", "vy", "age")}
        alive = (st["age"] >= 0.0) & (st["age"] < self.life)
        return {"x": st["x"], "y": st["y"], "vx": st["vx"], "vy": st["vy"],
                "age": st["age"], "alive": alive}

    def _closed_form(self, t, rect, img):
        px, py = self._emit(rect, img)
        vx, vy = self._speed()
        phase = self._birth_phase()
        age = np.mod(t + phase, self.life).astype(np.float32)
        g, wx, wy, drag, turb = self._forces()
        ax = wx
        ay = g + wy
        if drag > 1e-5:
            e = np.exp(-drag * age)
            vx_t = ax / drag + (vx - ax / drag) * e
            vy_t = ay / drag + (vy - ay / drag) * e
            x = px + (ax / drag) * age + (vx - ax / drag) / drag * (1.0 - e)
            y = py + (ay / drag) * age + (vy - ay / drag) / drag * (1.0 - e)
        else:
            vx_t = vx + ax * age
            vy_t = vy + ay * age
            x = px + vx * age + 0.5 * ax * age * age
            y = py + vy * age + 0.5 * ay * age * age
        if turb:
            x = x + np.sin(age * 2.1 + self.seed + px * 0.01) * turb * age * 0.15
            y = y + np.cos(age * 1.7 + self.seed * 0.1 + py * 0.01) * turb * age * 0.15
        return {"x": x.astype(np.float32), "y": y.astype(np.float32),
                "vx": vx_t.astype(np.float32), "vy": vy_t.astype(np.float32),
                "age": age, "phase": phase.astype(np.float32)}

    def _world0(self, rect, img):
        px, py = self._emit(rect, img)
        vx, vy = self._speed()
        # Pre-roll ages so the first frame already holds a full field.
        age = self._birth_phase().astype(np.float32)
        st = {"x": px, "y": py, "vx": vx, "vy": vy, "age": age, "phase": age}
        steps = int(math.ceil(float(np.max(age)) / self.dt)) if self.count else 0
        steps = min(max(steps, 0), 240)
        for s in range(steps):
            need = st["age"] > (s + 0.5) * self.dt
            if not np.any(need):
                break
            moved = self._step_arrays(st, s * self.dt, rect)
            st["x"] = np.where(need, moved["x"], st["x"])
            st["y"] = np.where(need, moved["y"], st["y"])
            st["vx"] = np.where(need, moved["vx"], st["vx"])
            st["vy"] = np.where(need, moved["vy"], st["vy"])
        return st

    def _world_step(self, st, t, rect, img):
        age = st["age"] + self.dt
        dead = age >= self.life
        x, y, vx, vy = st["x"], st["y"], st["vx"], st["vy"]
        if np.any(dead):
            bx, by = self._emit(rect, img)
            svx, svy = self._speed()
            x = np.where(dead, bx, x)
            y = np.where(dead, by, y)
            vx = np.where(dead, svx, vx)
            vy = np.where(dead, svy, vy)
            age = np.where(dead, age - self.life, age)
        stepped = self._step_arrays(
            {"x": x, "y": y, "vx": vx, "vy": vy, "phase": age}, t, rect)
        return {"x": stepped["x"], "y": stepped["y"], "vx": stepped["vx"], "vy": stepped["vy"],
                "age": age.astype(np.float32), "phase": age.astype(np.float32)}


_STAMP_CACHE = {}


def _sprite_stamp(radius, kind):
    key = (round(float(radius), 2), kind)
    hit = _STAMP_CACHE.get(key)
    if hit is not None:
        return hit
    r = max(1, int(math.ceil(radius)))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    if kind == "square":
        a = ((np.abs(xx) <= radius) & (np.abs(yy) <= radius)).astype(np.float32)
    elif kind == "streak":
        a = np.clip(1.0 - (np.abs(xx) / max(radius * 0.35, 0.4) + np.abs(yy) / max(radius, 0.4)), 0, 1)
    elif kind == "star":
        ang = np.arctan2(yy, xx)
        rad = np.sqrt(xx * xx + yy * yy)
        spike = 0.55 + 0.45 * np.cos(ang * 5.0)
        a = np.clip(1.0 - rad / np.maximum(radius * spike, 0.4), 0, 1)
    else:
        rad = np.sqrt(xx * xx + yy * yy)
        a = np.clip(1.0 - rad / max(radius, 0.4), 0, 1)
        a = a * a
    a = a.astype(np.float32)
    _STAMP_CACHE[key] = a
    return a


def _splat(h, w, xs, ys, weight, rgb):
    acc_a = np.zeros((h, w), np.float32)
    acc_c = np.zeros((h, w, 3), np.float32)
    if xs.size == 0:
        return acc_a, acc_c
    xi = np.rint(xs).astype(np.int32)
    yi = np.rint(ys).astype(np.int32)
    ok = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h) & (weight > 1e-5)
    if not np.any(ok):
        return acc_a, acc_c
    xi, yi, ww = xi[ok], yi[ok], weight[ok]
    np.add.at(acc_a, (yi, xi), ww)
    for c in range(3):
        np.add.at(acc_c[:, :, c], (yi, xi), ww * rgb[ok, c])
    return acc_a, acc_c


def draw_particles(h, w, state, spec):
    overlay = np.zeros((h, w, 4), np.float32)
    if state["x"].size == 0:
        return overlay
    alive = state["alive"]
    if not np.any(alive):
        return overlay
    age = state["age"][alive]
    life = max(_finite(spec.get("life", 1.0), 1.0), 1e-3)
    u = np.clip(age / life, 0.0, 1.0)
    size0 = max(_finite(spec.get("size", 3.0), 3.0), 0.4)
    size1 = max(_finite(spec.get("size_end", size0), size0), 0.3)
    size = size0 * (1.0 - u) + size1 * u
    c0 = np.array(spec.get("color", [1.0, 1.0, 1.0]), np.float32)
    c1 = np.array(spec.get("color_end", spec.get("color", [1.0, 1.0, 1.0])), np.float32)
    rgb = c0.reshape(1, 3) * (1.0 - u)[:, None] + c1.reshape(1, 3) * u[:, None]
    kind = spec.get("sprite", "circle")
    trail = int(max(0, min(2, _finite(spec.get("trail", 0), 0))))
    fade = np.clip(1.0 - u, 0.15, 1.0) * np.clip(u * 8.0, 0.0, 1.0)
    fade = fade * _finite(spec.get("opacity", 1.0), 1.0)
    xs = state["x"][alive]
    ys = state["y"][alive]
    vx = state["vx"][alive]
    vy = state["vy"][alive]
    samples = [(0.0, 1.0)]
    if trail:
        for k in range(1, trail + 1):
            samples.append((k * 0.035, max(0.15, 1.0 - k / (trail + 1.0))))
    mean_size = float(np.median(size)) if size.size else 2.0
    weight = fade * np.clip(size / max(mean_size, 0.4), 0.45, 1.8)
    pad = int(math.ceil(mean_size * 4.0 + 8.0))
    xcat = [xs]
    ycat = [ys]
    for back, _gain in samples[1:]:
        xcat.append(xs - vx * back)
        ycat.append(ys - vy * back)
    xcat = np.concatenate(xcat)
    ycat = np.concatenate(ycat)
    x0 = int(max(0, math.floor(float(np.min(xcat)) - pad)))
    y0 = int(max(0, math.floor(float(np.min(ycat)) - pad)))
    x1 = int(min(w, math.ceil(float(np.max(xcat)) + pad)))
    y1 = int(min(h, math.ceil(float(np.max(ycat)) + pad)))
    if x1 <= x0 or y1 <= y0:
        return overlay
    rh, rw = y1 - y0, x1 - x0
    acc_a = np.zeros((rh, rw), np.float32)
    acc_c = np.zeros((rh, rw, 3), np.float32)
    packed = np.zeros((rh, rw, 4), np.float32)
    for back, gain in samples:
        px = xs - vx * back - x0
        py = ys - vy * back - y0
        a, c = _splat(rh, rw, px, py, weight * gain, rgb)
        packed[:, :, :3] = c
        packed[:, :, 3] = a
        sigma = max(0.20, mean_size * (0.45 if back else 0.62))
        if kind == "streak" or back:
            packed = cv2.GaussianBlur(packed, (0, 0), sigmaX=max(0.4, sigma * 0.4), sigmaY=sigma * 1.5)
        elif kind == "square":
            k = max(1, int(round(mean_size)) * 2 + 1)
            packed = cv2.blur(packed, (k, k))
        else:
            packed = cv2.GaussianBlur(packed, (0, 0), sigma)
        gain_k = (16.0 if kind == "star" else 14.0) * max(1.0, mean_size * 0.55)
        acc_a += packed[:, :, 3] * gain_k
        acc_c += packed[:, :, :3] * gain_k
    roi = overlay[y0:y1, x0:x1]
    alpha = np.clip(acc_a, 0.0, 1.0)
    roi[:, :, 3] = alpha
    for ch in range(3):
        roi[:, :, ch] = np.minimum(np.clip(acc_c[:, :, ch], 0.0, 1.0), alpha)
    return overlay


def _blit(dst, stamp, cx, cy, color, alpha):
    h, w = dst.shape[:2]
    r = stamp.shape[0] // 2
    x0 = int(math.floor(cx)) - r
    y0 = int(math.floor(cy)) - r
    x1 = x0 + stamp.shape[1]
    y1 = y0 + stamp.shape[0]
    sx0 = 0
    sy0 = 0
    if x0 < 0:
        sx0 = -x0
        x0 = 0
    if y0 < 0:
        sy0 = -y0
        y0 = 0
    if x1 > w:
        x1 = w
    if y1 > h:
        y1 = h
    if x0 >= x1 or y0 >= y1:
        return
    patch = stamp[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)] * alpha
    roi = dst[y0:y1, x0:x1]
    src_a = patch
    out_a = src_a + roi[:, :, 3] * (1.0 - src_a)
    for c in range(3):
        roi[:, :, c] = color[c] * src_a + roi[:, :, c] * (1.0 - src_a)
    roi[:, :, 3] = out_a


def _layer_rect(ctx, img):
    if ctx and "rect" in ctx:
        return tuple(float(v) for v in ctx["rect"])
    h, w = img.shape[:2]
    return (0.0, 0.0, float(w), float(h))


def render_engine(img, spec, t, ctx=None):
    h, w = img.shape[:2]
    rect = _layer_rect(ctx, img)
    eng = ParticleEngine(spec)
    state = eng.seek(t, rect, img)
    return draw_particles(h, w, state, spec), state, eng


def composite(img, overlay, amount):
    a = float(np.clip(amount, 0.0, 1.0))
    out = img.copy()
    if a <= 1e-6:
        return out
    mask = overlay[:, :, 3] > 1e-5
    if not np.any(mask):
        return out
    src_a = overlay[:, :, 3][mask] * a
    inv = 1.0 - src_a
    for ch in range(3):
        dst = out[:, :, ch]
        dst[mask] = overlay[:, :, ch][mask] * a + dst[mask] * inv
        out[:, :, ch] = dst
    dst_a = out[:, :, 3]
    dst_a[mask] = src_a + dst_a[mask] * inv
    out[:, :, 3] = np.clip(dst_a, 0.0, 1.0)
    for ch in range(3):
        out[:, :, ch] = np.minimum(np.clip(out[:, :, ch], 0.0, 1.0), out[:, :, 3])
    return out


def _fx_from_preset(preset):
    def fn(img, p, ctx):
        """Composite one particle preset over the picture."""
        src = np.asarray(img, np.float32)
        amount = _finite(p.get("amount", 100.0), 100.0) / 100.0
        if amount <= 1e-6:
            return src.copy()
        s = _finite(ctx.get("s", 1.0), 1.0) if ctx else 1.0
        spec = dict(preset)
        spec["seed"] = int(_finite(p.get("seed", spec.get("seed", 0)), 0))
        spec["count"] = int(_finite(p.get("count", spec.get("count", 200)), spec.get("count", 200)))
        # Checker already scaled px params into this buffer.
        for key in ("size", "size_end", "speed", "gravity", "wind", "turbulence", "jitter"):
            if key in p:
                spec[key] = _finite(p[key], spec.get(key, 0.0))
            elif key in spec:
                spec[key] = _finite(spec[key], 0.0) * s
        if "color" in p:
            spec["color"] = list(p["color"])
        spec["fps"] = _finite(ctx.get("fps", 25.0), 25.0) if ctx else 25.0
        t = _finite(ctx.get("t", 0.0), 0.0) if ctx else 0.0
        overlay, _, _ = render_engine(src, spec, t, ctx)
        return composite(src, overlay, amount)
    return fn


PRESETS = {
    "snow": dict(emitter="line", count=220, life=2.4, speed=28, spread=18, angle=90, gravity=12,
                 wind=8, turbulence=10, drag=0.4, size=2.2, size_end=1.6, color=[0.92, 0.95, 1.0],
                 sprite="circle", trail=0, seed=1),
    "rain": dict(emitter="line", count=260, life=0.9, speed=220, spread=6, angle=98, gravity=40,
                 wind=18, turbulence=2, drag=0.05, size=3.4, size_end=2.2, color=[0.7, 0.8, 0.95],
                 sprite="streak", trail=2, seed=2),
    "sparks": dict(emitter="box", count=420, life=1.4, speed=40, spread=80, angle=-90, gravity=25,
                   wind=0, turbulence=12, drag=0.6, size=5.0, size_end=2.4, color=[1.0, 0.8, 0.3],
                   color_end=[1.0, 0.2, 0.05], sprite="circle", trail=0, jitter=6, seed=3),
    "confetti": dict(emitter="box", count=160, life=2.2, speed=50, spread=70, angle=90, gravity=35,
                     wind=12, turbulence=14, drag=0.5, size=3.2, size_end=2.4, color=[0.95, 0.3, 0.45],
                     color_end=[0.2, 0.7, 0.95], sprite="square", trail=0, seed=4),
    "dust": dict(emitter="box", count=260, life=3.0, speed=12, spread=180, angle=0, gravity=-2,
                 wind=6, turbulence=8, drag=0.9, size=1.6, size_end=1.2, color=[0.85, 0.8, 0.7],
                 sprite="circle", trail=0, seed=5),
    "embers": dict(emitter="line", count=150, life=1.6, speed=40, spread=30, angle=-90, gravity=-25,
                   wind=6, turbulence=12, drag=0.3, size=2.0, size_end=0.7, color=[1.0, 0.45, 0.1],
                   color_end=[0.4, 0.05, 0.02], sprite="circle", trail=2, seed=6),
    "smoke": dict(emitter="point", count=220, life=2.4, speed=22, spread=40, angle=-90, gravity=-8,
                  wind=10, turbulence=18, drag=0.7, size=8.0, size_end=16.0, color=[0.85, 0.85, 0.88],
                  color_end=[0.45, 0.45, 0.48], sprite="circle", trail=0, jitter=4, opacity=0.9, seed=7),
    "bubbles": dict(emitter="box", count=140, life=2.6, speed=24, spread=20, angle=-90, gravity=-18,
                    wind=4, turbulence=7, drag=0.4, size=4.5, size_end=6.0, color=[0.7, 0.9, 1.0],
                    sprite="circle", trail=0, opacity=0.7, seed=8),
    "stars": dict(emitter="box", count=140, life=1.8, speed=6, spread=180, angle=0, gravity=0,
                  wind=0, turbulence=2, drag=0.2, size=3.0, size_end=1.4, color=[1.0, 0.95, 0.7],
                  sprite="star", trail=0, seed=9),
    "glitter": dict(emitter="alpha", count=260, life=1.1, speed=10, spread=180, angle=0, gravity=0,
                    wind=2, turbulence=4, drag=0.3, size=1.8, size_end=0.8, color=[1.0, 0.9, 0.55],
                    sprite="star", trail=0, seed=10),
    "leaves": dict(emitter="line", count=120, life=2.8, speed=30, spread=40, angle=80, gravity=16,
                   wind=22, turbulence=20, drag=0.6, size=4.0, size_end=3.2, color=[0.45, 0.7, 0.2],
                   color_end=[0.7, 0.4, 0.1], sprite="square", trail=1, seed=11),
    "ash": dict(emitter="box", count=240, life=2.5, speed=16, spread=50, angle=-70, gravity=-6,
                   wind=14, turbulence=11, drag=0.5, size=2.4, size_end=1.6, color=[0.75, 0.72, 0.68],
                sprite="circle", trail=0, seed=12),
    "fountain": dict(emitter="box", count=380, life=1.8, speed=40, spread=40, angle=-90, gravity=40,
                     wind=0, turbulence=4, drag=0.15, size=5.0, size_end=3.2, color=[0.55, 0.85, 1.0],
                     sprite="circle", trail=0, jitter=3, seed=13),
    "explosion": dict(emitter="point", count=240, life=0.8, speed=180, spread=180, angle=0, gravity=40,
                      wind=0, turbulence=8, drag=1.1, size=2.6, size_end=0.8, color=[1.0, 0.7, 0.2],
                      color_end=[0.3, 0.05, 0.02], sprite="circle", trail=2, jitter=2, seed=14),
    "fireworks": dict(emitter="point", count=200, life=1.1, speed=150, spread=180, angle=0, gravity=50,
                      wind=0, turbulence=3, drag=0.7, size=2.0, size_end=0.7, color=[0.9, 0.3, 0.85],
                      color_end=[0.2, 0.4, 1.0], sprite="star", trail=3, jitter=2, seed=15),
    "fireflies": dict(emitter="box", count=140, life=2.2, speed=14, spread=180, angle=0, gravity=-2,
                      wind=3, turbulence=16, drag=0.8, size=2.4, size_end=1.6, color=[0.75, 1.0, 0.35],
                      sprite="circle", trail=1, seed=16),
    "pollen": dict(emitter="box", count=280, life=2.8, speed=10, spread=180, angle=0, gravity=3,
                   wind=9, turbulence=9, drag=0.7, size=2.4, size_end=1.8, color=[0.95, 0.9, 0.4],
                   sprite="circle", trail=0, seed=17),
    "hail": dict(emitter="line", count=120, life=1.0, speed=160, spread=10, angle=92, gravity=80,
                 wind=6, turbulence=2, drag=0.05, size=2.6, size_end=2.2, color=[0.85, 0.9, 0.95],
                 sprite="circle", trail=1, bounce=True, seed=18),
    "steam": dict(emitter="line", count=80, life=1.8, speed=26, spread=24, angle=-90, gravity=-10,
                  wind=8, turbulence=14, drag=0.6, size=5.0, size_end=11.0, color=[0.95, 0.97, 1.0],
                  sprite="circle", trail=0, opacity=0.85, seed=19),
    "ink": dict(emitter="point", count=220, life=1.6, speed=28, spread=180, angle=0, gravity=6,
                wind=0, turbulence=6, drag=1.0, size=8.0, size_end=12.0, color=[0.95, 0.2, 0.55],
                sprite="circle", trail=0, jitter=8, opacity=1.0, seed=20),
    "lens_dust": dict(emitter="box", count=120, life=3.5, speed=4, spread=180, angle=0, gravity=0,
                      wind=1, turbulence=2, drag=0.2, size=6.0, size_end=5.0, color=[1.0, 0.95, 0.75],
                      sprite="circle", trail=0, opacity=0.8, seed=21),
    "orbs": dict(emitter="box", count=90, life=2.0, speed=18, spread=180, angle=0, gravity=-4,
                 wind=2, turbulence=10, drag=0.5, size=5.5, size_end=3.0, color=[0.4, 0.7, 1.0],
                 color_end=[0.8, 0.4, 1.0], sprite="circle", trail=1, seed=22),
    "debris": dict(emitter="point", count=150, life=1.2, speed=110, spread=140, angle=-40, gravity=95,
                   wind=4, turbulence=5, drag=0.25, size=2.8, size_end=2.0, color=[0.45, 0.38, 0.3],
                   sprite="square", trail=1, jitter=4, bounce=True, seed=23),
    "warp_sparks": dict(emitter="alpha", count=170, life=0.9, speed=70, spread=50, angle=-90, gravity=20,
                        wind=10, turbulence=18, drag=0.4, size=2.1, size_end=0.8, color=[0.4, 0.9, 1.0],
                        color_end=[0.9, 0.4, 1.0], sprite="streak", trail=1, seed=24),
}


def _entry(name, label, preset):
    fn = _fx_from_preset(preset)
    fn.__name__ = "fx_" + name
    fn.__doc__ = label + " particles over the picture."
    return {
        "label": label,
        "group": "Particles",
        "fn": fn,
        "defaults": {
            "amount": 100.0,
            "count": float(preset["count"]),
            "size": float(preset["size"]),
            "size_end": float(preset.get("size_end", preset["size"])),
            "speed": float(preset["speed"]),
            "gravity": float(preset["gravity"]),
            "wind": float(preset["wind"]),
            "turbulence": float(preset["turbulence"]),
            "jitter": float(preset.get("jitter", 0.0)),
            "color": list(preset["color"]),
            "seed": int(preset.get("seed", 0)),
        },
        "px": ("size", "size_end", "speed", "gravity", "wind", "turbulence", "jitter"),
        "off": {"amount": 0.0},
    }


EFFECTS = {
    "snow": _entry("snow", "Snow", PRESETS["snow"]),
    "rain": _entry("rain", "Rain", PRESETS["rain"]),
    "sparks": _entry("sparks", "Sparks", PRESETS["sparks"]),
    "confetti": _entry("confetti", "Confetti", PRESETS["confetti"]),
    "dust": _entry("dust", "Dust Motes", PRESETS["dust"]),
    "embers": _entry("embers", "Embers", PRESETS["embers"]),
    "smoke": _entry("smoke", "Smoke", PRESETS["smoke"]),
    "bubbles": _entry("bubbles", "Bubbles", PRESETS["bubbles"]),
    "stars": _entry("stars", "Stars", PRESETS["stars"]),
    "glitter": _entry("glitter", "Glitter", PRESETS["glitter"]),
    "leaves": _entry("leaves", "Leaves", PRESETS["leaves"]),
    "ash": _entry("ash", "Ash", PRESETS["ash"]),
    "fountain": _entry("fountain", "Fountain", PRESETS["fountain"]),
    "explosion": _entry("explosion", "Explosion", PRESETS["explosion"]),
    "fireworks": _entry("fireworks", "Fireworks", PRESETS["fireworks"]),
    "fireflies": _entry("fireflies", "Fireflies", PRESETS["fireflies"]),
    "pollen": _entry("pollen", "Pollen", PRESETS["pollen"]),
    "hail": _entry("hail", "Hail", PRESETS["hail"]),
    "steam": _entry("steam", "Steam", PRESETS["steam"]),
    "ink": _entry("ink", "Ink Drops", PRESETS["ink"]),
    "lens_dust": _entry("lens_dust", "Lens Dust", PRESETS["lens_dust"]),
    "orbs": _entry("orbs", "Orbs", PRESETS["orbs"]),
    "debris": _entry("debris", "Debris", PRESETS["debris"]),
    "warp_sparks": _entry("warp_sparks", "Warp Sparks", PRESETS["warp_sparks"]),
}
