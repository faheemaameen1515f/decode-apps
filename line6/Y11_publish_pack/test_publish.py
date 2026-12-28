"""Hard-case tests for Y11 publish pack. Standard library only."""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import publish  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _words(items):
    out = []
    for w, a, b, line in items:
        out.append({"w": w, "a": a, "b": b, "line": line, "conf": 0.9})
    return out


def _sample():
    words = _words(
        [
            ("aaj", 0.0, 0.2, 0),
            ("hum", 0.2, 0.4, 0),
            ("kyun", 0.4, 0.6, 0),
            ("dar", 0.6, 0.8, 0),
            ("lagta", 0.8, 1.1, 0),
            ("hai", 1.1, 1.3, 0),
            ("dar", 4.0, 4.2, 1),
            ("tab", 4.2, 4.4, 1),
            ("aata", 4.4, 4.7, 1),
            ("hai", 4.7, 4.9, 1),
            ("jab", 4.9, 5.1, 1),
            ("khatra", 5.1, 5.5, 1),
            ("dikhta", 5.5, 5.9, 1),
        ]
    )
    lines = [
        {"i": 0, "text": "aaj hum kyun dar lagta hai", "a": 0.0, "b": 1.3, "section": "hook"},
        {"i": 1, "text": "dar tab aata hai jab khatra dikhta", "a": 4.0, "b": 5.9, "section": "body"},
    ]
    shorts = [{"name": "hook", "a": 0.0, "b": 1.3}]
    return words, lines, shorts


def test_chapters_and_spoken_only():
    words, lines, shorts = _sample()
    r = publish.pack(words, lines, shorts=shorts, title="Dar kyun lagta hai")
    if len(r["chapters"]) < 2:
        _fail("need two chapters: %s" % r["chapters"])
    spoken = set(w["w"] for w in words)
    for ch in r["chapters"]:
        for tok in ch["title"].split():
            clean = "".join(c for c in tok.lower() if c.isalnum())
            if clean and clean not in spoken:
                _fail("chapter title used an unspoken word: %s" % ch)
        if "why" not in ch or "score" not in ch:
            _fail("chapter missing why/score")
    for sw in r["search_words"]:
        if sw not in spoken:
            _fail("search word not spoken: %s" % sw)
    if "unicorn" in r["description"]:
        _fail("description invented a word")
    for tok in r["description"].replace("\n", " ").split():
        clean = "".join(c for c in tok.lower() if c.isalnum())
        if clean and clean not in spoken and clean not in ("dar",):
            # description may add simple labels only if they were spoken; titles from speech
            if clean not in spoken:
                _fail("description word not spoken: %s" % tok)


def test_pinned_question_from_speech():
    words, lines, shorts = _sample()
    r = publish.pack(words, lines, shorts=shorts, title="Dar")
    q = r["pinned_question"]
    if not q:
        _fail("pinned question missing")
    spoken = set(w["w"] for w in words)
    for tok in q.replace("?", "").split():
        clean = "".join(c for c in tok.lower() if c.isalnum())
        if clean and clean not in spoken:
            _fail("pinned question used unspoken word: %s" % q)
    if "kyun" not in q and "dar" not in q:
        _fail("pinned question ignored the spoken question: %s" % q)


def test_subtitles_and_short_shift():
    words, lines, shorts = _sample()
    r = publish.pack(words, lines, shorts=shorts, title="Dar")
    srt = r["subtitles_roman"]
    if "aaj" not in srt or "-->" not in srt:
        _fail("roman subtitles missing: %s" % srt)
    shifted = r["shorts_subtitles"]
    if "hook" not in shifted:
        _fail("short subtitles missing: %s" % shifted)
    body = shifted["hook"]
    if "00:00:00" not in body:
        _fail("short subtitles not shifted to zero: %s" % body)
    if "khatra" in body:
        _fail("short subtitles kept words outside the short: %s" % body)


def test_checklist_missing():
    r = publish.pack([], [], shorts=[], title="")
    missing = [c["item"] for c in r["checklist"] if not c["ok"]]
    if "title" not in missing:
        _fail("empty title not flagged: %s" % r["checklist"])
    if "words" not in missing:
        _fail("empty words not flagged: %s" % r["checklist"])
    for c in r["checklist"]:
        if "why" not in c or "score" not in c:
            _fail("checklist missing why/score")


def test_edges_and_determinism():
    words, lines, shorts = _sample()
    a = publish.pack(words, lines, shorts=shorts, title="Dar")
    b = publish.pack(words, lines, shorts=shorts, title="Dar")
    if a["chapters"] != b["chapters"] or a["subtitles_roman"] != b["subtitles_roman"]:
        _fail("not deterministic")
    wcopy = [dict(words[0])]
    publish.pack(words, lines, shorts=shorts, title="Dar")
    if words[0] != wcopy[0]:
        _fail("words mutated")
    one = publish.pack([{"w": "haan", "a": 0.0, "b": 0.2, "line": 0, "conf": 0.9}], [], shorts=[], title="Haan")
    if not one["subtitles_roman"]:
        _fail("one word produced no subtitles")


def test_precision_recall():
    words, lines, shorts = _sample()
    r = publish.pack(words, lines, shorts=shorts, title="Dar kyun")
    spoken = set(w["w"] for w in words)
    tp = sum(1 for sw in r["search_words"] if sw in spoken)
    fp = sum(1 for sw in r["search_words"] if sw not in spoken)
    fn = 0 if "dar" in r["search_words"] else 1
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = 1.0 if fn == 0 else 0.0
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("search word precision/recall low: %s" % r["search_words"])


def _run():
    tests = [
        test_chapters_and_spoken_only,
        test_pinned_question_from_speech,
        test_subtitles_and_short_shift,
        test_checklist_missing,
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
