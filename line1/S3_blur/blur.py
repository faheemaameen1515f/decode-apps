"""ctypes wrapper for S3_blur."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

EDGE_TRANSPARENT = 0
EDGE_REPEAT = 1

_HERE = Path(__file__).resolve().parent
_LIB = None


class BlurError(ValueError):
    pass


def _name():
    if sys.platform.startswith("win"):
        return "blur.dll"
    if sys.platform == "darwin":
        return "blur.dylib"
    return "blur.so"


def load_lib(path=None):
    global _LIB
    if path is None and _LIB is not None:
        return _LIB
    lib_path = Path(path) if path is not None else _HERE / _name()
    if not lib_path.is_file():
        raise BlurError("native library not found: %s" % lib_path)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(lib_path.parent))
    lib = ctypes.CDLL(str(lib_path))
    common = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.blur_box.argtypes = common + [ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.blur_box.restype = ctypes.c_int
    lib.blur_gaussian.argtypes = common + [ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.blur_gaussian.restype = ctypes.c_int
    lib.blur_directional.argtypes = common + [ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.blur_directional.restype = ctypes.c_int
    lib.blur_radial.argtypes = common + [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.blur_radial.restype = ctypes.c_int
    lib.blur_zoom.argtypes = common + [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.blur_zoom.restype = ctypes.c_int
    lib.blur_unsharp.argtypes = common + [ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.blur_unsharp.restype = ctypes.c_int
    lib.blur_glow.argtypes = common + [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int]
    lib.blur_glow.restype = ctypes.c_int
    lib.blur_median.argtypes = common + [ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.blur_median.restype = ctypes.c_int
    if path is None:
        _LIB = lib
    return lib


MAX_SIDE = 16384


def _prep(src):
    if not isinstance(src, np.ndarray) or src.dtype != np.float32 or src.ndim != 3 or src.shape[2] != 4:
        raise BlurError("src must be float32 (h, w, 4)")
    if src.shape[0] < 1 or src.shape[1] < 1:
        raise BlurError("empty picture")
    if src.shape[0] > MAX_SIDE or src.shape[1] > MAX_SIDE:
        raise BlurError("picture is larger than %d on one side" % MAX_SIDE)
    src_c = np.ascontiguousarray(src)
    if not np.isfinite(src_c).all():
        src_c = np.array(src_c, copy=True, order="C")
        src_c[~np.isfinite(src_c)] = 0.0
    dst = np.empty_like(src_c)
    return src_c, dst


def _edge(edge):
    if edge in ("transparent", 0):
        return 0
    if edge in ("repeat", "repeated", 1):
        return 1
    raise BlurError("edge must be transparent or repeat")


def _threads(threads):
    try:
        n = int(threads)
    except (TypeError, ValueError, OverflowError):
        raise BlurError("threads must be an integer >= 1")
    if n < 1:
        raise BlurError("threads must be >= 1")
    return n


def _finite(value, name):
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        raise BlurError("%s must be a finite number" % name)
    if not np.isfinite(v):
        raise BlurError("%s must be a finite number" % name)
    return v


def _call(fn, src, extra, lib):
    src_c, dst = _prep(src)
    h, w = src_c.shape[:2]
    rc = fn(src_c.ctypes.data_as(ctypes.c_void_p), w * 4, dst.ctypes.data_as(ctypes.c_void_p), w * 4, w, h, *extra)
    if rc != 0:
        raise BlurError("blur failed %d" % rc)
    return dst


def box(src, radius, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    radius = _finite(radius, "radius")
    if radius < 0.0 or radius > 500.0:
        raise BlurError("box radius must be 0..500")
    return _call(lib.blur_box, src, [ctypes.c_float(radius), _edge(edge), _threads(threads)], lib)


def gaussian(src, radius, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    radius = _finite(radius, "radius")
    if radius < 0.1 or radius > 500.0:
        raise BlurError("gaussian radius must be 0.1..500")
    return _call(lib.blur_gaussian, src, [ctypes.c_float(radius), _edge(edge), _threads(threads)], lib)


def directional(src, radius, angle_deg, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    radius = _finite(radius, "radius")
    angle_deg = _finite(angle_deg, "angle")
    if radius < 0.0 or radius > 500.0:
        raise BlurError("directional radius must be 0..500")
    return _call(lib.blur_directional, src, [ctypes.c_float(radius), ctypes.c_float(angle_deg), _edge(edge), _threads(threads)], lib)


def radial(src, amount, cx, cy, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    amount = _finite(amount, "amount")
    cx = _finite(cx, "cx")
    cy = _finite(cy, "cy")
    return _call(lib.blur_radial, src, [ctypes.c_float(amount), ctypes.c_float(cx), ctypes.c_float(cy), _edge(edge), _threads(threads)], lib)


def zoom(src, amount, cx, cy, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    amount = _finite(amount, "amount")
    cx = _finite(cx, "cx")
    cy = _finite(cy, "cy")
    return _call(lib.blur_zoom, src, [ctypes.c_float(amount), ctypes.c_float(cx), ctypes.c_float(cy), _edge(edge), _threads(threads)], lib)


def unsharp(src, radius, amount, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    radius = _finite(radius, "radius")
    amount = _finite(amount, "amount")
    if radius < 0.1 or radius > 500.0:
        raise BlurError("unsharp radius must be 0.1..500")
    return _call(lib.blur_unsharp, src, [ctypes.c_float(radius), ctypes.c_float(amount), _edge(edge), _threads(threads)], lib)


def glow(src, threshold, radius, intensity, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    threshold = _finite(threshold, "threshold")
    radius = _finite(radius, "radius")
    intensity = _finite(intensity, "intensity")
    if radius < 0.1 or radius > 250.0:
        raise BlurError("glow radius must be 0.1..250")
    return _call(lib.blur_glow, src, [ctypes.c_float(threshold), ctypes.c_float(radius), ctypes.c_float(intensity), _edge(edge), _threads(threads)], lib)


def median(src, ksize, edge="repeat", threads=1, lib=None):
    lib = lib or load_lib()
    try:
        ksize = int(ksize)
    except (TypeError, ValueError, OverflowError):
        raise BlurError("median size must be 3 or 5")
    if ksize != 3 and ksize != 5:
        raise BlurError("median size must be 3 or 5")
    return _call(lib.blur_median, src, [ksize, _edge(edge), _threads(threads)], lib)
