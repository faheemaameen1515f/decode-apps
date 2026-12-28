"""Hard-case tests for Y2 sync. Standard library only."""

from __future__ import annotations

import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sync  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _voice(sr, seconds, f0=140.0, amp=0.22, seed=1):
    n = int(sr * seconds)
    out = [0.0] * n
    state = seed & 0x7FFFFFFF
    phase = 0.0
    for i in range(n):
        t = i / float(sr)
        # Slow f0 drift so the take is not a pure repeating tone.
        f = f0 + 8.0 * math.sin(2.0 * math.pi * 0.7 * t)
        phase += 2.0 * math.pi * f / sr
        env = 0.50 + 0.50 * math.sin(2.0 * math.pi * 2.3 * t + 0.2 * seed)
        s = math.sin(phase) + 0.5 * math.sin(2.0 * phase) + 0.25 * math.sin(3.0 * phase)
        s += 0.15 * math.sin(2.0 * math.pi * 730.0 * t)
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        breath = ((state / 2147483647.0) * 2.0 - 1.0) * 0.01
        out[i] = amp * env * s / 1.9 + breath
    return out


def _noise(n, amp, seed):
    out = [0.0] * n
    state = seed & 0x7FFFFFFF
    for i in range(n):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        out[i] = amp * ((state / 2147483647.0) * 2.0 - 1.0)
    return out


def _add(a, b):
    return [a[i] + b[i] for i in range(len(a))]


def _scale(a, g):
    return [v * g for v in a]


def _delay(a, n, fill=0.0):
    if n <= 0:
        return list(a)
    return [fill] * n + list(a)


def _copy(a):
    return list(a)


def _resample_drift(a, ppm):
    # Clock faster by ppm: output is shorter.
    ratio = 1.0 + ppm / 1.0e6
    n_out = int(len(a) / ratio)
    out = [0.0] * n_out
    for i in range(n_out):
        src = i * ratio
        j = int(src)
        f = src - j
        if j + 1 < len(a):
            out[i] = a[j] * (1.0 - f) + a[j + 1] * f
        elif j < len(a):
            out[i] = a[j]
    return out


def test_offset_350ms():
    sr = 16000
    a = _voice(sr, 1.6, seed=1)
    delay = int(0.350 * sr)
    b = _delay(a, delay)
    src_a = _copy(a)
    src_b = _copy(b)
    r = sync.sync([a, b], sr)
    if a != src_a or b != src_b:
        _fail("inputs mutated")
    if not r["belongs"]:
        _fail("same take marked as not belonging: %s" % r)
    # b started later in the file? We delayed b by 350 ms of leading fill,
    # so b's content is 350 ms later. Offset to add to b is -0.350, or the
    # reported offset_s[1] is the time shift that aligns b onto a.
    off = r["offsets_s"][1]
    if abs(abs(off) - 0.350) > 0.001:
        _fail("offset not within 1 ms: %s" % off)
    if r["confidence"] < 0.55:
        _fail("confidence too low: %s" % r["confidence"])


def test_level_and_noise():
    sr = 16000
    a = _voice(sr, 1.4, seed=2)
    delay = int(0.120 * sr)
    b = _delay(_scale(a, 0.25), delay)
    b = _add(b, _noise(len(b), 0.02, 9))
    r = sync.sync([a, b], sr)
    if not r["belongs"]:
        _fail("level/noise take rejected: %s" % r)
    off = r["offsets_s"][1]
    if abs(abs(off) - 0.120) > 0.001:
        _fail("offset not within 1 ms under noise: %s" % off)


def test_drift_ppm():
    sr = 16000
    a = _voice(sr, 3.2, seed=3)
    b = _resample_drift(a, 120.0)
    r = sync.sync([a, b], sr)
    if not r["belongs"]:
        _fail("drift take rejected: %s" % r)
    ppm = r["drift_ppm"][1]
    if abs(abs(ppm) - 120.0) > 40.0:
        _fail("drift ppm off: %s" % ppm)
    if not r["drift_curve"][1]:
        _fail("missing drift curve")


def test_gap_reported():
    sr = 16000
    a = _voice(sr, 1.8, seed=4)
    b = _copy(a)
    g0 = int(0.70 * sr)
    g1 = int(0.74 * sr)
    for i in range(g0, g1):
        b[i] = 0.0
    r = sync.sync([a, b], sr)
    if not r["belongs"]:
        _fail("gapped take rejected")
    gaps = r["gaps"][1]
    if not gaps:
        _fail("gap not reported: %s" % r["gaps"])


