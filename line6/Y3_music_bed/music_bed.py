"""Fit a music bed to a length, duck under speech, lift at section changes."""

from __future__ import annotations

import math

import numpy as np

PARAM_LIMITS = {
    "crossfade_ms": (45.0, 12.0, 120.0),
    "duck_db": (10.0, 3.0, 24.0),
    "duck_attack_ms": (80.0, 20.0, 250.0),
    "duck_release_ms": (220.0, 40.0, 600.0),
    "lift_db": (2.5, 0.5, 6.0),
    "lift_ms": (180.0, 40.0, 500.0),
    "voice_fight_db": (3.0, 0.0, 8.0),
    "end_fade_ms": (180.0, 40.0, 600.0),
    "join_search_s": (0.40, 0.10, 1.50),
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
    return out


def _as_mono(audio):
    if audio is None:
        return np.zeros(0, dtype=np.float64)
    x = np.array(audio, dtype=np.float64, copy=True)
    if x.ndim == 2:
        x = x[:, 0]
    elif x.ndim != 1:
        x = x.reshape(-1)
    bad = ~np.isfinite(x)
    if np.any(bad):
        x[bad] = 0.0
    return x


def _hann(n):
    if n <= 1:
        return np.ones(max(n, 0), dtype=np.float64)
    i = np.arange(n, dtype=np.float64)
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * i / (n - 1))


def _onset_envelope(x, sr):
    n_fft = 1024 if sr >= 32000 else 512
    hop = n_fft // 4
    if x.size < n_fft:
        return np.zeros(1), hop, n_fft
    win = _hann(n_fft)
    n_frames = 1 + (x.size - n_fft) // hop
    frames = np.lib.stride_tricks.sliding_window_view(x, n_fft)[::hop][:n_frames]
    mag = np.abs(np.fft.rfft(frames * win, axis=1))
    flux = np.maximum(0.0, np.diff(mag, axis=0, prepend=mag[:1])).sum(axis=1)
    if flux.size:
        flux = flux - np.median(flux)
        flux = np.maximum(flux, 0.0)
    return flux, hop, n_fft


