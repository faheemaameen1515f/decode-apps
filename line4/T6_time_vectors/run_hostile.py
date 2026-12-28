"""Run 100 hostile time inputs. Clean errors are allowed. Crashes are not."""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from timecode import feet_frames, frame_to_tc, parse_srt, parse_vtt_time, tc_to_frame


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
            if kind == "tc_to_frame":
                tc_to_frame(row["tc"], row["rate"])
            elif kind == "frame_to_tc":
                frame_to_tc(row["frame"], row["rate"])
            elif kind == "parse_srt":
                parse_srt(row["text"])
            elif kind == "parse_vtt":
                parse_vtt_time(row["text"])
            elif kind == "feet":
                feet_frames(row["frame"], row["fpf"])
            else:
                raise ValueError("unknown hostile kind")
            ok += 1
        except (ValueError, TypeError, IndexError, KeyError):
            clean += 1
        except Exception as exc:
            print("crash", i, row["why"], type(exc).__name__, exc)
            crashes += 1
    print("hostile", len(rows), "ok", ok, "clean_error", clean, "crash", crashes)
    return 1 if crashes else 0


if __name__ == "__main__":
    sys.exit(main())
