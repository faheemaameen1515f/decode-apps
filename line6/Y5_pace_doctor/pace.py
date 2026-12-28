"""Rhythm of a finished cut. Proposals change pauses only. Inputs stay unchanged."""

from __future__ import annotations

import math

import numpy as np

PARAM_LIMITS = {
    "tight_ms": (40.0, 15.0, 80.0),
    "loose_ms": (1200.0, 700.0, 2500.0),
    "section_loose_ms": (1400.0, 800.0, 2800.0),
    "breath_min_ms": (80.0, 40.0, 180.0),
    "breath_max_ms": (420.0, 200.0, 700.0),
    "thought_min_ms": (450.0, 250.0, 800.0),
    "effect_min_ms": (220.0, 120.0, 400.0),
    "effect_max_ms": (750.0, 400.0, 1200.0),
    "breath_rms": (0.012, 0.004, 0.06),
    "speech_rms": (0.06, 0.02, 0.25),
    "min_words_mono": (6.0, 4.0, 12.0),
    "speed_cv": (0.08, 0.03, 0.20),
    "pitch_std_hz": (8.0, 3.0, 25.0),
    "loud_cv": (0.06, 0.02, 0.18),
    "target_breath_ms": (220.0, 120.0, 400.0),
    "target_thought_ms": (550.0, 300.0, 900.0),
    "target_tight_ms": (120.0, 70.0, 220.0),
    "min_score": (0.55, 0.30, 0.90),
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


def _safe_float(v, default=0.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(x):
        return default
    return x


def _copy_words(words):
    out = []
    for item in words or []:
        if not isinstance(item, dict):
            continue
        a = _safe_float(item.get("a", 0.0))
        b = _safe_float(item.get("b", 0.0))
        if b < a:
            a, b = b, a
        out.append(
            {
                "w": str(item.get("w", "")),
                "a": a,
                "b": b,
                "line": item.get("line", 0),
                "conf": _safe_float(item.get("conf", 1.0), 1.0),
            }
        )
    out.sort(key=lambda w: (w["a"], w["b"], w["w"]))
    return out


def _line_map(lines):
    by = {}
    for ln in lines or []:
        by[ln.get("i", 0)] = {
            "text": str(ln.get("text", "")),
            "a": float(ln.get("a", 0.0)),
            "b": float(ln.get("b", 0.0)),
            "section": str(ln.get("section", "")),
        }
    return by


def _audio(audio):
    if audio is None:
        return None
    x = np.array(audio, dtype=np.float64, copy=True)
    if x.ndim != 1:
        x = x.reshape(-1)
    return x


def _slice(x, sr, a, b):
    if x is None:
        return None
    i0 = max(0, int(round(a * sr)))
    i1 = min(x.size, int(round(b * sr)))
    if i1 <= i0:
        return x[0:0]
    return x[i0:i1]


def _rms(seg):
    if seg is None or seg.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(seg * seg)))


def _peak(seg):
    if seg is None or seg.size == 0:
        return 0.0
    return float(np.max(np.abs(seg)))


def _f0(seg, sr):
    if seg is None or seg.size < int(0.04 * sr):
        return None
    y = seg - float(np.mean(seg))
    if float(np.max(np.abs(y))) < 1e-4:
        return None
    n = int(y.size)
    nfft = 1
    while nfft < 2 * n:
        nfft *= 2
    spec = np.fft.rfft(y, nfft)
    ac = np.fft.irfft(spec * np.conjugate(spec), nfft)[:n]
    if ac[0] <= 1e-12:
        return None
    ac = ac / ac[0]
    lo = max(2, int(sr / 400.0))
    hi = min(n - 2, int(sr / 80.0))
    if hi <= lo:
        return None
    region = ac[lo : hi + 1]
    k = int(np.argmax(region))
    peak = float(region[k])
    if peak < 0.35:
        return None
    lag = lo + k
    if lag <= 0:
        return None
    return float(sr) / float(lag)


