"""Run 100 hostile timeline inputs. Clean errors are allowed. Crashes are not."""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from apply import apply_command
from checker import check_state
from model import EditError, dumps_state, loads_state
from timeutil import TimeError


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
        state = row["state"]
        command = row["command"]
        try:
            frozen = None
            if isinstance(state, dict):
                try:
                    frozen = dumps_state(loads_state(state))
                except (EditError, TimeError, ValueError, TypeError, KeyError):
                    frozen = None
            after = apply_command(state, command)
            if frozen is not None and dumps_state(loads_state(state)) != frozen:
                print("mutated", i, row["why"])
                crashes += 1
                continue
            check_state(after)
            ok += 1
        except (EditError, TimeError, ValueError, TypeError, KeyError):
            clean += 1
        except Exception as exc:
            print("crash", i, row["why"], type(exc).__name__, exc)
            crashes += 1
    print("hostile", len(rows), "ok", ok, "clean_error", clean, "crash", crashes)
    return 1 if crashes else 0


if __name__ == "__main__":
    sys.exit(main())
