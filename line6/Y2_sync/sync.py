"""Align 2-6 recordings of the same moment. Numpy only. Inputs are never changed."""

from __future__ import annotations

import math

import numpy as np

PARAM_LIMITS = {
    "min_corr": (0.08, 0.02, 0.95),
    "min_peak_ratio": (1.80, 1.05, 4.0),
    "min_prominence": (12.0, 4.0, 40.0),
    "max_offset_frac": (0.45, 0.10, 0.80),
    "drift_win_s": (0.45, 0.20, 1.20),
    "drift_hop_s": (0.22, 0.10, 0.60),
    "max_drift_ppm": (220.0, 50.0, 400.0),
    "gap_corr": (0.18, 0.05, 0.50),
    "gap_min_ms": (25.0, 10.0, 80.0),
    "work_sr": (16000.0, 8000.0, 48000.0),
}

ALLOWED_SR = (16000, 48000)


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
    out["work_sr"] = int(round(out["work_sr"]))
    return out


def _as_mono(audio):
    x = np.array(audio, dtype=np.float64, copy=True)
    if x.ndim == 2:
        x = x[:, 0]
    elif x.ndim != 1:
        x = x.reshape(-1)
    bad = ~np.isfinite(x)
    if np.any(bad):
        x[bad] = 0.0
    return x


def _resample_linear(x, sr_in, sr_out):
    if sr_in == sr_out or x.size == 0:
        return x.copy()
    n_out = int(round(x.size * float(sr_out) / float(sr_in)))
    if n_out <= 1:
        return x[:1].copy()
    t = np.linspace(0.0, x.size - 1, n_out)
    i0 = np.floor(t).astype(np.int64)
    i1 = np.minimum(i0 + 1, x.size - 1)
    f = t - i0
    return x[i0] * (1.0 - f) + x[i1] * f


def _prep(x, sr, work_sr):
    y = _resample_linear(x, sr, work_sr)
    # Light pre-emphasis helps consonants line up across mics.
    if y.size >= 2:
        y = np.concatenate([[y[0]], y[1:] - 0.95 * y[:-1]])
    y = y - np.mean(y)
    rms = float(np.sqrt(np.mean(y * y))) if y.size else 0.0
    if rms > 1e-9:
        y = y / rms
    return y


def _next_pow2(n):
    p = 1
    while p < n:
        p *= 2
    return p


def gcc_phat(a, b):
    """Return lag of b relative to a, peak value, and the correlation curve.

    Positive lag means b is delayed versus a (b starts later).
    """
    n = a.size + b.size
    nfft = _next_pow2(max(16, n))
    fa = np.fft.rfft(a, n=nfft)
    fb = np.fft.rfft(b, n=nfft)
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-12
    cc = np.fft.irfft(r, n=nfft)
    # Lags from -(b.size-1) to a.size-1, packed like numpy correlate.
    cc = np.concatenate([cc[-(b.size - 1) :], cc[: a.size]]) if b.size > 1 else cc[: a.size]
    # Index 0 corresponds to lag = -(b.size-1)
    peak_i = int(np.argmax(cc))
    peak = float(cc[peak_i])
    lag = peak_i - (b.size - 1)
    # Second peak outside a 2 ms guard.
    guard = 8
    masked = cc.copy()
    lo = max(0, peak_i - guard)
    hi = min(cc.size, peak_i + guard + 1)
    masked[lo:hi] = -1e9
    second = float(np.max(masked)) if masked.size else 0.0
    # Parabolic refine.
    if 0 < peak_i < cc.size - 1:
        ym1 = float(cc[peak_i - 1])
        y0 = float(cc[peak_i])
        yp1 = float(cc[peak_i + 1])
        den = ym1 - 2.0 * y0 + yp1
        if abs(den) > 1e-12:
            delta = 0.5 * (ym1 - yp1) / den
            if abs(delta) < 1.0:
                lag = lag + delta
    return float(lag), peak, second, cc


