"""2.5D renderer: textured planes, cameras, lights, DOF, shadows, presets."""
from __future__ import annotations

import math
import numpy as np
import cv2


def _finite3(v, fallback):
    a = np.array(v, np.float64).reshape(-1)
    if a.size < 3 or not np.isfinite(a[:3]).all():
        return np.array(fallback, np.float64)
    return a[:3].astype(np.float64)


def _rot_matrix(rx, ry, rz):
    ax, ay, az = [math.radians(float(v)) for v in (rx, ry, rz)]
    cx, sx = math.cos(ax), math.sin(ax)
    cy, sy = math.cos(ay), math.sin(ay)
    cz, sz = math.cos(az), math.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], np.float64)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float64)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], np.float64)
    return Rz @ Ry @ Rx


class Layer:
    def __init__(self, texture, position=(0, 0, 0), size=(1, 1), rotation=(0, 0, 0), opacity=1.0):
        tex = np.asarray(texture)
        if tex.ndim == 2:
            tex = np.dstack([tex, tex, tex, np.ones_like(tex)])
        elif tex.shape[2] == 3:
            a = np.ones(tex.shape[:2] + (1,), tex.dtype)
            tex = np.concatenate([tex, a], axis=2)
        if tex.dtype == np.uint8:
            tex = tex.astype(np.float32) / 255.0
        self.texture = np.clip(tex.astype(np.float32), 0.0, 1.0)
        self.position = _finite3(position, (0.0, 0.0, 0.0))
        try:
            sx = float(size[0])
            sy = float(size[1])
        except (TypeError, ValueError):
            sx, sy = 1.0, 1.0
        if not math.isfinite(sx) or abs(sx) <= 1e-6:
            sx = 1e-3
        if not math.isfinite(sy) or abs(sy) <= 1e-6:
            sy = 1e-3
        self.size = (sx, sy)
        rot = []
        for v in rotation:
            try:
                fv = float(v)
            except (TypeError, ValueError):
                fv = 0.0
            rot.append(fv if math.isfinite(fv) else 0.0)
        while len(rot) < 3:
            rot.append(0.0)
        self.rotation = tuple(rot[:3])
        try:
            op = float(opacity)
        except (TypeError, ValueError):
            op = 1.0
        self.opacity = float(np.clip(op if math.isfinite(op) else 1.0, 0.0, 1.0))
        self.valid = bool(np.isfinite(np.asarray(position, np.float64)).all()) if np.asarray(position).size >= 3 else False

    def corners(self):
        sx, sy = self.size
        local = np.array([
            [-sx * 0.5, -sy * 0.5, 0.0],
            [sx * 0.5, -sy * 0.5, 0.0],
            [sx * 0.5, sy * 0.5, 0.0],
            [-sx * 0.5, sy * 0.5, 0.0],
        ], np.float64)
        R = _rot_matrix(*self.rotation)
        return (local @ R.T) + self.position

    def normal(self):
        R = _rot_matrix(*self.rotation)
        n = R @ np.array([0.0, 0.0, 1.0])
        n = n / max(np.linalg.norm(n), 1e-9)
        return n


