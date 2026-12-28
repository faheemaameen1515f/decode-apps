"""Hard-case tests for Y1 voice repair. Standard library only."""

from __future__ import annotations

import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import voice_repair  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _voice(sr, seconds, f0=140.0, amp=0.22, seed=1):
    n = int(sr * seconds)
    out = [0.0] * n
    # Deterministic LCG for a little breath, same every run.
    state = seed & 0x7FFFFFFF
    for i in range(n):
        t = i / float(sr)
        # Slow amplitude for syllable-like pulses, never a hard gate.
        env = 0.55 + 0.45 * math.sin(2.0 * math.pi * 3.1 * t)
        s = 0.0
        for h, g in ((1, 1.0), (2, 0.55), (3, 0.32), (4, 0.18), (5, 0.10), (6, 0.06)):
            s += g * math.sin(2.0 * math.pi * f0 * h * t)
        # Two fixed formant-like resonances via extra sines.
        s += 0.25 * math.sin(2.0 * math.pi * 520.0 * t)
        s += 0.12 * math.sin(2.0 * math.pi * 1480.0 * t)
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        breath = ((state / 2147483647.0) * 2.0 - 1.0) * 0.008
        out[i] = amp * env * (s / 2.4) + breath
    return out


def _silence(sr, seconds, noise=0.0, seed=2):
    n = int(sr * seconds)
    out = [0.0] * n
    state = seed & 0x7FFFFFFF
    for i in range(n):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        out[i] = noise * ((state / 2147483647.0) * 2.0 - 1.0)
    return out


def _concat(parts):
    out = []
    for p in parts:
        out.extend(p)
    return out


def _copy(x):
    return list(x)


def _rms(x, a=0, b=None):
    if b is None:
        b = len(x)
    if b <= a:
        return 0.0
    s = 0.0
    for i in range(a, b):
        s += x[i] * x[i]
    return math.sqrt(s / float(b - a))


def _peak(x):
    m = 0.0
    for v in x:
        av = abs(v)
        if av > m:
            m = av
    return m


def _corr(a, b):
    n = min(len(a), len(b))
    if n == 0:
        return 1.0
    ma = 0.0
    mb = 0.0
    for i in range(n):
        ma += a[i]
        mb += b[i]
    ma /= n
    mb /= n
    num = 0.0
    da = 0.0
    db = 0.0
    for i in range(n):
        xa = a[i] - ma
        xb = b[i] - mb
        num += xa * xb
        da += xa * xa
        db += xb * xb
    den = math.sqrt(da * db)
    if den < 1e-18:
        return 1.0 if da < 1e-18 and db < 1e-18 else 0.0
    return num / den


def _max_abs_diff(a, b):
    n = min(len(a), len(b))
    m = abs(len(a) - len(b))
    d = 0.0
    for i in range(n):
        v = abs(a[i] - b[i])
        if v > d:
            d = v
    return d if m == 0 else max(d, 1.0)


def _band_energy(x, sr, f0, f1):
    # Goertzel-like DFT bins via a coarse FFT using math, for short checks.
    n = len(x)
    if n < 8:
        return 0.0
    # Use a Hann window and a few dozen bins between f0 and f1.
    steps = 24
    acc = 0.0
    for k in range(steps):
        f = f0 + (f1 - f0) * (k + 0.5) / steps
        re = 0.0
        im = 0.0
        w = 2.0 * math.pi * f / sr
        for i in range(n):
            hann = 0.5 - 0.5 * math.cos(2.0 * math.pi * i / (n - 1))
            re += x[i] * hann * math.cos(w * i)
            im -= x[i] * hann * math.sin(w * i)
        acc += re * re + im * im
    return acc / float(n * n)


def _flat_run(x, level):
    # Count equal samples sitting on the peak, not merely loud samples.
    best = 0
    run = 1
    for i in range(1, len(x)):
        if abs(x[i]) >= level and abs(x[i] - x[i - 1]) <= 1e-6:
            run += 1
            if run > best:
                best = run
        else:
            run = 1
    return best


def _as_list(audio):
    return [float(v) for v in audio]


