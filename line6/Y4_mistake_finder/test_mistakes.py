"""Hard-case tests for Y4 mistake finder. Standard library only."""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import mistakes  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _words(items):
    out = []
    for w, a, b, line in items:
        out.append({"w": w, "a": a, "b": b, "line": line, "conf": 0.9})
    return out


def _silence(sr, seconds, noise=0.0, seed=1):
    n = int(sr * seconds)
    out = [0.0] * n
    state = seed & 0x7FFFFFFF
    for i in range(n):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        out[i] = noise * ((state / 2147483647.0) * 2.0 - 1.0)
    return out


def _tone(sr, seconds, f=180.0, amp=0.2):
    n = int(sr * seconds)
    out = [0.0] * n
    for i in range(n):
        out[i] = amp * math.sin(2.0 * math.pi * f * i / sr)
    return out


def _classes(result):
    return [s["class"] for s in result["spans"]]


def test_false_start_and_repeat_begin():
    words = _words(
        [
            ("aaj", 0.00, 0.20, 0),
            ("hum", 0.20, 0.40, 0),
            ("aaj", 0.55, 0.75, 0),
            ("hum", 0.75, 0.95, 0),
            ("baat", 0.95, 1.20, 0),
            ("karenge", 1.20, 1.55, 0),
        ]
    )
    lines = [{"i": 0, "text": "aaj hum baat karenge", "a": 0.0, "b": 1.55, "section": "hook"}]
    r = mistakes.find(words, lines, audio=None, sr=16000)
    kinds = _classes(r)
    if "false_start" not in kinds and "repeat_begin" not in kinds:
        _fail("false start not found: %s" % r["spans"])
    # The good tail must not be marked as a mistake.
    for s in r["spans"]:
        if s["a"] >= 0.95 and s["class"] in ("false_start", "repeat_begin", "restart_middle"):
            _fail("good tail marked: %s" % s)


def test_restart_middle():
    words = _words(
        [
            ("baat", 0.0, 0.2, 0),
            ("karenge", 0.2, 0.5, 0),
            ("is", 0.5, 0.65, 0),
            ("baat", 0.80, 1.0, 0),
            ("karenge", 1.0, 1.3, 0),
            ("is", 1.3, 1.45, 0),
            ("baare", 1.45, 1.7, 0),
            ("mein", 1.7, 1.9, 0),
        ]
    )
    lines = [{"i": 0, "text": "baat karenge is baare mein", "a": 0.0, "b": 1.9, "section": "body"}]
    r = mistakes.find(words, lines, None, 16000)
    kinds = _classes(r)
    if "restart_middle" not in kinds and "repeat_begin" not in kinds:
        _fail("middle restart not found: %s" % r["spans"])


def test_again_words_and_off_topic():
    words = _words(
        [
            ("sorry", 0.0, 0.3, 0),
            ("dobara", 0.3, 0.6, 0),
            ("aaj", 0.7, 0.9, 0),
            ("hum", 0.9, 1.1, 0),
            ("hold", 1.3, 1.5, 0),
            ("on", 1.5, 1.65, 0),
            ("camera", 1.65, 1.95, 0),
        ]
    )
    lines = [{"i": 0, "text": "aaj hum", "a": 0.7, "b": 1.1, "section": "hook"}]
    r = mistakes.find(words, lines, None, 16000)
    kinds = set(_classes(r))
    if "again_word" not in kinds:
        _fail("again words missed: %s" % r["spans"])
    if "off_topic" not in kinds:
        _fail("off topic missed: %s" % r["spans"])


def test_phir_alone_is_not_again():
    words = _words(
        [
            ("phir", 0.0, 0.2, 0),
            ("woh", 0.2, 0.4, 0),
            ("aaya", 0.4, 0.7, 0),
        ]
    )
    lines = [{"i": 0, "text": "phir woh aaya", "a": 0.0, "b": 0.7, "section": "body"}]
    r = mistakes.find(words, lines, None, 16000)
    bad = [s for s in r["spans"] if s["class"] == "again_word"]
    if bad:
        _fail("plain 'phir' cut as again: %s" % bad)
    words2 = _words([("phir", 0.0, 0.2, 0), ("se", 0.2, 0.35, 0), ("bolo", 0.4, 0.7, 0)])
    r2 = mistakes.find(words2, [{"i": 0, "text": "bolo", "a": 0.4, "b": 0.7, "section": "body"}], None, 16000)
    if "again_word" not in _classes(r2):
        _fail("phir se not marked: %s" % r2["spans"])


