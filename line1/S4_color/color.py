"""ctypes wrapper for S4_color. Checks sizes, copies unsafe layouts, calls the C library."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_LIB = None


class ColorError(ValueError):
    pass


def _name():
    if sys.platform.startswith("win"):
        return "color.dll"
    if sys.platform == "darwin":
        return "color.dylib"
    return "color.so"


def load_lib(path=None):
    global _LIB
    if path is None and _LIB is not None:
        return _LIB
    lib_path = Path(path) if path is not None else _HERE / _name()
    if not lib_path.is_file():
        raise ColorError("native library not found: %s" % lib_path)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(lib_path.parent))
    lib = ctypes.CDLL(str(lib_path))
    lib.color_have_avx2.restype = ctypes.c_int
    lib.color_force_scalar.argtypes = [ctypes.c_int]
    lib.color_grade.restype = ctypes.c_int
    lib.color_grade.argtypes = (
        [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        + [ctypes.c_float] * 10
        + [ctypes.c_void_p] * 7
        + [ctypes.c_float] * 9
        + [ctypes.c_void_p, ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_uint32]
    )
    lib.color_rgb_to_yuv.restype = ctypes.c_int
    lib.color_rgb_to_yuv.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.color_yuv_to_rgb.restype = ctypes.c_int
    lib.color_yuv_to_rgb.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    if path is None:
        _LIB = lib
    return lib


def force_scalar(on, lib=None):
    (lib or load_lib()).color_force_scalar(1 if on else 0)


def have_avx2(lib=None):
    return bool((lib or load_lib()).color_have_avx2())


def _check_threads(threads):
    if not isinstance(threads, (int, np.integer)) or int(threads) < 1:
        raise ColorError("threads must be an integer >= 1")
    return int(threads)


def _as_rgba(arr, name):
    if not isinstance(arr, np.ndarray):
        raise ColorError("%s must be a numpy array" % name)
    if arr.ndim != 3 or arr.shape[2] != 4:
        raise ColorError("%s must have shape (h, w, 4)" % name)
    if arr.shape[0] < 1 or arr.shape[1] < 1:
        raise ColorError("%s height and width must be >= 1" % name)
    if arr.dtype != np.float32:
        raise ColorError("%s dtype must be float32" % name)
    return np.ascontiguousarray(arr)


def _ptr(a, n, name):
    if a is None:
        return None
    a = np.ascontiguousarray(a, dtype=np.float32)
    if a.size != n:
        raise ColorError("%s must have %d floats" % (name, n))
    return a.ctypes.data_as(ctypes.c_void_p)


def grade(src, threads=1, lib=None, **kw):
    src_c = _as_rgba(src, "src")
    threads = _check_threads(threads)
    dst = np.empty_like(src_c)
    h, w = src_c.shape[:2]
    lut = kw.get("lut")
    lut_n = 0
    lut_ptr = None
    if lut is not None:
        lut = np.ascontiguousarray(lut, dtype=np.float32)
        if lut.ndim != 4 or lut.shape[3] != 3 or lut.shape[0] != lut.shape[1] or lut.shape[1] != lut.shape[2]:
            raise ColorError("lut must have shape (n,n,n,3)")
        lut_n = int(lut.shape[0])
        if lut_n not in (17, 33, 65):
            raise ColorError("lut size must be 17, 33 or 65")
        lut_ptr = lut.ctypes.data_as(ctypes.c_void_p)
    lib = lib or load_lib()
    rc = lib.color_grade(
        src_c.ctypes.data_as(ctypes.c_void_p), w * 4,
        dst.ctypes.data_as(ctypes.c_void_p), w * 4, w, h, threads,
        ctypes.c_float(kw.get("exposure", 0.0)),
        ctypes.c_float(kw.get("wb_r", 1.0)),
        ctypes.c_float(kw.get("wb_b", 1.0)),
        ctypes.c_float(kw.get("contrast", 1.0)),
        ctypes.c_float(kw.get("highlights", 0.0)),
        ctypes.c_float(kw.get("shadows", 0.0)),
        ctypes.c_float(kw.get("whites", 0.0)),
        ctypes.c_float(kw.get("blacks", 0.0)),
        ctypes.c_float(kw.get("saturation", 1.0)),
        ctypes.c_float(kw.get("vibrance", 0.0)),
        _ptr(kw.get("curve_r"), 256, "curve_r"),
        _ptr(kw.get("curve_g"), 256, "curve_g"),
        _ptr(kw.get("curve_b"), 256, "curve_b"),
        _ptr(kw.get("curve_m"), 256, "curve_m"),
        _ptr(kw.get("hue_hue"), 256, "hue_hue"),
        _ptr(kw.get("hue_sat"), 256, "hue_sat"),
        _ptr(kw.get("hue_lum"), 256, "hue_lum"),
        ctypes.c_float(kw.get("lift_r", 0.0)), ctypes.c_float(kw.get("lift_g", 0.0)), ctypes.c_float(kw.get("lift_b", 0.0)),
        ctypes.c_float(kw.get("gamma_r", 1.0)), ctypes.c_float(kw.get("gamma_g", 1.0)), ctypes.c_float(kw.get("gamma_b", 1.0)),
        ctypes.c_float(kw.get("gain_r", 1.0)), ctypes.c_float(kw.get("gain_g", 1.0)), ctypes.c_float(kw.get("gain_b", 1.0)),
        lut_ptr, lut_n,
        ctypes.c_float(kw.get("vignette", 0.0)),
        ctypes.c_float(kw.get("grain", 0.0)),
        ctypes.c_uint32(int(kw.get("seed", 0)) & 0xFFFFFFFF),
    )
    if rc != 0:
        raise ColorError("color_grade failed %d" % rc)
    return dst


def _yuv_size(w, h, fmt):
    if fmt == 2:
        return w * h * 2 + w * (h // 2) * 2
    return w * h + (w * h) // 2


FMT = {"nv12": 0, "i420": 1, "p010": 2}
MAT = {"bt601": 0, "bt709": 1, "bt2020": 2}


def rgb_to_yuv(src, fmt="nv12", matrix="bt709", yuv_range="limited", threads=1, lib=None):
    src_c = _as_rgba(src, "src")
    threads = _check_threads(threads)
    h, w = src_c.shape[:2]
    if (w & 1) or (h & 1) or w < 2 or h < 2:
        raise ColorError("YUV needs even width and height of at least 2")
    if fmt not in FMT or matrix not in MAT or yuv_range not in ("limited", "full"):
        raise ColorError("unknown YUV format, matrix or range")
    fmt_i = FMT[fmt]
    out = np.zeros(_yuv_size(w, h, fmt_i), dtype=np.uint8)
    rc = (lib or load_lib()).color_rgb_to_yuv(
        src_c.ctypes.data_as(ctypes.c_void_p), w * 4, w, h,
        out.ctypes.data_as(ctypes.c_void_p), fmt_i, MAT[matrix], 1 if yuv_range == "full" else 0, threads,
    )
    if rc != 0:
        raise ColorError("rgb_to_yuv failed %d" % rc)
    return out


def yuv_to_rgb(buf, w, h, fmt="nv12", matrix="bt709", yuv_range="limited", threads=1, lib=None):
    if not isinstance(buf, np.ndarray):
        raise ColorError("buf must be a numpy array")
    threads = _check_threads(threads)
    w = int(w)
    h = int(h)
    if (w & 1) or (h & 1) or w < 2 or h < 2:
        raise ColorError("YUV needs even width and height of at least 2")
    if fmt not in FMT or matrix not in MAT or yuv_range not in ("limited", "full"):
        raise ColorError("unknown YUV format, matrix or range")
    buf = np.ascontiguousarray(buf, dtype=np.uint8)
    need = _yuv_size(w, h, FMT[fmt])
    if buf.size < need:
        raise ColorError("YUV buffer is too small")
    dst = np.empty((h, w, 4), dtype=np.float32)
    rc = (lib or load_lib()).color_yuv_to_rgb(
        buf.ctypes.data_as(ctypes.c_void_p), w, h,
        dst.ctypes.data_as(ctypes.c_void_p), w * 4,
        FMT[fmt], MAT[matrix], 1 if yuv_range == "full" else 0, threads,
    )
    if rc != 0:
        raise ColorError("yuv_to_rgb failed %d" % rc)
    return dst
