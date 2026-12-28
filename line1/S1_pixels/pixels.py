"""ctypes wrapper for S1_pixels. Checks sizes, copies unsafe layouts, calls the C library."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

import numpy as np

MODE_NORMAL = 0
MODE_DISSOLVE = 1
MODE_DANCING_DISSOLVE = 2
MODE_DARKEN = 3
MODE_MULTIPLY = 4
MODE_COLOR_BURN = 5
MODE_CLASSIC_COLOR_BURN = 6
MODE_LINEAR_BURN = 7
MODE_DARKER_COLOR = 8
MODE_ADD = 9
MODE_LIGHTEN = 10
MODE_SCREEN = 11
MODE_COLOR_DODGE = 12
MODE_CLASSIC_COLOR_DODGE = 13
MODE_LINEAR_DODGE = 14
MODE_LIGHTER_COLOR = 15
MODE_OVERLAY = 16
MODE_SOFT_LIGHT = 17
MODE_HARD_LIGHT = 18
MODE_LINEAR_LIGHT = 19
MODE_VIVID_LIGHT = 20
MODE_PIN_LIGHT = 21
MODE_HARD_MIX = 22
MODE_DIFFERENCE = 23
MODE_CLASSIC_DIFFERENCE = 24
MODE_EXCLUSION = 25
MODE_SUBTRACT = 26
MODE_DIVIDE = 27
MODE_HUE = 28
MODE_SATURATION = 29
MODE_COLOR = 30
MODE_LUMINOSITY = 31
MODE_STENCIL_ALPHA = 32
MODE_STENCIL_LUMA = 33
MODE_SILHOUETTE_ALPHA = 34
MODE_SILHOUETTE_LUMA = 35
MODE_ALPHA_ADD = 36
MODE_LUMINESCENT_PREMUL = 37

MODE_NAMES = [
    "normal",
    "dissolve",
    "dancing_dissolve",
    "darken",
    "multiply",
    "color_burn",
    "classic_color_burn",
    "linear_burn",
    "darker_color",
    "add",
    "lighten",
    "screen",
    "color_dodge",
    "classic_color_dodge",
    "linear_dodge",
    "lighter_color",
    "overlay",
    "soft_light",
    "hard_light",
    "linear_light",
    "vivid_light",
    "pin_light",
    "hard_mix",
    "difference",
    "classic_difference",
    "exclusion",
    "subtract",
    "divide",
    "hue",
    "saturation",
    "color",
    "luminosity",
    "stencil_alpha",
    "stencil_luma",
    "silhouette_alpha",
    "silhouette_luma",
    "alpha_add",
    "luminescent_premul",
]

MODE_BY_NAME = {name: i for i, name in enumerate(MODE_NAMES)}

_HERE = Path(__file__).resolve().parent
_LIB = None


class PixelsError(ValueError):
    pass


def _lib_name() -> str:
    if sys.platform.startswith("win"):
        return "pixels.dll"
    if sys.platform == "darwin":
        return "pixels.dylib"
    return "pixels.so"


def load_lib(path: str | os.PathLike | None = None):
    global _LIB
    if path is None and _LIB is not None:
        return _LIB
    lib_path = Path(path) if path is not None else _HERE / _lib_name()
    if not lib_path.is_file():
        raise PixelsError("native library not found: %s" % lib_path)
    if sys.platform.startswith("win") and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(lib_path.parent))
    lib = ctypes.CDLL(str(lib_path))
    lib.pixels_have_avx2.restype = ctypes.c_int
    lib.pixels_force_scalar.argtypes = [ctypes.c_int]
    lib.pixels_u8_to_f32.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.pixels_u8_to_f32.restype = ctypes.c_int
    lib.pixels_f32_to_u8.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.pixels_f32_to_u8.restype = ctypes.c_int
    lib.pixels_premultiply.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.pixels_premultiply.restype = ctypes.c_int
    lib.pixels_unpremultiply.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.pixels_unpremultiply.restype = ctypes.c_int
    lib.pixels_srgb_to_linear.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.pixels_srgb_to_linear.restype = ctypes.c_int
    lib.pixels_linear_to_srgb.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ]
    lib.pixels_linear_to_srgb.restype = ctypes.c_int
    lib.pixels_blend.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_float,
        ctypes.c_void_p, ctypes.c_int,
        ctypes.c_uint32, ctypes.c_int, ctypes.c_int,
    ]
    lib.pixels_blend.restype = ctypes.c_int
    if path is None:
        _LIB = lib
    return lib


def force_scalar(on: bool, lib=None) -> None:
    (lib or load_lib()).pixels_force_scalar(1 if on else 0)


def have_avx2(lib=None) -> bool:
    return bool((lib or load_lib()).pixels_have_avx2())


def _check_threads(threads: int) -> int:
    if not isinstance(threads, (int, np.integer)) or int(threads) < 1:
        raise PixelsError("threads must be an integer >= 1")
    return int(threads)


def _as_rgba(arr, dtype, name: str):
    if not isinstance(arr, np.ndarray):
        raise PixelsError("%s must be a numpy array" % name)
    if arr.ndim != 3 or arr.shape[2] != 4:
        raise PixelsError("%s must have shape (h, w, 4)" % name)
    if arr.shape[0] < 1 or arr.shape[1] < 1:
        raise PixelsError("%s height and width must be >= 1" % name)
    if arr.dtype != dtype:
        raise PixelsError("%s dtype must be %s" % (name, np.dtype(dtype).name))
    return arr


def _finite_copy(arr: np.ndarray) -> np.ndarray:
    if arr.dtype != np.float32:
        return arr
    if np.isfinite(arr).all():
        return arr
    out = np.array(arr, dtype=np.float32, copy=True, order="C")
    out[~np.isfinite(out)] = 0.0
    return out


def _packed_or_copy(arr: np.ndarray):
    """Return (work, row_stride_in_elements, copied)."""
    item = arr.dtype.itemsize
    h, w, c = arr.shape
    if c != 4:
        raise PixelsError("expected 4 channels")
    # Packed rows: last axis contiguous, pixel stride equals 4 elements.
    if (
        arr.strides[2] == item
        and arr.strides[1] == item * 4
        and arr.strides[0] >= item * w * 4
        and arr.strides[0] % item == 0
        and (arr.ctypes.data % item) == 0
    ):
        return arr, arr.strides[0] // item, False
    copy = np.ascontiguousarray(arr)
    return copy, w * 4, True


def _ptr(arr: np.ndarray):
    return arr.ctypes.data_as(ctypes.c_void_p)


def _raise_rc(rc: int, what: str) -> None:
    if rc != 0:
        raise PixelsError("%s failed with code %d" % (what, rc))


def u8_to_f32(src, threads=1, lib=None):
    src = _as_rgba(src, np.uint8, "src")
    threads = _check_threads(threads)
    work, stride, _ = _packed_or_copy(src)
    h, w = src.shape[:2]
    dst = np.empty((h, w, 4), dtype=np.float32)
    rc = (lib or load_lib()).pixels_u8_to_f32(
        _ptr(work), stride, _ptr(dst), w * 4, w, h, threads
    )
    _raise_rc(rc, "u8_to_f32")
    return dst


def f32_to_u8(src, threads=1, lib=None):
    src = _finite_copy(_as_rgba(src, np.float32, "src"))
    threads = _check_threads(threads)
    work, stride, _ = _packed_or_copy(src)
    h, w = src.shape[:2]
    dst = np.empty((h, w, 4), dtype=np.uint8)
    rc = (lib or load_lib()).pixels_f32_to_u8(
        _ptr(work), stride, _ptr(dst), w * 4, w, h, threads
    )
    _raise_rc(rc, "f32_to_u8")
    return dst


def _f32_map(fn_name, src, threads, lib):
    src = _finite_copy(_as_rgba(src, np.float32, "src"))
    threads = _check_threads(threads)
    work, stride, _ = _packed_or_copy(src)
    h, w = src.shape[:2]
    dst = np.empty((h, w, 4), dtype=np.float32)
    fn = getattr(lib or load_lib(), fn_name)
    rc = fn(_ptr(work), stride, _ptr(dst), w * 4, w, h, threads)
    _raise_rc(rc, fn_name)
    return dst


def premultiply(src, threads=1, lib=None):
    return _f32_map("pixels_premultiply", src, threads, lib)


def unpremultiply(src, threads=1, lib=None):
    return _f32_map("pixels_unpremultiply", src, threads, lib)


def srgb_to_linear(src, threads=1, lib=None):
    return _f32_map("pixels_srgb_to_linear", src, threads, lib)


def linear_to_srgb(src, threads=1, lib=None):
    return _f32_map("pixels_linear_to_srgb", src, threads, lib)


def _as_matte(matte, src_h, src_w):
    if matte is None:
        return None, 0
    if not isinstance(matte, np.ndarray):
        raise PixelsError("matte must be a numpy array")
    if matte.dtype != np.float32:
        raise PixelsError("matte dtype must be float32")
    if matte.ndim == 3 and matte.shape[2] == 1:
        matte = matte[:, :, 0]
    if matte.ndim != 2:
        raise PixelsError("matte must have shape (h, w) or (h, w, 1)")
    if matte.shape[0] != src_h or matte.shape[1] != src_w:
        raise PixelsError("matte size must match source")
    if matte.strides[1] == 4 and matte.strides[0] >= 4 * src_w and matte.strides[0] % 4 == 0:
        matte = _finite_copy(matte)
        return matte, matte.strides[0] // 4
    copy = np.ascontiguousarray(_finite_copy(matte))
    return copy, src_w


def blend(
    dst,
    src,
    mode=MODE_NORMAL,
    opacity=1.0,
    matte=None,
    rect=None,
    dst_xy=(0, 0),
    seed=0,
    frame=0,
    threads=1,
    lib=None,
):
    """Composite src onto dst in place. dst and src are premultiplied float32 RGBA.

    rect is (x, y, w, h) in destination pixels. Only that rectangle is written.
    dst_xy is where source pixel (0, 0) lands in the destination.
    """
    dst = _as_rgba(dst, np.float32, "dst")
    src = _finite_copy(_as_rgba(src, np.float32, "src"))
    threads = _check_threads(threads)
    if isinstance(mode, str):
        if mode not in MODE_BY_NAME:
            raise PixelsError("unknown blend mode %r" % mode)
        mode = MODE_BY_NAME[mode]
    mode = int(mode)
    if mode < 0 or mode > 37:
        raise PixelsError("blend mode must be 0..37")
    opacity = float(opacity)
    if not np.isfinite(opacity):
        raise PixelsError("opacity must be finite")
    dst_x, dst_y = int(dst_xy[0]), int(dst_xy[1])
    dst_h, dst_w = dst.shape[:2]
    src_h, src_w = src.shape[:2]
    if rect is None:
        rect_x, rect_y, rect_w, rect_h = 0, 0, dst_w, dst_h
    else:
        if len(rect) != 4:
            raise PixelsError("rect must be (x, y, w, h)")
        rect_x, rect_y, rect_w, rect_h = (int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3]))
        if rect_w < 0 or rect_h < 0:
            raise PixelsError("rect width and height must be >= 0")

    dst_clean = _finite_copy(dst)
    dst_work, dst_stride, dst_copied = _packed_or_copy(dst_clean)
    if dst_clean is not dst:
        dst_copied = True
    src_work, src_stride, _ = _packed_or_copy(src)
    if dst_work is src_work or (
        dst_work.ctypes.data == src_work.ctypes.data and dst_work.size and src_work.size
    ):
        raise PixelsError("dst and src must not overlap")
    matte_work, matte_stride = _as_matte(matte, src_h, src_w)
    matte_ptr = _ptr(matte_work) if matte_work is not None else None

    rc = (lib or load_lib()).pixels_blend(
        _ptr(dst_work), dst_stride, dst_w, dst_h,
        _ptr(src_work), src_stride, src_w, src_h,
        dst_x, dst_y,
        rect_x, rect_y, rect_w, rect_h,
        mode, ctypes.c_float(opacity),
        matte_ptr, matte_stride,
        ctypes.c_uint32(int(seed) & 0xFFFFFFFF), int(frame), threads,
    )
    _raise_rc(rc, "blend")
    if dst_copied:
        dst[...] = dst_work
    return dst
