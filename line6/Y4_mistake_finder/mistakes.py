"""Find retake mistakes from words and audio. Inputs are never changed."""

from __future__ import annotations

import math

import numpy as np

PARAM_LIMITS = {
    "min_conf": (0.45, 0.20, 0.90),
    "again_score": (0.86, 0.50, 0.99),
    "repeat_score": (0.80, 0.50, 0.99),
    "cough_rms": (0.08, 0.02, 0.40),
    "breath_rms": (0.018, 0.005, 0.08),
    "smack_peak": (0.35, 0.10, 0.95),
    "breath_min_ms": (80.0, 40.0, 250.0),
    "cough_min_ms": (40.0, 20.0, 150.0),
    "cough_max_ms": (220.0, 80.0, 500.0),
}

ALLOWED_SR = (16000, 48000)

AGAIN = {
    "again",
    "dobara",
    "dobarah",
    "phir",
    "phirse",
    "sorry",
    "wait",
    "ruko",
    "once",
    "repeat",
    "matlab",
}
AGAIN_PHRASES = (
    ("phir", "se"),
    ("ek", "baar"),
    ("once", "more"),
    ("ek", "minute"),
)
OFF_TOPIC = {
    "hold",
    "camera",
    "theek",
    "light",
    "mic",
    "cut",
    "bhai",
    "yaar",
    "hello",
    "check",
}
OFF_PHRASES = (("hold", "on"), ("ek", "minute"), ("camera", "theek"))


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


def _norm(w):
    return "".join(ch for ch in str(w).lower() if ch.isalnum())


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
        out.append(
            {
                "w": _norm(item.get("w", "")),
                "raw": str(item.get("w", "")),
                "a": _safe_float(item.get("a", 0.0)),
                "b": _safe_float(item.get("b", 0.0)),
                "line": item.get("line", 0),
                "conf": _safe_float(item.get("conf", 1.0), 1.0),
            }
        )
    return out


def _line_tokens(lines):
    by = {}
    for ln in lines or []:
        text = str(ln.get("text", ""))
        toks = [_norm(t) for t in text.split() if _norm(t)]
        by[ln.get("i", 0)] = toks
    return by


def _span(cls, a, b, score, why):
    return {
        "class": cls,
        "a": float(a),
        "b": float(b),
        "confidence": float(score),
        "why": why,
        "score": float(score),
    }


def _intentional_repeat(words, line_toks):
    """Two complete copies of the same line, back to back, are kept."""
    kept = set()
    n = len(words)
    i = 0
    while i < n:
        line = words[i]["line"]
        toks = line_toks.get(line) or []
        if len(toks) < 3:
            i += 1
            continue
        seq = [words[k]["w"] for k in range(i, min(n, i + len(toks)))]
        if seq == toks:
            j = i + len(toks)
            if j + len(toks) <= n:
                seq2 = [words[k]["w"] for k in range(j, j + len(toks))]
                if seq2 == toks:
                    for k in range(i, j + len(toks)):
                        kept.add(k)
                    i = j + len(toks)
                    continue
        i += 1
    return kept


def _find_word_mistakes(words, lines, params):
    spans = []
    line_toks = _line_tokens(lines)
    kept = _intentional_repeat(words, line_toks)
    n = len(words)
    used = set()

    # Again words and short phrases.
    i = 0
    while i < n:
        w = words[i]["w"]
        hit = None
        if w in AGAIN:
            hit = (i, i + 1, w)
        for a, b in AGAIN_PHRASES:
            if i + 1 < n and words[i]["w"] == a and words[i + 1]["w"] == b:
                hit = (i, i + 2, a + " " + b)
        if hit:
            a, b, label = hit
            spans.append(
                _span(
                    "again_word",
                    words[a]["a"],
                    words[b - 1]["b"],
                    params["again_score"],
                    "again word '%s'" % label,
                )
            )
            for k in range(a, b):
                used.add(k)
            i = b
            continue
        i += 1

    # Off-topic words and phrases, if they are not in the line text.
    script = set()
    for toks in line_toks.values():
        script.update(toks)
    i = 0
    while i < n:
        if i in used or i in kept:
            i += 1
            continue
        phrase = None
        for a, b in OFF_PHRASES:
            if i + 1 < n and words[i]["w"] == a and words[i + 1]["w"] == b:
                phrase = (i, i + 2, a + " " + b)
        w = words[i]["w"]
        if phrase:
            a, b, label = phrase
            spans.append(
                _span("off_topic", words[a]["a"], words[b - 1]["b"], 0.84, "off-topic phrase '%s'" % label)
            )
            for k in range(a, b):
                used.add(k)
            i = b
            continue
        if w in OFF_TOPIC and w not in script:
            spans.append(
                _span("off_topic", words[i]["a"], words[i]["b"], 0.78, "off-topic word '%s'" % w)
            )
            used.add(i)
        i += 1

    # Repeated beginnings and false starts: same 2+ word prefix later, first copy shorter.
    i = 0
    while i < n - 1:
        if i in kept or i in used:
            i += 1
            continue
        # Look ahead for a restart of words[i:i+2]
        prefix = [words[i]["w"], words[i + 1]["w"]]
        found = None
        for j in range(i + 2, min(n - 1, i + 10)):
            if [words[j]["w"], words[j + 1]["w"]] == prefix:
                found = j
                break
        if found is not None:
            # If the first run is a complete line and the second is too, keep both.
            line = words[i]["line"]
            toks = line_toks.get(line) or []
            first = [words[k]["w"] for k in range(i, found)]
            if toks and first == toks and found + len(toks) <= n:
                second = [words[k]["w"] for k in range(found, found + len(toks))]
                if second == toks:
                    i = found
                    continue
            # False start if the first run is shorter than the later run.
            later_len = 0
            k = found
            while k < n and later_len < len(first) + 3:
                later_len += 1
                k += 1
            cls = "false_start" if len(first) <= 3 else "repeat_begin"
            toks_here = line_toks.get(words[i]["line"]) or []
            # A restart of the line opening after the take already moved on.
            if toks_here and prefix == toks_here[:2] and len(first) > 2:
                cls = "restart_middle"
            elif i > 0 and words[i]["line"] == words[i - 1]["line"]:
                if not toks_here or words[i]["w"] != toks_here[0]:
                    cls = "restart_middle"
            spans.append(
                _span(
                    cls,
                    words[i]["a"],
                    words[found - 1]["b"],
                    params["repeat_score"],
                    "prefix '%s' starts again at %.2f s" % (" ".join(prefix), words[found]["a"]),
                )
            )
            for k in range(i, found):
                used.add(k)
            i = found
            continue
        i += 1

    # Single word repeated immediately: "the the"
    for i in range(n - 1):
        if i in used or i in kept:
            continue
        if words[i]["w"] and words[i]["w"] == words[i + 1]["w"]:
            spans.append(
                _span(
                    "repeat_begin",
                    words[i]["a"],
                    words[i]["b"],
                    0.74,
                    "word '%s' said twice" % words[i]["w"],
                )
            )
    return spans


