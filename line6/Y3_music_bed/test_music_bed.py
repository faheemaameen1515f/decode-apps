"""Hard-case tests for Y3 music bed. Standard library only."""

from __future__ import annotations

import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import music_bed  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _tone_bed(sr, seconds, bpm=100.0, seed=1):
    n = int(sr * seconds)
    out = [0.0] * n
    beat = 60.0 / bpm
    state = seed & 0x7FFFFFFF
    for i in range(n):
        t = i / float(sr)
        # Bass + chord, with a short hit on each beat.
        s = 0.18 * math.sin(2.0 * math.pi * 110.0 * t)
        s += 0.10 * math.sin(2.0 * math.pi * 220.0 * t)
        s += 0.06 * math.sin(2.0 * math.pi * 330.0 * t)
        phase = t / beat
        frac = phase - math.floor(phase)
        hit = math.exp(-frac * 18.0) * 0.22 * math.sin(2.0 * math.pi * 880.0 * t)
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        noise = ((state / 2147483647.0) * 2.0 - 1.0) * 0.004
        out[i] = s + hit + noise
    # Real ending: last 0.25 s fade.
    fade_n = int(0.25 * sr)
    for k in range(fade_n):
        i = n - fade_n + k
        if i >= 0:
            out[i] *= 1.0 - (k + 1) / float(fade_n)
    return out


def _rms(x, a, b):
    if b <= a:
        return 0.0
    s = 0.0
    for i in range(a, b):
        s += x[i] * x[i]
    return math.sqrt(s / float(b - a))


def _copy(x):
    return list(x)


def test_extend_to_length():
    sr = 16000
    music = _tone_bed(sr, 1.2)
    src = _copy(music)
    target = 2.5
    r = music_bed.fit(music, sr, target)
    y = [float(v) for v in r["audio"]]
    if music != src:
        _fail("music mutated")
    if abs(len(y) / float(sr) - target) > 0.001:
        _fail("length %s != %s" % (len(y) / float(sr), target))
    if not r["joins"]:
        _fail("expected at least one join when extending")
    # No click: max jump near each join stays modest.
    for j in r["joins"]:
        i = int(j["at_s"] * sr)
        if 2 <= i < len(y) - 2:
            jump = abs(y[i] - y[i - 1])
            if jump > 0.35:
                _fail("click at join %s jump %s" % (j, jump))


def test_shorten_to_length_and_ending():
    sr = 16000
    music = _tone_bed(sr, 2.4)
    target = 1.5
    r = music_bed.fit(music, sr, target)
    y = [float(v) for v in r["audio"]]
    if abs(len(y) / float(sr) - target) > 0.001:
        _fail("shorten length wrong")
    # End should be quieter than the middle: fade or real ending.
    mid = _rms(y, int(0.4 * sr), int(0.8 * sr))
    end = _rms(y, len(y) - int(0.08 * sr), len(y))
    if end > 0.85 * mid:
        _fail("end not faded or ended: mid %s end %s" % (mid, end))


def test_near_end_keeps_quiet_ending():
    sr = 16000
    music = _tone_bed(sr, 2.0)
    # Quiet real ending on the last 0.25 s.
    for i in range(int(1.75 * sr), len(music)):
        music[i] *= 0.05
    r = music_bed.fit(music, sr, 1.90)
    y = [float(v) for v in r["audio"]]
    if abs(len(y) / float(sr) - 1.90) > 0.001:
        _fail("near-end length wrong")
    end = _rms(y, int(1.80 * sr), int(1.88 * sr))
    mid = _rms(y, int(0.40 * sr), int(0.80 * sr))
    if end > 0.40 * mid:
        _fail("quiet source ending was not kept: mid %s end %s" % (mid, end))


def test_same_length_no_join():
    sr = 16000
    music = _tone_bed(sr, 1.0)
    r = music_bed.fit(music, sr, 1.0)
    if abs(len(r["audio"]) / float(sr) - 1.0) > 0.001:
        _fail("same length changed")
    if r["joins"]:
        _fail("unexpected joins: %s" % r["joins"])


