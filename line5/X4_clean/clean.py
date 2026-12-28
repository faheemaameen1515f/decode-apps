"""Picture clean tools: denoise, flicker, banding, deblock, sharpen, dust."""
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


def _from_f32(img, like):
    like = np.asarray(like)
    img = np.clip(img, 0.0, 1.0)
    if like.dtype == np.uint8:
        out = cv2.convertScaleAbs(img, alpha=255.0)
        if like.ndim == 2:
            return cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
        if like.ndim == 3 and like.shape[2] == 4:
            a = like[:, :, 3:]
            return np.concatenate([out, a], axis=2)
        return out
    if like.ndim == 2:
        return img[:, :, 0]
    if like.ndim == 3 and like.shape[2] == 4:
        return np.concatenate([img, like[:, :, 3:]], axis=2)
    return img.astype(np.float32)


def _flow(a, b):
    ga = cv2.cvtColor((np.clip(a, 0, 1) * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    gb = cv2.cvtColor((np.clip(b, 0, 1) * 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    h, w = ga.shape
    sa = cv2.resize(ga, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    sb = cv2.resize(gb, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    flow = cv2.calcOpticalFlowFarneback(sa, sb, None, 0.5, 3, 13, 3, 5, 1.1, 0)
    flow = cv2.resize(flow, (w, h), interpolation=cv2.INTER_LINEAR)
    flow *= 2.0
    return flow


def _warp(img, flow):
    h, w = img.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(img, gx - flow[:, :, 0], gy - flow[:, :, 1],
                     interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def _denoise_with_flow(curr, prev, nxt, flow_prev, flow_nxt, strength=0.65):
    acc = curr.copy()
    wsum = 1.0
    if prev is not None and flow_prev is not None:
        wp = _warp(prev, flow_prev)
        diff = np.max(np.abs(wp - curr), axis=2)
        w = (np.clip(1.0 - diff / 0.12, 0.0, 1.0) * strength)[:, :, None]
        acc = acc + wp * w
        wsum = wsum + w
    if nxt is not None and flow_nxt is not None:
        wn = _warp(nxt, flow_nxt)
        diff = np.max(np.abs(wn - curr), axis=2)
        w = (np.clip(1.0 - diff / 0.12, 0.0, 1.0) * strength)[:, :, None]
        acc = acc + wn * w
        wsum = wsum + w
    return acc / wsum


def denoise_temporal(curr, prev=None, nxt=None, strength=0.65):
    """Motion-compensated average of neighbouring frames."""
    acc = curr.copy()
    wsum = 1.0
    if prev is not None:
        wp = _warp(prev, _flow(curr, prev))
        diff = np.max(np.abs(wp - curr), axis=2)
        w = (np.clip(1.0 - diff / 0.12, 0.0, 1.0) * strength)[:, :, None]
        acc = acc + wp * w
        wsum = wsum + w
    if nxt is not None:
        wn = _warp(nxt, _flow(curr, nxt))
        diff = np.max(np.abs(wn - curr), axis=2)
        w = (np.clip(1.0 - diff / 0.12, 0.0, 1.0) * strength)[:, :, None]
        acc = acc + wn * w
        wsum = wsum + w
    out = acc / wsum
    if prev is None and nxt is None:
        spat = cv2.bilateralFilter((np.clip(out, 0, 1) * 255).astype(np.uint8), 5, 18, 5)
        spat = spat.astype(np.float32) / 255.0
        return 0.75 * out + 0.25 * spat
    return out


def remove_flicker(frames):
    """Match each frame's mean and spread to a temporal median curve."""
    n = len(frames)
    if n == 0:
        return []
    means = np.array([f.reshape(-1, 3).mean(axis=0) for f in frames], np.float32)
    # Temporal median of means, window 5.
    target = means.copy()
    for i in range(n):
        a = max(0, i - 2)
        b = min(n, i + 3)
        target[i] = np.median(means[a:b], axis=0)
    out = []
    for i, f in enumerate(frames):
        scale = target[i] / np.maximum(means[i], 1e-4)
        g = np.clip(f * scale.reshape(1, 1, 3), 0.0, 1.0)
        out.append(g)
    return out


def _banding_f32(img, strength=1.0):
    blur = cv2.bilateralFilter((np.clip(img, 0, 1) * 255).astype(np.uint8), 5, 12, 5).astype(np.float32) / 255.0
    img = (1.0 - 0.55 * strength) * img + (0.55 * strength) * blur
    bayer = np.array([
        [0, 8, 2, 10],
        [12, 4, 14, 6],
        [3, 11, 1, 9],
        [15, 7, 13, 5],
    ], np.float32)
    h, w = img.shape[:2]
    tile = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w]
    dither = ((tile / 16.0) - 0.5) * (strength / 255.0) * 2.0
    return np.clip(img + dither[:, :, None], 0.0, 1.0)


def remove_banding(frame, strength=1.0):
    """Smooth posterised steps and add ordered dither."""
    like = np.asarray(frame)
    return _from_f32(_banding_f32(_as_f32(frame), strength), like)


def _deblock_f32(img, strength=0.7):
    h, w = img.shape[:2]
    out = img.copy()
    xs = np.arange(8, w, 8)
    if xs.size:
        left = img[:, xs - 1]
        right = img[:, xs]
        seam = np.mean(np.abs(left - right), axis=2) < 0.12
        mix = 0.5 * (left + right)
        a = 0.5 * strength
        new_l = (1 - a) * left + a * mix
        new_r = (1 - a) * right + a * mix
        for i, x in enumerate(xs):
            m = seam[:, i]
            out[m, x - 1] = new_l[m, i]
            out[m, x] = new_r[m, i]
    img = out
    out = img.copy()
    ys = np.arange(8, h, 8)
    if ys.size:
        up = img[ys - 1, :]
        dn = img[ys, :]
        seam = np.mean(np.abs(up - dn), axis=2) < 0.12
        mix = 0.5 * (up + dn)
        a = 0.5 * strength
        new_u = (1 - a) * up + a * mix
        new_d = (1 - a) * dn + a * mix
        for i, y in enumerate(ys):
            m = seam[i]
            out[y - 1, m] = new_u[i, m]
            out[y, m] = new_d[i, m]
    return out


def deblock(frame, strength=0.7):
    """Soften 8x8 block seams without wiping real edges."""
    like = np.asarray(frame)
    return _from_f32(_deblock_f32(_as_f32(frame), strength), like)


def _sharpen_f32(frame, amount=0.6):
    blur = cv2.GaussianBlur(frame, (0, 0), 1.1)
    sharp = frame + amount * (frame - blur)
    k = np.ones((3, 3), np.uint8)
    mn = cv2.erode(frame, k)
    mx = cv2.dilate(frame, k)
    return np.clip(np.minimum(np.maximum(sharp, mn), mx), 0.0, 1.0)


def sharpen(frame, amount=0.6):
    """Unsharp mask that clamps overshoot so edges do not halo."""
    like = np.asarray(frame)
    return _from_f32(_sharpen_f32(_as_f32(frame), amount), like)


def _dust_f32(img, thresh=0.18):
    src = np.clip(img, 0, 1)
    med = cv2.medianBlur((src * 255).astype(np.uint8), 3).astype(np.float32) / 255.0
    out = src.copy()
    speck = np.max(np.abs(src - med), axis=2) > thresh
    out[speck] = med[speck]
    gray = out[:, :, 1]
    if out.shape[1] >= 3:
        side = 0.5 * (gray[:, :-2] + gray[:, 2:])
        hit = (np.abs(gray[:, 1:-1] - side) > thresh) & (np.abs(gray[:, :-2] - gray[:, 2:]) < thresh)
        if hit.any():
            repl = 0.5 * (out[:, :-2] + out[:, 2:])
            sl = out[:, 1:-1]
            sl[hit] = repl[hit]
            out[:, 1:-1] = sl
    if out.shape[0] >= 3:
        gray = out[:, :, 1]
        side = 0.5 * (gray[:-2, :] + gray[2:, :])
        hit = (np.abs(gray[1:-1, :] - side) > thresh) & (np.abs(gray[:-2, :] - gray[2:, :]) < thresh)
        if hit.any():
            repl = 0.5 * (out[:-2, :] + out[2:, :])
            sl = out[1:-1, :]
            sl[hit] = repl[hit]
            out[1:-1, :] = sl
    return out


def remove_dust(frame, thresh=0.18):
    """Replace thin outliers that disagree with both neighbours."""
    like = np.asarray(frame)
    return _from_f32(_dust_f32(_as_f32(frame), thresh), like)


def clean_frame(frame, prev=None, nxt=None, denoise=True, flicker=False, banding=True,
                deblock_on=True, sharpen_on=True, dust=True):
    like = np.asarray(frame)
    img = _as_f32(frame)
    p = None if prev is None else _as_f32(prev)
    n = None if nxt is None else _as_f32(nxt)
    if dust:
        img = _dust_f32(img)
    if denoise:
        img = denoise_temporal(img, p, n)
    if banding:
        img = _banding_f32(img)
    if deblock_on:
        img = _deblock_f32(img)
    if sharpen_on:
        img = _sharpen_f32(img)
    return _from_f32(img, like)


def clean_sequence(frames, denoise=True, flicker=True, banding=True,
                   deblock_on=True, sharpen_on=True, dust=True):
    likes = [np.asarray(f) for f in frames]
    f32 = [_as_f32(f) for f in frames]
    if flicker and f32:
        f32 = remove_flicker(f32)
    out = []
    n = len(f32)
    flows_fwd = [None] * n  # flow from i to i+1
    if denoise and n > 1:
        for i in range(n - 1):
            flows_fwd[i] = _flow(f32[i], f32[i + 1])
    for i in range(n):
        prev = f32[i - 1] if i > 0 else None
        nxt = f32[i + 1] if i + 1 < n else None
        img = f32[i]
        if dust:
            img = _dust_f32(img)
        if denoise:
            img = _denoise_with_flow(img, prev, nxt,
                                     None if i == 0 else -flows_fwd[i - 1],
                                     None if i + 1 >= n else flows_fwd[i])
        # Remaining tools accept float and return the same dtype as `like`.
        if banding:
            img = _banding_f32(img)
        if deblock_on:
            img = _deblock_f32(img)
        if sharpen_on:
            img = _sharpen_f32(img)
        out.append(_from_f32(img, likes[i]))
    return out