def test_clean_voice_left_alone():
    sr = 16000
    x = _voice(sr, 0.45, f0=140.0)
    src = _copy(x)
    r = voice_repair.repair(x, sr)
    y = _as_list(r["audio"])
    if _max_abs_diff(x, src) != 0.0:
        _fail("input was mutated")
    if _max_abs_diff(y, src) > 1e-6:
        _fail("clean voice was changed, max diff %s" % _max_abs_diff(y, src))
    if r["damage"]["total"] > 0.02:
        _fail("clean damage too high: %s" % r["damage"]["total"])
    strong = [p for p in r["proposals"] if p["score"] >= 0.55]
    if strong:
        _fail("clean voice got strong proposals: %s" % strong)


def test_click_in_vowel_and_pause():
    sr = 16000
    v = _voice(sr, 0.35)
    pause = _silence(sr, 0.12, noise=0.001)
    x = _concat([v, pause, v])
    c1 = int(0.12 * sr)
    c2 = int(0.35 * sr) + int(0.05 * sr)
    x[c1] += 0.85
    x[c2] -= 0.70
    src = _copy(x)
    r = voice_repair.repair(x, sr)
    y = _as_list(r["audio"])
    if _max_abs_diff(x, src) != 0.0:
        _fail("input mutated")
    kinds = [p["kind"] for p in r["proposals"] if p["kind"] == "click" and p["score"] >= 0.5]
    if len(kinds) < 2:
        _fail("expected two click proposals, got %s" % r["proposals"])
    if abs(y[c1]) > 0.45:
        _fail("click in vowel not reduced: %s" % y[c1])
    if abs(y[c2]) > 0.25:
        _fail("click in pause not reduced: %s" % y[c2])
    # Neighbour speech should stay close.
    if abs(y[c1 + 8] - src[c1 + 8]) > 0.05:
        _fail("click repair smeared the vowel")


def test_t_burst_is_not_a_click():
    sr = 16000
    x = _silence(sr, 0.08, noise=0.001)
    burst_n = int(0.012 * sr)
    tburst = []
    for i in range(burst_n):
        tburst.append(0.35 * math.sin(2.0 * math.pi * 1800.0 * i / sr) * (1.0 - i / burst_n))
    x = _concat([x, tburst, _voice(sr, 0.25)])
    r = voice_repair.repair(x, sr)
    clicks = [p for p in r["proposals"] if p["kind"] == "click" and p["score"] >= 0.6]
    # A 12 ms burst must not be labelled as a mouth click.
    for p in clicks:
        dur = p["b"] - p["a"]
        if 0.07 <= p["a"] <= 0.10 and dur > 0.004:
            _fail("t burst treated as click: %s" % p)


def test_plosive_low_burst():
    sr = 16000
    pre = _silence(sr, 0.06, noise=0.001)
    burst = []
    bn = int(0.028 * sr)
    for i in range(bn):
        burst.append(0.55 * math.sin(2.0 * math.pi * 90.0 * i / sr) * math.sin(math.pi * i / bn))
    x = _concat([pre, burst, _voice(sr, 0.30)])
    r = voice_repair.repair(x, sr)
    y = _as_list(r["audio"])
    pl = [p for p in r["proposals"] if p["kind"] == "plosive" and p["score"] >= 0.5]
    if not pl:
        _fail("plosive not proposed: %s" % r["proposals"])
    a = int(0.06 * sr)
    b = a + bn
    e0 = _band_energy(x[a:b], sr, 60.0, 160.0)
    e1 = _band_energy(y[a:b], sr, 60.0, 160.0)
    if e1 > 0.55 * e0:
        _fail("plosive low band not reduced enough: %s -> %s" % (e0, e1))


