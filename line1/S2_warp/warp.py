"""ctypes wrapper for S2_warp."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

FILTER_NEAREST = 0
FILTER_BILINEAR = 1
FILTER_BICUBIC = 2
FILTER_AREA = 3
FILTER_NAMES = ["nearest", "bilinear", "bicubic", "area"]

_HERE = Path(__file__).resolve().parent
_LIB = None


class WarpError(ValueError):
    pass


def _lib_name():
    if sys.platform.startswith("win"):
        return "warp.dll"
    if sys.platform == "darwin":
        return "warp.dylib"
    return "warp.so"


def load_lib(path=None):
    global _LIB
    if path is None and _LIB is not None:
        return _LIB
    lib_path = Path(path) if path is not None else _HERE / _lib_name()
    if not lib_path.is_file():
        raise WarpError("native library not found: %s" % lib_path)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(lib_path.parent))
    lib = ctypes.CDLL(str(lib_path))
    lib.warp_have_avx2.restype = ctypes.c_int
    lib.warp_force_scalar.argtypes = [ctypes.c_int]
    lib.warp_matrix.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    ]
    lib.warp_matrix.restype = ctypes.c_int
    lib.warp_remap.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int,
    ]
    lib.warp_remap.restype = ctypes.c_int
    lib.warp_motion.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.warp_motion.restype = ctypes.c_int
    if path is None:
        _LIB = lib
    return lib


def _as_rgba(arr, name):
    if not isinstance(arr, np.ndarray) or arr.dtype != np.float32:
        raise WarpError("%s must be float32" % name)
    if arr.ndim != 3 or arr.shape[2] != 4 or arr.shape[0] < 1 or arr.shape[1] < 1:
        raise WarpError("%s must have shape (h, w, 4)" % name)
    return arr


def _contig(arr):
    if arr.flags["C_CONTIGUOUS"]:
        return arr, False
    return np.ascontiguousarray(arr), True


def _mat3(m):
    m = np.asarray(m, dtype=np.float32)
    if m.shape == (2, 3):
        out = np.eye(3, dtype=np.float32)
        out[:2, :] = m
        return np.ascontiguousarray(out)
    if m.shape == (3, 3):
        return np.ascontiguousarray(m)
    raise WarpError("matrix must be 2x3 or 3x3")


def _filter(f):
    if isinstance(f, str):
        if f not in FILTER_NAMES:
            raise WarpError("unknown filter %r" % f)
        return FILTER_NAMES.index(f)
    f = int(f)
    if f < 0 or f > 3:
        raise WarpError("filter must be 0..3")
    return f


def warp(src, matrix, out_shape=None, filter="bilinear", threads=1, dst=None, lib=None):
    src = _as_rgba(src, "src")
    src_c, _ = _contig(src)
    m = _mat3(matrix)
    filt = _filter(filter)
    threads = int(threads)
    if threads < 1:
        raise WarpError("threads must be >= 1")
    if dst is None:
        if out_shape is None:
            out_shape = src.shape
        dst = np.zeros(out_shape, dtype=np.float32)
        write_all = True
    else:
        dst = _as_rgba(dst, "dst")
        write_all = False
    dst_c, dst_copied = _contig(dst)
    if write_all:
        dst_c.fill(0)
    h, w = dst_c.shape[:2]
    sh, sw = src_c.shape[:2]
    x0 = ctypes.c_int(); y0 = ctypes.c_int(); x1 = ctypes.c_int(); y1 = ctypes.c_int()
    rc = (lib or load_lib()).warp_matrix(
        dst_c.ctypes.data_as(ctypes.c_void_p), w * 4, w, h,
        src_c.ctypes.data_as(ctypes.c_void_p), sw * 4, sw, sh,
        m.ctypes.data_as(ctypes.c_void_p), filt, threads,
        ctypes.byref(x0), ctypes.byref(y0), ctypes.byref(x1), ctypes.byref(y1),
    )
    if rc != 0:
        raise WarpError("warp_matrix failed %d" % rc)
    if dst_copied:
        dst[...] = dst_c
        return dst, (x0.value, y0.value, x1.value, y1.value)
    return dst_c, (x0.value, y0.value, x1.value, y1.value)


def remap(src, map_x, map_y, filter="bilinear", threads=1, lib=None):
    src = _as_rgba(src, "src")
    src_c, _ = _contig(src)
    if map_x.shape != map_y.shape or map_x.ndim != 2:
        raise WarpError("maps must be 2d and the same shape")
    map_x = np.ascontiguousarray(map_x, dtype=np.float32)
    map_y = np.ascontiguousarray(map_y, dtype=np.float32)
    h, w = map_x.shape
    dst = np.zeros((h, w, 4), dtype=np.float32)
    sh, sw = src_c.shape[:2]
    rc = (lib or load_lib()).warp_remap(
        dst.ctypes.data_as(ctypes.c_void_p), w * 4, w, h,
        src_c.ctypes.data_as(ctypes.c_void_p), sw * 4, sw, sh,
        map_x.ctypes.data_as(ctypes.c_void_p), map_y.ctypes.data_as(ctypes.c_void_p), w,
        _filter(filter), int(threads),
    )
    if rc != 0:
        raise WarpError("warp_remap failed %d" % rc)
    return dst


def motion(src, matrices, out_shape=None, filter="bilinear", threads=1, lib=None):
    src = _as_rgba(src, "src")
    src_c, _ = _contig(src)
    mats = [_mat3(m) for m in matrices]
    if not mats:
        raise WarpError("need at least one matrix")
    packed = np.ascontiguousarray(np.stack(mats, axis=0), dtype=np.float32)
    if out_shape is None:
        out_shape = src.shape
    dst = np.zeros(out_shape, dtype=np.float32)
    h, w = dst.shape[:2]
    sh, sw = src_c.shape[:2]
    rc = (lib or load_lib()).warp_motion(
        dst.ctypes.data_as(ctypes.c_void_p), w * 4, w, h,
        src_c.ctypes.data_as(ctypes.c_void_p), sw * 4, sw, sh,
        packed.ctypes.data_as(ctypes.c_void_p), len(mats), _filter(filter), int(threads),
    )
    if rc != 0:
        raise WarpError("warp_motion failed %d" % rc)
    return dst