class Camera:
    def __init__(self, position=(0, 0, -4), poi=(0, 0, 0), rotation=(0, 0, 0),
                 focal=35.0, width=960, height=540, mode="two",
                 focus=None, aperture=0.0, film=36.0):
        self.position = _finite3(position, (0.0, 0.0, -4.0))
        self.poi = _finite3(poi, (0.0, 0.0, 0.0))
        rot = []
        for v in rotation:
            try:
                fv = float(v)
            except (TypeError, ValueError):
                fv = 0.0
            rot.append(fv if math.isfinite(fv) else 0.0)
        while len(rot) < 3:
            rot.append(0.0)
        self.rotation = tuple(rot[:3])
        try:
            foc = float(focal)
        except (TypeError, ValueError):
            foc = 35.0
        self.focal = max(foc if math.isfinite(foc) else 35.0, 1.0)
        try:
            self.width = max(1, int(width))
            self.height = max(1, int(height))
        except (TypeError, ValueError):
            self.width, self.height = 960, 540
        self.mode = mode if mode in ("one", "two") else "two"
        try:
            foc_d = float(focus) if focus is not None else float(np.linalg.norm(self.poi - self.position))
        except (TypeError, ValueError):
            foc_d = float(np.linalg.norm(self.poi - self.position))
        self.focus = foc_d if math.isfinite(foc_d) and foc_d > 1e-4 else float(np.linalg.norm(self.poi - self.position))
        try:
            ap = float(aperture)
        except (TypeError, ValueError):
            ap = 0.0
        self.aperture = max(ap if math.isfinite(ap) else 0.0, 0.0)
        try:
            fl = float(film)
        except (TypeError, ValueError):
            fl = 36.0
        self.film = fl if math.isfinite(fl) and fl > 1e-3 else 36.0

    def axes(self):
        if self.mode == "one":
            R = _rot_matrix(*self.rotation)
            right = R @ np.array([1.0, 0.0, 0.0])
            up = R @ np.array([0.0, 1.0, 0.0])
            fwd = R @ np.array([0.0, 0.0, 1.0])
        else:
            fwd = self.poi - self.position
            n = np.linalg.norm(fwd)
            fwd = fwd / n if n > 1e-9 else np.array([0.0, 0.0, 1.0])
            up0 = np.array([0.0, 1.0, 0.0])
            if abs(np.dot(fwd, up0)) > 0.98:
                up0 = np.array([0.0, 0.0, 1.0])
            right = np.cross(up0, fwd)
            right = right / max(np.linalg.norm(right), 1e-9)
            up = np.cross(fwd, right)
            up = up / max(np.linalg.norm(up), 1e-9)
        return right, up, fwd

    def project(self, pts):
        right, up, fwd = self.axes()
        rel = pts - self.position
        x = rel @ right
        y = rel @ up
        z = rel @ fwd
        # Focal length in pixels: focal_mm / film_mm * width.
        fpx = (self.focal / self.film) * self.width
        zsafe = np.where(np.abs(z) < 1e-4, 1e-4, z)
        u = self.width * 0.5 + fpx * (x / zsafe)
        v = self.height * 0.5 - fpx * (y / zsafe)
        return np.stack([u, v, z], axis=1)


class Light:
    def __init__(self, kind="ambient", position=(0, 2, -2), direction=(0, -1, 1),
                 intensity=1.0, color=(1, 1, 1), cone=35.0, shadow=False, softness=0.15):
        self.kind = kind
        self.position = np.array(position, np.float64)
        d = np.array(direction, np.float64)
        self.direction = d / max(np.linalg.norm(d), 1e-9)
        self.intensity = float(intensity)
        self.color = np.array(color, np.float64)
        self.cone = float(cone)
        self.shadow = bool(shadow)
        self.softness = float(softness)


def _shade(point, normal, lights, shadow_fn):
    rgb = np.zeros(3, np.float64)
    if not lights:
        return np.array([1.0, 1.0, 1.0])
    for L in lights:
        col = L.color * L.intensity
        if L.kind == "ambient":
            rgb += col
            continue
        to_l = L.position - point
        dist = np.linalg.norm(to_l)
        if dist < 1e-6:
            continue
        ldir = to_l / dist
        ndot = max(0.0, float(np.dot(normal, ldir)))
        atten = 1.0 / (1.0 + 0.15 * dist * dist)
        if L.kind == "spot":
            cosang = float(np.dot(-ldir, L.direction))
            cutoff = math.cos(math.radians(L.cone))
            if cosang < cutoff:
                continue
            atten *= (cosang - cutoff) / max(1e-4, 1.0 - cutoff)
        sh = 1.0
        if L.shadow and shadow_fn is not None:
            sh = shadow_fn(point, L)
        rgb += col * ndot * atten * sh
    return np.clip(rgb, 0.0, 4.0)


