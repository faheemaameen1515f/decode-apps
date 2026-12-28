"""Tests for S6_audio."""

from __future__ import annotations

import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audio  # noqa: E402


def build(sanitize=False):
    src = HERE / "audio.c"
    out = HERE / (("audio_asan.dll" if sanitize else "audio.dll") if sys.platform.startswith("win") else ("audio_asan.so" if sanitize else "audio.so"))
    if sanitize:
        cc = r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin\clang.exe" if sys.platform.startswith("win") else "clang"
        cmd = [cc, "-fsanitize=address,undefined", "-g", "-O1", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    else:
        cc = r"C:\Users\Docker\winlibs\mingw64\bin\gcc.exe" if sys.platform.startswith("win") else "gcc"
        cmd = [cc, "-O3", "-std=c11", "-shared", "-o", str(out), str(src), "-lm"]
    subprocess.check_call(cmd)
    return out


def ref_mix(dst, src, g0, g1):
    n = src.shape[0]
    out = dst.copy()
    for i in range(n):
        t = 0.0 if n <= 1 else i / (n - 1)
        g = g0 + (g1 - g0) * t
        out[i] += src[i] * g
    return out


def sine(n, sr, freq, amp, ch=2):
    t = np.arange(n, dtype=np.float32) / np.float32(sr)
    s = (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    return np.stack([s] * ch, axis=1)


def test_mix(lib):
    rng = np.random.default_rng(1)
    sizes = [1, 2, 7, 64, 1000]
    while len(sizes) < 200:
        sizes.append(int(rng.integers(1, 300)))
    for n in sizes:
        src = rng.standard_normal((n, 2)).astype(np.float32)
        dst = rng.standard_normal((n, 2)).astype(np.float32)
        before_s, before_d = src.copy(), dst.copy()
        audio.mix(dst, src, 0.25, 0.75, lib=lib)
        ref = ref_mix(before_d, src, 0.25, 0.75)
        if float(np.max(np.abs(dst - ref))) > 1e-6:
            raise AssertionError("mix %d" % n)
        if not np.array_equal(src, before_s):
            raise AssertionError("mix changed src")


def test_resample(lib):
    n = 4800
    src = sine(n, 48000, 1000, 0.5)
    same = audio.resample(src, 48000, 48000, lib=lib)
    if same.shape[0] != n:
        raise AssertionError("same rate length")
    if float(np.max(np.abs(same[64:-64] - src[64:-64]))) > 0.02:
        raise AssertionError("48k identity")
    src441 = sine(4410, 44100, 1000, 0.5)
    up = audio.resample(src441, 44100, 48000, lib=lib)
    const = np.full((100, 2), 0.3, np.float32)
    c2 = audio.resample(const, 44100, 48000, lib=lib)
    if float(np.max(np.abs(c2 - 0.3))) > 1e-4:
        raise AssertionError("constant resample")
    # frequency stays near 1 kHz after 44.1 -> 48
    spec = np.abs(np.fft.rfft(up[:, 0]))
    freqs = np.fft.rfftfreq(up.shape[0], 1.0 / 48000)
    peak = freqs[int(np.argmax(spec))]
    if abs(peak - 1000) > 20:
        raise AssertionError("resample pitch %g" % peak)


def test_biquad(lib):
    sr = 48000
    low = sine(4800, sr, 200, 0.5)
    high = sine(4800, sr, 8000, 0.5)
    yl = audio.biquad_lowpass(low, sr, 1000, lib=lib)
    yh = audio.biquad_lowpass(high, sr, 1000, lib=lib)
    if float(np.sqrt(np.mean(yl[1000:] ** 2))) < 0.2:
        raise AssertionError("lowpass killed low tone")
    if float(np.sqrt(np.mean(yh[1000:] ** 2))) > 0.1:
        raise AssertionError("lowpass passed high tone")
    sweep = audio.biquad_lowpass(low, sr, 400, 2000, lib=lib)
    if not np.isfinite(sweep).all():
        raise AssertionError("sweep not finite")


def test_compress_limit(lib):
    quiet = sine(2000, 48000, 440, 0.05)
    loud = sine(2000, 48000, 440, 0.8)
    cq = audio.compress(quiet, threshold_db=-12, ratio=4, lib=lib)
    cl = audio.compress(loud, threshold_db=-12, ratio=4, lib=lib)
    if float(np.max(np.abs(cq[200:] - quiet[200:]))) > 0.02:
        raise AssertionError("compressor changed quiet signal")
    if float(np.max(np.abs(cl[500:]))) >= float(np.max(np.abs(loud[500:]))):
        raise AssertionError("compressor did not reduce loud signal")
    hot = sine(2000, 48000, 1000, 0.95)
    lim = audio.limit(hot, ceiling=0.5, lookahead=32, lib=lib)
    if float(np.max(np.abs(lim[64:]))) > 0.52:
        raise AssertionError("limiter peak %g" % float(np.max(np.abs(lim))))
    if float(np.max(np.abs(lim[:16]))) > 1e-6:
        raise AssertionError("limiter lookahead delay")


def test_loudness(lib):
    sr = 48000
    amp = 10 ** (-23.0 / 20.0)
    src = sine(sr * 4, sr, 1000, amp, ch=2)
    lufs = audio.loudness(src, sr, lib=lib)
    print("R128 stereo 1 kHz -23 dBFS: %.3f LUFS" % lufs)
    if abs(lufs + 23.0) > 0.2:
        raise AssertionError("R128 expected -23, got %g" % lufs)
    silence = np.zeros((sr, 2), np.float32)
    ls = audio.loudness(silence, sr, lib=lib)
    if not math.isfinite(ls) or ls > -60:
        raise AssertionError("silence loudness %g" % ls)


def test_stretch_peaks(lib):
    sr = 48000
    src = sine(sr, sr, 440, 0.4)
    one = audio.stretch(src, 1.0, lib=lib)
    if abs(one.shape[0] - src.shape[0]) > 2:
        raise AssertionError("stretch 1 length")
    half = audio.stretch(src, 0.5, lib=lib)
    dbl = audio.stretch(src, 2.0, lib=lib)
    if abs(half.shape[0] - src.shape[0] // 2) > 4:
        raise AssertionError("stretch 0.5 length")
    if abs(dbl.shape[0] - src.shape[0] * 2) > 4:
        raise AssertionError("stretch 2 length")
    spec = np.abs(np.fft.rfft(dbl[2000:12000, 0]))
    freqs = np.fft.rfftfreq(10000, 1.0 / sr)
    peak = freqs[int(np.argmax(spec))]
    if abs(peak - 440) > 30:
        raise AssertionError("stretch pitch %g" % peak)
    mins, maxs = audio.peaks(src, 128, lib=lib)
    ref_min = src[:128].min()
    ref_max = src[:128].max()
    if abs(mins[0] - ref_min) > 1e-6 or abs(maxs[0] - ref_max) > 1e-6:
        raise AssertionError("peaks")
    tiny = np.full((64, 2), 1e-30, np.float32)
    out = audio.biquad_lowpass(tiny, sr, 1000, lib=lib)
    if not np.isfinite(out).all():
        raise AssertionError("denormal")


def test_threads(lib):
    src = sine(4000, 48000, 500, 0.3)
    a = np.zeros_like(src)
    b = np.zeros_like(src)
    audio.mix(a, src, 0.5, 1.0, threads=1, lib=lib)
    audio.mix(b, src, 0.5, 1.0, threads=4, lib=lib)
    if not np.array_equal(a, b):
        raise AssertionError("threads")


def bench(lib):
    src = sine(48000, 48000, 440, 0.2)
    dst = np.zeros_like(src)

    def time_ms(fn, n=3):
        fn()
        t0 = time.perf_counter()
        for _ in range(n):
            fn()
        return (time.perf_counter() - t0) * 1000.0 / n

    print("BENCH audio 1 second stereo 48 kHz")
    for th in (1, 2, 4):
        print("  mix threads=%d  %.3f ms" % (th, time_ms(lambda th=th: audio.mix(dst, src, 0.8, 0.8, threads=th, lib=lib))))
    for th in (1, 2, 4):
        print("  resample threads=%d  %.3f ms" % (th, time_ms(lambda th=th: audio.resample(src, 48000, 44100, threads=th, lib=lib), n=1)))
    print("  loudness  %.3f ms" % time_ms(lambda: audio.loudness(src, 48000, lib=lib), n=1))
    t0 = time.perf_counter()
    _ = src * 0.8
    print("  numpy gain  %.3f ms" % ((time.perf_counter() - t0) * 1000.0))


def run_all(lib, do_bench=True):
    test_mix(lib)
    test_resample(lib)
    test_biquad(lib)
    test_compress_limit(lib)
    test_loudness(lib)
    test_stretch_peaks(lib)
    test_threads(lib)
    print("all tests passed")
    if do_bench:
        bench(lib)


def main():
    lib = audio.load_lib(build(False))
    run_all(lib, True)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        p = Path(r"C:\Users\Docker\llvm-mingw\llvm-mingw-20261215-ucrt-x86_64\bin")
        if p.is_dir():
            os.add_dll_directory(str(p))
    asan = audio.load_lib(build(True))
    run_all(asan, False)
    print("sanitizer tests passed")


if __name__ == "__main__":
    main()
