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
    return np.ascontiguousarray(a)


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
    u = np.ascontiguousarray(u, np.float32)
    v = np.ascontiguousarray(v, np.float32)
    h, w = src.shape[:2]
    if u.shape != (h, w) or v.shape != (h, w):
        raise FlowError("flow shape must match picture")
    dst = np.empty_like(src)
    rc = (lib or load_lib()).flow_warp(
        src.ctypes.data_as(ctypes.c_void_p), w * 4, dst.ctypes.data_as(ctypes.c_void_p), w * 4,
        w, h, u.ctypes.data_as(ctypes.c_void_p), v.ctypes.data_as(ctypes.c_void_p), _threads(threads),
    )
    if rc != 0:
        raise FlowError("flow_warp failed %d" % rc)
    return dst


def occlusion(uf, vf, ub, vb, threads=1, lib=None):
    uf = np.ascontiguousarray(uf, np.float32)
    vf = np.ascontiguousarray(vf, np.float32)
    ub = np.ascontiguousarray(ub, np.float32)
    vb = np.ascontiguousarray(vb, np.float32)
    h, w = uf.shape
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
