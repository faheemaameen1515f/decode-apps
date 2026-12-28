"""Run 100 hostile media-zoo inputs. Clean errors are allowed. Crashes are not."""

from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from barcode import make_picture, read_barcode
from beep import find_beeps
from catalog import catalog


def main():
    path = os.path.join(ROOT, "hostile.json")
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    if len(rows) != 100:
        print("need 100 hostile rows, got", len(rows))
        return 1
    names = {item["name"] for item in catalog()}
    crashes = 0
    clean = 0
    ok = 0
    for i, row in enumerate(rows):
        try:
            kind = row["kind"]
            if kind == "barcode":
                w = int(row["w"])
                h = int(row["h"])
                if w <= 0 or h <= 0:
                    clean += 1
                    continue
                img = make_picture(w, h, int(row["n"]), 30)
                read_barcode(img)
                ok += 1
            elif kind == "beep":
                n = max(0, int(float(row["seconds"]) * int(row["rate"])))
                samples = np.zeros(n, dtype=np.float64)
                find_beeps(samples, int(row["rate"]))
                ok += 1
            elif kind == "catalog_name":
                if row["text"] not in names:
                    raise ValueError("missing catalog name")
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