def _window_lags(a, b, work_sr, win_s, hop_s, global_lag):
    win = max(64, int(win_s * work_sr))
    hop = max(32, int(hop_s * work_sr))
    curve = []
    # Drift of 200 ppm moves the lag by 0.2 ms per second. Search a small band.
    max_dev = int(0.008 * work_sr)
    t = 0
    while t + win <= a.size:
        a0 = t
        b_center = int(round(t + global_lag))
        b0 = b_center - max_dev
        b1 = b_center + win + max_dev
        if b0 < 0 or b1 > b.size:
            t += hop
            continue
        aa = a[a0 : a0 + win]
        bb = b[b0:b1]
        lag, peak, second, cc = gcc_phat(aa, bb)
        lag = -lag
        med = float(np.median(cc))
        mad = float(np.median(np.abs(cc - med))) + 1e-12
        prominence = (peak - med) / (1.4826 * mad)
        # lag is relative to the slice bb, whose start is max_dev before the expected place.
        local = lag - max_dev
        if prominence >= 8.0 and abs(local) <= max_dev:
            curve.append(
                {
                    "t": (a0 + 0.5 * win) / float(work_sr),
                    "offset_s": (global_lag + local) / float(work_sr),
                    "corr": float(peak),
                    "prominence": float(prominence),
                }
            )
        t += hop
    return curve


def _fit_drift(curve):
    good = [p for p in curve if p.get("prominence", 0.0) >= 10.0]
    if len(good) < 3:
        good = curve
    if len(good) < 2:
        return 0.0, 0.0
    ts = np.array([p["t"] for p in good], dtype=np.float64)
    ys = np.array([p["offset_s"] for p in good], dtype=np.float64)
    t0 = float(np.mean(ts))
    y0 = float(np.mean(ys))
    den = float(np.dot(ts - t0, ts - t0)) + 1e-18
    slope = float(np.dot(ts - t0, ys - y0) / den)
    # slope is seconds of offset per second of time = ppm / 1e6
    ppm = slope * 1.0e6
    return ppm, slope


def _find_gaps(a, b, lag, work_sr, params):
    win = max(16, int(0.020 * work_sr))
    hop = max(8, int(0.010 * work_sr))
    min_frames = max(2, int(params["gap_min_ms"] / 10.0))
    flags = []
    times = []
    t = 0
    lag_i = int(round(lag))
    while t + win <= a.size:
        b0 = t + lag_i
        if b0 < 0 or b0 + win > b.size:
            t += hop
            continue
        aa = a[t : t + win]
        bb = b[b0 : b0 + win]
        na = float(np.sqrt(np.dot(aa, aa)))
        nb = float(np.sqrt(np.dot(bb, bb)))
        if na < 1e-6 or nb < 1e-6:
            c = 0.0
        else:
            c = float(np.dot(aa, bb) / (na * nb))
        flags.append(c < params["gap_corr"])
        times.append(t / float(work_sr))
        t += hop
    gaps = []
    i = 0
    while i < len(flags):
        if not flags[i]:
            i += 1
            continue
        j = i
        while j < len(flags) and flags[j]:
            j += 1
        if j - i >= min_frames:
            gaps.append({"a": times[i], "b": times[j - 1] + win / float(work_sr)})
        i = j
    return gaps


