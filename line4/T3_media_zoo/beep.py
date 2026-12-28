"""Make and find the once-per-second beep."""

from __future__ import annotations

import math
import wave

import numpy as np


def write_wav(path, seconds, sample_rate, channels, beep_hz=1000.0, delay=0.0):
    seconds = float(seconds)
    sample_rate = int(sample_rate)
    channels = int(channels)
    n = int(round(seconds * sample_rate))
    t = np.arange(n, dtype=np.float64) / sample_rate
    audio = np.zeros(n, dtype=np.float64)
    # beep for 40 ms at each whole second, after `delay`
    beep_len = int(0.04 * sample_rate)
    start_sec = int(math.ceil(delay))
    end_sec = int(math.floor(seconds + delay))
    for sec in range(0, int(math.floor(seconds)) + 1):
        at = sec + delay
        i0 = int(round(at * sample_rate))
        if i0 < 0 or i0 >= n:
            continue
        i1 = min(n, i0 + beep_len)
        tt = np.arange(i1 - i0) / sample_rate
        audio[i0:i1] = 0.6 * np.sin(2 * math.pi * beep_hz * tt)
    pcm = np.clip(audio * 32767.0, -32767, 32767).astype(np.int16)
    if channels == 1:
        interleaved = pcm
    else:
        interleaved = np.repeat(pcm[:, None], channels, axis=1).reshape(-1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(interleaved.tobytes())


def find_beeps(samples, sample_rate, thresh=0.2):
    """samples: 1d float -1..1. Return beep start times."""
    samples = np.asarray(samples, dtype=np.float64)
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    sample_rate = int(sample_rate)
    win = max(1, int(0.01 * sample_rate))
    times = []
    i = 0
    n = len(samples)
    last = -1.0
    while i + win <= n:
        energy = float(np.sqrt(np.mean(samples[i:i + win] ** 2)))
        t = i / sample_rate
        if energy >= thresh and (t - last) > 0.3:
            times.append(t)
            last = t
            i += int(0.2 * sample_rate)
        else:
            i += win
    return times