def test_sibilance_reduced_not_killed():
    sr = 16000
    v = _voice(sr, 0.25)
    sib = []
    n = int(0.09 * sr)
    # Band-limited 5.5-7.2 kHz, as a real /s/ is, not broadband hiss.
    tones = (5500.0, 5800.0, 6100.0, 6400.0, 6700.0, 7000.0, 7200.0)
    state = 9
    for i in range(n):
        s = 0.0
        for k, f in enumerate(tones):
            state = (1103515245 * state + 12345) & 0x7FFFFFFF
            phase = (state / 2147483647.0) * 2.0 * math.pi
            s += math.sin(2.0 * math.pi * f * i / sr + phase * 0.15)
        sib.append(0.10 * s)
    x = _concat([v, sib, v])
    r = voice_repair.repair(x, sr)
    y = _as_list(r["audio"])
    a = int(0.25 * sr)
    b = a + n
    e0 = _band_energy(x[a:b], sr, 5000.0, 7500.0)
    e1 = _band_energy(y[a:b], sr, 5000.0, 7500.0)
    if e1 > 0.72 * e0:
        _fail("sibilance not reduced: %s -> %s" % (e0, e1))
    if e1 < 0.08 * e0:
        _fail("sibilance killed, hollow: %s -> %s" % (e0, e1))
    props = [p for p in r["proposals"] if p["kind"] == "sibilance" and p["score"] >= 0.5]
    if not props:
        _fail("sibilance not proposed")


def test_hum_50_and_60():
    for hum_f in (50.0, 60.0):
        sr = 16000
        v = _voice(sr, 0.40, f0=140.0)
        pause = _silence(sr, 0.20, noise=0.0005)
        x = _concat([pause, v, pause])
        for i in range(len(x)):
            t = i / float(sr)
            h = 0.0
            for k, g in ((1, 0.07), (2, 0.04), (3, 0.025), (4, 0.015)):
                h += g * math.sin(2.0 * math.pi * hum_f * k * t)
            x[i] += h
        r = voice_repair.repair(x, sr)
        y = _as_list(r["audio"])
        props = [p for p in r["proposals"] if p["kind"] == "hum" and p["score"] >= 0.5]
        if not props:
            _fail("hum %s not proposed: %s" % (hum_f, r["proposals"]))
        # Pause region: hum should drop.
        a = 0
        b = int(0.18 * sr)
        e0 = _band_energy(x[a:b], sr, hum_f - 3.0, hum_f + 3.0)
        e1 = _band_energy(y[a:b], sr, hum_f - 3.0, hum_f + 3.0)
        if e1 > 0.45 * e0:
            _fail("hum %s not reduced in pause: %s -> %s" % (hum_f, e0, e1))
        # Voice around 140 Hz stays.
        va = int(0.22 * sr)
        vb = int(0.55 * sr)
        v0 = _band_energy(x[va:vb], sr, 130.0, 150.0)
        v1 = _band_energy(y[va:vb], sr, 130.0, 150.0)
        if v1 < 0.55 * v0:
            _fail("hum repair ate the voice at 140 Hz")


def test_clip_flat_tops():
    sr = 16000
    x = _voice(sr, 0.35, amp=0.55)
    for i in range(len(x)):
        if x[i] > 0.32:
            x[i] = 0.32
        if x[i] < -0.32:
            x[i] = -0.32
    flat0 = _flat_run(x, 0.319)
    if flat0 < 4:
        _fail("test clip did not create flat tops")
    r = voice_repair.repair(x, sr)
    y = _as_list(r["audio"])
    props = [p for p in r["proposals"] if p["kind"] == "clip" and p["score"] >= 0.5]
    if not props:
        _fail("clip not proposed")
    flat1 = _flat_run(y, 0.319)
    if flat1 >= flat0:
        _fail("flat tops not repaired: %s -> %s" % (flat0, flat1))
    if _peak(y) <= 0.321:
        _fail("declip did not restore a peak above the clip level")


