"""Offline voice repair for one speaker. Numpy only. Inputs are never changed."""

from __future__ import annotations

import math

import numpy as np

# Every number is a parameter with a limit: default, min, max.
PARAM_LIMITS = {
    "click_k": (8.0, 3.0, 20.0),
    "click_max_ms": (2.2, 0.3, 6.0),
    "plosive_hz": (180.0, 80.0, 280.0),
    "plosive_db": (10.0, 3.0, 16.0),
    "sibilance_hz": (5000.0, 3500.0, 9000.0),
    "sibilance_ratio": (1.8, 1.2, 6.0),
    "sibilance_db": (8.0, 2.0, 12.0),
    "hum_q": (28.0, 8.0, 60.0),
    "hum_harmonics": (8.0, 2.0, 12.0),
    "hum_min_harmonics": (3.0, 2.0, 6.0),
    "clip_level": (0.985, 0.90, 0.999),
    "clip_min_run": (3.0, 2.0, 12.0),
    "echo_min_ms": (18.0, 10.0, 30.0),
    "echo_max_ms": (70.0, 30.0, 120.0),
    "echo_gain_max": (0.55, 0.15, 0.75),
    "noise_reduce_db": (12.0, 0.0, 18.0),
    "noise_floor_db": (10.0, 3.0, 16.0),
    "pause_rms": (0.012, 0.002, 0.05),
    "max_damage": (0.28, 0.05, 0.50),
    "score_cut": (0.50, 0.30, 0.80),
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
    out["hum_harmonics"] = int(round(out["hum_harmonics"]))
    out["hum_min_harmonics"] = int(round(out["hum_min_harmonics"]))
    out["clip_min_run"] = int(round(out["clip_min_run"]))
    return out


def _as_mono(audio):
    if audio is None:
        return np.zeros(0, dtype=np.float64), False
    x = np.array(audio, dtype=np.float64, copy=True)
    stereo = False
    if x.ndim == 2:
        stereo = True
        x = x[:, 0]
    elif x.ndim != 1:
        x = x.reshape(-1)
    return x, stereo


def _finite_copy(x):
    y = np.array(x, dtype=np.float64, copy=True)
    bad = ~np.isfinite(y)
    n_bad = int(np.count_nonzero(bad))
    if n_bad:
        y[bad] = 0.0
    return y, n_bad


def _rms(x):
    if x.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(x * x)))


def _hann(n):
    if n <= 1:
        return np.ones(max(n, 0), dtype=np.float64)
    i = np.arange(n, dtype=np.float64)
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * i / (n - 1))


def _stft_params(sr):
    n_fft = 1024 if sr >= 32000 else 512
    hop = n_fft // 4
    return n_fft, hop