def test_three_and_six():
    sr = 16000
    base = _voice(sr, 1.2, seed=5)
    takes = [base]
    delays = [0.050, 0.110, 0.180, 0.240, 0.300]
    for i, d in enumerate(delays):
        takes.append(_delay(_scale(base, 0.8 - 0.05 * i), int(d * sr)))
    r = sync.sync(takes[:3], sr)
    if not r["belongs"] or len(r["offsets_s"]) != 3:
        _fail("3-take sync failed: %s" % r)
    r6 = sync.sync(takes, sr)
    if not r6["belongs"] or len(r6["offsets_s"]) != 6:
        _fail("6-take sync failed: %s" % r6)
    for i, d in enumerate(delays):
        if abs(abs(r6["offsets_s"][i + 1]) - d) > 0.0015:
            _fail("6-take offset %s != %s" % (r6["offsets_s"][i + 1], d))


def test_does_not_belong():
    sr = 16000
    a = _voice(sr, 1.2, f0=130.0, seed=6)
    b = _voice(sr, 1.2, f0=190.0, seed=99)
    r = sync.sync([a, b], sr)
    if r["belongs"]:
        _fail("different takes locked: %s" % r)
    if r["confidence"] > 0.45:
        _fail("confidence too high for mismatch: %s" % r["confidence"])
    silence = [0.0] * int(1.2 * sr)
    r2 = sync.sync([a, silence], sr)
    if r2["belongs"]:
        _fail("silence locked to speech")
    rev = list(reversed(a))
    r3 = sync.sync([a, rev], sr)
    if r3["belongs"]:
        _fail("reversed take locked")


def test_48k_and_determinism():
    sr = 48000
    a = _voice(sr, 0.8, seed=7)
    b = _delay(a, int(0.080 * sr))
    r1 = sync.sync([a, b], sr)
    r2 = sync.sync([a, b], sr)
    if r1["offsets_s"] != r2["offsets_s"] or r1["belongs"] != r2["belongs"]:
        _fail("not deterministic")
    if not r1["belongs"]:
        _fail("48k same take rejected")
    if abs(abs(r1["offsets_s"][1]) - 0.080) > 0.001:
        _fail("48k offset %s" % r1["offsets_s"][1])


def test_edges_and_params():
    sr = 16000
    try:
        sync.sync([], sr)
        _fail("empty list should raise")
    except ValueError:
        pass
    a = _voice(sr, 0.4, seed=8)
    r = sync.sync([a], sr)
    if r["belongs"] is not True:
        _fail("single take should belong to itself")
    r = sync.sync([a, a], sr, params={"min_corr": 9.0})
    if r["params"]["min_corr"] > 0.95:
        _fail("min_corr not clamped")
    try:
        sync.sync([a, a], 123)
        _fail("bad sr should raise")
    except ValueError:
        pass
    short = sync.sync([[0.1], [0.1, 0.2]], sr)
    if short["belongs"]:
        _fail("tiny files should not claim a lock")


def test_precision_recall():
    sr = 16000
    pairs = []
    base = _voice(sr, 1.0, seed=11)
    pairs.append((base, _delay(base, int(0.2 * sr)), True))
    pairs.append((base, _delay(_scale(base, 0.3), int(0.07 * sr)), True))
    pairs.append((base, _add(_delay(base, int(0.15 * sr)), _noise(int(1.15 * sr), 0.015, 3)), True))
    pairs.append((base, _voice(sr, 1.0, f0=200.0, seed=44), False))
    pairs.append((base, list(reversed(base)), False))
    pairs.append((base, [0.0] * len(base), False))
    tp = fp = fn = tn = 0
    for a, b, truth in pairs:
        got = sync.sync([a, b], sr)["belongs"]
        if truth and got:
            tp += 1
        elif (not truth) and got:
            fp += 1
        elif truth and (not got):
            fn += 1
        else:
            tn += 1
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = tp / float(tp + fn) if (tp + fn) else 1.0
    print("precision=%.3f recall=%.3f tp=%d fp=%d fn=%d tn=%d" % (prec, rec, tp, fp, fn, tn))
    if prec < 0.80:
        _fail("precision too low: %s" % prec)
    if rec < 0.80:
        _fail("recall too low: %s" % rec)


def test_speed():
    sr = 48000
    a = _voice(sr, 2.0, seed=12)
    b = _delay(a, int(0.25 * sr))
    t0 = time.perf_counter()
    sync.sync([a, b], sr)
    dt = time.perf_counter() - t0
    print("speed_2s_48k_ms=%.1f" % (dt * 1000.0))
    if dt > 8.0:
        _fail("too slow: %.2f s" % dt)


def _run():
    tests = [
        test_offset_350ms,
        test_level_and_noise,
        test_drift_ppm,
        test_gap_reported,
        test_three_and_six,
        test_does_not_belong,
        test_48k_and_determinism,
        test_edges_and_params,
        test_precision_recall,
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
