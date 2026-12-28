"""Hard-case tests for Y5 pace doctor. Standard library only."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pace  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _words(items):
    out = []
    for w, a, b, line in items:
        out.append({"w": w, "a": a, "b": b, "line": line, "conf": 0.9})
    return out


def _silence(sr, seconds, noise=0.0, seed=1):
    n = int(round(sr * seconds))
    out = [0.0] * n
    state = seed & 0x7FFFFFFF
    for i in range(n):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        out[i] = noise * ((state / 2147483647.0) * 2.0 - 1.0)
    return out


def _put_tone(audio, sr, a, b, f, amp):
    i0 = int(round(a * sr))
    i1 = int(round(b * sr))
    for i in range(i0, min(len(audio), i1)):
        audio[i] = amp * math.sin(2.0 * math.pi * f * i / sr)


def _put_noise(audio, sr, a, b, amp, seed):
    i0 = int(round(a * sr))
    i1 = int(round(b * sr))
    state = seed & 0x7FFFFFFF
    for i in range(i0, min(len(audio), i1)):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        audio[i] = amp * ((state / 2147483647.0) * 2.0 - 1.0)


def _kinds(result):
    return [p["kind"] for p in result["pauses"]]


def _flags(result):
    return [f["kind"] for f in result["flags"]]


def test_pause_kinds():
    sr = 16000
    audio = _silence(sr, 3.2, noise=0.001)
    words = _words(
        [
            ("aaj", 0.10, 0.35, 0),
            ("hum", 0.55, 0.80, 0),
            ("sochte", 1.55, 1.90, 1),
            ("hain", 2.20, 2.45, 1),
        ]
    )
    lines = [
        {"i": 0, "text": "aaj hum", "a": 0.10, "b": 0.80, "section": "hook"},
        {"i": 1, "text": "sochte hain", "a": 1.55, "b": 2.45, "section": "body"},
    ]
    _put_tone(audio, sr, 0.10, 0.35, 180.0, 0.22)
    _put_noise(audio, sr, 0.35, 0.55, 0.035, 4)
    _put_tone(audio, sr, 0.55, 0.80, 190.0, 0.22)
    _put_tone(audio, sr, 1.55, 1.90, 170.0, 0.22)
    _put_tone(audio, sr, 2.20, 2.45, 175.0, 0.22)
    src = list(audio)
    r = pace.doctor(words, lines, audio, sr)
    if audio != src:
        _fail("audio mutated")
    kinds = _kinds(r)
    if "breath" not in kinds:
        _fail("breath pause missed: %s" % r["pauses"])
    if "thought" not in kinds:
        _fail("thought pause missed: %s" % r["pauses"])
    for p in r["pauses"]:
        if "why" not in p or "score" not in p:
            _fail("pause missing why/score: %s" % p)


def test_effect_pause():
    sr = 16000
    audio = _silence(sr, 1.6, noise=0.001)
    words = _words([("ruk", 0.10, 0.28, 0), ("jao", 0.78, 1.05, 0)])
    lines = [{"i": 0, "text": "ruk jao", "a": 0.10, "b": 1.05, "section": "hook"}]
    _put_tone(audio, sr, 0.10, 0.28, 200.0, 0.28)
    audio[int(0.50 * sr)] = 0.55
    _put_tone(audio, sr, 0.78, 1.05, 160.0, 0.20)
    r = pace.doctor(words, lines, audio, sr)
    if "effect" not in _kinds(r):
        _fail("effect pause missed: %s" % r["pauses"])


def test_too_tight_and_too_loose():
    sr = 16000
    tight_audio = _silence(sr, 1.0, noise=0.001)
    tight_words = _words(
        [
            ("ek", 0.05, 0.20, 0),
            ("do", 0.22, 0.36, 0),
            ("teen", 0.38, 0.54, 0),
            ("char", 0.56, 0.70, 0),
        ]
    )
    tight_lines = [{"i": 0, "text": "ek do teen char", "a": 0.05, "b": 0.70, "section": "body"}]
    for w in tight_words:
        _put_tone(tight_audio, sr, w["a"], w["b"], 180.0, 0.2)
    rt = pace.doctor(tight_words, tight_lines, tight_audio, sr)
    if "too_tight" not in _flags(rt):
        _fail("too tight missed: %s" % rt["flags"])
    for prop in rt["proposals"]:
        if prop["kind"] not in ("lengthen_pause", "shorten_pause"):
            _fail("proposal touches more than a pause: %s" % prop)
        if prop.get("word") is not None:
            _fail("proposal names a word: %s" % prop)

    loose_audio = _silence(sr, 3.0, noise=0.001)
    loose_words = _words([("pehle", 0.10, 0.40, 0), ("baad", 2.10, 2.40, 0)])
    loose_lines = [{"i": 0, "text": "pehle baad", "a": 0.10, "b": 2.40, "section": "body"}]
    _put_tone(loose_audio, sr, 0.10, 0.40, 180.0, 0.2)
    _put_tone(loose_audio, sr, 2.10, 2.40, 180.0, 0.2)
    rl = pace.doctor(loose_words, loose_lines, loose_audio, sr)
    if "too_loose" not in _flags(rl):
        _fail("too loose missed: %s" % rl["flags"])
    shorts = [p for p in rl["proposals"] if p["kind"] == "shorten_pause"]
    if not shorts:
        _fail("no shorten proposal for dead air: %s" % rl["proposals"])
    for p in shorts:
        if p["b"] <= p["a"]:
            _fail("bad pause span: %s" % p)
        # Proposal must sit inside the gap, never on a word.
        if p["a"] < 0.40 - 1e-6 or p["b"] > 2.10 + 1e-6:
            _fail("shorten proposal touches a word: %s" % p)


def test_normal_breath_not_flagged():
    sr = 16000
    audio = _silence(sr, 1.4, noise=0.001)
    words = _words([("theek", 0.10, 0.40, 0), ("hai", 0.62, 0.88, 0)])
    lines = [{"i": 0, "text": "theek hai", "a": 0.10, "b": 0.88, "section": "hook"}]
    _put_tone(audio, sr, 0.10, 0.40, 180.0, 0.2)
    _put_noise(audio, sr, 0.40, 0.62, 0.03, 9)
    _put_tone(audio, sr, 0.62, 0.88, 180.0, 0.2)
    r = pace.doctor(words, lines, audio, sr)
    bad = [f for f in r["flags"] if f["kind"] in ("too_tight", "too_loose")]
    if bad:
        _fail("normal breath flagged: %s" % bad)
    cuts = [p for p in r["proposals"] if p["kind"] == "shorten_pause"]
    if cuts:
        _fail("normal breath shortened: %s" % cuts)


def test_monotony_by_section():
    sr = 16000
    # Monotone: 8 equal words, same pitch, same loudness.
    audio = _silence(sr, 3.4, noise=0.001)
    words = []
    t = 0.10
    for i in range(8):
        words.append({"w": "w%d" % i, "a": t, "b": t + 0.22, "line": 0, "conf": 0.9})
        _put_tone(audio, sr, t, t + 0.22, 180.0, 0.20)
        t += 0.34
    lines = [{"i": 0, "text": " ".join(w["w"] for w in words), "a": 0.10, "b": t, "section": "body"}]
    r = pace.doctor(words, lines, audio, sr)
    flags = set(_flags(r))
    if "monotone_speed" not in flags:
        _fail("monotone speed missed: %s" % r["flags"])
    if "monotone_pitch" not in flags:
        _fail("monotone pitch missed: %s" % r["flags"])
    if "monotone_loudness" not in flags:
        _fail("monotone loudness missed: %s" % r["flags"])

    # Varied: changing length, pitch, loudness.
    audio2 = _silence(sr, 4.2, noise=0.001)
    words2 = []
    t = 0.10
    pitches = [140.0, 190.0, 160.0, 220.0, 150.0, 200.0, 175.0, 210.0]
    amps = [0.12, 0.28, 0.16, 0.30, 0.14, 0.26, 0.18, 0.24]
    durs = [0.16, 0.30, 0.20, 0.34, 0.18, 0.28, 0.22, 0.32]
    for i in range(8):
        words2.append({"w": "v%d" % i, "a": t, "b": t + durs[i], "line": 0, "conf": 0.9})
        _put_tone(audio2, sr, t, t + durs[i], pitches[i], amps[i])
        t += durs[i] + 0.12
    lines2 = [{"i": 0, "text": " ".join(w["w"] for w in words2), "a": 0.10, "b": t, "section": "body"}]
    r2 = pace.doctor(words2, lines2, audio2, sr)
    flags2 = set(_flags(r2))
    for bad in ("monotone_speed", "monotone_pitch", "monotone_loudness"):
        if bad in flags2:
            _fail("varied section called %s: %s" % (bad, r2["flags"]))


def test_proposals_never_touch_words():
    sr = 16000
    audio = _silence(sr, 2.6, noise=0.001)
    words = _words([("sun", 0.10, 0.40, 0), ("lo", 1.80, 2.10, 0)])
    lines = [{"i": 0, "text": "sun lo", "a": 0.10, "b": 2.10, "section": "body"}]
    _put_tone(audio, sr, 0.10, 0.40, 180.0, 0.2)
    _put_tone(audio, sr, 1.80, 2.10, 180.0, 0.2)
    before = [dict(w) for w in words]
    r = pace.doctor(words, lines, audio, sr)
    if words != before:
        _fail("words mutated")
    for p in r["proposals"]:
        for w in words:
            overlap = min(p["b"], w["b"]) - max(p["a"], w["a"])
            if overlap > 1e-4:
                _fail("proposal overlaps word %s with %s" % (w, p))


def test_edges_and_determinism():
    r = pace.doctor([], [], None, 16000)
    if r["pauses"] or r["proposals"]:
        _fail("empty input invented work")
    words = _words([("haan", 0.0, 0.2, 0)])
    a = pace.doctor(words, [], None, 16000)
    b = pace.doctor(words, [], None, 16000)
    if a["pauses"] != b["pauses"] or a["proposals"] != b["proposals"]:
        _fail("not deterministic")
    wcopy = [dict(words[0])]
    pace.doctor(words, [], None, 16000)
    if words != wcopy:
        _fail("words mutated")
    try:
        pace.doctor(words, [], None, 123)
        _fail("bad sr should raise")
    except ValueError:
        pass


def test_precision_recall():
    sr = 16000
    cases = []

    # good breath
    audio = _silence(sr, 1.2, noise=0.001)
    words = _words([("ab", 0.10, 0.32, 0), ("dekho", 0.54, 0.86, 0)])
    lines = [{"i": 0, "text": "ab dekho", "a": 0.10, "b": 0.86, "section": "hook"}]
    _put_tone(audio, sr, 0.10, 0.32, 180.0, 0.2)
    _put_noise(audio, sr, 0.32, 0.54, 0.03, 2)
    _put_tone(audio, sr, 0.54, 0.86, 180.0, 0.2)
    cases.append((words, lines, audio, set(), True))

    # dead air
    audio = _silence(sr, 2.8, noise=0.001)
    words = _words([("ruk", 0.10, 0.35, 0), ("jao", 2.00, 2.30, 0)])
    lines = [{"i": 0, "text": "ruk jao", "a": 0.10, "b": 2.30, "section": "body"}]
    _put_tone(audio, sr, 0.10, 0.35, 180.0, 0.2)
    _put_tone(audio, sr, 2.00, 2.30, 180.0, 0.2)
    cases.append((words, lines, audio, {"too_loose"}, False))

    # jammed words
    audio = _silence(sr, 0.9, noise=0.001)
    words = _words(
        [("ek", 0.05, 0.18, 0), ("do", 0.20, 0.33, 0), ("teen", 0.35, 0.50, 0), ("char", 0.52, 0.66, 0)]
    )
    lines = [{"i": 0, "text": "ek do teen char", "a": 0.05, "b": 0.66, "section": "body"}]
    for w in words:
        _put_tone(audio, sr, w["a"], w["b"], 180.0, 0.2)
    cases.append((words, lines, audio, {"too_tight"}, False))

    tp = fp = fn = 0
    for words, lines, audio, truth, clean in cases:
        r = pace.doctor(words, lines, audio, sr)
        got = set(_flags(r)) & {"too_tight", "too_loose"}
        if truth:
            if got & truth:
                tp += 1
            else:
                fn += 1
        else:
            if got:
                fp += 1
            if clean and any(p["kind"] == "shorten_pause" for p in r["proposals"]):
                fp += 1
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = tp / float(tp + fn) if (tp + fn) else 1.0
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("precision/recall too low: %s %s" % (prec, rec))


def _run():
    tests = [
        test_pause_kinds,
        test_effect_pause,
        test_too_tight_and_too_loose,
        test_normal_breath_not_flagged,
        test_monotony_by_section,
        test_proposals_never_touch_words,
        test_edges_and_determinism,
        test_precision_recall,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as exc:
            failed += 1
            print("FAIL", fn.__name__, ":", exc)
    if failed:
        print("%s failed" % failed)
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(_run())