def _pair(ref, other, work_sr, params):
    if ref.size < 32 or other.size < 32:
        return {
            "lag": 0.0,
            "offset_s": 0.0,
            "peak": 0.0,
            "second": 0.0,
            "belongs": False,
            "confidence": 0.0,
            "ppm": 0.0,
            "curve": [],
            "gaps": [],
            "why": "take shorter than 32 analysis samples",
        }
    lag, peak, second, cc = gcc_phat(ref, other)
    med = float(np.median(cc))
    mad = float(np.median(np.abs(cc - med))) + 1e-12
    prominence = (peak - med) / (1.4826 * mad)
    # gcc_phat: positive lag means `other` is delayed vs ref? 
    # fa * conj(fb): peak lag is shift of a relative to b.
    # We defined positive lag as b delayed versus a, so invert.
    lag = -lag
    max_off = params["max_offset_frac"] * min(ref.size, other.size)
    ratio = peak / (abs(second) + 1e-9)
    conf = max(
        0.0,
        min(
            1.0,
            0.35 * min(peak / 0.25, 1.0)
            + 0.35 * min(ratio / 4.0, 1.0)
            + 0.30 * min(prominence / 30.0, 1.0),
        ),
    )
    belongs = (
        peak >= params["min_corr"]
        and ratio >= params["min_peak_ratio"]
        and prominence >= params["min_prominence"]
        and abs(lag) <= max_off
    )
    why = "gcc-phat peak %.3f, second %.3f, prominence %.1f, lag %.2f ms" % (
        peak,
        second,
        prominence,
        1000.0 * lag / work_sr,
    )
    curve = []
    ppm = 0.0
    gaps = []
    if belongs:
        curve = _window_lags(ref, other, work_sr, params["drift_win_s"], params["drift_hop_s"], lag)
        ppm, _slope = _fit_drift(curve)
        if abs(ppm) > params["max_drift_ppm"]:
            belongs = False
            why += "; drift %.1f ppm above limit" % ppm
            conf *= 0.5
        gaps = _find_gaps(ref, other, lag, work_sr, params)
    else:
        why += "; peak too weak or offset too large"
    return {
        "lag": lag,
        "offset_s": lag / float(work_sr),
        "peak": peak,
        "second": second,
        "belongs": belongs,
        "confidence": conf if belongs else min(conf, 0.40),
        "ppm": ppm,
        "curve": curve,
        "gaps": gaps,
        "why": why,
    }


def sync(takes, sr, words=None, lines=None, params=None):
    """Align takes to take 0. `takes` is a list of mono arrays."""
    if sr not in ALLOWED_SR:
        raise ValueError("sample rate must be 16000 or 48000")
    if takes is None or len(takes) < 1:
        raise ValueError("need at least one take")
    if len(takes) > 6:
        raise ValueError("at most 6 takes")
    params = clamp_params(params)
    work_sr = 16000 if sr == 48000 else sr
    raw = [_as_mono(t) for t in takes]
    prepped = [_prep(x, sr, work_sr) for x in raw]

    n = len(prepped)
    offsets = [0.0] * n
    drift_ppm = [0.0] * n
    curves = [[] for _ in range(n)]
    gaps = [[] for _ in range(n)]
    pair_info = []
    belongs = True
    confs = [1.0]
    proposals = []

    if n == 1:
        return {
            "belongs": True,
            "confidence": 1.0,
            "reference": 0,
            "offsets_s": [0.0],
            "drift_ppm": [0.0],
            "drift_curve": [[]],
            "gaps": [[]],
            "proposals": [],
            "why": "single take is its own reference",
            "params": params,
            "sr": sr,
            "work_sr": work_sr,
        }

    for i in range(1, n):
        info = _pair(prepped[0], prepped[i], work_sr, params)
        pair_info.append(info)
        offsets[i] = float(info["offset_s"])
        drift_ppm[i] = float(info["ppm"])
        curves[i] = info["curve"]
        gaps[i] = info["gaps"]
        confs.append(float(info["confidence"]))
        if not info["belongs"]:
            belongs = False
        proposals.append(
            {
                "kind": "align" if info["belongs"] else "reject",
                "a": 0.0,
                "b": float(raw[i].size) / float(sr),
                "score": float(info["confidence"]),
                "why": "take %d: %s" % (i, info["why"]),
            }
        )
        if info["gaps"]:
            proposals.append(
                {
                    "kind": "gap",
                    "a": float(info["gaps"][0]["a"]),
                    "b": float(info["gaps"][-1]["b"]),
                    "score": 0.70,
                    "why": "take %d has %d low-correlation gap(s)" % (i, len(info["gaps"])),
                }
            )

    confidence = float(min(confs[1:])) if n > 1 else 1.0
    if belongs:
        why = "all takes lock to take 0 within the correlation and drift limits"
    else:
        why = "at least one take does not belong with take 0"
    _ = words
    _ = lines
    return {
        "belongs": bool(belongs),
        "confidence": confidence,
        "reference": 0,
        "offsets_s": offsets,
        "drift_ppm": drift_ppm,
        "drift_curve": curves,
        "gaps": gaps,
        "proposals": proposals,
        "why": why,
        "params": params,
        "sr": sr,
        "work_sr": work_sr,
        "pairs": pair_info,
    }