def _beat_period_frames(flux, hop, sr):
    if flux.size < 8:
        return max(1, int(0.5 * sr / hop))
    env = flux - np.mean(flux)
    best_lag = max(1, int(0.50 * sr / hop))
    best = -1e9
    min_lag = max(2, int(60.0 / 160.0 * sr / hop))
    max_lag = min(flux.size // 2, int(60.0 / 60.0 * sr / hop))
    for lag in range(min_lag, max_lag + 1):
        c = float(np.dot(env[lag:], env[:-lag]))
        if c > best:
            best = c
            best_lag = lag
    return best_lag


def _frame_feat(x, sr, i0, n_fft):
    sl = np.zeros(n_fft, dtype=np.float64)
    if i0 < 0:
        i0 = 0
    take = min(n_fft, max(0, x.size - i0))
    if take > 0:
        sl[:take] = x[i0 : i0 + take]
    mag = np.abs(np.fft.rfft(sl * _hann(n_fft)))
    # Coarse bands.
    bands = 16
    feat = np.zeros(bands, dtype=np.float64)
    edges = np.linspace(0, mag.size, bands + 1).astype(int)
    for b in range(bands):
        feat[b] = float(np.mean(mag[edges[b] : max(edges[b] + 1, edges[b + 1])]))
    nrm = float(np.linalg.norm(feat)) + 1e-12
    return feat / nrm


def _best_join(x, sr, end_i, params):
    """Find a start index whose following audio matches the audio before end_i."""
    n_fft = 1024 if sr >= 32000 else 512
    flux, hop, _n = _onset_envelope(x, sr)
    beat_frames = _beat_period_frames(flux, hop, sr)
    beat = max(1, beat_frames * hop)
    target = _frame_feat(x, sr, max(0, end_i - n_fft), n_fft)
    best_i = 0
    best_s = -1e9
    # Search beat-aligned starts across the first part of the bed, not only bar 1.
    hi = max(beat, x.size - n_fft - beat)
    i = 0
    while i <= hi:
        feat = _frame_feat(x, sr, i, n_fft)
        sim = float(np.dot(target, feat))
        # Prefer a start that is not the very end of the source.
        if i > x.size * 0.85:
            sim -= 0.05
        if sim > best_s:
            best_s = sim
            best_i = i
        i += beat
    if best_s < 0.0:
        best_i = 0
    return best_i, best_s


def _crossfade_append(dst, src, fade):
    if dst.size == 0:
        return src.copy()
    if src.size == 0:
        return dst.copy()
    fade = int(min(fade, dst.size, src.size))
    if fade <= 1:
        return np.concatenate([dst, src])
    out = np.concatenate([dst, src[fade:]])
    w = np.linspace(0.0, 1.0, fade)
    out[dst.size - fade : dst.size] = dst[dst.size - fade :] * (1.0 - w) + src[:fade] * w
    return out


def _extend(x, sr, target_n, params):
    fade = max(2, int(params["crossfade_ms"] * 0.001 * sr))
    joins = []
    y = x.copy()
    guard = 0
    while y.size < target_n and guard < 64:
        guard += 1
        join_i, sim = _best_join(x, sr, x.size, params)
        piece = x[join_i:]
        if piece.size < fade + 8:
            piece = x
            join_i = 0
        at = y.size / float(sr)
        y = _crossfade_append(y, piece, fade)
        joins.append(
            {
                "at_s": at,
                "from_s": join_i / float(sr),
                "score": float(max(0.0, min(1.0, sim))),
                "why": "spectrum match %.3f at %.3f s" % (sim, join_i / float(sr)),
            }
        )
    if y.size > target_n:
        y = y[:target_n]
    elif y.size < target_n:
        y = np.pad(y, (0, target_n - y.size))
    return y, joins


def _shorten(x, sr, target_n, params):
    fade = max(2, int(params["end_fade_ms"] * 0.001 * sr))
    # If the target sits near the source end and that end is already quiet, keep the real ending.
    near = x.size - target_n <= int(0.45 * sr)
    tail_n = max(8, int(0.18 * sr))
    if near and x.size > tail_n * 2:
        mid = float(np.sqrt(np.mean(x[x.size // 3 : x.size // 3 + tail_n] ** 2)))
        tail = float(np.sqrt(np.mean(x[-tail_n:] ** 2)))
        if mid > 1e-6 and tail < 0.35 * mid:
            y = np.zeros(target_n, dtype=np.float64)
            take = min(target_n, x.size)
            y[:take] = x[:take]
            return y
    y = x[:target_n].copy()
    # Otherwise fade the cut so a hit is not chopped.
    if fade < y.size:
        w = np.linspace(1.0, 0.0, fade)
        y[-fade:] *= w
    return y


def _safe_time(v, default=0.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(x):
        return default
    return x


def _speech_spans(words, lines, n, sr):
    spans = []
    for src in (words or [], lines or []):
        for item in src:
            a = _safe_time(item.get("a", 0.0), None)
            b = _safe_time(item.get("b", 0.0), None)
            if a is None or b is None:
                continue
            if b > a:
                spans.append((a, b))
    spans.sort()
    # Merge overlaps.
    merged = []
    for a, b in spans:
        if not merged or a > merged[-1][1] + 0.04:
            merged.append([a, b])
        else:
            merged[-1][1] = max(merged[-1][1], b)
    return merged


def _section_times(lines):
    times = []
    prev = None
    for item in lines or []:
        sec = item.get("section")
        a = _safe_time(item.get("a", 0.0), None)
        if a is None:
            continue
        if prev is not None and sec != prev:
            times.append(a)
        prev = sec
    return times


def _voice_fight(x, sr, spans):
    if not spans or x.size < 16:
        return 0.0
    n_fft = 1024 if sr >= 32000 else 512
    # Measure mid-band share during speech.
    acc = 0.0
    cnt = 0
    for a, b in spans:
        i0 = max(0, int(a * sr))
        i1 = min(x.size, int(b * sr))
        if i1 - i0 < n_fft:
            continue
        sl = x[i0 : i0 + n_fft]
        mag = np.abs(np.fft.rfft(sl * _hann(n_fft)))
        freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
        mid = mag[(freqs >= 300.0) & (freqs <= 3000.0)]
        tot = float(np.mean(mag)) + 1e-12
        acc += float(np.mean(mid)) / tot
        cnt += 1
    if cnt == 0:
        return 0.0
    return acc / cnt


def _apply_gain_curve(x, gain):
    return x * gain


def _duck_and_lift(x, sr, spans, section_times, params):
    n = x.size
    gain = np.ones(n, dtype=np.float64)
    duck = 10.0 ** (-params["duck_db"] / 20.0)
    fight = _voice_fight(x, sr, spans)
    extra = 0.0
    if fight > 0.55:
        extra = params["voice_fight_db"]
        duck *= 10.0 ** (-extra / 20.0)
    attack = max(1, int(params["duck_attack_ms"] * 0.001 * sr))
    release = max(1, int(params["duck_release_ms"] * 0.001 * sr))
    target = np.ones(n, dtype=np.float64)
    for a, b in spans:
        i0 = max(0, int(a * sr))
        i1 = min(n, int(b * sr))
        target[i0:i1] = np.minimum(target[i0:i1], duck)
    # Smooth toward target with attack/release.
    g = 1.0
    for i in range(n):
        want = target[i]
        if want < g:
            g += (want - g) / float(attack)
        else:
            g += (want - g) / float(release)
        gain[i] = g
    lift = 10.0 ** (params["lift_db"] / 20.0)
    lift_n = max(1, int(params["lift_ms"] * 0.001 * sr))
    for t in section_times:
        i0 = max(0, int(t * sr))
        i1 = min(n, i0 + lift_n)
        if i1 <= i0:
            continue
        w = np.hanning(i1 - i0) if (i1 - i0) > 2 else np.ones(i1 - i0)
        # Do not lift through a duck below 1.
        gain[i0:i1] *= 1.0 + (lift - 1.0) * w
    return x * gain, extra, fight


def fit(music, sr, target_s, words=None, lines=None, params=None):
    if sr not in ALLOWED_SR:
        raise ValueError("sample rate must be 16000 or 48000")
    params = clamp_params(params)
    x = _as_mono(music)
    words_in = words or []
    lines_in = lines or []
    proposals = []
    notes = []

    try:
        target_s = float(target_s)
    except (TypeError, ValueError):
        target_s = 0.0
    if not math.isfinite(target_s) or target_s <= 0.0 or x.size == 0:
        return {
            "audio": np.zeros(0, dtype=np.float32),
            "sr": sr,
            "joins": [],
            "proposals": [],
            "params": params,
            "notes": ["empty music or non-positive target"],
        }

    target_n = int(round(target_s * sr))
    joins = []
    if target_n == x.size:
        y = x.copy()
        proposals.append(
            {
                "kind": "keep",
                "a": 0.0,
                "b": target_s,
                "score": 1.0,
                "why": "music already matches the target length",
            }
        )
    elif target_n > x.size:
        y, joins = _extend(x, sr, target_n, params)
        for j in joins:
            proposals.append(
                {
                    "kind": "join",
                    "a": float(j["at_s"]),
                    "b": float(j["at_s"]) + params["crossfade_ms"] / 1000.0,
                    "score": float(j["score"]),
                    "why": j["why"],
                }
            )
    else:
        y = _shorten(x, sr, target_n, params)
        proposals.append(
            {
                "kind": "end",
                "a": max(0.0, target_s - params["end_fade_ms"] / 1000.0),
                "b": target_s,
                "score": 0.80,
                "why": "cut to target length with a fade so the last hit is not chopped",
            }
        )

    spans = _speech_spans(words_in, lines_in, y.size, sr)
    sections = _section_times(lines_in)
    y, extra, fight = _duck_and_lift(y, sr, spans, sections, params)
    for a, b in spans:
        proposals.append(
            {
                "kind": "duck",
                "a": float(a),
                "b": float(b),
                "score": 0.85,
                "why": "speech from %.2f to %.2f s; duck %.1f dB%s"
                % (
                    a,
                    b,
                    params["duck_db"] + extra,
                    " plus voice-fight" if extra > 0 else "",
                ),
            }
        )
    for t in sections:
        proposals.append(
            {
                "kind": "lift",
                "a": float(t),
                "b": float(t) + params["lift_ms"] / 1000.0,
                "score": 0.75,
                "why": "section change at %.2f s" % t,
            }
        )
    if fight > 0.55:
        notes.append("music mid band is strong under speech (share %.2f)" % fight)

    # Always leave a short fade at the target end so a loop join is not a hard stop.
    end_fade = max(2, int(params["end_fade_ms"] * 0.001 * sr))
    if y.size > end_fade and joins:
        y[-end_fade:] *= np.linspace(1.0, 0.0, end_fade)

    # Peak safety.
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak > 0.99:
        y = y * (0.99 / peak)
        notes.append("peak limited to 0.99")

    return {
        "audio": y.astype(np.float32),
        "sr": sr,
        "joins": joins,
        "proposals": proposals,
        "params": params,
        "notes": notes,
        "target_s": target_n / float(sr),
    }