def test_echo_reduced_not_watery():
    sr = 16000
    dry = _concat([_silence(sr, 0.08, 0.0004), _voice(sr, 0.40), _silence(sr, 0.12, 0.0004)])
    delay = int(0.032 * sr)
    x = _copy(dry)
    for i in range(delay, len(x)):
        x[i] += 0.38 * dry[i - delay]
    r = voice_repair.repair(x, sr)
    y = _as_list(r["audio"])
    props = [p for p in r["proposals"] if p["kind"] == "echo" and p["score"] >= 0.45]
    if not props:
        _fail("echo not proposed: %s" % r["proposals"])
    # Delayed correlation should drop if repair ran.
    def delayed_corr(sig):
        a = sig[delay:]
        b = sig[:-delay]
        return abs(_corr(a, b))
    if r.get("applied", {}).get("echo"):
        if delayed_corr(y) > delayed_corr(x) - 0.02:
            _fail("echo correlation did not drop")
        if r["damage"]["watery"] > 0.35:
            _fail("echo repair watery: %s" % r["damage"])
        if r["damage"]["hollow"] > 0.35:
            _fail("echo repair hollow: %s" % r["damage"])


def test_noise_print_from_pauses():
    sr = 16000
    speech = _voice(sr, 0.35)
    pause = _silence(sr, 0.18, noise=0.0)
    clean = _concat([pause, speech, pause, speech, pause])
    x = _copy(clean)
    state = 11
    for i in range(len(x)):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        x[i] += 0.035 * ((state / 2147483647.0) * 2.0 - 1.0)
    r = voice_repair.repair(x, sr)
    y = _as_list(r["audio"])
    props = [p for p in r["proposals"] if p["kind"] == "noise" and p["score"] >= 0.5]
    if not props:
        _fail("noise not proposed: %s" % r["proposals"])
    # First pause noise should drop.
    a = int(0.02 * sr)
    b = int(0.16 * sr)
    if _rms(y, a, b) > 0.75 * _rms(x, a, b):
        _fail("pause noise not reduced: %s -> %s" % (_rms(x, a, b), _rms(y, a, b)))
    # Speech region still correlated with clean speech.
    sa = int(0.18 * sr)
    sb = int(0.53 * sr)
    if _corr(y[sa:sb], clean[sa:sb]) < 0.75:
        _fail("denoise damaged speech, corr=%s" % _corr(y[sa:sb], clean[sa:sb]))
    if r["damage"]["hollow"] > 0.40:
        _fail("denoise hollow")
    if r["damage"]["watery"] > 0.40:
        _fail("denoise watery")


def test_no_pause_does_not_invent_print():
    sr = 16000
    x = _voice(sr, 0.40)
    r = voice_repair.repair(x, sr)
    noise = [p for p in r["proposals"] if p["kind"] == "noise" and p["score"] >= 0.55]
    if noise:
        _fail("noise proposed with no pause print: %s" % noise)


def test_48k_and_determinism_and_params():
    sr = 48000
    x = _voice(sr, 0.20, f0=130.0)
    x[1000] += 0.9
    a = voice_repair.repair(x, sr)
    b = voice_repair.repair(x, sr)
    if _max_abs_diff(_as_list(a["audio"]), _as_list(b["audio"])) != 0.0:
        _fail("not deterministic")
    r = voice_repair.repair(x, sr, params={"click_k": 999.0, "noise_reduce_db": -4.0})
    used = r["params"]
    if used["click_k"] > 20.0 or used["click_k"] < 3.0:
        _fail("click_k not clamped: %s" % used["click_k"])
    if used["noise_reduce_db"] < 0.0:
        _fail("noise_reduce_db not clamped")


def test_empty_short_nan_words_untouched():
    r = voice_repair.repair([], 16000)
    if len(_as_list(r["audio"])) != 0:
        _fail("empty audio should stay empty")
    r = voice_repair.repair([0.1], 16000)
    if len(_as_list(r["audio"])) != 1:
        _fail("one sample length changed")
    bad = [0.0, float("nan"), 0.2, float("inf"), -0.1]
    r = voice_repair.repair(bad, 16000)
    y = _as_list(r["audio"])
    for v in y:
        if not math.isfinite(v):
            _fail("non-finite sample left in output")
    words = [{"w": "namaste", "a": 0.0, "b": 0.2, "line": 0, "conf": 0.9}]
    lines = [{"i": 0, "text": "namaste", "a": 0.0, "b": 0.2, "section": "hook"}]
    wcopy = [dict(words[0])]
    lcopy = [dict(lines[0])]
    voice_repair.repair(_voice(16000, 0.2), 16000, words=words, lines=lines)
    if words != wcopy or lines != lcopy:
        _fail("words or lines mutated")
    try:
        voice_repair.repair(_voice(16000, 0.1), 123)
        _fail("bad sample rate should raise")
    except ValueError:
        pass


