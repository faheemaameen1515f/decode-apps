"""ctypes wrapper for S5_raster."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

OP_MOVE = 0
OP_LINE = 1
OP_CUBIC = 2
OP_CLOSE = 3
CAP_BUTT = 0
CAP_ROUND = 1
CAP_SQUARE = 2
JOIN_MITER = 0
JOIN_ROUND = 1
JOIN_BEVEL = 2

_HERE = Path(__file__).resolve().parent
_LIB = None


class RasterError(ValueError):
    pass


def _name():
    if sys.platform.startswith("win"):
        return "raster.dll"
    if sys.platform == "darwin":
        return "raster.dylib"
    return "raster.so"


def load_lib(path=None):
    global _LIB
    if path is None and _LIB is not None:
        return _LIB
    lib_path = Path(path) if path is not None else _HERE / _name()
    if not lib_path.is_file():
        raise RasterError("native library not found: %s" % lib_path)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(lib_path.parent))
    lib = ctypes.CDLL(str(lib_path))
    lib.raster_have_avx2.restype = ctypes.c_int
    lib.raster_force_scalar.argtypes = [ctypes.c_int]
    lib.raster_fill.restype = ctypes.c_int
    lib.raster_fill.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_float, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
    ]
    lib.raster_stroke.restype = ctypes.c_int
    lib.raster_stroke.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_float, ctypes.c_int, ctypes.c_int, ctypes.c_float,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_float,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_float, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
    ]
    if path is None:
        _LIB = lib
    return lib


def force_scalar(on, lib=None):
    (lib or load_lib()).raster_force_scalar(1 if on else 0)


def have_avx2(lib=None):
    return bool((lib or load_lib()).raster_have_avx2())


def _check_dst(dst):
    if not isinstance(dst, np.ndarray) or dst.dtype != np.float32 or dst.ndim != 3 or dst.shape[2] != 4:
        raise RasterError("dst must be float32 (h,w,4)")
    if dst.shape[0] < 1 or dst.shape[1] < 1:
        raise RasterError("dst height and width must be >= 1")
    if dst.shape[0] > 16384 or dst.shape[1] > 16384:
        raise RasterError("dst is larger than 16384 on one side")
    return dst


def _finite(value, name):
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        raise RasterError("%s must be a finite number" % name)
    if not np.isfinite(v):
        raise RasterError("%s must be a finite number" % name)
    return v


def _coord(value):
    v = _finite(value, "path coordinate")
    if v < -1.0e6 or v > 1.0e6:
        raise RasterError("path coordinate is outside -1e6..1e6")
    return v


def _check_threads(threads):
    if not isinstance(threads, (int, np.integer)) or int(threads) < 1:
        raise RasterError("threads must be an integer >= 1")
    return int(threads)


def encode_path(commands):
    if commands is None:
        raise RasterError("path commands are required")
    try:
        commands = list(commands)
    except TypeError:
        raise RasterError("path commands must be a sequence")
    if len(commands) > 100000:
        raise RasterError("path has more than 100000 commands")
    ops = []
    pts = []
    for cmd in commands:
        try:
            kind = cmd[0]
        except (TypeError, IndexError, KeyError):
            raise RasterError("bad path command")
        if kind == "M" or kind == "L":
            if len(cmd) < 3:
                raise RasterError("move and line need x and y")
            ops.append(OP_MOVE if kind == "M" else OP_LINE)
            pts.extend([_coord(cmd[1]), _coord(cmd[2])])
        elif kind == "C":
            if len(cmd) < 7:
                raise RasterError("cubic needs six coordinates")
            ops.append(OP_CUBIC)
            pts.extend([_coord(v) for v in cmd[1:7]])
        elif kind == "Z":
            ops.append(OP_CLOSE)
        else:
            raise RasterError("unknown path command")
    return np.asarray(ops, np.int32), np.asarray(pts, np.float32)


def _clip(dst, clip):
    h, w = dst.shape[:2]
    if clip is None:
        return 0, 0, w, h
    try:
        x, y, cw, ch = [int(v) for v in clip]
    except (TypeError, ValueError, OverflowError):
        raise RasterError("clip must be (x, y, w, h)")
    return x, y, cw, ch


def _grad(gradient):
    if gradient is None:
        return 0, None
    try:
        kind = gradient["type"]
    except (TypeError, KeyError):
        raise RasterError("gradient needs a type")
    if kind == "linear":
        try:
            vals = list(gradient["p0"]) + list(gradient["p1"]) + list(gradient["c0"]) + list(gradient["c1"])
        except (TypeError, KeyError):
            raise RasterError("linear gradient needs p0, p1, c0 and c1")
        if len(vals) != 12:
            raise RasterError("linear gradient needs 12 values")
        g = np.asarray([_finite(v, "gradient") for v in vals], np.float32)
        return 1, g
    if kind == "radial":
        try:
            g = np.zeros(12, np.float32)
            g[0] = _finite(gradient["cx"], "gradient")
            g[1] = _finite(gradient["cy"], "gradient")
            g[2] = _finite(gradient["r"], "gradient")
            g[4:8] = [_finite(v, "gradient") for v in gradient["c0"]]
            g[8:12] = [_finite(v, "gradient") for v in gradient["c1"]]
        except (TypeError, KeyError, ValueError):
            raise RasterError("radial gradient needs cx, cy, r, c0 and c1")
        return 2, g
    raise RasterError("unknown gradient type")


def fill(dst, commands, color, even_odd=False, clip=None, feather=0.0, gradient=None, threads=1, lib=None):
    dst = _check_dst(dst)
    threads = _check_threads(threads)
    ops, pts = encode_path(commands)
    try:
        color = np.ascontiguousarray(color, dtype=np.float32)
    except (TypeError, ValueError):
        raise RasterError("color must have 4 values")
    if color.size != 4 or not np.isfinite(color).all():
        raise RasterError("color must have 4 finite values")
    feather = _finite(feather, "feather")
    if feather < 0.0 or feather > 64.0:
        raise RasterError("feather must be 0..64")
    work = dst if dst.flags["C_CONTIGUOUS"] else np.ascontiguousarray(dst)
    h, w = work.shape[:2]
    cx, cy, cw, ch = _clip(work, clip)
    gtype, g = _grad(gradient)
    gptr = None if g is None else g.ctypes.data_as(ctypes.c_void_p)
    rc = (lib or load_lib()).raster_fill(
        work.ctypes.data_as(ctypes.c_void_p), w * 4, w, h,
        ops.ctypes.data_as(ctypes.c_void_p), int(ops.size),
        pts.ctypes.data_as(ctypes.c_void_p) if pts.size else None, int(pts.size),
        color.ctypes.data_as(ctypes.c_void_p), 1 if even_odd else 0,
        cx, cy, cw, ch, ctypes.c_float(feather), gtype, gptr, threads,
    )
    if rc != 0:
        raise RasterError("raster_fill failed %d" % rc)
    if work is not dst:
        dst[:] = work
    return dst


def stroke(dst, commands, color, width, cap="butt", join="miter", miter_limit=4.0,
           dashes=None, dash_offset=0.0, clip=None, feather=0.0, gradient=None, threads=1, lib=None):
    dst = _check_dst(dst)
    threads = _check_threads(threads)
    ops, pts = encode_path(commands)
    try:
        color = np.ascontiguousarray(color, dtype=np.float32)
    except (TypeError, ValueError):
        raise RasterError("color must have 4 values")
    if color.size != 4 or not np.isfinite(color).all():
        raise RasterError("color must have 4 finite values")
    width = _finite(width, "width")
    miter_limit = _finite(miter_limit, "miter_limit")
    dash_offset = _finite(dash_offset, "dash_offset")
    feather = _finite(feather, "feather")
    if width < 0.0 or width > 4096.0:
        raise RasterError("width must be 0..4096")
    if feather < 0.0 or feather > 64.0:
        raise RasterError("feather must be 0..64")
    work = dst if dst.flags["C_CONTIGUOUS"] else np.ascontiguousarray(dst)
    h, w = work.shape[:2]
    cx, cy, cw, ch = _clip(work, clip)
    gtype, g = _grad(gradient)
    gptr = None if g is None else g.ctypes.data_as(ctypes.c_void_p)
    caps = {"butt": 0, "round": 1, "square": 2}
    joins = {"miter": 0, "round": 1, "bevel": 2}
    if cap not in caps or join not in joins:
        raise RasterError("unknown cap or join")
    cap_i = caps[cap]
    join_i = joins[join]
    if dashes is None:
        dptr, nd = None, 0
        darr = None
    else:
        try:
            darr = np.ascontiguousarray(dashes, dtype=np.float32)
        except (TypeError, ValueError):
            raise RasterError("dashes must be finite lengths")
        if darr.size < 1 or not np.isfinite(darr).all() or np.any(darr < 0):
            raise RasterError("dashes must be finite lengths")
        dptr, nd = darr.ctypes.data_as(ctypes.c_void_p), int(darr.size)
    rc = (lib or load_lib()).raster_stroke(
        work.ctypes.data_as(ctypes.c_void_p), w * 4, w, h,
        ops.ctypes.data_as(ctypes.c_void_p), int(ops.size),
        pts.ctypes.data_as(ctypes.c_void_p) if pts.size else None, int(pts.size),
        color.ctypes.data_as(ctypes.c_void_p), ctypes.c_float(width), cap_i, join_i, ctypes.c_float(miter_limit),
        dptr, nd, ctypes.c_float(dash_offset),
        cx, cy, cw, ch, ctypes.c_float(feather), gtype, gptr, threads,
    )
    if rc != 0:
        raise RasterError("raster_stroke failed %d" % rc)
    if work is not dst:
        dst[:] = work
    return dst
