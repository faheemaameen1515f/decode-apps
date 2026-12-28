"""Hard-case tests for Y6 attention map. Standard library only."""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import attention  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _words(items):
    out = []
    for w, a, b, line in items:
        out.append({"w": w, "a": a, "b": b, "line": line, "conf": 0.9})
    return out


def _frame(val, h=8, w=8):
    return [[val for _ in range(w)] for _ in range(h)]


def test_question_raised_and_answered():
    words = _words(
        [
            ("kyun", 1.0, 1.2, 0),
            ("dar", 1.2, 1.4, 0),
            ("lagta", 1.4, 1.7, 0),
            ("hai", 1.7, 1.9, 0),
            ("dar", 8.0, 8.2, 1),
            ("tab", 8.2, 8.4, 1),
            ("lagta", 8.4, 8.7, 1),
            ("hai", 8.7, 8.9, 1),
            ("jab", 8.9, 9.1, 1),
            ("khatra", 9.1, 9.5, 1),
        ]
    )
    lines = [
        {"i": 0, "text": "kyun dar lagta hai?", "a": 1.0, "b": 1.9, "section": "hook"},
        {"i": 1, "text": "dar tab lagta hai jab khatra", "a": 8.0, "b": 9.5, "section": "body"},
    ]
    r = attention.map_video(words, lines, audio=None, sr=16000, cuts=[], frames=None)
    qs = r["questions"]
    if not qs:
        _fail("question not raised: %s" % r)
    if not qs[0].get("answered"):
        _fail("question not answered: %s" % qs)
    if "why" not in qs[0] or "score" not in qs[0]:
        _fail("question missing why/score")


def test_open_question_stays_open():
    words = _words(
        [
            ("why", 1.0, 1.2, 0),
            ("trust", 1.2, 1.5, 0),
            ("breaks", 1.5, 1.9, 0),
            ("namaste", 10.0, 10.4, 1),
            ("dosto", 10.4, 10.8, 1),
        ]
    )
    lines = [
        {"i": 0, "text": "why trust breaks?", "a": 1.0, "b": 1.9, "section": "hook"},
        {"i": 1, "text": "namaste dosto", "a": 10.0, "b": 10.8, "section": "body"},
    ]
    r = attention.map_video(words, lines, None, 16000, [], None)
    qs = r["questions"]
    if not qs:
        _fail("question not raised")
    if qs[0].get("answered"):
        _fail("unrelated later talk marked answered: %s" % qs)


def test_hook_promise_kept_and_open():
    words = _words(
        [
            ("aaj", 0.2, 0.4, 0),
            ("hum", 0.4, 0.6, 0),
            ("attachment", 0.6, 1.1, 0),
            ("samjhenge", 1.1, 1.6, 0),
            ("attachment", 20.0, 20.5, 1),
            ("ka", 20.5, 20.7, 1),
            ("matlab", 20.7, 21.1, 1),
        ]
    )
    lines = [
        {"i": 0, "text": "aaj hum attachment samjhenge", "a": 0.2, "b": 1.6, "section": "hook"},
        {"i": 1, "text": "attachment ka matlab", "a": 20.0, "b": 21.1, "section": "body"},
    ]
    r = attention.map_video(words, lines, None, 16000, [], None)
    kept = [p for p in r["promises"] if p.get("kept")]
    if not kept:
        _fail("kept promise missed: %s" % r["promises"])

    words2 = _words(
        [
            ("aaj", 0.2, 0.4, 0),
            ("hum", 0.4, 0.6, 0),
            ("jealousy", 0.6, 1.1, 0),
            ("samjhenge", 1.1, 1.6, 0),
            ("namaste", 20.0, 20.4, 1),
        ]
    )
    lines2 = [
        {"i": 0, "text": "aaj hum jealousy samjhenge", "a": 0.2, "b": 1.6, "section": "hook"},
        {"i": 1, "text": "namaste", "a": 20.0, "b": 20.4, "section": "body"},
    ]
    r2 = attention.map_video(words2, lines2, None, 16000, [], None)
    open_p = [p for p in r2["promises"] if not p.get("kept")]
    if not open_p:
        _fail("open promise missed: %s" % r2["promises"])


def test_stretch_without_news_and_repeat():
    words = []
    t = 0.2
    for i in range(20):
        words.append({"w": "dar", "a": t, "b": t + 0.3, "line": 0, "conf": 0.9})
        words.append({"w": "lagta", "a": t + 0.3, "b": t + 0.6, "line": 0, "conf": 0.9})
        t += 4.0
    lines = [{"i": 0, "text": "dar lagta", "a": 0.2, "b": t, "section": "body"}]
    r = attention.map_video(words, lines, None, 16000, [], None)
    if not r["stretches_without_news"]:
        _fail("stretch without news missed: %s" % r)
    if not r["repeated_ideas"]:
        _fail("repeated idea missed: %s" % r)


