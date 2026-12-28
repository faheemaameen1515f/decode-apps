"""Minute-by-minute attention map. Inputs are never changed."""

from __future__ import annotations

import math

import numpy as np

PARAM_LIMITS = {
    "minute_s": (60.0, 30.0, 120.0),
    "answer_overlap": (0.40, 0.20, 0.90),
    "promise_overlap": (0.40, 0.20, 0.90),
    "news_low": (0.28, 0.10, 0.50),
    "stretch_s": (45.0, 20.0, 120.0),
    "window_s": (10.0, 5.0, 20.0),
    "repeat_gap_s": (8.0, 3.0, 40.0),
    "picture_news": (0.12, 0.04, 0.40),
    "fps": (2.0, 0.01, 30.0),
    "min_score": (0.50, 0.20, 0.90),
}

ALLOWED_SR = (16000, 48000)

STOP = {
    "a",
    "aaj",
    "an",
    "and",
    "hai",
    "hain",
    "hum",
    "i",
    "is",
    "ka",
    "ke",
    "ki",
    "ko",
    "mein",
    "of",
    "the",
    "to",
    "we",
    "yeh",
    "ye",
    "hai?",
}

QUESTION = {
    "kyun",
    "kyon",
    "kya",
    "kaise",
    "kab",
    "kahan",
    "kaun",
    "why",
    "how",
    "what",
    "when",
    "where",
    "who",
}

PROMISE_MARK = {
    "bataunga",
    "bataungi",
    "bataenge",
    "samjhenge",
    "samjhaunga",
    "dekhenge",
    "will",
    "today",
}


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
    return "".join(ch for ch in str(w).lower() if ch.isalnum() or ch == "?")


def _token(w):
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
                "w": _token(item.get("w", "")),
                "raw": str(item.get("w", "")),
                "a": _safe_float(item.get("a", 0.0)),
                "b": _safe_float(item.get("b", 0.0)),
                "line": item.get("line", 0),
                "conf": _safe_float(item.get("conf", 1.0), 1.0),
            }
        )
    out.sort(key=lambda w: (w["a"], w["b"], w["w"]))
    return out


def _copy_lines(lines):
    out = []
    for ln in lines or []:
        text = str(ln.get("text", ""))
        out.append(
            {
                "i": ln.get("i", 0),
                "text": text,
                "a": _safe_float(ln.get("a", 0.0)),
                "b": _safe_float(ln.get("b", 0.0)),
                "section": str(ln.get("section", "")),
                "toks": [_token(t) for t in text.split() if _token(t)],
            }
        )
    out.sort(key=lambda ln: (ln["a"], ln["i"]))
    return out


def _content(toks):
    return [t for t in toks if t and t not in STOP and t not in QUESTION and t not in PROMISE_MARK]


def _overlap(a, b):
    sa = set(a)
    sb = set(b)
    if not sa:
        return 0.0
    return len(sa & sb) / float(len(sa))