def _sample_tex(tex, u, v):
    h, w = tex.shape[:2]
    x = np.clip(u, 0, 1) * (w - 1)
    y = np.clip(v, 0, 1) * (h - 1)
    x0 = np.floor(x).astype(np.int32)
    y0 = np.floor(y).astype(np.int32)
    x1 = np.clip(x0 + 1, 0, w - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)
    x0 = np.clip(x0, 0, w - 1)
    y0 = np.clip(y0, 0, h - 1)
    fx = (x - x0)[:, None]
    fy = (y - y0)[:, None]
    c00 = tex[y0, x0]
    c10 = tex[y0, x1]
    c01 = tex[y1, x0]
    c11 = tex[y1, x1]
    return (c00 * (1 - fx) + c10 * fx) * (1 - fy) + (c01 * (1 - fx) + c11 * fx) * fy


def _raster_layer(layer, cam, lights, shadow_fn, W, H, zbuf, color, cover, keybuf, key):
    if not getattr(layer, "valid", True):
        return
    corners = layer.corners()
    if not np.isfinite(corners).all():
        return
    cam_pts = _cam_xyz(corners, cam)
    clipped = _clip_near_poly(cam_pts, 0.05)
    if len(clipped) < 3:
        return
    dst_clip = _project_cam(clipped, cam)
    th, tw = layer.texture.shape[:2]
    src = np.array([[0, 0], [tw - 1, 0], [tw - 1, th - 1], [0, th - 1]], np.float32)
    all_front = bool(np.all(cam_pts[:, 2] > 0.05))
    if all_front:
        proj = cam.project(corners)
        dst = proj[:, :2].astype(np.float32)
        try:
            M = cv2.getPerspectiveTransform(src, dst)
        except cv2.error:
            return
    else:
        dst = dst_clip.astype(np.float32)
        M = None
    minx = int(max(0, math.floor(float(dst_clip[:, 0].min()))))
    maxx = int(min(W - 1, math.ceil(float(dst_clip[:, 0].max()))))
    miny = int(max(0, math.floor(float(dst_clip[:, 1].min()))))
    maxy = int(min(H - 1, math.ceil(float(dst_clip[:, 1].max()))))
    if minx > maxx or miny > maxy:
        return
    bw, bh = maxx - minx + 1, maxy - miny + 1
    if all_front:
        T = np.array([[1, 0, -minx], [0, 1, -miny], [0, 0, 1]], np.float64)
        warped = cv2.warpPerspective(layer.texture, T @ M, (bw, bh), flags=cv2.INTER_LINEAR,
                                     borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    else:
        # Ray-plane sample for a quad clipped by the near plane.
        warped = np.zeros((bh, bw, 4), np.float32)
        nrm0 = layer.normal()
        right, up, fwd = cam.axes()
        fpx = (cam.focal / cam.film) * cam.width
        yy, xx = np.mgrid[miny:maxy + 1, minx:maxx + 1]
        ndc_x = (xx + 0.5 - W * 0.5) / max(fpx, 1e-6)
        ndc_y = -(yy + 0.5 - H * 0.5) / max(fpx, 1e-6)
        dirs = (fwd.reshape(1, 1, 3)
                + right.reshape(1, 1, 3) * ndc_x[:, :, None]
                + up.reshape(1, 1, 3) * ndc_y[:, :, None])
        denom = dirs @ nrm0
        plane = float((layer.position - cam.position) @ nrm0)
        t = np.full(denom.shape, np.nan, np.float64)
        ok = np.abs(denom) > 1e-6
        t[ok] = plane / denom[ok]
        hit = ok & np.isfinite(t) & (t > 0.05)
        pts = cam.position.reshape(1, 1, 3) + dirs * t[:, :, None]
        e1 = corners[1] - corners[0]
        e2 = corners[3] - corners[0]
        rel = pts - corners[0]
        uu = (rel @ e1) / max(float(np.dot(e1, e1)), 1e-9)
        vv = (rel @ e2) / max(float(np.dot(e2, e2)), 1e-9)
        inside = hit & (uu >= -0.001) & (uu <= 1.001) & (vv >= -0.001) & (vv <= 1.001)
        if inside.any():
            samp = _sample_tex(layer.texture, uu[inside].ravel(), vv[inside].ravel())
            warped[inside] = samp.astype(np.float32)
    mask = warped[:, :, 3] * layer.opacity > 0.01
    if not mask.any():
        return
    nrm = layer.normal()
    if np.dot(nrm, cam.position - layer.position) < 0:
        nrm = -nrm
    right, up, fwd = cam.axes()
    fpx = (cam.focal / cam.film) * cam.width
    yy, xx = np.mgrid[miny:maxy + 1, minx:maxx + 1]
    ndc_x = (xx + 0.5 - W * 0.5) / max(fpx, 1e-6)
    ndc_y = -(yy + 0.5 - H * 0.5) / max(fpx, 1e-6)
    dirs = (fwd.reshape(1, 1, 3)
            + right.reshape(1, 1, 3) * ndc_x[:, :, None]
            + up.reshape(1, 1, 3) * ndc_y[:, :, None])
    denom = dirs @ nrm
    plane = float((layer.position - cam.position) @ nrm)
    t = np.full(denom.shape, 1e9, np.float64)
    ok = np.abs(denom) > 1e-6
    t[ok] = plane / denom[ok]
    z = t * (dirs @ fwd)
    zbuf_roi = zbuf[miny:maxy + 1, minx:maxx + 1]
    key_roi = keybuf[miny:maxy + 1, minx:maxx + 1]
    nearer = z < zbuf_roi - 1e-4
    tie = np.abs(z - zbuf_roi) <= 1e-4
    vis = mask & ok & (z > 0.05) & (nearer | (tie & (key < key_roi)))
    if not vis.any():
        return
    # Shade at the plane centre. Per-pixel shadows still run when a light asks for them.
    shade_c = _shade(layer.position, nrm, lights, None)
    shade = np.broadcast_to(shade_c.reshape(1, 1, 3), warped.shape[:2] + (3,)).astype(np.float64)
    if lights and shadow_fn is not None and any(L.shadow for L in lights):
        pts = cam.position.reshape(1, 1, 3) + dirs * t[:, :, None]
        shade = np.zeros(warped.shape[:2] + (3,), np.float64)
        for L in lights:
            col = L.color * L.intensity
            if L.kind == "ambient":
                shade += col
                continue
            to_l = L.position.reshape(1, 1, 3) - pts
            dist = np.sqrt((to_l * to_l).sum(axis=2))
            ldir = to_l / np.maximum(dist, 1e-6)[:, :, None]
            ndot = np.clip(ldir @ nrm, 0.0, 1.0)
            atten = 1.0 / (1.0 + 0.15 * dist * dist)
            sh = np.ones(dist.shape, np.float64)
            if L.shadow:
                ys, xs = np.where(vis)
                sh[ys, xs] = shadow_fn(pts[ys, xs], L)
            shade += col.reshape(1, 1, 3) * (ndot * atten * sh)[:, :, None]
        shade = np.clip(shade, 0.0, 4.0)
    src_a = warped[:, :, 3] * layer.opacity
    src_rgb = warped[:, :, :3] * shade
    roi = color[miny:maxy + 1, minx:maxx + 1]
    dst_a = roi[:, :, 3]
    out_a = src_a + dst_a * (1.0 - src_a)
    out_rgb = src_rgb * src_a[:, :, None] + roi[:, :, :3] * (1.0 - src_a)[:, :, None]
    roi[vis, :3] = out_rgb[vis]
    roi[vis, 3] = out_a[vis]
    zbuf_roi[vis] = z[vis].astype(np.float32)
    key_roi[vis] = key
    cover[miny:maxy + 1, minx:maxx + 1][vis] = 1


def _cam_xyz(pts, cam):
    right, up, fwd = cam.axes()
    rel = pts - cam.position
    return np.stack([rel @ right, rel @ up, rel @ fwd], axis=1)


def _clip_near_poly(pts, near=0.05):
    if pts is None or len(pts) == 0:
        return np.zeros((0, 3), np.float64)
    out = []
    n = len(pts)
    for i in range(n):
        a = pts[i]
        b = pts[(i + 1) % n]
        ain = a[2] >= near
        bin_ = b[2] >= near
        if ain and bin_:
            out.append(b)
        elif ain and not bin_:
            t = (near - a[2]) / (b[2] - a[2] + 1e-15)
            out.append(a + t * (b - a))
        elif (not ain) and bin_:
            t = (near - a[2]) / (b[2] - a[2] + 1e-15)
            out.append(a + t * (b - a))
            out.append(b)
    if not out:
        return np.zeros((0, 3), np.float64)
    return np.asarray(out, np.float64)


def _project_cam(pts, cam):
    fpx = (cam.focal / cam.film) * cam.width
    z = np.maximum(pts[:, 2], 1e-4)
    u = cam.width * 0.5 + fpx * (pts[:, 0] / z)
    v = cam.height * 0.5 - fpx * (pts[:, 1] / z)
    return np.stack([u, v], axis=1)


def _make_shadow_fn(layers, cam):
    # Soft shadow: a point is shadowed if a ray toward the light hits another plane.
    planes = []
    for ly in layers:
        if not getattr(ly, "valid", True):
            continue
        planes.append((ly.corners(), ly.normal(), ly))

    def shadow_fn(pts, light):
        n = pts.shape[0]
        sh = np.ones(n, np.float64)
        # Sample a few jittered light positions for softness.
        offsets = [(0, 0, 0)]
        if light.softness > 0:
            s = light.softness
            offsets = [(0, 0, 0), (s, 0, 0), (-s, 0, 0), (0, s, 0), (0, -s, 0)]
        acc = np.zeros(n, np.float64)
        for ox, oy, oz in offsets:
            lpos = light.position + np.array([ox, oy, oz])
            blocked = np.zeros(n, bool)
            for corners, normal, ly in planes:
                direction = lpos - pts
                dist = np.linalg.norm(direction, axis=1)
                direction = direction / np.maximum(dist, 1e-6)[:, None]
                denom = direction @ normal
                ok = np.abs(denom) > 1e-5
                t = np.zeros(n)
                t[ok] = ((corners[0] - pts[ok]) @ normal) / denom[ok]
                hit = ok & (t > 1e-3) & (t < dist - 1e-3)
                if not hit.any():
                    continue
                p = pts[hit] + direction[hit] * t[hit, None]
                # Barycentric in plane using two edges of the quad.
                e1 = corners[1] - corners[0]
                e2 = corners[3] - corners[0]
                rel = p - corners[0]
                a = (rel @ e1) / max(np.dot(e1, e1), 1e-9)
                b = (rel @ e2) / max(np.dot(e2, e2), 1e-9)
                inside = (a >= -0.02) & (a <= 1.02) & (b >= -0.02) & (b <= 1.02)
                idx = np.where(hit)[0]
                blocked[idx[inside]] = True
            acc += (~blocked).astype(np.float64)
        return acc / float(len(offsets))

    return shadow_fn


def _dof(color, depth, cam):
    if cam.aperture <= 1e-6:
        return color
    # Circle of confusion from depth vs focus.
    z = depth.copy()
    z[z > 1e8] = cam.focus
    coc = np.clip(np.abs(z - cam.focus) / max(cam.focus, 1e-3) * cam.aperture * 18.0, 0.0, 8.0)
    out = color.copy()
    # A few blur levels, pick by coc.
    levels = [color]
    cur = color
    for _ in range(3):
        cur = cv2.GaussianBlur(cur, (0, 0), 1.4)
        levels.append(cur)
    for i, img in enumerate(levels):
        lo = i - 0.5
        hi = i + 0.5
        m = (coc >= lo * 2.0) & (coc < hi * 2.0 + 0.01)
        if i == len(levels) - 1:
            m = coc >= lo * 2.0
        out[m] = img[m]
    return out


def render(layers, camera, lights=None, aa=1):
    """Render layers to float32 HxWx4 straight RGBA, 0..1."""
    aa = max(1, int(aa))
    W = max(1, camera.width * aa)
    H = max(1, camera.height * aa)
    # Temporary camera with scaled film size in pixels.
    cam = Camera(position=camera.position, poi=camera.poi, rotation=camera.rotation,
                 focal=camera.focal, width=W, height=H, mode=camera.mode,
                 focus=camera.focus, aperture=camera.aperture, film=camera.film)
    color = np.zeros((H, W, 4), np.float32)
    zbuf = np.full((H, W), 1e9, np.float32)
    keybuf = np.full((H, W), 10**9, np.int32)
    cover = np.zeros((H, W), np.uint8)
    lights = lights or []
    shadow_fn = _make_shadow_fn(layers, cam) if any(getattr(L, "shadow", False) for L in lights) else None
    # Draw far to near so alpha composite is stable; zbuf still keeps the nearest hit.
    order = sorted(range(len(layers)), key=lambda i: (
        -float(np.linalg.norm(layers[i].position - cam.position)) if getattr(layers[i], "valid", True) else 0.0,
        i,
    ))
    for i in order:
        ly = layers[i]
        key = int(abs(ly.position[0] * 73856093 + ly.position[1] * 19349663 + ly.position[2] * 83492791
                      + ly.rotation[0] * 1009 + ly.rotation[1] * 9176 + ly.rotation[2] * 433
                      + ly.size[0] * 31 + ly.size[1] * 17)) % 1000000007
        _raster_layer(ly, cam, lights, shadow_fn, W, H, zbuf, color, cover, keybuf, key)
    color = _dof(color, zbuf, cam)
    if aa > 1:
        color = cv2.resize(color, (camera.width, camera.height), interpolation=cv2.INTER_AREA)
    np.clip(color, 0.0, 1.0, out=color)
    return color.astype(np.float32, copy=False)


def preset_camera(name, base, t=0.0, radius=None):
    t = float(t)
    pos = np.array(base.position, np.float64)
    poi = np.array(base.poi, np.float64)
    r = float(radius) if radius is not None else float(np.linalg.norm(pos - poi))
    if name == "orbit":
        ang = t * 2.0 * math.pi
        p = poi + np.array([math.sin(ang) * r, 0.0, -math.cos(ang) * r])
        return Camera(position=p, poi=poi, focal=base.focal, width=base.width, height=base.height,
                      mode="two", focus=base.focus, aperture=base.aperture, film=base.film)
    if name == "push":
        p = pos + (poi - pos) * (0.35 * t)
        return Camera(position=p, poi=poi, focal=base.focal, width=base.width, height=base.height,
                      mode="two", focus=float(np.linalg.norm(poi - p)), aperture=base.aperture, film=base.film)
    if name == "parallax":
        # Lateral move that keeps the look direction, so near layers slide more than far ones.
        delta = np.array([0.4 * math.sin(t * 2 * math.pi), 0.1 * math.cos(t * 2 * math.pi), 0.0])
        p = pos + delta
        return Camera(position=p, poi=poi + delta, focal=base.focal, width=base.width, height=base.height,
                      mode="two", focus=base.focus, aperture=base.aperture, film=base.film)
    return base


def parallax_layers(picture, depth, slices=6):
    """Cut a flat picture into depth slices for a parallax camera move."""
    pic = np.asarray(picture)
    if pic.dtype == np.uint8:
        pic = pic.astype(np.float32) / 255.0
    if pic.shape[2] == 3:
        pic = np.concatenate([pic, np.ones(pic.shape[:2] + (1,), np.float32)], axis=2)
    d = np.asarray(depth, np.float32)
    if d.max() > 1.5:
        d = d / 255.0
    slices = max(2, int(slices))
    layers = []
    h, w = d.shape
    for i in range(slices):
        lo = i / slices
        hi = (i + 1) / slices
        mask = (d >= lo) & (d < hi if i + 1 < slices else d <= hi + 1e-6)
        tex = pic.copy()
        tex[:, :, 3] *= mask.astype(np.float32)
        z = 1.5 * (1.0 - 0.5 * (lo + hi))
        layers.append(Layer(tex, position=(0, 0, z), size=(w / 40.0, h / 40.0)))
    return layers
