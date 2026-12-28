"""ctypes wrapper for S6_audio."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_LIB = None


class AudioError(ValueError):
    pass


def _name():
    if sys.platform.startswith("win"):
        return "audio.dll"
    if sys.platform == "darwin":
        return "audio.dylib"
    return "audio.so"


def load_lib(path=None):
    global _LIB
    if path is None and _LIB is not None:
        return _LIB
    lib_path = Path(path) if path is not None else _HERE / _name()
    if not lib_path.is_file():
        raise AudioError("native library not found: %s" % lib_path)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(lib_path.parent))
    lib = ctypes.CDLL(str(lib_path))
    lib.audio_have_avx2.restype = ctypes.c_int
    lib.audio_force_scalar.argtypes = [ctypes.c_int]
    lib.audio_mix.restype = ctypes.c_int
    lib.audio_mix.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_int]
    lib.audio_resample.restype = ctypes.c_int
    lib.audio_resample.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_double, ctypes.c_double, ctypes.c_int]
    lib.audio_biquad.restype = ctypes.c_int
    lib.audio_biquad.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int]
    lib.audio_compress.restype = ctypes.c_int
    lib.audio_compress.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int]
    lib.audio_limit.restype = ctypes.c_int
    lib.audio_limit.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.audio_loudness.restype = ctypes.c_int
    lib.audio_loudness.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_void_p]
    lib.audio_stretch.restype = ctypes.c_int
    lib.audio_stretch.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lib.audio_peaks.restype = ctypes.c_int
    lib.audio_peaks.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    if path is None:
        _LIB = lib
    return lib


def force_scalar(on, lib=None):
    (lib or load_lib()).audio_force_scalar(1 if on else 0)


def _audio(a, name):
    if not isinstance(a, np.ndarray) or a.dtype != np.float32 or a.ndim != 2:
        raise AudioError("%s must be float32 (n, ch)" % name)
    if a.shape[0] < 0 or a.shape[1] < 1 or a.shape[1] > 8:
        raise AudioError("%s channel count must be 1..8" % name)
    return np.ascontiguousarray(a)


def _threads(threads):
    if not isinstance(threads, (int, np.integer)) or int(threads) < 1:
        raise AudioError("threads must be an integer >= 1")
    return int(threads)


def mix(dst, src, gain0=1.0, gain1=None, threads=1, lib=None):
    dst_c = _audio(dst, "dst")
    src_c = _audio(src, "src")
    if dst_c.shape != src_c.shape:
        raise AudioError("mix shapes must match")
    if gain1 is None:
        gain1 = gain0
    work = dst if dst.flags["C_CONTIGUOUS"] else dst_c
    rc = (lib or load_lib()).audio_mix(
        src_c.ctypes.data_as(ctypes.c_void_p), work.ctypes.data_as(ctypes.c_void_p),
        src_c.shape[0], src_c.shape[1], ctypes.c_float(gain0), ctypes.c_float(gain1), _threads(threads),
    )
    if rc != 0:
        raise AudioError("audio_mix failed %d" % rc)
    if work is not dst:
        dst[:] = work
    return dst


def resample(src, sr_in, sr_out, threads=1, lib=None):
    src_c = _audio(src, "src")
    if sr_in <= 0 or sr_out <= 0:
        raise AudioError("sample rates must be positive")
    n_out = int(round(src_c.shape[0] * float(sr_out) / float(sr_in)))
    if n_out < 1:
        n_out = 1
    dst = np.empty((n_out, src_c.shape[1]), np.float32)
    rc = (lib or load_lib()).audio_resample(
        src_c.ctypes.data_as(ctypes.c_void_p), src_c.shape[0], src_c.shape[1],
        dst.ctypes.data_as(ctypes.c_void_p), n_out, float(sr_in), float(sr_out), _threads(threads),
    )
    if rc != 0:
        raise AudioError("audio_resample failed %d" % rc)
    return dst


def biquad_lowpass(src, sr, freq0, freq1=None, q=0.707, threads=1, lib=None):
    src_c = _audio(src, "src")
    if freq1 is None:
        freq1 = freq0
    dst = np.empty_like(src_c)
    rc = (lib or load_lib()).audio_biquad(
        src_c.ctypes.data_as(ctypes.c_void_p), dst.ctypes.data_as(ctypes.c_void_p),
        src_c.shape[0], src_c.shape[1], ctypes.c_float(sr), ctypes.c_float(freq0), ctypes.c_float(freq1), ctypes.c_float(q), _threads(threads),
    )
    if rc != 0:
        raise AudioError("audio_biquad failed %d" % rc)
    return dst


def compress(src, threshold_db=-18.0, ratio=4.0, attack=0.01, release=0.1, sr=48000.0, threads=1, lib=None):
    src_c = _audio(src, "src")
    dst = np.empty_like(src_c)
    rc = (lib or load_lib()).audio_compress(
        src_c.ctypes.data_as(ctypes.c_void_p), dst.ctypes.data_as(ctypes.c_void_p),
        src_c.shape[0], src_c.shape[1], ctypes.c_float(threshold_db), ctypes.c_float(ratio),
        ctypes.c_float(attack), ctypes.c_float(release), ctypes.c_float(sr), _threads(threads),
    )
    if rc != 0:
        raise AudioError("audio_compress failed %d" % rc)
    return dst


def limit(src, ceiling=0.89, lookahead=64, threads=1, lib=None):
    src_c = _audio(src, "src")
    dst = np.empty_like(src_c)
    rc = (lib or load_lib()).audio_limit(
        src_c.ctypes.data_as(ctypes.c_void_p), dst.ctypes.data_as(ctypes.c_void_p),
        src_c.shape[0], src_c.shape[1], ctypes.c_float(ceiling), int(lookahead), _threads(threads),
    )
    if rc != 0:
        raise AudioError("audio_limit failed %d" % rc)
    return dst


def loudness(src, sr=48000.0, lib=None):
    src_c = _audio(src, "src")
    out = ctypes.c_float()
    rc = (lib or load_lib()).audio_loudness(
        src_c.ctypes.data_as(ctypes.c_void_p), src_c.shape[0], src_c.shape[1], ctypes.c_float(sr), ctypes.byref(out),
    )
    if rc != 0:
        raise AudioError("audio_loudness failed %d" % rc)
    return float(out.value)


def stretch(src, ratio, threads=1, lib=None):
    src_c = _audio(src, "src")
    if ratio < 0.25 or ratio > 4.0:
        raise AudioError("stretch ratio must be 0.25 to 4")
    n_out = max(1, int(round(src_c.shape[0] * ratio)))
    dst = np.empty((n_out, src_c.shape[1]), np.float32)
    rc = (lib or load_lib()).audio_stretch(
        src_c.ctypes.data_as(ctypes.c_void_p), src_c.shape[0], src_c.shape[1],
        dst.ctypes.data_as(ctypes.c_void_p), n_out, _threads(threads),
    )
    if rc != 0:
        raise AudioError("audio_stretch failed %d" % rc)
    return dst


def peaks(src, bin_size, threads=1, lib=None):
    src_c = _audio(src, "src")
    if bin_size < 1:
        raise AudioError("bin size must be >= 1")
    nb = (src_c.shape[0] + bin_size - 1) // bin_size
    mins = np.empty(nb, np.float32)
    maxs = np.empty(nb, np.float32)
    rc = (lib or load_lib()).audio_peaks(
        src_c.ctypes.data_as(ctypes.c_void_p), src_c.shape[0], src_c.shape[1], int(bin_size),
        mins.ctypes.data_as(ctypes.c_void_p), maxs.ctypes.data_as(ctypes.c_void_p), nb, _threads(threads),
    )
    if rc != 0:
        raise AudioError("audio_peaks failed %d" % rc)
    return mins, maxs
