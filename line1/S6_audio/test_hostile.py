"""100 hostile inputs for S6_audio. Each case must return a finite result or a clean error."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audio  # noqa: E402


def lib():
    if sys.platform.startswith("win"):
        path = HERE / "audio.dll"
    elif sys.platform == "darwin":
        path = HERE / "audio.dylib"
    else:
        path = HERE / "audio.so"
    return audio.load_lib(path)


def finite_or_error(fn):
    try:
        out = fn()
    except (audio.AudioError, ValueError, TypeError, OverflowError):
        return
    items = out if isinstance(out, tuple) else (out,)
    for item in items:
        if isinstance(item, np.ndarray) and item.dtype == np.float32 and not np.isfinite(item).all():
            raise AssertionError("non-finite output")
        if isinstance(item, float) and not np.isfinite(item):
            raise AssertionError("non-finite loudness")


def tone(n, ch=2):
    t = np.arange(n, dtype=np.float32) / 48000.0
    x = (0.1 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    return np.repeat(x[:, None], ch, axis=1)


def cases():
    L = lib()
    src = tone(64)
    out = []

    def add(name, fn):
        out.append((name, fn))

    add("none", lambda: audio.mix(None, src, lib=L))
    add("list", lambda: audio.resample([[0.0]], 48000, 44100, lib=L))
    add("dtype", lambda: audio.compress(src.astype(np.float64), lib=L))
    add("ndim", lambda: audio.limit(np.zeros(8, np.float32), lib=L))
    add("empty", lambda: audio.peaks(np.zeros((0, 2), np.float32), 8, lib=L))
    add("channels 0", lambda: audio.mix(np.zeros((4, 0), np.float32), np.zeros((4, 0), np.float32), lib=L))
    add("channels 9", lambda: audio.loudness(np.zeros((8, 9), np.float32), lib=L))
    add("threads 0", lambda: audio.mix(src.copy(), src, threads=0, lib=L))
    add("threads text", lambda: audio.resample(src, 48000, 44100, threads="चार", lib=L))
    add("one sample", lambda: audio.resample(tone(1), 48000, 44100, lib=L))
    add("one channel", lambda: audio.biquad_lowpass(tone(32, 1), 48000, 1000, lib=L))
    nan = src.copy(); nan[0, 0] = np.nan
    add("nan", lambda: audio.compress(nan, lib=L))
    inf = src.copy(); inf[1, 1] = np.inf
    add("inf", lambda: audio.limit(inf, lib=L))
    add("gain nan", lambda: audio.mix(src.copy(), src, gain0=float("nan"), lib=L))
    add("rate 0", lambda: audio.resample(src, 0, 44100, lib=L))
    add("rate nan", lambda: audio.resample(src, float("nan"), 44100, lib=L))
    add("rate text", lambda: audio.resample(src, "अड़तालीस", 44100, lib=L))
    add("three hours out", lambda: audio.resample(src, 1.0, 1.0e12, lib=L))
    add("freq nan", lambda: audio.biquad_lowpass(src, 48000, float("nan"), lib=L))
    add("q 0", lambda: audio.biquad_lowpass(src, 48000, 1000, q=0, lib=L))
    add("ratio 0", lambda: audio.compress(src, ratio=0, lib=L))
    add("attack nan", lambda: audio.compress(src, attack=float("nan"), lib=L))
    add("ceiling 0", lambda: audio.limit(src, ceiling=0, lib=L))
    add("lookahead huge", lambda: audio.limit(src, lookahead=10**9, lib=L))
    add("lookahead text", lambda: audio.limit(src, lookahead="🙂", lib=L))
    add("stretch 0", lambda: audio.stretch(src, 0.0, lib=L))
    add("stretch 8", lambda: audio.stretch(src, 8.0, lib=L))
    add("stretch nan", lambda: audio.stretch(src, float("nan"), lib=L))
    add("bin 0", lambda: audio.peaks(src, 0, lib=L))
    add("bin text", lambda: audio.peaks(src, "आठ", lib=L))
    add("sr loudness 0", lambda: audio.loudness(src, sr=0, lib=L))
    add("shape mismatch", lambda: audio.mix(src.copy(), tone(32), lib=L))
    add("fortran", lambda: audio.compress(np.asfortranarray(src), lib=L))
    raw = np.zeros(src.nbytes + 8, np.uint8)
    view = np.ndarray(src.shape, np.float32, buffer=raw, offset=4)
    view[:] = src
    add("unaligned", lambda: audio.limit(view, lib=L))
    add("silence loudness", lambda: audio.loudness(np.zeros((480, 2), np.float32), lib=L))
    add("stretch half", lambda: audio.stretch(src, 0.5, lib=L))
    add("peaks", lambda: audio.peaks(src, 7, lib=L))
    add("mix ramp", lambda: audio.mix(src.copy(), src, gain0=0.0, gain1=1.0, lib=L))

    k = 0
    while len(out) < 100:
        n = 1 + (k % 40)
        ch = 1 + (k % 3)
        buf = tone(n, ch)
        if k % 11 == 0:
            buf[0, 0] = np.nan
        op = k % 6
        if op == 0:
            add("mix %d" % n, lambda buf=buf: audio.mix(buf.copy(), buf, lib=L))
        elif op == 1:
            add("rs %d" % n, lambda buf=buf: audio.resample(buf, 48000, 44100, lib=L))
        elif op == 2:
            add("bq %d" % n, lambda buf=buf: audio.biquad_lowpass(buf, 48000, 800 + k, lib=L))
        elif op == 3:
            add("cp %d" % n, lambda buf=buf: audio.compress(buf, lib=L))
        elif op == 4:
            add("st %d" % n, lambda buf=buf: audio.stretch(buf, 1.25, lib=L))
        else:
            add("pk %d" % n, lambda buf=buf: audio.peaks(buf, 3, lib=L))
        k += 1
    return out[:100]


def main():
    items = cases()
    if len(items) != 100:
        raise AssertionError("expected 100 hostile inputs, got %d" % len(items))
    for name, fn in items:
        try:
            finite_or_error(fn)
        except Exception as exc:
            raise AssertionError("%s crashed: %s" % (name, exc))
    print("100 hostile inputs passed")


if __name__ == "__main__":
    main()
