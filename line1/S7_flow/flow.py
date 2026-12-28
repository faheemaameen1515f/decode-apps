"""ctypes wrapper for S7_flow."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
_LIB = None


class FlowError(ValueError):
    pass


def _name():
    if sys.platform.startswith("win"):
        return "flow.dll"
    if sys.platform == "darwin":
        return "flow.dylib"
    return "flow.so"


def load_lib(path=None):
    global _LIB
    if path is None and _LIB is not None:
        return _LIB
    lib_path = Path(path) if path is not None else _HERE / _name()
    if not lib_path.is_file():
        raise FlowError("native library not found: %s" % lib_path)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(lib_path.parent))
    lib = ctypes.CDLL(str(lib_path))
    lib.flow_have_avx2.restype = ctypes.c_int
    lib.flow_force_scalar.argtypes = [ctypes.c_int]
    lib.flow_dense.restype = ctypes.c_int
    lib.flow_dense.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    lib.flow_warp.restype = ctypes.c_int
    lib.flow_warp.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    lib.flow_occlusion.restype = ctypes.c_int
    lib.flow_occlusion.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    lib.flow_inbetween.restype = ctypes.c_int
    lib.flow_inbetween.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_float, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lib.flow_block_score.restype = ctypes.c_int
    lib.flow_block_score.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    if path is None:
        _LIB = lib
    return lib


def _rgba(a, name):
    if not isinstance(a, np.ndarray) or a.dtype != np.float32 or a.ndim != 3 or a.shape[2] != 4:
        raise FlowError("%s must be float32 (h,w,4)" % name)
    if a.shape[0] < 1 or a.shape[1] < 1:
        raise FlowError("%s size" % name)
    if a.shape[0] > 16384 or a.shape[1] > 16384:
        raise FlowError("%s is larger than 16384 on one side" % name)
    out = np.ascontiguousarray(a)
    if not np.isfinite(out).all():
        out = np.array(out, copy=True, order="C")
        out[~np.isfinite(out)] = 0.0
    return out


def _flow(arr, shape, name):
    if not isinstance(arr, np.ndarray):
        raise FlowError("%s must be a float flow field" % name)
    try:
        out = np.ascontiguousarray(arr, dtype=np.float32)
    except (TypeError, ValueError):
        raise FlowError("%s must be a float flow field" % name)
    if out.shape != shape:
        raise FlowError("flow shape must match picture")
    if not np.isfinite(out).all():
        out = np.array(out, copy=True)
        out[~np.isfinite(out)] = 0.0
    return out


def _threads(threads):
    if not isinstance(threads, (int, np.integer)) or int(threads) < 1:
        raise FlowError("threads must be an integer >= 1")
    return int(threads)


def dense(a, b, threads=1, lib=None):
    a = _rgba(a, "a")
    b = _rgba(b, "b")
    if a.shape != b.shape:
        raise FlowError("frames must match")
    h, w = a.shape[:2]
    u = np.empty((h, w), np.float32)
    v = np.empty((h, w), np.float32)
    rc = (lib or load_lib()).flow_dense(
        a.ctypes.data_as(ctypes.c_void_p), w * 4, b.ctypes.data_as(ctypes.c_void_p), w * 4,
        w, h, u.ctypes.data_as(ctypes.c_void_p), v.ctypes.data_as(ctypes.c_void_p), _threads(threads),
    )
    if rc != 0:
        raise FlowError("flow_dense failed %d" % rc)
    return u, v


def warp(src, u, v, threads=1, lib=None):
    src = _rgba(src, "src")
    h, w = src.shape[:2]
    u = _flow(u, (h, w), "u")
    v = _flow(v, (h, w), "v")
    dst = np.empty_like(src)
    rc = (lib or load_lib()).flow_warp(
        src.ctypes.data_as(ctypes.c_void_p), w * 4, dst.ctypes.data_as(ctypes.c_void_p), w * 4,
        w, h, u.ctypes.data_as(ctypes.c_void_p), v.ctypes.data_as(ctypes.c_void_p), _threads(threads),
    )
    if rc != 0:
        raise FlowError("flow_warp failed %d" % rc)
    return dst


def occlusion(uf, vf, ub, vb, threads=1, lib=None):
    if not isinstance(uf, np.ndarray) or uf.ndim != 2:
        raise FlowError("flow shape must match picture")
    h, w = uf.shape
    if h < 1 or w < 1 or h > 16384 or w > 16384:
        raise FlowError("flow size")
    uf = _flow(uf, (h, w), "uf")
    vf = _flow(vf, (h, w), "vf")
    ub = _flow(ub, (h, w), "ub")
    vb = _flow(vb, (h, w), "vb")
    mask = np.empty((h, w), np.float32)
    rc = (lib or load_lib()).flow_occlusion(
        uf.ctypes.data_as(ctypes.c_void_p), vf.ctypes.data_as(ctypes.c_void_p),
        ub.ctypes.data_as(ctypes.c_void_p), vb.ctypes.data_as(ctypes.c_void_p),
        w, h, mask.ctypes.data_as(ctypes.c_void_p), _threads(threads),
    )
    if rc != 0:
        raise FlowError("flow_occlusion failed %d" % rc)
    return mask


def inbetween(a, b, t, threads=1, lib=None):
    a = _rgba(a, "a")
    b = _rgba(b, "b")
    if a.shape != b.shape:
        raise FlowError("frames must match")
    try:
        t = float(t)
    except (TypeError, ValueError, OverflowError):
        raise FlowError("t must be a finite number")
    if not np.isfinite(t):
        raise FlowError("t must be a finite number")
    h, w = a.shape[:2]
    dst = np.empty_like(a)
    rc = (lib or load_lib()).flow_inbetween(
        a.ctypes.data_as(ctypes.c_void_p), w * 4, b.ctypes.data_as(ctypes.c_void_p), w * 4,
        w, h, ctypes.c_float(t), dst.ctypes.data_as(ctypes.c_void_p), w * 4, _threads(threads),
    )
    if rc != 0:
        raise FlowError("flow_inbetween failed %d" % rc)
    return dst


def block_score(a, b, block=16, threads=1, lib=None):
    a = _rgba(a, "a")
    b = _rgba(b, "b")
    if a.shape != b.shape:
        raise FlowError("frames must match")
    try:
        block = int(block)
    except (TypeError, ValueError, OverflowError):
        raise FlowError("block must be an integer >= 1")
    if block < 1:
        raise FlowError("block must be an integer >= 1")
    h, w = a.shape[:2]
    sw = (w + block - 1) // block
    sh = (h + block - 1) // block
    scores = np.empty((sh, sw), np.float32)
    frame = ctypes.c_float()
    rc = (lib or load_lib()).flow_block_score(
        a.ctypes.data_as(ctypes.c_void_p), w * 4, b.ctypes.data_as(ctypes.c_void_p), w * 4,
        w, h, int(block), scores.ctypes.data_as(ctypes.c_void_p), sw, sh, ctypes.byref(frame), _threads(threads),
    )
    if rc != 0:
        raise FlowError("flow_block_score failed %d" % rc)
    return scores, float(frame.value)


def is_frozen(score, thresh=0.01):
    return score < thresh


def is_cut(score, thresh=0.25):
    return score > thresh
