"""Publish pack from spoken words only. Inputs are never changed."""

from __future__ import annotations

import math

PARAM_LIMITS = {
    "chapter_gap_s": (1.6, 0.6, 6.0),
    "search_limit": (8.0, 3.0, 20.0),
    "min_desc_words": (8.0, 3.0, 40.0),
}

STOP = {
    "a",
    "aaj",
    "hai",
    "hain",
    "hum",
    "ka",
    "ke",
    "ki",
    "ko",
    "mein",
    "tab",
    "the",
    "to",
    "jab",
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
            }
        )
    out.sort(key=lambda w: (w["a"], w["b"], w["w"]))
    return out


def _copy_lines(lines):
    out = []
    for ln in lines or []:
        out.append(
            {
                "i": ln.get("i", 0),
                "text": str(ln.get("text", "")),
                "a": _safe_float(ln.get("a", 0.0)),
                "b": _safe_float(ln.get("b", 0.0)),
                "section": str(ln.get("section", "")),
            }
        )
    out.sort(key=lambda ln: (ln["a"], ln["i"]))
    return out


def _stamp(t):
    if t < 0:
        t = 0.0
    ms = int(round(t * 1000.0))
    h = ms // 3600000
    ms -= h * 3600000
    m = ms // 60000
    ms -= m * 60000
    s = ms // 1000
    ms -= s * 1000
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def _srt(words, shift=0.0, clip_a=None, clip_b=None):
    kept = []
    for w in words:
        if clip_a is not None and w["b"] <= clip_a:
            continue
        if clip_b is not None and w["a"] >= clip_b:
            continue
        kept.append(w)
    groups = []
    cur = []
    for w in kept:
        if not cur:
            cur = [w]
            continue
        text_len = sum(len(x["raw"]) + 1 for x in cur) + len(w["raw"])
        span = w["b"] - cur[0]["a"]
        gap = w["a"] - cur[-1]["b"]
        same_line = w["line"] == cur[-1]["line"]
        if (not same_line) or text_len > 42 or span > 2.4 or gap > 0.55:
            groups.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        groups.append(cur)
    rows = []
    for n, group in enumerate(groups, start=1):
        a = group[0]["a"]
        b = group[-1]["b"]
        if clip_a is not None:
            a = max(0.0, a - clip_a)
            b = max(a + 0.04, min(b, clip_b if clip_b is not None else b) - clip_a)
        else:
            a = a - shift
            b = b - shift
        text = " ".join(x["raw"] for x in group)
        rows.append("%s\n%s --> %s\n%s\n" % (n, _stamp(a), _stamp(b), text))
    return "\n".join(rows)


def _chapters(words, lines, params):
    if not words:
        return []
    line_sec = {ln["i"]: ln["section"] for ln in lines}
    chapters = []
    start = 0
    for i in range(1, len(words) + 1):
        cut = i == len(words)
        if not cut:
            gap = words[i]["a"] - words[i - 1]["b"]
            sec_change = line_sec.get(words[i]["line"], "") != line_sec.get(words[i - 1]["line"], "")
            cut = gap >= params["chapter_gap_s"] or sec_change or words[i]["line"] != words[i - 1]["line"]
        if cut:
            chunk = words[start:i]
            title = " ".join(w["raw"] for w in chunk[:5])
            chapters.append(
                {
                    "a": chunk[0]["a"],
                    "b": chunk[-1]["b"],
                    "title": title,
                    "score": 0.82,
                    "why": "spoken words from %.2f s" % chunk[0]["a"],
                }
            )
            start = i
    return chapters


def _search_words(words, limit):
    counts = {}
    order = []
    for w in words:
        tok = w["w"]
        if not tok or tok in STOP or len(tok) < 3:
            continue
        if tok not in counts:
            counts[tok] = 0
            order.append(tok)
        counts[tok] += 1
    order.sort(key=lambda t: (-counts[t], t))
    return order[: int(limit)]


def _pinned(words, lines):
    spoken = [w["raw"] for w in words]
    # Prefer a spoken line that already asks something.
    for ln in lines:
        text = ln["text"].strip()
        toks = [_norm(t) for t in text.split()]
        if "kyun" in toks or "kya" in toks or "why" in toks or "how" in toks or text.endswith("?"):
            q = text if text.endswith("?") else text + "?"
            return q
    if spoken:
        take = spoken[:6]
        return " ".join(take) + "?"
    return ""


def pack(words, lines, shorts=None, title="", params=None):
    params = clamp_params(params)
    wds = _copy_words(words)
    lns = _copy_lines(lines)
    shorts = list(shorts or [])
    chapters = _chapters(wds, lns, params)
    search = _search_words(wds, params["search_limit"])
    desc_words = [w["raw"] for w in wds]
    description = " ".join(desc_words)
    pinned = _pinned(wds, lns)
    srt = _srt(wds)
    short_subs = {}
    for sh in shorts:
        name = str(sh.get("name", "short"))
        a = float(sh.get("a", 0.0))
        b = float(sh.get("b", a))
        short_subs[name] = _srt(wds, shift=a, clip_a=a, clip_b=b)

    checklist = []

    def row(item, ok, why):
        checklist.append({"item": item, "ok": bool(ok), "why": why, "score": 0.9 if ok else 0.4})

    row("title", bool(str(title).strip()), "title is set" if str(title).strip() else "title is missing")
    row("words", bool(wds), "spoken words present" if wds else "no spoken words")
    row("chapters", len(chapters) >= 1, "chapters built from speech" if chapters else "no chapters")
    row("subtitles", bool(srt), "roman subtitles built" if srt else "no subtitles")
    row(
        "description",
        len(desc_words) >= int(params["min_desc_words"]),
        "description uses spoken words" if desc_words else "description empty",
    )
    row("question", bool(pinned), "pinned question taken from speech" if pinned else "no question")
    row("shorts", True, "short subtitle shifts: %s" % len(short_subs))

    return {
        "chapters": chapters,
        "description": description,
        "search_words": search,
        "pinned_question": pinned,
        "subtitles_roman": srt,
        "shorts_subtitles": short_subs,
        "checklist": checklist,
        "params": params,
    }