def _cv(vals):
    if len(vals) < 2:
        return 0.0
    m = sum(vals) / float(len(vals))
    if abs(m) < 1e-12:
        return 0.0
    var = sum((v - m) * (v - m) for v in vals) / float(len(vals))
    return math.sqrt(var) / abs(m)


def _std(vals):
    if len(vals) < 2:
        return 0.0
    m = sum(vals) / float(len(vals))
    var = sum((v - m) * (v - m) for v in vals) / float(len(vals))
    return math.sqrt(var)


def _item(kind, a, b, score, why, extra=None):
    row = {
        "kind": kind,
        "a": float(a),
        "b": float(b),
        "score": float(score),
        "why": why,
    }
    if extra:
        row.update(extra)
    return row


def _classify_pause(gap, left, right, lines, x, sr, params):
    dur_ms = (gap["b"] - gap["a"]) * 1000.0
    seg = _slice(x, sr, gap["a"], gap["b"])
    rms = _rms(seg)
    peak = _peak(seg)
    left_line = lines.get(left["line"], {})
    right_line = lines.get(right["line"], {})
    line_change = left["line"] != right["line"]
    section_change = left_line.get("section") != right_line.get("section") and bool(
        left_line or right_line
    )
    punch = (left["b"] - left["a"]) <= 0.22

    if x is not None and params["breath_min_ms"] <= dur_ms <= params["breath_max_ms"]:
        if params["breath_rms"] <= rms < params["speech_rms"] and peak < 0.28:
            return "breath", 0.82, "quiet noise %.0f ms between words" % dur_ms

    if (
        x is not None
        and punch
        and params["effect_min_ms"] <= dur_ms <= params["effect_max_ms"]
        and peak >= 0.32
        and rms < params["speech_rms"]
    ):
        return "effect", 0.78, "held gap %.0f ms after a short word, with a peak" % dur_ms

    if dur_ms >= params["thought_min_ms"] and (line_change or section_change or rms < params["breath_rms"]):
        why = "near-silent gap %.0f ms" % dur_ms
        if line_change:
            why = "line-end gap %.0f ms" % dur_ms
        return "thought", 0.80, why

    if x is None and params["breath_min_ms"] <= dur_ms <= params["breath_max_ms"]:
        return "breath", 0.60, "short gap %.0f ms, no audio to confirm breath" % dur_ms

    if params["effect_min_ms"] <= dur_ms <= params["effect_max_ms"] and punch:
        return "effect", 0.66, "held gap %.0f ms after a short word" % dur_ms

    if dur_ms < params["tight_ms"]:
        return "tight", 0.84, "gap only %.0f ms" % dur_ms

    return "plain", 0.58, "gap %.0f ms" % dur_ms


def _section_stats(words, x, sr):
    durs = []
    pitches = []
    louds = []
    for w in words:
        durs.append(max(0.0, w["b"] - w["a"]))
        seg = _slice(x, sr, w["a"], w["b"])
        if seg is not None:
            louds.append(_rms(seg))
            f0 = _f0(seg, sr)
            if f0 is not None:
                pitches.append(f0)
    return durs, pitches, louds


