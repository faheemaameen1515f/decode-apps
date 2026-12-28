"""Run 100 hostile picture inputs. Clean errors are allowed. Crashes are not."""

from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from blend import blend
from compare import compare
from sample import gaussian_blur, scale_area


def solid(h, w, fill):
    img = np.zeros((h, w, 4), dtype=np.float64)
    if img.size:
        img[...] = [fill, fill, fill, 1.0]
    return img


def main():
    path = os.path.join(ROOT, "hostile.json")
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    if len(rows) != 100:
        print("need 100 hostile rows, got", len(rows))
        return 1
    crashes = 0
    clean = 0
    ok = 0
    for i, row in enumerate(rows):
        try:
            kind = row["kind"]
            if kind == "blend":
                img = solid(row["h"], row["w"], row["fill"])
                blend(img, img, row["mode"])
                ok += 1
            elif kind == "blend_nan":
                img = solid(row["h"], row["w"], 0.5)
                img[0, 0, 0] = np.nan
                blend(img, img, row["mode"])
                ok += 1
            elif kind == "scale":
                scale_area(solid(row["h"], row["w"], 0.4), row["nw"], row["nh"])
                ok += 1
            elif kind == "blur":
                gaussian_blur(solid(row["h"], row["w"], 0.4), row["sigma"])
                ok += 1
            elif kind == "compare":
                compare(solid(row["h"], row["w"], 0.2), solid(row["h2"], row["w2"], 0.2))
                ok += 1
            elif kind == "compare_nan":
                a = solid(row["h"], row["w"], 0.2)
                b = solid(row["h"], row["w"], 0.2)
                b[0, 0, 1] = np.nan
                compare(a, b)
                ok += 1
            else:
                raise ValueError("unknown hostile kind")
        except (ValueError, TypeError, IndexError):
            clean += 1
        except Exception as exc:
            print("crash", i, row["why"], type(exc).__name__, exc)
            crashes += 1
    print("hostile", len(rows), "ok", ok, "clean_error", clean, "crash", crashes)
    return 1 if crashes else 0


if __name__ == "__main__":
    sys.exit(main())
