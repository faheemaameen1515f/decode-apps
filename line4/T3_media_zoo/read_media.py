"""Read barcode frames and beeps from a zoo file."""

from __future__ import annotations

import subprocess
import wave

import numpy as np

from barcode import read_barcode
from beep import find_beeps


def read_frame_number(ffmpeg, path, frame_index, width, height):
    cmd = [
        ffmpeg, "-v", "error",
        "-i", path,
        "-vf", "select=eq(n\\,%s)" % int(frame_index),
        "-vframes", "1",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0 or len(proc.stdout) < width * height * 3:
        return None
    frame = np.frombuffer(proc.stdout[: width * height * 3], dtype=np.uint8).reshape((height, width, 3))
    return read_barcode(frame)


def read_wav_beeps(path):
    with wave.open(path, "rb") as wf:
        rate = wf.getframerate()
        ch = wf.getnchannels()
        n = wf.getnframes()
        raw = wf.readframes(n)
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32767.0
    if ch > 1:
        data = data.reshape(-1, ch)
    return find_beeps(data, rate)