def test_intentional_repeat_survives():
    words = _words(
        [
            ("yeh", 0.0, 0.2, 0),
            ("baat", 0.2, 0.45, 0),
            ("sach", 0.45, 0.7, 0),
            ("hai", 0.7, 0.9, 0),
            ("yeh", 1.2, 1.4, 1),
            ("baat", 1.4, 1.65, 1),
            ("sach", 1.65, 1.9, 1),
            ("hai", 1.9, 2.1, 1),
        ]
    )
    lines = [
        {"i": 0, "text": "yeh baat sach hai", "a": 0.0, "b": 0.9, "section": "hook"},
        {"i": 1, "text": "yeh baat sach hai", "a": 1.2, "b": 2.1, "section": "hook"},
    ]
    r = mistakes.find(words, lines, None, 16000)
    bad = [s for s in r["spans"] if s["class"] in ("false_start", "repeat_begin", "restart_middle")]
    if bad:
        _fail("intentional repeat cut: %s" % bad)


def test_cough_breath_smack():
    sr = 16000
    audio = _silence(sr, 1.2, noise=0.001)
    # Breath: 180 ms of louder noise.
    state = 3
    for i in range(int(0.20 * sr), int(0.38 * sr)):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        audio[i] = 0.04 * ((state / 2147483647.0) * 2.0 - 1.0)
    # Lip smack: 2-sample spike.
    audio[int(0.55 * sr)] = 0.7
    # Cough: 80 ms broadband.
    for i in range(int(0.80 * sr), int(0.88 * sr)):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        audio[i] = 0.25 * ((state / 2147483647.0) * 2.0 - 1.0)
    words = _words([("namaste", 0.95, 1.15, 0)])
    lines = [{"i": 0, "text": "namaste", "a": 0.95, "b": 1.15, "section": "hook"}]
    src = list(audio)
    r = mistakes.find(words, lines, audio, sr)
    if audio != src:
        _fail("audio mutated")
    kinds = set(_classes(r))
    if "breath" not in kinds:
        _fail("breath missed: %s" % r["spans"])
    if "lip_smack" not in kinds:
        _fail("lip smack missed: %s" % r["spans"])
    if "cough" not in kinds:
        _fail("cough missed: %s" % r["spans"])


def test_edges_and_determinism():
    r = mistakes.find([], [], None, 16000)
    if r["spans"]:
        _fail("empty input invented spans")
    words = _words([("haan", 0.0, 0.2, 0)])
    a = mistakes.find(words, [], None, 16000)
    b = mistakes.find(words, [], None, 16000)
    if a["spans"] != b["spans"]:
        _fail("not deterministic")
    wcopy = [dict(words[0])]
    mistakes.find(words, [], None, 16000)
    if words != wcopy:
        _fail("words mutated")
    try:
        mistakes.find(words, [], None, 123)
        _fail("bad sr should raise")
    except ValueError:
        pass


def test_precision_recall():
    cases = []
    # good sentence
    cases.append(
        (
            _words([("aaj", 0, 0.2, 0), ("hum", 0.2, 0.4, 0), ("baat", 0.4, 0.6, 0)]),
            [{"i": 0, "text": "aaj hum baat", "a": 0, "b": 0.6, "section": "hook"}],
            set(),
        )
    )
    cases.append(
        (
            _words([("again", 0, 0.2, 0), ("aaj", 0.3, 0.5, 0), ("hum", 0.5, 0.7, 0)]),
            [{"i": 0, "text": "aaj hum", "a": 0.3, "b": 0.7, "section": "hook"}],
            {"again_word"},
        )
    )
    cases.append(
        (
            _words(
                [
                    ("the", 0, 0.15, 0),
                    ("mind", 0.15, 0.35, 0),
                    ("the", 0.45, 0.6, 0),
                    ("mind", 0.6, 0.8, 0),
                    ("works", 0.8, 1.05, 0),
                ]
            ),
            [{"i": 0, "text": "the mind works", "a": 0, "b": 1.05, "section": "body"}],
            {"false_start", "repeat_begin"},
        )
    )
    tp = fp = fn = 0
    for words, lines, truth in cases:
        got = set(_classes(mistakes.find(words, lines, None, 16000)))
        # A clean case must stay empty of mistake classes.
        mistake = got & {
            "false_start",
            "repeat_begin",
            "restart_middle",
            "again_word",
            "off_topic",
            "cough",
            "breath",
            "lip_smack",
        }
        if not truth and mistake:
            fp += 1
        if truth and not (mistake & truth) and not (truth & got):
            # accept either false_start or repeat_begin for the third case
            if not (mistake & truth):
                fn += 1
        if truth and (mistake & truth or (truth & got)):
            tp += 1
        elif truth and not mistake:
            fn += 1
    # recount cleanly
    tp = fp = fn = 0
    for words, lines, truth in cases:
        got = set(_classes(mistakes.find(words, lines, None, 16000)))
        if truth:
            if got & truth:
                tp += 1
            else:
                fn += 1
        else:
            if got:
                fp += 1
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = tp / float(tp + fn) if (tp + fn) else 1.0
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("precision/recall too low: %s %s" % (prec, rec))


def _run():
    tests = [
        test_false_start_and_repeat_begin,
        test_restart_middle,
        test_again_words_and_off_topic,
        test_phir_alone_is_not_again,
        test_intentional_repeat_survives,
        test_cough_breath_smack,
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