def _audio_events(audio, sr, words, params):
    spans = []
    if audio is None:
        return spans
    x = np.array(audio, dtype=np.float64, copy=True)
    if x.ndim != 1:
        x = x.reshape(-1)
    n = x.size
    if n < 8:
        return spans
    # Word mask.
    mask = np.zeros(n, dtype=np.bool_)
    for w in words:
        a = max(0, int(w["a"] * sr))
        b = min(n, int(w["b"] * sr))
        mask[a:b] = True

    win = max(8, int(0.010 * sr))
    hop = max(4, int(0.005 * sr))
    frames = []
    i = 0
    while i + win <= n:
        sl = x[i : i + win]
        rms = float(np.sqrt(np.mean(sl * sl)))
        peak = float(np.max(np.abs(sl)))
        spoken = bool(np.any(mask[i : i + win]))
        frames.append((i, rms, peak, spoken))
        i += hop

    # Lip smack: isolated peak in a pause, very short.
    ax = np.abs(x)
    mid = ax[1:-1]
    hit = (
        (~mask[1:-1])
        & (mid >= params["smack_peak"])
        & (mid > 3.0 * ax[:-2])
        & (mid > 3.0 * ax[2:])
    )
    idxs = np.flatnonzero(hit) + 1
    last = -10
    for i in idxs:
        i = int(i)
        if i <= last + 2:
            continue
        spans.append(
            _span("lip_smack", i / float(sr), (i + 1) / float(sr), 0.80, "short spike in a pause")
        )
        last = i

    # Group pause frames into breath / cough.
    i = 0
    while i < len(frames):
        idx, rms, peak, spoken = frames[i]
        if spoken or rms < params["breath_rms"] * 0.6:
            i += 1
            continue
        j = i
        peak_max = peak
        rms_max = rms
        while j < len(frames) and (not frames[j][3]) and frames[j][1] >= params["breath_rms"] * 0.5:
            peak_max = max(peak_max, frames[j][2])
            rms_max = max(rms_max, frames[j][1])
            j += 1
        a = frames[i][0] / float(sr)
        b = min(n, frames[j - 1][0] + win) / float(sr)
        dur_ms = (b - a) * 1000.0
        if params["cough_min_ms"] <= dur_ms <= params["cough_max_ms"] and rms_max >= params["cough_rms"]:
            spans.append(_span("cough", a, b, 0.82, "loud broadband burst %.0f ms in a pause" % dur_ms))
        elif dur_ms >= params["breath_min_ms"] and rms_max >= params["breath_rms"] and rms_max < params["cough_rms"]:
            spans.append(_span("breath", a, b, 0.76, "quiet noise %.0f ms in a pause" % dur_ms))
        i = max(j, i + 1)
    return spans


def find(words, lines, audio, sr, params=None):
    if sr not in ALLOWED_SR:
        raise ValueError("sample rate must be 16000 or 48000")
    params = clamp_params(params)
    w = _copy_words(words)
    spans = _find_word_mistakes(w, lines or [], params)
    spans.extend(_audio_events(audio, sr, w, params))
    spans.sort(key=lambda s: (s["a"], s["b"], s["class"]))
    # Drop very low confidence.
    spans = [s for s in spans if s["confidence"] >= params["min_conf"]]
    proposals = [
        {
            "kind": s["class"],
            "a": s["a"],
            "b": s["b"],
            "score": s["score"],
            "why": s["why"],
        }
        for s in spans
    ]
    return {"spans": spans, "proposals": proposals, "params": params, "sr": sr}
