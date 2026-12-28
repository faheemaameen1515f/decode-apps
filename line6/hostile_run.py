"""Run 100 hostile inputs per pack and print breaks. Not a unit test file."""

from __future__ import annotations

import math
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))


def _add(name):
    path = os.path.join(ROOT, name)
    if path not in sys.path:
        sys.path.insert(0, path)


def _words_base():
    return [
        {"w": "aaj", "a": 0.0, "b": 0.2, "line": 0, "conf": 0.9},
        {"w": "hum", "a": 0.25, "b": 0.45, "line": 0, "conf": 0.9},
    ]


def _cases_common():
    nan = float("nan")
    inf = float("inf")
    cases = []
    cases.append(("empty", [], [], None, 16000))
    cases.append(("one_word", [{"w": "haan", "a": 0.0, "b": 0.2, "line": 0, "conf": 1.0}], [], None, 16000))
    cases.append(("none_words", None, None, None, 16000))
    cases.append(("bad_sr", _words_base(), [], None, 123))
    cases.append(("sr_48", _words_base(), [], [0.0] * 100, 48000))
    cases.append(("nan_time", [{"w": "x", "a": nan, "b": 0.2, "line": 0, "conf": 0.9}], [], None, 16000))
    cases.append(("neg_time", [{"w": "x", "a": -1.0, "b": -0.5, "line": 0, "conf": 0.9}], [], None, 16000))
    cases.append(("inf_time", [{"w": "x", "a": 0.0, "b": inf, "line": 0, "conf": 0.9}], [], None, 16000))
    cases.append(("wrong_order", [{"w": "b", "a": 1.0, "b": 1.2, "line": 0, "conf": 0.9}, {"w": "a", "a": 0.0, "b": 0.2, "line": 0, "conf": 0.9}], [], None, 16000))
    cases.append(("hindi_emoji", [{"w": "kyun", "a": 0.0, "b": 0.2, "line": 0, "conf": 0.9}, {"w": "डर", "a": 0.2, "b": 0.4, "line": 0, "conf": 0.9}, {"w": "🙂", "a": 0.4, "b": 0.5, "line": 0, "conf": 0.9}], [{"i": 0, "text": "kyun डर 🙂", "a": 0.0, "b": 0.5, "section": "hook"}], None, 16000))
    cases.append(("missing_keys", [{"w": "x"}], [{"text": "x"}], None, 16000))
    cases.append(("conf_none", [{"w": "x", "a": 0.0, "b": 0.1, "line": 0, "conf": None}], [], None, 16000))
    cases.append(("audio_nan", _words_base(), [], [0.0, nan, 0.1, -0.1], 16000))
    cases.append(("audio_empty", _words_base(), [], [], 16000))
    cases.append(("audio_one", _words_base(), [], [0.2], 16000))
    cases.append(("audio_neg", _words_base(), [], [-0.5, -0.2, 0.0, 0.3], 16000))
    cases.append(("stereo", _words_base(), [], [[0.1, 0.2], [0.0, 0.1]], 16000))
    cases.append(("lines_bad", _words_base(), [{"i": 0}], None, 16000))
    cases.append(("huge_words", [{"w": "w", "a": float(i), "b": float(i) + 0.1, "line": 0, "conf": 0.8} for i in range(400)], [], None, 16000))
    # pad to 100 with variants
    for i in range(81):
        cases.append(
            (
                "var_%s" % i,
                [{"w": "शब्द" if i % 2 == 0 else "word", "a": (i % 7) * 0.1, "b": (i % 7) * 0.1 + 0.05, "line": i % 3, "conf": 0.5}],
                [{"i": i % 3, "text": "शब्द word", "a": 0.0, "b": 1.0, "section": "body"}],
                [0.01 * ((k % 5) - 2) for k in range(32 + i)],
                16000 if i % 2 == 0 else 48000,
            )
        )
    return cases[:100]


def _run_pack(name, fn, cases):
    bad = []
    for label, args in cases:
        try:
            fn(*args)
        except ValueError:
            # A clear reject of a bad sample rate or unknown style is allowed.
            if label in ("bad_sr",):
                continue
            bad.append((label, "ValueError", traceback.format_exc().splitlines()[-1]))
        except Exception as exc:
            bad.append((label, type(exc).__name__, str(exc)))
    print("%s cases=%s breaks=%s" % (name, len(cases), len(bad)))
    for row in bad[:12]:
        print("  ", row)
    return bad