def stft(x, n_fft, hop, pad_edges=True):
    """STFT of x. pad_edges adds n_fft zeros on both sides so every real sample is covered."""
    window = _hann(n_fft)
    pad = n_fft if pad_edges else 0
    if x.size == 0:
        return np.zeros((0, n_fft // 2 + 1), dtype=np.complex128), window
    xp = np.zeros(x.size + 2 * pad, dtype=np.float64)
    xp[pad : pad + x.size] = x
    n_frames = 1 + max(0, (xp.size - n_fft) // hop)
    need = (n_frames - 1) * hop + n_fft
    if need > xp.size:
        xp = np.pad(xp, (0, need - xp.size))
    frames = np.lib.stride_tricks.sliding_window_view(xp, n_fft)[::hop][:n_frames]
    spec = np.fft.rfft(frames * window, axis=1)
    return spec, window


def istft(spec, window, hop, n_out):
    n_fft = int(window.size)
    pad = n_fft
    n_pad = n_out + 2 * pad
    n_frames = spec.shape[0]
    acc = np.zeros(n_pad + n_fft, dtype=np.float64)
    wsum = np.zeros(n_pad + n_fft, dtype=np.float64)
    frames = np.fft.irfft(spec, n=n_fft, axis=1)
    ww = window * window
    for i in range(n_frames):
        a = i * hop
        acc[a : a + n_fft] += frames[i] * window
        wsum[a : a + n_fft] += ww
    nz = wsum > 1e-8
    acc[nz] /= wsum[nz]
    return acc[pad : pad + n_out]


def _frame_time(i, hop, sr, n_fft):
    # stft pads n_fft zeros on the left, so frame i starts at i*hop - n_fft.
    return (i * hop - n_fft) / float(sr)


def find_pauses(x, sr, params):
    win = max(16, int(0.020 * sr))
    hop = max(8, int(0.010 * sr))
    if x.size == 0:
        return [], np.zeros(0), win, hop
    if x.size < win:
        rms = np.array([_rms(x)], dtype=np.float64)
    else:
        n = 1 + (x.size - win) // hop
        idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
        frames = x[idx]
        rms = np.sqrt(np.mean(frames * frames, axis=1))
    speech_ref = float(np.percentile(rms, 85))
    quiet_ref = float(np.percentile(rms, 15))
    # Relative gate: pauses are the quiet cluster, even when hum or hiss sits in them.
    if speech_ref > 1e-6 and quiet_ref < 0.88 * speech_ref:
        gate = 0.50 * (quiet_ref + speech_ref)
        gate = max(gate, params["pause_rms"] * 0.5)
    else:
        gate = max(params["pause_rms"], 0.18 * speech_ref)
    flags = rms < gate
    spans = []
    i = 0
    min_frames = 8
    while i < flags.size:
        if not flags[i]:
            i += 1
            continue
        j = i
        while j < flags.size and flags[j]:
            j += 1
        if j - i >= min_frames:
            a = i * hop
            b = min(x.size, (j - 1) * hop + win)
            spans.append((int(a), int(b)))
        i = j
    return spans, rms, win, hop


def _median_spectrum_from_spans(x, sr, spans, n_fft, hop):
    specs = []
    window = _hann(n_fft)
    for a, b in spans:
        sl = x[a:b]
        if sl.size < 16:
            continue
        if sl.size < n_fft:
            pad = np.zeros(n_fft, dtype=np.float64)
            pad[: sl.size] = sl
            specs.append(np.abs(np.fft.rfft(pad * window)))
        else:
            spec, _ = stft(sl, n_fft, hop, pad_edges=False)
            mag = np.abs(spec)
            # 60th percentile: a pause that is half digital silence must not
            # pull the print to zero.
            specs.append(np.percentile(mag, 60, axis=0))
    if not specs:
        return None
    return np.median(np.stack(specs, axis=0), axis=0)


def _biquad_notch(f, sr, q):
    w0 = 2.0 * math.pi * f / sr
    alpha = math.sin(w0) / (2.0 * q)
    b0 = 1.0
    b1 = -2.0 * math.cos(w0)
    b2 = 1.0
    a0 = 1.0 + alpha
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha
    return (b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)


def _apply_biquad(x, coef):
    b0, b1, b2, a1, a2 = coef
    y = np.empty_like(x)
    x1 = x2 = y1 = y2 = 0.0
    # Local names for speed in CPython.
    n = x.size
    xv = x
    for i in range(n):
        xn = xv[i]
        yn = b0 * xn + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        y[i] = yn
        x2 = x1
        x1 = xn
        y2 = y1
        y1 = yn
    return y


def _highpass_coef(fc, sr):
    w0 = 2.0 * math.pi * fc / sr
    cosw = math.cos(w0)
    sinw = math.sin(w0)
    alpha = sinw / (2.0 * 0.7071067811865476)
    b0 = (1.0 + cosw) / 2.0
    b1 = -(1.0 + cosw)
    b2 = (1.0 + cosw) / 2.0
    a0 = 1.0 + alpha
    a1 = -2.0 * cosw
    a2 = 1.0 - alpha
    return (b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)


def detect_clicks(x, sr, params):
    n = x.size
    if n < 8:
        return []
    d = np.zeros(n, dtype=np.float64)
    d[1:-1] = np.abs(x[1:-1] - 0.5 * (x[:-2] + x[2:]))
    win = max(32, int(0.020 * sr))
    max_len = max(1, int(params["click_max_ms"] * 0.001 * sr))
    k = params["click_k"]
    # Block-wise robust scale, then pick isolated peaks.
    hop = win
    n_blocks = max(1, 1 + (n - 1) // hop)
    scale = np.empty(n, dtype=np.float64)
    for bi in range(n_blocks):
        a = bi * hop
        b = min(n, a + win)
        local = d[a:b]
        med = float(np.median(local))
        mad = float(np.median(np.abs(local - med))) + 1e-9
        scale[a:b] = 1.4826 * mad
    thr = np.maximum(k * scale, 0.06)
    peaks = np.where(d > thr)[0]
    proposals = []
    used = np.zeros(n, dtype=np.bool_)
    for i in peaks:
        if i < 2 or i >= n - 2 or used[i]:
            continue
        j = i
        while j < n - 2 and d[j] > 0.45 * d[i] and (j - i + 1) <= max_len:
            j += 1
        length = max(1, j - i)
        if length > max_len:
            continue
        spike = float(np.max(np.abs(x[i:j])))
        left = abs(float(x[i - 1]))
        right = abs(float(x[min(n - 1, j)]))
        if spike < 2.0 * max(left, right, 0.02) and d[i] < 0.20:
            continue
        score = min(0.99, 0.50 + 0.08 * float(d[i] / (scale[i] + 1e-9)))
        proposals.append(
            {
                "kind": "click",
                "a": i / float(sr),
                "b": j / float(sr),
                "score": float(score),
                "why": "short spike %.2f ms, prediction error %.1f times local spread"
                % ((j - i) * 1000.0 / sr, float(d[i] / (scale[i] + 1e-9))),
                "i0": int(i),
                "i1": int(j),
            }
        )
        used[max(0, i - 2) : min(n, j + 2)] = True
    # A dense cloud of spikes is sibilance or hiss, not mouth clicks.
    if len(proposals) >= 6:
        span = proposals[-1]["b"] - proposals[0]["a"]
        if span < 0.25:
            return []
        kept = []
        for p in proposals:
            near = 0
            for q in proposals:
                if abs(q["a"] - p["a"]) < 0.040:
                    near += 1
            if near <= 2:
                kept.append(p)
        return kept
    return proposals


def repair_clicks(x, proposals):
    y = x.copy()
    n = y.size
    for p in proposals:
        i0 = p["i0"]
        i1 = max(p["i1"], i0 + 1)
        left = i0 - 1
        right = min(n - 1, i1)
        if left < 0:
            y[i0:i1] = y[right]
            continue
        if i1 >= n:
            y[i0:i1] = y[left]
            continue
        span = right - left
        for idx in range(i0, i1):
            t = (idx - left) / float(span)
            y[idx] = (1.0 - t) * y[left] + t * y[right]
    return y


def detect_plosives(x, sr, params, words):
    n_fft, hop = _stft_params(sr)
    spec, _ = stft(x, n_fft, hop)
    mag = np.abs(spec)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    fc = params["plosive_hz"]
    low = (freqs >= 40.0) & (freqs <= fc)
    mid = (freqs >= 400.0) & (freqs <= 2200.0)
    if not np.any(low) or mag.shape[0] < 4:
        return []
    e_low = np.mean(mag[:, low], axis=1) + 1e-12
    e_mid = np.mean(mag[:, mid], axis=1) + 1e-12
    hi = freqs >= min(2500.0, 0.20 * sr)
    e_hi = np.mean(mag[:, hi], axis=1) + 1e-12 if np.any(hi) else np.ones_like(e_low)
    # A plosive is a short low-band spike, not the steady low energy of a male vowel.
    med_low = float(np.median(e_low)) + 1e-12
    proposals = []
    i = 1
    nf = e_low.size
    min_f = 1
    max_f = max(2, int(0.070 * sr / hop))
    while i < nf - 1:
        spike = e_low[i] > max(0.08, 3.2 * med_low) and e_low[i] > 1.7 * e_low[i - 1]
        low_vs_hi = e_low[i] > 2.4 * e_hi[i]
        if spike and low_vs_hi:
            peak = e_low[i]
            j = i
            while j < nf and e_low[j] > 0.35 * peak and (j - i) <= max_f + 1:
                j += 1
            if min_f <= (j - i) <= max_f + 1:
                t0 = max(0.0, _frame_time(i, hop, sr, n_fft))
                t1 = max(t0, min(x.size / float(sr), _frame_time(j - 1, hop, sr, n_fft) + n_fft / float(sr)))
                rmean = float(np.mean(e_low[i:j] / (e_mid[i:j] + 1e-12)))
                score = min(0.99, 0.52 + 0.04 * (e_low[i] / med_low))
                why = "short low burst under %.0f Hz, %.1f times the median low band" % (
                    fc,
                    e_low[i] / med_low,
                )
                if words:
                    for w in words:
                        ww = str(w.get("w", "")).lower()
                        wa = float(w.get("a", -1.0))
                        if ww[:1] in ("p", "b", "t", "k", "d") and abs(wa - t0) < 0.08:
                            score = min(0.99, score + 0.08)
                            why += "; word %s starts nearby" % ww
                            break
                proposals.append(
                    {
                        "kind": "plosive",
                        "a": t0,
                        "b": t1,
                        "score": float(min(0.99, score)),
                        "why": why,
                        "i0": int(max(0, i * hop - n_fft)),
                        "i1": int(min(x.size, max(0, (j - 1) * hop))),
                    }
                )
            i = max(j, i + 1)
            continue
        i += 1
    return proposals


def repair_plosives(x, sr, proposals, params):
    y = x.copy()
    coef = _highpass_coef(params["plosive_hz"], sr)
    n = y.size
    fade = max(4, int(0.004 * sr))
    mix = 1.0 - 10.0 ** (-params["plosive_db"] / 20.0)
    for p in proposals:
        i0 = max(0, p["i0"])
        i1 = min(n, p["i1"])
        if i1 - i0 < 4:
            continue
        sl = y[i0:i1].copy()
        hp = _apply_biquad(sl, coef)
        mixed = (1.0 - mix) * sl + mix * hp
        length = i1 - i0
        for k in range(length):
            g = 1.0
            if k < fade:
                g = k / float(fade)
            elif (length - 1 - k) < fade:
                g = (length - 1 - k) / float(fade)
            y[i0 + k] = (1.0 - g) * sl[k] + g * mixed[k]
    return y


def detect_sibilance(x, sr, params):
    n_fft, hop = _stft_params(sr)
    spec, _ = stft(x, n_fft, hop)
    mag = np.abs(spec)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    ny = 0.45 * sr
    f_s = min(params["sibilance_hz"], ny - 400.0)
    sib = (freqs >= f_s) & (freqs <= ny)
    mid = (freqs >= 400.0) & (freqs <= 2800.0)
    if spec.shape[0] == 0 or not np.any(sib) or not np.any(mid):
        return []
    e_s = np.mean(mag[:, sib], axis=1) + 1e-12
    e_m = np.mean(mag[:, mid], axis=1) + 1e-12
    ratio = e_s / e_m
    thr = params["sibilance_ratio"]
    proposals = []
    i = 0
    nf = ratio.size
    min_f = max(1, int(0.020 * sr / hop))
    max_f = max(min_f + 1, int(0.200 * sr / hop))
    while i < nf:
        if ratio[i] >= thr and e_s[i] > 0.008:
            j = i
            while j < nf and ratio[j] >= thr * 0.80:
                j += 1
            if min_f <= (j - i) <= max_f:
                t0 = max(0.0, _frame_time(i, hop, sr, n_fft))
                t1 = max(t0, min(x.size / float(sr), _frame_time(j - 1, hop, sr, n_fft) + n_fft / float(sr)))
                rmean = float(np.mean(ratio[i:j]))
                score = min(0.99, 0.45 + 0.12 * (rmean / thr))
                proposals.append(
                    {
                        "kind": "sibilance",
                        "a": t0,
                        "b": t1,
                        "score": float(score),
                        "why": "high band above %.0f Hz is %.2f times the mid band" % (f_s, rmean),
                        "f0": int(i),
                        "f1": int(j),
                    }
                )
            i = max(j, i + 1)
            continue
        i += 1
    return proposals


def repair_sibilance(x, sr, proposals, params):
    if not proposals:
        return x.copy()
    n_fft, hop = _stft_params(sr)
    spec, window = stft(x, n_fft, hop)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    ny = 0.45 * sr
    f_s = min(params["sibilance_hz"], ny - 400.0)
    sib = freqs >= f_s
    gain = 10.0 ** (-params["sibilance_db"] / 20.0)
    out = spec.copy()
    nf = spec.shape[0]
    for p in proposals:
        a = max(0, p["f0"] - 1)
        b = min(nf, p["f1"] + 1)
        for fi in range(a, b):
            edge = 0.55 if fi in (a, b - 1) else 1.0
            g = 1.0 - edge * (1.0 - gain)
            out[fi, sib] *= g
    return istft(out, window, hop, x.size)


def _peak_prominence(mag, idx, rad=4):
    lo = max(0, idx - rad)
    hi = min(mag.size, idx + rad + 1)
    parts = []
    if idx > lo:
        parts.append(mag[lo:idx])
    if idx + 1 < hi:
        parts.append(mag[idx + 1 : hi])
    if not parts:
        return 0.0
    neigh = np.concatenate(parts)
    floor = float(np.median(neigh)) + 1e-12
    return float(mag[idx] / floor)


def _harmonic_hits(mag, sr, n_fft, f0, max_h, prom_cut):
    hits = 0
    for h in range(1, max_h + 1):
        f = f0 * h
        if f >= 0.45 * sr:
            break
        idx = int(round(f * n_fft / float(sr)))
        if idx <= 1 or idx >= mag.size - 2:
            continue
        lo = max(1, idx - 2)
        hi = min(mag.size - 1, idx + 3)
        loc = lo + int(np.argmax(mag[lo:hi]))
        if _peak_prominence(mag, loc, rad=5) >= prom_cut:
            hits += 1
    return hits


def detect_hum(x, sr, params, pauses):
    n = x.size
    if n < int(0.20 * sr):
        return []
    n_fft = 8192 if sr >= 32000 else 8192
    if n < 512:
        return []
    n_fft = min(n_fft, 1 << int(math.floor(math.log2(n))))
    if n_fft < 512:
        return []
    # Average a few windows so a short first pause does not hide the stack.
    hop_h = n_fft // 2
    mags = []
    window = _hann(n_fft)
    start = 0
    while start + n_fft <= n and len(mags) < 6:
        mags.append(np.abs(np.fft.rfft(x[start : start + n_fft] * window)))
        start += hop_h
    if not mags:
        buf = np.zeros(n_fft, dtype=np.float64)
        take = min(n, n_fft)
        buf[:take] = x[:take] * _hann(take)
        mags.append(np.abs(np.fft.rfft(buf)))
    mag = np.median(np.stack(mags, axis=0), axis=0)

    pause_mag = None
    if pauses:
        chunks = [x[a:b] for a, b in pauses if b - a >= 32]
        if chunks:
            cat = np.concatenate(chunks)
            t = min(cat.size, n_fft)
            pbuf = np.zeros(n_fft, dtype=np.float64)
            pbuf[:t] = cat[:t] * _hann(t)
            pause_mag = np.abs(np.fft.rfft(pbuf))

    def fund_mag(f0, spectrum):
        idx = int(round(f0 * n_fft / float(sr)))
        if idx <= 1 or idx >= spectrum.size - 2:
            return 0.0, 0.0
        # Search only one bin: 50 Hz and 60 Hz sit close together.
        lo = max(1, idx - 1)
        hi = min(spectrum.size - 1, idx + 2)
        loc = lo + int(np.argmax(spectrum[lo:hi]))
        return float(spectrum[loc]), _peak_prominence(spectrum, loc, rad=6)

    mag50, prom50 = fund_mag(50.0, mag)
    mag60, prom60 = fund_mag(60.0, mag)
    # 50 and 60 sit close; keep only the louder mains line.
    candidates = []
    if mag50 >= mag60 * 1.25 and prom50 >= 3.5:
        candidates.append(50.0)
    if mag60 >= mag50 * 1.25 and prom60 >= 3.5:
        candidates.append(60.0)
    if not candidates:
        if mag50 > mag60 and prom50 >= 4.0:
            candidates.append(50.0)
        elif mag60 > mag50 and prom60 >= 4.0:
            candidates.append(60.0)

    best = None
    max_h = params["hum_harmonics"]
    need = params["hum_min_harmonics"]
    for f0 in candidates:
        _fund, fund_prom = fund_mag(f0, mag)
        hits = _harmonic_hits(mag, sr, n_fft, f0, max_h, 3.0)
        if hits < need:
            continue
        pause_hits = 0
        if pause_mag is not None:
            pause_hits = _harmonic_hits(pause_mag, sr, n_fft, f0, max_h, 2.4)
            if pause_hits < 2:
                continue
        elif pauses:
            continue
        else:
            # No pauses: demand a stronger stack so a voice is not notched.
            if hits < need + 1 or fund_prom < 5.0:
                continue
        score = min(0.99, 0.42 + 0.07 * hits + 0.04 * pause_hits)
        cand = {
            "kind": "hum",
            "a": 0.0,
            "b": n / float(sr),
            "score": float(score),
            "why": "%.0f Hz hum with %d harmonics (pause hits %d)" % (f0, hits, pause_hits),
            "f0": f0,
        }
        if best is None or cand["score"] > best["score"]:
            best = cand
    return [best] if best else []


def repair_hum(x, sr, proposals, params):
    y = x.copy()
    if not proposals:
        return y
    f0 = proposals[0]["f0"]
    q = params["hum_q"]
    for h in range(1, params["hum_harmonics"] + 1):
        f = f0 * h
        if f >= 0.45 * sr:
            break
        y = _apply_biquad(y, _biquad_notch(f, sr, q))
    return y


def detect_clip(x, sr, params):
    n = x.size
    if n < 8:
        return []
    peak = float(np.max(np.abs(x)))
    if peak < 0.05:
        return []
    level = params["clip_level"] * peak
    min_run = params["clip_min_run"]
    # True digital clip: neighbouring samples stay equal, not a rounded sine top.
    eq = np.zeros(n, dtype=np.bool_)
    eq[1:] = np.abs(x[1:] - x[:-1]) <= (1e-4 * peak + 1e-7)
    at = np.abs(x) >= level
    proposals = []
    i = 0
    while i < n:
        if at[i]:
            j = i + 1
            while j < n and at[j] and (eq[j] or abs(x[j] - x[i]) <= 1e-4 * peak + 1e-7):
                j += 1
            run = j - i
            if run >= min_run:
                sl = x[i:j]
                if float(np.max(sl) - np.min(sl)) <= 1e-4 * peak + 1e-6:
                    proposals.append(
                        {
                            "kind": "clip",
                            "a": i / float(sr),
                            "b": j / float(sr),
                            "score": float(min(0.99, 0.58 + 0.03 * run)),
                            "why": "flat peak run of %d equal samples at level %.3f" % (run, peak),
                            "i0": int(i),
                            "i1": int(j),
                            "peak": peak,
                        }
                    )
            i = max(j, i + 1)
            continue
        i += 1
    return proposals


def repair_clip(x, proposals):
    y = x.copy()
    n = y.size
    for p in proposals:
        i0 = p["i0"]
        i1 = p["i1"]
        peak = p["peak"]
        if i0 <= 1 or i1 >= n - 2:
            continue
        sign = 1.0 if y[i0] >= 0.0 else -1.0
        a = i0 - 1
        while a > 1 and abs(y[a]) >= 0.90 * peak:
            a -= 1
        b = i1
        while b < n - 2 and abs(y[b]) >= 0.90 * peak:
            b += 1
        if b <= a + 1:
            continue
        slope_in = abs(y[a + 1] - y[a])
        slope_out = abs(y[b] - y[b - 1])
        overshoot = 0.55 * (slope_in + slope_out) * max(1.0, 0.5 * (i1 - i0))
        target = sign * min(1.35 * peak, peak + max(overshoot, 0.04 * peak))
        mid = 0.5 * (y[a] + y[b])
        span = float(b - a)
        for idx in range(i0, i1):
            t = (idx - a) / span
            y[idx] = y[a] + (y[b] - y[a]) * t + 4.0 * (target - mid) * t * (1.0 - t)
    return y


def detect_echo(x, sr, params):
    n = x.size
    if n < int(0.20 * sr):
        return []
    min_lag = int(params["echo_min_ms"] * 0.001 * sr)
    max_lag = min(int(params["echo_max_ms"] * 0.001 * sr), n // 3)
    if max_lag <= min_lag + 2:
        return []
    # Cepstrum: a delayed copy draws a peak at that quefrency. Pitch does not.
    n_fft = 1 << int(math.ceil(math.log2(n)))
    spec = np.fft.rfft(x, n=n_fft)
    cep = np.fft.irfft(np.log(np.abs(spec) + 1e-12), n=n_fft)
    band = cep[min_lag : max_lag + 1]
    if band.size < 3:
        return []
    loc = int(np.argmax(band))
    peak = float(band[loc])
    med = float(np.median(band))
    mad = float(np.median(np.abs(band - med))) + 1e-9
    if peak < 0.045 or peak < med + 6.0 * mad:
        return []
    best_lag = min_lag + loc
    sl = x - np.mean(x)
    a = sl[best_lag:]
    b = sl[:-best_lag]
    g = float(np.dot(a, b) / (np.dot(b, b) + 1e-12))
    if g < 0.08:
        # Periodic speech can hide the waveform gain; still trust a sharp cepstrum peak.
        g = min(params["echo_gain_max"], max(0.18, peak * 1.6))
    if g > params["echo_gain_max"] + 0.25:
        return []
    score = min(0.99, 0.50 + 1.8 * peak)
    return [
        {
            "kind": "echo",
            "a": 0.0,
            "b": n / float(sr),
            "score": float(score),
            "why": "cepstrum peak at %.1f ms, height %.3f, gain %.2f"
            % (1000.0 * best_lag / sr, peak, g),
            "lag": int(best_lag),
            "gain": float(max(0.0, min(params["echo_gain_max"], g))),
        }
    ]


def repair_echo(x, proposals):
    if not proposals:
        return x.copy()
    lag = proposals[0]["lag"]
    g = proposals[0]["gain"] * 0.90
    out = np.empty_like(x)
    for i in range(x.size):
        prev = out[i - lag] if i >= lag else 0.0
        out[i] = x[i] - g * prev
    return out


def detect_noise(x, sr, params, pauses, n_fft, hop):
    if not pauses:
        return [], None
    # Digital silence is not a noise print. Keep only pauses that actually hold a floor.
    noisy_spans = [(a, b) for a, b in pauses if _rms(x[a:b]) >= 0.006]
    if not noisy_spans:
        return [], None
    noise_mag = _median_spectrum_from_spans(x, sr, noisy_spans, n_fft, hop)
    if noise_mag is None:
        return [], None
    if float(np.max(noise_mag)) < 1e-5:
        return [], noise_mag
    pause_rms = [_rms(x[a:b]) for a, b in noisy_spans]
    pr = float(np.median(pause_rms)) if pause_rms else 0.0
    if pr < 0.006:
        return [], noise_mag
    # Pauses must be quieter than the loud part of the take, not necessarily
    # half of the whole-file rms (a quiet talker with hiss can sit close).
    loud = float(np.percentile(np.abs(x), 90))
    if loud > 1e-6 and pr > 0.85 * loud:
        return [], noise_mag
    # Harmonic quiet syllables are not a noise print.
    flat = float(np.exp(np.mean(np.log(noise_mag + 1e-12))) / (np.mean(noise_mag) + 1e-12))
    if flat < 0.80:
        return [], noise_mag
    # A pause that still looks like the voice is an echo tail, not a noise print.
    n_fft_s, hop_s = n_fft, hop
    spec_all, _ = stft(x, n_fft_s, hop_s, pad_edges=False)
    if spec_all.shape[0] >= 4:
        mag_all = np.abs(spec_all)
        frame_e = np.mean(mag_all, axis=1)
        loud_frames = mag_all[frame_e >= np.percentile(frame_e, 70)]
        if loud_frames.shape[0] < 2:
            loud_frames = mag_all
        speech_mag = np.median(loud_frames, axis=0)
        a = noise_mag - np.mean(noise_mag)
        b = speech_mag - np.mean(speech_mag)
        den = float(np.linalg.norm(a) * np.linalg.norm(b)) + 1e-18
        sim = float(np.dot(a, b) / den)
        if sim > 0.86:
            return [], noise_mag
    score = min(0.99, 0.50 + 6.0 * pr)
    return (
        [
            {
                "kind": "noise",
                "a": 0.0,
                "b": x.size / float(sr),
                "score": float(max(0.50, score)),
                "why": "pause noise rms %.4f, print taken from %d pause spans" % (pr, len(noisy_spans)),
            }
        ],
        noise_mag,
    )


def repair_noise(x, noise_mag, params, n_fft, hop, sr):
    spec, window = stft(x, n_fft, hop)
    mag = np.abs(spec)
    phase = np.angle(spec)
    reduce = 10.0 ** (-params["noise_reduce_db"] / 20.0)
    floor = 10.0 ** (-params["noise_floor_db"] / 20.0)
    noise = noise_mag[None, :] + 1e-12
    snr = (mag * mag) / (noise * noise)
    gain = snr / (snr + 1.0)
    gain = np.maximum(gain, floor)
    gain = np.minimum(gain, 1.0)
    gain = np.maximum(gain, reduce)
    # Keep the speech body. Mid bins may not fall as far as the hiss band.
    freqs = np.linspace(0.0, sr * 0.5, mag.shape[1])
    mid = (freqs >= 300.0) & (freqs <= 3000.0)
    if np.any(mid):
        gain[:, mid] = np.maximum(gain[:, mid], 0.62)
    sm = gain.copy()
    for i in range(1, gain.shape[0]):
        sm[i] = 0.60 * sm[i - 1] + 0.40 * gain[i]
    if sm.shape[1] >= 3:
        sm[:, 1:-1] = 0.25 * sm[:, :-2] + 0.50 * sm[:, 1:-1] + 0.25 * sm[:, 2:]
    out = (mag * sm) * np.exp(1j * phase)
    return istft(out, window, hop, x.size)


def measure_damage(orig, proc, sr):
    n = min(orig.size, proc.size)
    if n < 8:
        return {"total": 0.0, "corr": 1.0, "hollow": 0.0, "watery": 0.0, "lsd": 0.0}
    a = orig[:n]
    b = proc[:n]
    a0 = a - np.mean(a)
    b0 = b - np.mean(b)
    den = float(np.sqrt(np.dot(a0, a0) * np.dot(b0, b0))) + 1e-18
    corr = float(np.dot(a0, b0) / den)
    n_fft, hop = _stft_params(sr)
    sa, _ = stft(a, n_fft, hop)
    sb, _ = stft(b, n_fft, hop)
    ma = np.abs(sa) + 1e-12
    mb = np.abs(sb) + 1e-12
    lsd = float(np.mean(np.abs(np.log(ma) - np.log(mb))))
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    hi = freqs >= min(4000.0, 0.30 * sr)
    mid = (freqs >= 300.0) & (freqs <= 2500.0)
    ha = float(np.mean(ma[:, hi])) if np.any(hi) else 1.0
    hb = float(np.mean(mb[:, hi])) if np.any(hi) else 1.0
    mida = float(np.mean(ma[:, mid])) if np.any(mid) else 1.0
    midb = float(np.mean(mb[:, mid])) if np.any(mid) else 1.0
    ratio_a = ha / (mida + 1e-12)
    ratio_b = hb / (midb + 1e-12)
    hollow = max(0.0, (ratio_a - ratio_b) / (ratio_a + 1e-6))
    # Mid-band collapse is also hollow / lost speech.
    mid_loss = max(0.0, 1.0 - midb / (mida + 1e-12))

    def flatness(m):
        g = np.exp(np.mean(np.log(m), axis=1))
        arith = np.mean(m, axis=1) + 1e-12
        return float(np.mean(g / arith))

    watery = max(0.0, flatness(mb) - flatness(ma))
    total = (
        min(1.0, hollow) * 0.30
        + min(1.0, mid_loss) * 0.30
        + min(1.0, watery * 3.0) * 0.25
        + min(1.0, max(0.0, 0.55 - corr)) * 0.15
    )
    return {
        "total": float(total),
        "corr": float(corr),
        "hollow": float(max(0.0, hollow)),
        "watery": float(max(0.0, watery)),
        "lsd": float(lsd),
        "mid_loss": float(mid_loss),
    }


def _strip_internal(p):
    return {
        "kind": p["kind"],
        "a": float(p["a"]),
        "b": float(p["b"]),
        "score": float(p["score"]),
        "why": p["why"],
    }


def repair(audio, sr, words=None, lines=None, params=None):
    """Repair one mono take. Returns a new dict; `audio` and word lists are not changed."""
    if sr not in ALLOWED_SR:
        raise ValueError("sample rate must be 16000 or 48000")
    params = clamp_params(params)
    raw, stereo = _as_mono(audio)
    x, n_bad = _finite_copy(raw)
    n = int(x.size)
    words_in = words or []

    result = {
        "sr": sr,
        "params": params,
        "proposals": [],
        "applied": {},
        "left_alone": True,
        "damage": {"total": 0.0, "corr": 1.0, "hollow": 0.0, "watery": 0.0, "lsd": 0.0},
        "notes": [],
        "pauses": [],
    }
    if n_bad:
        result["notes"].append("replaced %d non-finite samples with 0" % n_bad)
    if stereo:
        result["notes"].append("input had 2 dimensions; used channel 0")

    if n == 0:
        result["audio"] = np.zeros(0, dtype=np.float32)
        return result
    if n < 8:
        result["audio"] = x.astype(np.float32)
        return result

    pauses, _, _, _ = find_pauses(x, sr, params)
    n_fft, hop = _stft_params(sr)

    clicks = detect_clicks(x, sr, params)
    plosives = detect_plosives(x, sr, params, words_in)
    sib = detect_sibilance(x, sr, params)
    hums = detect_hum(x, sr, params, pauses)
    clips = detect_clip(x, sr, params)
    echoes = detect_echo(x, sr, params)
    noises, noise_mag = detect_noise(x, sr, params, pauses, n_fft, hop)

    all_p = clicks + plosives + sib + hums + clips + echoes + noises
    cut = params["score_cut"]
    strong = [p for p in all_p if p["score"] >= cut]

    y = x.copy()
    applied = {
        "click": False,
        "clip": False,
        "plosive": False,
        "hum": False,
        "sibilance": False,
        "echo": False,
        "noise": False,
    }

    def maybe_apply(name, cand, fn):
        nonlocal y
        use = [p for p in cand if p["score"] >= cut]
        if not use:
            return
        trial = fn(y, use)
        dmg = measure_damage(x, trial, sr)
        # Hollow / watery / lost mid band can veto a repair. Correlation with a
        # dirty original is not a veto: removing hum or noise must change it.
        if (
            dmg["hollow"] > 0.55
            or dmg["watery"] > 0.28
            or dmg.get("mid_loss", 0.0) > 0.55
            or dmg["total"] > params["max_damage"] + 0.35
        ):
            result["notes"].append(
                "%s repair skipped: hollow %.3f watery %.3f mid_loss %.3f"
                % (name, dmg["hollow"], dmg["watery"], dmg.get("mid_loss", 0.0))
            )
            return
        y = trial
        applied[name] = True

    if strong:
        maybe_apply("click", clicks, lambda sig, use: repair_clicks(sig, use))
        maybe_apply("clip", clips, lambda sig, use: repair_clip(sig, use))
        maybe_apply("plosive", plosives, lambda sig, use: repair_plosives(sig, sr, use, params))
        maybe_apply("hum", hums, lambda sig, use: repair_hum(sig, sr, use, params))
        maybe_apply("sibilance", sib, lambda sig, use: repair_sibilance(sig, sr, use, params))
        maybe_apply("echo", echoes, lambda sig, use: repair_echo(sig, use))
        if noise_mag is not None:
            maybe_apply("noise", noises, lambda sig, use: repair_noise(sig, noise_mag, params, n_fft, hop, sr))
        result["left_alone"] = not any(applied.values())
    else:
        y = x.copy()
        result["left_alone"] = True

    dmg = measure_damage(x, y, sr)
    if (not result["left_alone"]) and (
        dmg["hollow"] > 0.70 or dmg["watery"] > 0.40 or dmg["total"] > params["max_damage"] + 0.45
    ):
        y = x.copy()
        result["left_alone"] = True
        result["notes"].append("rolled back: speech became hollow or watery")
        dmg = measure_damage(x, y, sr)
        applied = {k: False for k in applied}

    result["audio"] = np.asarray(y, dtype=np.float32)
    result["proposals"] = [_strip_internal(p) for p in all_p]
    result["applied"] = applied
    result["damage"] = dmg
    result["pauses"] = [[a / float(sr), b / float(sr)] for a, b in pauses]
    _ = lines
    return result


def analyze(audio, sr, words=None, lines=None, params=None):
    r = repair(audio, sr, words=words, lines=lines, params=params)
    raw, _ = _as_mono(audio)
    finite, _ = _finite_copy(raw)
    r["audio"] = finite.astype(np.float32)
    r["applied"] = {k: False for k in r["applied"]}
    r["left_alone"] = True
    return r
