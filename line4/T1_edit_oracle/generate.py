"""Random command lists. Same seed always gives the same list."""

from __future__ import annotations

import random

from model import ALL_TRACKS, empty_state
from timeutil import S


def generate_commands(seed, count):
    rng = random.Random(int(seed))
    commands = []
    next_clip = 1
    for _ in range(int(count)):
        kind = rng.choice([
            "insert", "overwrite", "razor", "nudge", "trim", "copy", "paste",
            "lift", "extract", "ripple_delete", "slip", "link",
        ])
        cid = "g%s" % next_clip
        track = rng.choice(["V1", "V2", "A1"])
        start_media = rng.randint(0, 3)
        length = rng.randint(1, 4)
        time = rng.randint(0, 8)
        if kind in ("insert", "overwrite"):
            commands.append({
                "op": kind,
                "time": S(time),
                "clips": [{
                    "id": cid,
                    "track": track,
                    "start": "0",
                    "in": S(start_media),
                    "out": S(start_media + length),
                    "speed": "1",
                    "link": None,
                    "media_length": "20",
                    "enabled": True,
                }],
            })
            next_clip += 1
        elif kind == "razor":
            commands.append({"op": "razor", "track": track, "time": S(time)})
        elif kind == "nudge":
            commands.append({"op": "nudge", "clip_ids": [cid], "delta": S(rng.choice([-1, 1]))})
        elif kind == "trim":
            commands.append({"op": "trim", "clip_id": cid, "edge": rng.choice(["head", "tail"]), "to": S(time)})
        elif kind == "copy":
            commands.append({"op": "copy", "clip_ids": [cid]})
        elif kind == "paste":
            commands.append({"op": "paste", "time": S(time)})
        elif kind == "lift":
            a = rng.randint(0, 6)
            commands.append({"op": "lift", "in": S(a), "out": S(a + rng.randint(1, 3))})
        elif kind == "extract":
            a = rng.randint(0, 6)
            commands.append({"op": "extract", "in": S(a), "out": S(a + rng.randint(1, 3))})
        elif kind == "ripple_delete":
            commands.append({"op": "ripple_delete", "clip_ids": [cid]})
        elif kind == "slip":
            commands.append({"op": "slip", "clip_id": cid, "delta": S(rng.choice([-1, 1]))})
        elif kind == "link":
            commands.append({"op": "link", "clip_ids": [cid, "g%s" % max(1, next_clip - 1)]})
    return commands


def generate_session(seed, count):
    return {"seed": int(seed), "start": empty_state(), "commands": generate_commands(seed, count)}