def test_precision_recall_made_up():
    sr = 16000
    cases = []
    # Clean
    cases.append(("clean", _voice(sr, 0.30), set()))
    # Click
    x = _voice(sr, 0.30)
    x[int(0.11 * sr)] += 0.9
    cases.append(("click", x, {"click"}))
    # Hum
    x = _concat([_silence(sr, 0.15, 0.0004), _voice(sr, 0.30), _silence(sr, 0.15, 0.0004)])
    for i in range(len(x)):
        t = i / float(sr)
        x[i] += 0.06 * math.sin(2 * math.pi * 50 * t) + 0.03 * math.sin(2 * math.pi * 100 * t) + 0.02 * math.sin(2 * math.pi * 150 * t)
    cases.append(("hum", x, {"hum"}))
    # Noise
    clean = _concat([_silence(sr, 0.16), _voice(sr, 0.28), _silence(sr, 0.16)])
    x = _copy(clean)
    state = 21
    for i in range(len(x)):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        x[i] += 0.04 * ((state / 2147483647.0) * 2.0 - 1.0)
    cases.append(("noise", x, {"noise"}))
    # Clip
    x = _voice(sr, 0.28, amp=0.6)
    for i in range(len(x)):
        if x[i] > 0.30:
            x[i] = 0.30
        elif x[i] < -0.30:
            x[i] = -0.30
    cases.append(("clip", x, {"clip"}))

    labels = ["click", "plosive", "sibilance", "hum", "clip", "echo", "noise"]
    tp = {k: 0 for k in labels}
    fp = {k: 0 for k in labels}
    fn = {k: 0 for k in labels}
    for name, audio, truth in cases:
        r = voice_repair.repair(audio, sr)
        got = set(p["kind"] for p in r["proposals"] if p["score"] >= 0.5)
        for k in labels:
            if k in truth and k in got:
                tp[k] += 1
            elif k not in truth and k in got:
                fp[k] += 1
            elif k in truth and k not in got:
                fn[k] += 1
        if name == "clean" and got:
            _fail("clean case false proposals: %s" % got)

    # Overall: recall at least 0.6 on this tiny set, precision at least 0.7.
    TP = sum(tp.values())
    FP = sum(fp.values())
    FN = sum(fn.values())
    prec = TP / float(TP + FP) if (TP + FP) else 1.0
    rec = TP / float(TP + FN) if (TP + FN) else 1.0
    if rec < 0.60:
        _fail("recall too low: %s tp=%s fn=%s" % (rec, tp, fn))
    if prec < 0.70:
        _fail("precision too low: %s tp=%s fp=%s" % (prec, tp, fp))
    # Stash for NOTES via a side file the pack runner can read? Tests just print.
    print("precision=%.3f recall=%.3f tp=%s fp=%s fn=%s" % (prec, rec, TP, FP, FN))


def test_speed_smoke():
    sr = 48000
    x = _concat([_silence(sr, 0.2, 0.01), _voice(sr, 0.8), _silence(sr, 0.2, 0.01)])
    t0 = time.perf_counter()
    voice_repair.repair(x, sr)
    dt = time.perf_counter() - t0
    print("speed_1p2s_48k_ms=%.1f" % (dt * 1000.0))
    if dt > 8.0:
        _fail("too slow for 1.2 s of 48 kHz: %.2f s" % dt)


def _run():
    tests = [
        test_clean_voice_left_alone,
        test_click_in_vowel_and_pause,
        test_t_burst_is_not_a_click,
        test_plosive_low_burst,
        test_sibilance_reduced_not_killed,
        test_hum_50_and_60,
        test_clip_flat_tops,
        test_echo_reduced_not_watery,
        test_noise_print_from_pauses,
        test_no_pause_does_not_invent_print,
        test_48k_and_determinism_and_params,
        test_empty_short_nan_words_untouched,
        test_precision_recall_made_up,
        test_speed_smoke,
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