def doctor(words, lines, audio, sr, params=None):
    if sr not in ALLOWED_SR:
        raise ValueError("sample rate must be 16000 or 48000")
    params = clamp_params(params)
    wds = _copy_words(words)
    lmap = _line_map(lines)
    x = _audio(audio)

    pauses = []
    flags = []
    proposals = []

    for i in range(len(wds) - 1):
        left = wds[i]
        right = wds[i + 1]
        a = left["b"]
        b = right["a"]
        if b <= a:
            continue
        gap = {"a": a, "b": b}
        kind, score, why = _classify_pause(gap, left, right, lmap, x, sr, params)
        pauses.append(
            _item(
                kind,
                a,
                b,
                score,
                why,
                {"dur_ms": (b - a) * 1000.0},
            )
        )

        left_sec = lmap.get(left["line"], {}).get("section", "")
        right_sec = lmap.get(right["line"], {}).get("section", "")
        section_change = left_sec != right_sec and (left_sec or right_sec)
        dur_ms = (b - a) * 1000.0
        loose_lim = params["section_loose_ms"] if section_change else params["loose_ms"]

        if dur_ms + 1e-6 < params["tight_ms"] and kind != "breath":
            flags.append(
                _item("too_tight", a, b, 0.84, "words closer than %.0f ms" % params["tight_ms"])
            )
            target = params["target_tight_ms"] / 1000.0
            extra = target - (b - a)
            if extra > 0.01:
                proposals.append(
                    _item(
                        "lengthen_pause",
                        a,
                        b,
                        0.80,
                        "open this gap from %.0f ms to %.0f ms" % (dur_ms, params["target_tight_ms"]),
                        {"delta_s": extra},
                    )
                )
        elif dur_ms > loose_lim and kind != "effect":
            flags.append(
                _item("too_loose", a, b, 0.86, "dead air %.0f ms" % dur_ms)
            )
            if kind == "thought":
                keep = params["target_thought_ms"] / 1000.0
            elif kind == "breath":
                keep = params["target_breath_ms"] / 1000.0
            else:
                keep = params["target_thought_ms"] / 1000.0
            # Keep the tail of the pause; shorten from the middle of the silence.
            new_b = a + keep
            if new_b < b - 0.04:
                proposals.append(
                    _item(
                        "shorten_pause",
                        a,
                        b,
                        0.84,
                        "cut dead air from %.0f ms to %.0f ms" % (dur_ms, keep * 1000.0),
                        {"delta_s": -(b - new_b), "keep_s": keep},
                    )
                )

    # Monotony by section.
    sections = {}
    order = []
    for w in wds:
        sec = lmap.get(w["line"], {}).get("section", "") or ("line-%s" % w["line"])
        if sec not in sections:
            sections[sec] = []
            order.append(sec)
        sections[sec].append(w)

    section_rows = []
    need = int(params["min_words_mono"])
    for sec in order:
        group = sections[sec]
        durs, pitches, louds = _section_stats(group, x, sr)
        row = {
            "section": sec,
            "words": len(group),
            "speed_cv": _cv(durs),
            "pitch_std_hz": _std(pitches) if pitches else None,
            "loud_cv": _cv(louds) if louds else None,
        }
        section_rows.append(row)
        if len(group) < need:
            continue
        a = group[0]["a"]
        b = group[-1]["b"]
        if _cv(durs) < params["speed_cv"]:
            flags.append(
                _item(
                    "monotone_speed",
                    a,
                    b,
                    0.76,
                    "section '%s' word lengths barely change (cv %.3f)" % (sec, _cv(durs)),
                )
            )
        if x is not None and len(pitches) >= need and _std(pitches) < params["pitch_std_hz"]:
            flags.append(
                _item(
                    "monotone_pitch",
                    a,
                    b,
                    0.78,
                    "section '%s' pitch stays within %.1f Hz" % (sec, _std(pitches)),
                )
            )
        if x is not None and len(louds) >= need and _cv(louds) < params["loud_cv"]:
            flags.append(
                _item(
                    "monotone_loudness",
                    a,
                    b,
                    0.77,
                    "section '%s' loudness barely changes (cv %.3f)" % (sec, _cv(louds)),
                )
            )

    pauses = [p for p in pauses if p["score"] >= params["min_score"] or p["kind"] in ("tight", "plain")]
    flags.sort(key=lambda r: (r["a"], r["b"], r["kind"]))
    proposals.sort(key=lambda r: (r["a"], r["b"], r["kind"]))
    return {
        "pauses": pauses,
        "flags": flags,
        "proposals": proposals,
        "sections": section_rows,
        "params": params,
        "sr": sr,
    }