def test_duck_under_speech():
    sr = 16000
    music = _tone_bed(sr, 2.0)
    words = [{"w": "baat", "a": 0.70, "b": 1.20, "line": 0, "conf": 0.9}]
    lines = [{"i": 0, "text": "baat", "a": 0.70, "b": 1.20, "section": "body"}]
    r = music_bed.fit(music, sr, 2.0, words=words, lines=lines)
    y = [float(v) for v in r["audio"]]
    speech = _rms(y, int(0.80 * sr), int(1.10 * sr))
    gap = _rms(y, int(0.15 * sr), int(0.45 * sr))
    if speech > 0.72 * gap:
        _fail("not ducked under speech: speech %s gap %s" % (speech, gap))
    # Attack is not a hard gate: sample just after speech start is not already fully ducked? 
    # Check envelope moves: rms in first 20 ms of speech is higher than later speech.
    early = _rms(y, int(0.70 * sr), int(0.72 * sr))
    late = _rms(y, int(0.95 * sr), int(1.10 * sr))
    if early < late * 0.95:
        _fail("duck attack looks instant or inverted: early %s late %s" % (early, late))


def test_lift_at_section():
    sr = 16000
    music = _tone_bed(sr, 2.0)
    lines = [
        {"i": 0, "text": "hook", "a": 0.0, "b": 0.9, "section": "hook"},
        {"i": 1, "text": "body", "a": 0.9, "b": 2.0, "section": "body"},
    ]
    r = music_bed.fit(music, sr, 2.0, lines=lines)
    y = [float(v) for v in r["audio"]]
    before = _rms(y, int(0.55 * sr), int(0.80 * sr))
    lift = _rms(y, int(0.90 * sr), int(1.05 * sr))
    if lift < before * 1.04:
        _fail("no lift at section change: before %s lift %s" % (before, lift))
    lifts = [p for p in r["proposals"] if p["kind"] == "lift"]
    if not lifts:
        _fail("lift not proposed")


def test_48k_determinism_edges():
    sr = 48000
    music = _tone_bed(sr, 0.6, bpm=120.0)
    a = music_bed.fit(music, sr, 1.1)
    b = music_bed.fit(music, sr, 1.1)
    ya = [float(v) for v in a["audio"]]
    yb = [float(v) for v in b["audio"]]
    if ya != yb:
        _fail("not deterministic")
    if abs(len(ya) / float(sr) - 1.1) > 0.001:
        _fail("48k length wrong")
    r = music_bed.fit([], sr, 1.0)
    if len(r["audio"]) != 0:
        _fail("empty music should stay empty")
    try:
        music_bed.fit(music, 123, 1.0)
        _fail("bad sr should raise")
    except ValueError:
        pass
    r = music_bed.fit(music, sr, -1.0)
    if len(r["audio"]) != 0:
        _fail("negative target should give empty audio")
    r = music_bed.fit(music, sr, 1.0, params={"duck_db": 99.0})
    if r["params"]["duck_db"] > 24.0:
        _fail("duck_db not clamped")


def test_speed():
    sr = 48000
    music = _tone_bed(sr, 4.0)
    words = [{"w": "line", "a": 1.0, "b": 2.5, "line": 0, "conf": 0.9}]
    t0 = time.perf_counter()
    music_bed.fit(music, sr, 8.0, words=words)
    dt = time.perf_counter() - t0
    print("speed_extend_8s_48k_ms=%.1f" % (dt * 1000.0))
    if dt > 8.0:
        _fail("too slow: %.2f" % dt)


def _run():
    tests = [
        test_extend_to_length,
        test_shorten_to_length_and_ending,
        test_near_end_keeps_quiet_ending,
        test_same_length_no_join,
        test_duck_under_speech,
        test_lift_at_section,
        test_48k_determinism_edges,
        test_speed,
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