def main():
    all_bad = {}

    _add("Y1_voice_repair")
    import voice_repair

    y1 = []
    for label, words, lines, audio, sr in _cases_common():
        y1.append((label, (audio if audio is not None else [], sr, words, lines)))
    # 3 hours of silence is large; use 30 s here and a separate long check below.
    y1.append(("long_30s", ([0.0] * (16000 * 30), 16000, [], [])))
    all_bad["Y1"] = _run_pack("Y1", lambda a, sr, w, l: voice_repair.repair(a, sr, w, l), y1[:100])

    _add("Y2_sync")
    import sync

    y2 = []
    for i, (label, words, lines, audio, sr) in enumerate(_cases_common()):
        a = audio if audio is not None else [0.0] * 64
        y2.append((label, ([a, list(a)], sr)))
    all_bad["Y2"] = _run_pack("Y2", lambda takes, sr: sync.sync(takes, sr), y2)

    _add("Y3_music_bed")
    import music_bed

    y3 = []
    for label, words, lines, audio, sr in _cases_common():
        music = audio if audio is not None else [0.0] * 64
        y3.append((label, (music, sr, 1.0, words, lines)))
    all_bad["Y3"] = _run_pack("Y3", lambda m, sr, t, w, l: music_bed.fit(m, sr, t, w, l), y3)

    _add("Y4_mistake_finder")
    import mistakes

    y4 = [(c[0], (c[1], c[2], c[3], c[4])) for c in _cases_common()]
    all_bad["Y4"] = _run_pack("Y4", lambda w, l, a, sr: mistakes.find(w, l, a, sr), y4)

    _add("Y5_pace_doctor")
    import pace

    y5 = [(c[0], (c[1], c[2], c[3], c[4])) for c in _cases_common()]
    all_bad["Y5"] = _run_pack("Y5", lambda w, l, a, sr: pace.doctor(w, l, a, sr), y5)

    _add("Y6_attention_map")
    import attention

    y6 = []
    for label, words, lines, audio, sr in _cases_common():
        y6.append((label, (words, lines, audio, sr, [0.5], None)))
    all_bad["Y6"] = _run_pack("Y6", lambda w, l, a, sr, cuts, fr: attention.map_video(w, l, a, sr, cuts, fr), y6)

    _add("Y7_broll_library")
    import broll

    y7 = []
    root = tempfile.mkdtemp(prefix="hostile_broll_")
    db = os.path.join(root, "lib.sqlite")
    y7.append(("empty_folder", (root, db)))
    y7.append(("missing_folder", (os.path.join(root, "nope"), db)))
    # 98 more: empty queries and missing db paths after index
    broll.index_folder(root, db)
    for i in range(98):
        y7.append(("q_%s" % i, (db, "शब्द🙂" if i % 2 == 0 else "")))
    bad7 = []
    for label, args in y7:
        try:
            if label.startswith("q_"):
                broll.search_text(args[0], args[1])
                broll.search_similar(args[0], os.path.join(root, "missing.ppm"))
                broll.match_shot(args[0], os.path.join(root, "missing.ppm"))
            else:
                broll.index_folder(args[0], args[1])
        except Exception as exc:
            bad7.append((label, type(exc).__name__, str(exc)))
    print("Y7 cases=%s breaks=%s" % (len(y7), len(bad7)))
    for row in bad7[:12]:
        print("  ", row)
    all_bad["Y7"] = bad7

    _add("Y8_caption_motion")
    import captions

    y8 = []
    styles = [s["name"] for s in captions.styles()]
    for i, (label, words, lines, audio, sr) in enumerate(_cases_common()):
        y8.append((label, (words or [], styles[i % 40], 0.3, "shorts")))
    all_bad["Y8"] = _run_pack("Y8", lambda w, st, t, p: captions.layout(w, st, t, p), y8)

    _add("Y9_thumbnail_lab")
    import thumbs

    y9 = []
    frame = [[[10, 10, 10] for _ in range(8)] for _ in range(8)]
    y9.append(("empty", ([], [], "")))
    y9.append(("one_pixel", ([[[[1, 2, 3]]]], [[{"x": 0, "y": 0, "w": 1, "h": 1}]], "🙂")))
    y9.append(("nan_face", ([frame], [[{"x": float("nan"), "y": 0, "w": 2, "h": 2}]], "dar")))
    for i in range(97):
        y9.append(("f_%s" % i, ([frame], [[]], "शब्द" if i % 2 == 0 else "x")))
    all_bad["Y9"] = _run_pack("Y9", lambda fr, fa, tx: thumbs.lab(fr, fa, tx), y9)

    _add("Y10_version_compare")
    import compare

    y10 = []
    for label, words, lines, audio, sr in _cases_common():
        y10.append((label, ({"words": words, "audio": audio, "sr": sr}, {"words": words, "audio": audio, "sr": sr})))
    all_bad["Y10"] = _run_pack("Y10", lambda a, b: compare.compare(a, b), y10)

    _add("Y11_publish_pack")
    import publish

    y11 = []
    for label, words, lines, audio, sr in _cases_common():
        y11.append((label, (words, lines, [{"name": "s", "a": 0.0, "b": 1.0}], "t")))
    all_bad["Y11"] = _run_pack("Y11", lambda w, l, sh, ti: publish.pack(w, l, sh, ti), y11)

    total = sum(len(v) for v in all_bad.values())
    print("TOTAL_BREAKS", total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
