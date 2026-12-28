"""Tests for creator effects. Run: python test_creator_fx.py"""
import sys
import traceback

import numpy as np

import creator_fx as F


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


def picture(h=72, w=128):
    img = np.zeros((h, w, 4), np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img[:, :, 0] = xx / max(w - 1, 1)
    img[:, :, 1] = yy / max(h - 1, 1)
    img[:, :, 2] = 0.45
    img[:, :, 3] = 1.0
    img[20:40, 30:70, :3] = (0.95, 0.9, 0.7)
    img[:, :, :3] *= img[:, :, 3:]
    return img


CTX = {"t": 0.52, "fps": 25.0, "s": 1.0, "ox": 0.0, "oy": 0.0, "rect": (0, 0, 128, 72)}


def test_contract():
    img = picture()
    before = img.copy()
    check(len(F.EFFECTS) == 20, "20 effects")
    for name, e in F.EFFECTS.items():
        out = e["fn"](img, e["defaults"], CTX)
        check(np.array_equal(img, before), name + " leaves input")
        check(out.shape == img.shape and out.dtype == np.float32, name + " shape")
        check(np.isfinite(out).all(), name + " finite")
        check(float((out[:, :, :3] - out[:, :, 3:4]).max()) < 2e-3, name + " premultiplied")
        off = dict(e["defaults"])
        off.update(e["off"])
        quiet = e["fn"](img, off, CTX)
        check(float(np.max(np.abs(quiet - img))) < 2e-3, name + " off is unchanged")
        again = e["fn"](img, e["defaults"], CTX)
        check(np.array_equal(out, again), name + " deterministic")
        check(float(np.mean(np.abs(out - img))) > 1e-4, name + " changes the picture")


def test_time_and_bad():
    img = picture()
    a = F.EFFECTS["shake"]["fn"](img, F.EFFECTS["shake"]["defaults"], CTX)
    bctx = dict(CTX)
    bctx["t"] = 1.2
    b = F.EFFECTS["shake"]["fn"](img, F.EFFECTS["shake"]["defaults"], bctx)
    check(float(np.mean(np.abs(a - b))) > 1e-5, "shake changes with time")
    tiny = np.zeros((1, 1, 4), np.float32)
    tiny[:, :, 3] = 1
    out = F.EFFECTS["dream"]["fn"](tiny, F.EFFECTS["dream"]["defaults"],
                                   {"t": 0, "fps": 25, "s": 1, "ox": 0, "oy": 0, "rect": (0, 0, 1, 1)})
    check(np.isfinite(out).all(), "one pixel stays finite")
    clear = np.zeros((8, 8, 4), np.float32)
    out2 = F.EFFECTS["neon"]["fn"](clear, F.EFFECTS["neon"]["defaults"],
                                   {"t": 0.2, "fps": 25, "s": 1, "ox": 0, "oy": 0, "rect": (0, 0, 8, 8)})
    check(np.isfinite(out2).all(), "transparent input stays finite")


def main():
    for fn in (test_contract, test_time_and_bad):
        try:
            fn()
        except Exception:
            FAILS.append(fn.__name__ + " raised")
            print("FAIL:", fn.__name__, "raised")
            traceback.print_exc()
    print("%d failed" % len(FAILS))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
