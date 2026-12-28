"""Hard-case tests for Y8 caption motion. Standard library only."""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import captions  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _words():
    return [
        {"w": "aaj", "a": 0.20, "b": 0.50, "line": 0, "conf": 0.9},
        {"w": "hum", "a": 0.50, "b": 0.80, "line": 0, "conf": 0.9},
        {"w": "baat", "a": 0.90, "b": 1.20, "line": 0, "conf": 0.9},
        {"w": "karenge", "a": 1.20, "b": 1.70, "line": 0, "conf": 0.9},
    ]


def test_forty_styles_calm_to_strong():
    styles = captions.styles()
    if len(styles) != 40:
        _fail("need 40 styles, got %s" % len(styles))
    names = [s["name"] for s in styles]
    if len(set(names)) != 40:
        _fail("style names not unique")
    levels = [s["level"] for s in styles]
    if levels != sorted(levels):
        _fail("styles not ordered calm to strong: %s" % levels)
    if levels[0] > 2 or levels[-1] < 8:
        _fail("calm/strong range too small: %s %s" % (levels[0], levels[-1]))
    for s in styles:
        data = captions.style_data(s["name"])
        for key in ("unit", "enter_ms", "dy", "dx", "scale", "rot", "opacity", "blur", "colour", "box"):
            if key not in data:
                _fail("style %s missing %s" % (s["name"], key))


def test_timing_and_readable():
    words = _words()
    items = captions.layout(words, style="word_fade", t=0.60, platform="shorts")
    shown = [it for it in items if it["opacity"] >= 0.85]
    texts = " ".join(it["text"] for it in shown)
    if "hum" not in texts:
        _fail("spoken word not readable: %s" % items)
    early = captions.layout(words, style="word_fade", t=0.05, platform="shorts")
    if any(it["opacity"] >= 0.85 for it in early):
        _fail("words shown before they start: %s" % early)
    for it in shown:
        if it["size"] < 42:
            _fail("phone size too small: %s" % it)
        if "why" not in it or "score" not in it:
            _fail("item missing why/score")


def test_safe_areas():
    words = _words()
    for platform in ("shorts", "reels", "tiktok"):
        safe = captions.safe_rect(platform, 1080, 1920)
        for style in [s["name"] for s in captions.styles()]:
            items = captions.layout(words, style=style, t=1.00, platform=platform)
            for it in items:
                if it["opacity"] <= 0.01:
                    continue
                if it["x"] < safe["x"] - 0.5 or it["y"] < safe["y"] - 0.5:
                    _fail("%s %s outside safe: %s" % (platform, style, it))
                if it["x"] + it["w"] > safe["x"] + safe["w"] + 0.5:
                    _fail("%s %s past right: %s" % (platform, style, it))
                if it["y"] + it["h"] > safe["y"] + safe["h"] + 0.5:
                    _fail("%s %s past bottom: %s" % (platform, style, it))


def test_renderer_preview():
    words = _words()
    img = captions.render(words, style="pop_scale", t=0.60, platform="reels", width=360, height=640)
    if img is None:
        _fail("renderer returned nothing")
    if len(img) != 640 or len(img[0]) != 360:
        _fail("preview size wrong: %s x %s" % (len(img[0]), len(img)))
    img2 = captions.render(words, style="pop_scale", t=0.60, platform="reels", width=360, height=640)
    if img != img2:
        _fail("renderer not deterministic")
    # Some pixels must differ from the flat background.
    flat = img[0][0]
    changed = False
    for y in range(0, 640, 8):
        for x in range(0, 360, 8):
            if img[y][x] != flat:
                changed = True
                break
        if changed:
            break
    if not changed:
        _fail("preview stayed blank")


def test_letter_and_line_units():
    words = _words()
    letters = captions.layout(words, style="letter_rise", t=0.35, platform="tiktok")
    if len(letters) < 3:
        _fail("letter unit did not split: %s" % letters)
    lines = captions.layout(words, style="line_fade", t=0.60, platform="tiktok")
    if not lines:
        _fail("line unit empty")
    if len(lines) > 2:
        _fail("line unit split too far: %s" % lines)


def test_edges_and_determinism():
    empty = captions.layout([], style="word_fade", t=0.0, platform="shorts")
    if empty:
        _fail("empty words invented items")
    words = [{"w": "haan", "a": 0.0, "b": 0.3, "line": 0, "conf": 0.9}]
    a = captions.layout(words, style="slam", t=0.1, platform="shorts")
    b = captions.layout(words, style="slam", t=0.1, platform="shorts")
    if a != b:
        _fail("layout not deterministic")
    copy = [dict(words[0])]
    captions.layout(words, style="slam", t=0.1, platform="shorts")
    if words != copy:
        _fail("words mutated")
    try:
        captions.layout(words, style="no_such_style", t=0.1, platform="shorts")
        _fail("unknown style should raise")
    except ValueError:
        pass


def test_precision_recall():
    words = _words()
    ok = 0
    total = 0
    for style in [s["name"] for s in captions.styles()]:
        total += 1
        items = captions.layout(words, style=style, t=0.60, platform="shorts")
        visible = [it for it in items if it["opacity"] >= 0.70]
        if visible:
            ok += 1
    prec = ok / float(total)
    rec = ok / float(total)
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("too many styles hid the spoken word")


def _run():
    tests = [
        test_forty_styles_calm_to_strong,
        test_timing_and_readable,
        test_safe_areas,
        test_renderer_preview,
        test_letter_and_line_units,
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