def test_cut_and_picture_count_as_news():
    words = []
    t = 0.2
    for i in range(16):
        words.append({"w": "dar", "a": t, "b": t + 0.3, "line": 0, "conf": 0.9})
        t += 4.0
    lines = [{"i": 0, "text": "dar", "a": 0.2, "b": t, "section": "body"}]
    frames = [_frame(10), _frame(10), _frame(200), _frame(200)]
    r = attention.map_video(words, lines, None, 16000, cuts=[30.0], frames=iter(frames), fps=0.05)
    news = [m["news"] for m in r["minutes"]]
    if not news or max(news) < 0.3:
        _fail("cut/picture news too low: %s" % r["minutes"])


def test_float_frames_count_as_news():
    words = []
    t = 0.2
    for i in range(8):
        words.append({"w": "dar", "a": t, "b": t + 0.3, "line": 0, "conf": 0.9})
        t += 4.0
    lines = [{"i": 0, "text": "dar", "a": 0.2, "b": t, "section": "body"}]
    dark = [[[0.05, 0.05, 0.05] for _ in range(6)] for _ in range(6)]
    bright = [[[0.90, 0.90, 0.90] for _ in range(6)] for _ in range(6)]
    frames = [dark, dark, bright, bright]
    r = attention.map_video(words, lines, None, 16000, cuts=[], frames=iter(frames), fps=0.1)
    news = [m["picture_change"] for m in r["minutes"]]
    if not news or max(news) < 0.12:
        _fail("0-1 frames did not count as picture change: %s" % r["minutes"])


def test_chart_page_and_minutes():
    words = _words([("aaj", 0.0, 0.3, 0), ("hum", 0.3, 0.5, 0), ("baat", 70.0, 70.4, 1)])
    lines = [
        {"i": 0, "text": "aaj hum", "a": 0.0, "b": 0.5, "section": "hook"},
        {"i": 1, "text": "baat", "a": 70.0, "b": 70.4, "section": "body"},
    ]
    r = attention.map_video(words, lines, None, 16000, [], None)
    if "chart" not in r or "minutes" not in r:
        _fail("chart page missing")
    if len(r["minutes"]) < 2:
        _fail("need at least two minutes: %s" % r["minutes"])
    for key in ("news", "repeat", "questions_open", "loudness"):
        if key not in r["chart"]:
            _fail("chart series missing %s" % key)
    for m in r["minutes"]:
        if "why" not in m or "score" not in m:
            _fail("minute missing why/score: %s" % m)


def test_edges_and_determinism():
    r = attention.map_video([], [], None, 16000, [], None)
    if r["questions"] or r["promises"]:
        _fail("empty input invented findings")
    words = _words([("haan", 0.0, 0.2, 0)])
    a = attention.map_video(words, [], None, 16000, [], None)
    b = attention.map_video(words, [], None, 16000, [], None)
    if a["minutes"] != b["minutes"] or a["questions"] != b["questions"]:
        _fail("not deterministic")
    wcopy = [dict(words[0])]
    attention.map_video(words, [], None, 16000, [], None)
    if words != wcopy:
        _fail("words mutated")
    try:
        attention.map_video(words, [], None, 123, [], None)
        _fail("bad sr should raise")
    except ValueError:
        pass


def test_precision_recall():
    cases = []
    words = _words(
        [
            ("kyun", 0.2, 0.4, 0),
            ("gussa", 0.4, 0.7, 0),
            ("aata", 0.7, 1.0, 0),
            ("gussa", 5.0, 5.3, 1),
            ("aata", 5.3, 5.6, 1),
            ("hai", 5.6, 5.8, 1),
        ]
    )
    lines = [
        {"i": 0, "text": "kyun gussa aata?", "a": 0.2, "b": 1.0, "section": "hook"},
        {"i": 1, "text": "gussa aata hai", "a": 5.0, "b": 5.8, "section": "body"},
    ]
    cases.append((words, lines, "answered_question"))

    words = _words([("hello", 0.2, 0.5, 0), ("dosto", 0.5, 0.9, 0)])
    lines = [{"i": 0, "text": "hello dosto", "a": 0.2, "b": 0.9, "section": "hook"}]
    cases.append((words, lines, "clean"))

    tp = fp = fn = 0
    for words, lines, kind in cases:
        r = attention.map_video(words, lines, None, 16000, [], None)
        if kind == "answered_question":
            if r["questions"] and r["questions"][0].get("answered"):
                tp += 1
            else:
                fn += 1
        else:
            if r["questions"] or r["promises"] or r["repeated_ideas"]:
                fp += 1
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = tp / float(tp + fn) if (tp + fn) else 1.0
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("precision/recall too low")


def _run():
    tests = [
        test_question_raised_and_answered,
        test_open_question_stays_open,
        test_hook_promise_kept_and_open,
        test_stretch_without_news_and_repeat,
        test_cut_and_picture_count_as_news,
        test_float_frames_count_as_news,
        test_chart_page_and_minutes,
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