def _gray(frame):
    arr = np.array(frame, dtype=np.float64, copy=True)
    if arr.ndim == 3:
        arr = arr.mean(axis=2)
    if arr.ndim != 2 or arr.size == 0:
        return None
    h, w = arr.shape
    step_h = max(1, h // 16)
    step_w = max(1, w // 16)
    return arr[::step_h, ::step_w]


def _read_frames(frames, fps):
    rows = []
    if frames is None:
        return rows
    prev = None
    idx = 0
    for item in frames:
        t = None
        pic = item
        if isinstance(item, dict):
            pic = item.get("frame", item.get("pic"))
            if "t" in item:
                t = float(item["t"])
        if t is None:
            t = idx / float(fps)
        g = _gray(pic)
        change = 0.0
        if prev is not None and g is not None and prev.shape == g.shape:
            scale = 255.0
            peak = max(float(np.max(np.abs(g))), float(np.max(np.abs(prev))))
            if peak <= 1.5:
                scale = 1.0
            change = float(np.mean(np.abs(g - prev))) / scale
            if change > 1.0:
                change = 1.0
        rows.append({"t": t, "change": change})
        if g is not None:
            prev = g
        idx += 1
    return rows


def _loudness_minutes(audio, sr, n_min, minute_s):
    out = [0.0] * n_min
    if audio is None:
        return out
    x = np.array(audio, dtype=np.float64, copy=True)
    if x.ndim != 1:
        x = x.reshape(-1)
    for i in range(n_min):
        a = int(i * minute_s * sr)
        b = int(min(x.size, (i + 1) * minute_s * sr))
        if b > a:
            sl = x[a:b]
            out[i] = float(np.sqrt(np.mean(sl * sl)))
    return out


def _finding(kind, a, b, score, why, extra=None):
    row = {"kind": kind, "a": float(a), "b": float(b), "score": float(score), "why": why}
    if extra:
        row.update(extra)
    return row


def map_video(words, lines, audio, sr, cuts=None, frames=None, fps=None, params=None):
    if sr not in ALLOWED_SR:
        raise ValueError("sample rate must be 16000 or 48000")
    params = clamp_params(params)
    if fps is None:
        fps = params["fps"]
    else:
        try:
            fps = float(fps)
        except (TypeError, ValueError):
            fps = params["fps"]
        if not math.isfinite(fps) or fps <= 0:
            fps = params["fps"]

    wds = _copy_words(words)
    lns = _copy_lines(lines)
    cut_times = []
    for c in cuts or []:
        try:
            cut_times.append(float(c))
        except (TypeError, ValueError):
            continue
    cut_times.sort()
    pic = _read_frames(frames, fps)

    end = 0.0
    if wds:
        end = max(end, max(w["b"] for w in wds))
    if lns:
        end = max(end, max(ln["b"] for ln in lns))
    if cut_times:
        end = max(end, cut_times[-1])
    if pic:
        end = max(end, pic[-1]["t"])
    if audio is not None:
        try:
            end = max(end, len(audio) / float(sr))
        except TypeError:
            pass

    minute_s = params["minute_s"]
    n_min = int(math.ceil(end / minute_s)) if end > 0 else 0
    loud = _loudness_minutes(audio, sr, n_min, minute_s)

    questions = []
    promises = []
    for ln in lns:
        raw = ln["text"]
        toks = ln["toks"]
        is_q = raw.strip().endswith("?") or any(t in QUESTION for t in toks)
        if is_q:
            content = _content(toks)
            later = [w["w"] for w in wds if w["a"] >= ln["b"] - 1e-6]
            ov = _overlap(content, later)
            answered = bool(content) and ov >= params["answer_overlap"]
            questions.append(
                {
                    "text": raw,
                    "a": ln["a"],
                    "b": ln["b"],
                    "answered": answered,
                    "overlap": ov,
                    "score": 0.84 if answered else 0.80,
                    "why": (
                        "later speech shares %.0f%% of the question words" % (ov * 100.0)
                        if answered
                        else "no later overlap with the question words"
                    ),
                }
            )
        hook = ln["section"] == "hook" or ln["a"] < 20.0
        promise = hook and (
            ("aaj" in toks and "hum" in toks)
            or any(t in PROMISE_MARK for t in toks)
            or ("i" in toks and "will" in toks)
            or ("today" in toks and "we" in toks)
        )
        if promise:
            content = _content(toks)
            later = [w["w"] for w in wds if w["a"] >= ln["b"] - 1e-6]
            ov = _overlap(content, later)
            kept = bool(content) and ov >= params["promise_overlap"]
            promises.append(
                {
                    "text": raw,
                    "a": ln["a"],
                    "b": ln["b"],
                    "kept": kept,
                    "overlap": ov,
                    "score": 0.83 if kept else 0.79,
                    "why": (
                        "later speech returns %.0f%% of the promise words" % (ov * 100.0)
                        if kept
                        else "promise words do not return later"
                    ),
                }
            )

    # Repeated ideas: same content pair far apart.
    repeats = []
    pairs = []
    for i in range(len(wds) - 1):
        a = wds[i]["w"]
        b = wds[i + 1]["w"]
        if a in STOP or b in STOP or not a or not b:
            continue
        pairs.append((a, b, wds[i]["a"], wds[i + 1]["b"]))
    seen = {}
    reported = set()
    for a, b, t0, t1 in pairs:
        key = a + " " + b
        if key in seen and t0 - seen[key] >= params["repeat_gap_s"] and key not in reported:
            repeats.append(
                _finding(
                    "repeated_idea",
                    seen[key],
                    t1,
                    0.78,
                    "idea '%s' comes back after %.1f s" % (key, t0 - seen[key]),
                    {"idea": key},
                )
            )
            reported.add(key)
        if key not in seen:
            seen[key] = t0

    minutes = []
    seen_content = set()
    for i in range(n_min):
        a = i * minute_s
        b = min(end, (i + 1) * minute_s)
        in_words = [w for w in wds if w["b"] > a and w["a"] < b]
        content = _content([w["w"] for w in in_words])
        new = [t for t in content if t not in seen_content]
        news_words = (len(set(new)) / float(len(set(content)))) if content else 0.0
        for t in content:
            seen_content.add(t)
        cuts_here = [c for c in cut_times if a <= c < b]
        pic_here = [p["change"] for p in pic if a <= p["t"] < b]
        pic_score = max(pic_here) if pic_here else 0.0
        news = news_words
        if cuts_here:
            news = max(news, 0.55)
        if pic_score >= params["picture_news"]:
            news = max(news, min(1.0, 0.40 + pic_score))
        repeat = 0.0
        if content:
            repeat = 1.0 - news_words
        q_open = sum(1 for q in questions if q["a"] < b and not q["answered"])
        p_open = sum(1 for p in promises if p["a"] < b and not p["kept"])
        why = "new words %.0f%%" % (news_words * 100.0)
        if cuts_here:
            why += ", %s cut(s)" % len(cuts_here)
        if pic_score >= params["picture_news"]:
            why += ", picture change %.2f" % pic_score
        minutes.append(
            {
                "i": i,
                "a": a,
                "b": b,
                "questions_open": q_open,
                "promises_open": p_open,
                "news": float(news),
                "repeat": float(repeat),
                "cuts": len(cuts_here),
                "picture_change": float(pic_score),
                "loudness": float(loud[i]),
                "score": 0.75,
                "why": why,
            }
        )

    stretches = []
    win = params["window_s"]
    n_win = int(math.ceil(end / win)) if end > 0 else 0
    seen_w = set()
    run_a = None
    last_low_b = None
    for i in range(n_win):
        a = i * win
        b = min(end, (i + 1) * win)
        in_words = [w for w in wds if w["b"] > a and w["a"] < b]
        content = _content([w["w"] for w in in_words])
        new = [t for t in content if t not in seen_w]
        news_words = (len(set(new)) / float(len(set(content)))) if content else 0.0
        for t in content:
            seen_w.add(t)
        cuts_here = [c for c in cut_times if a <= c < b]
        pic_here = [p["change"] for p in pic if a <= p["t"] < b]
        pic_score = max(pic_here) if pic_here else 0.0
        news = news_words
        if cuts_here:
            news = max(news, 0.55)
        if pic_score >= params["picture_news"]:
            news = max(news, min(1.0, 0.40 + pic_score))
        # An empty window after speech has started is also without news.
        low = news < params["news_low"]
        if low:
            if run_a is None:
                run_a = a
            last_low_b = b
        elif run_a is not None:
            if last_low_b - run_a >= params["stretch_s"]:
                stretches.append(
                    _finding(
                        "no_news",
                        run_a,
                        last_low_b,
                        0.80,
                        "no new words, cuts, or picture change for %.0f s" % (last_low_b - run_a),
                    )
                )
            run_a = None
            last_low_b = None
    if run_a is not None and last_low_b is not None and last_low_b - run_a >= params["stretch_s"]:
        stretches.append(
            _finding(
                "no_news",
                run_a,
                last_low_b,
                0.80,
                "no new words, cuts, or picture change for %.0f s" % (last_low_b - run_a),
            )
        )

    chart = {
        "t": [m["a"] for m in minutes],
        "news": [m["news"] for m in minutes],
        "repeat": [m["repeat"] for m in minutes],
        "questions_open": [m["questions_open"] for m in minutes],
        "promises_open": [m["promises_open"] for m in minutes],
        "loudness": [m["loudness"] for m in minutes],
        "picture_change": [m["picture_change"] for m in minutes],
        "cuts": [m["cuts"] for m in minutes],
    }
    return {
        "minutes": minutes,
        "questions": questions,
        "promises": promises,
        "stretches_without_news": stretches,
        "repeated_ideas": repeats,
        "chart": chart,
        "params": params,
        "sr": sr,
        "fps": fps,
    }
