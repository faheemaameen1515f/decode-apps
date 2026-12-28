"""Build 600 fixed cases. Each case is before, command, after, why."""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from apply import apply_command, dumps_state, loads_state
from checker import check_state
from model import empty_state
from timeutil import S


def clip(cid, track, start, inn, out, speed=1, link=None, media=20, enabled=True):
    return {
        "id": cid,
        "track": track,
        "start": S(start),
        "in": S(inn),
        "out": S(out),
        "speed": S(speed),
        "link": link,
        "media_length": S(media),
        "enabled": enabled,
    }


def with_clips(clips, **extra):
    st = empty_state()
    for c in clips:
        st["tracks"][c["track"]]["clips"].append(c)
    for k, v in extra.items():
        st[k] = v
    return loads_state(st)


def add_case(cases, before, command, why, reject=False):
    before_n = loads_state(before)
    if reject:
        rejected = False
        try:
            apply_command(before_n, command)
        except Exception:
            rejected = True
        if not rejected:
            raise RuntimeError("expected reject: %s" % why)
        after = before_n
        cases.append({
            "before": json.loads(dumps_state(before_n)),
            "command": command,
            "after": json.loads(dumps_state(after)),
            "why": why,
            "reject": True,
        })
        return
    after = apply_command(before_n, command)
    problems = check_state(after)
    if problems:
        raise RuntimeError("checker failed for %s: %s" % (why, problems))
    cases.append({
        "before": json.loads(dumps_state(before_n)),
        "command": command,
        "after": json.loads(dumps_state(after)),
        "why": why,
    })


def build():
    cases = []

    # empty inserts and overwrites
    for i in range(40):
        t = i % 8
        dur = 1 + (i % 4)
        add_case(
            cases,
            empty_state(),
            {"op": "insert", "time": S(t), "clips": [clip("n%s" % i, "V1", 0, 0, dur)]},
            "insert on empty V1 at %s duration %s" % (t, dur),
        )
    for i in range(20):
        t = i % 6
        add_case(
            cases,
            empty_state(),
            {"op": "overwrite", "time": S(t), "clips": [clip("o%s" % i, "V1", 0, 1, 4)]},
            "overwrite on empty V1 at %s" % t,
        )

    # inserts that shift and split
    for i in range(30):
        base = with_clips([clip("a", "V1", 0, 0, 8)])
        t = i % 7
        add_case(
            cases,
            base,
            {"op": "insert", "time": S(t), "clips": [clip("n", "V1", 0, 0, 1 + (i % 3))]},
            "insert into a long clip at %s" % t,
        )

    # overwrite shapes
    shapes = [
        (0, 2, "overwrite head"),
        (6, 2, "overwrite tail"),
        (2, 3, "overwrite middle"),
        (0, 8, "overwrite whole"),
        (1, 6, "overwrite most"),
    ]
    for i, (t, d, why) in enumerate(shapes * 6):
        base = with_clips([clip("a", "V1", 0, 0, 8)])
        add_case(
            cases,
            base,
            {"op": "overwrite", "time": S(t), "clips": [clip("n", "V1", 0, 0, d)]},
            "%s #%s" % (why, i),
        )

    # three and four point
    for i in range(15):
        add_case(
            cases,
            empty_state(),
            {
                "op": "three_point",
                "mode": "overwrite" if i % 2 == 0 else "insert",
                "source_in": S(i % 3),
                "source_out": S((i % 3) + 2 + (i % 2)),
                "seq_in": S(i % 5),
                "media_length": "20",
                "speed": "1",
                "video_track": "V1",
            },
            "three-point seq_in #%s" % i,
        )
    for i in range(10):
        add_case(
            cases,
            empty_state(),
            {
                "op": "three_point",
                "mode": "overwrite",
                "source_in": "0",
                "source_out": "3",
                "seq_out": S(5 + i),
                "media_length": "20",
                "speed": "1",
                "video_track": "V1",
            },
            "three-point backtimed #%s" % i,
        )
    for i in range(10):
        seq_dur = 1 + (i % 4)
        add_case(
            cases,
            empty_state(),
            {
                "op": "four_point",
                "mode": "overwrite",
                "source_in": "0",
                "source_out": "4",
                "seq_in": S(i % 3),
                "seq_out": S((i % 3) + seq_dur),
                "media_length": "20",
                "video_track": "V1",
            },
            "four-point fit #%s" % i,
        )

    # trim family
    for i in range(12):
        base = with_clips([clip("a", "V1", 0, 0, 8, media=20)])
        add_case(
            cases,
            base,
            {"op": "trim", "clip_id": "a", "edge": "tail", "to": S(3 + (i % 4))},
            "trim tail #%s" % i,
        )
        add_case(
            cases,
            base,
            {"op": "trim", "clip_id": "a", "edge": "head", "to": S(1 + (i % 3))},
            "trim head #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 6, media=20), clip("b", "V1", 6, 0, 2)]),
            {"op": "ripple_trim", "clip_id": "a", "edge": "tail", "to": S(3 + (i % 3))},
            "ripple trim tail #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 6, media=20), clip("b", "V1", 6, 0, 2)]),
            {"op": "ripple_trim", "clip_id": "a", "edge": "head", "to": S(1 + (i % 2))},
            "ripple trim head #%s" % i,
        )

    for i in range(8):
        base = with_clips([
            clip("a", "V1", 0, 1, 5, media=20),
            clip("b", "V1", 4, 2, 6, media=20),
        ])
        add_case(
            cases,
            base,
            {"op": "roll", "left_id": "a", "right_id": "b", "to": S(3 + (i % 3))},
            "roll #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 1, 2, 6, media=20)]),
            {"op": "slip", "clip_id": "a", "delta": S((i % 3) - 1)},
            "slip #%s" % i,
        )
        add_case(
            cases,
            with_clips([
                clip("a", "V1", 0, 0, 4, media=20),
                clip("b", "V1", 4, 0, 3, media=20),
                clip("c", "V1", 7, 2, 8, media=20),
            ]),
            {"op": "slide", "clip_id": "b", "to": S(4 + (i % 2))},
            "slide #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 4, media=20)]),
            {"op": "rate_stretch", "clip_id": "a", "duration": S(2 + (i % 5))},
            "rate stretch #%s" % i,
        )

    # razor lift extract delete gap nudge
    for i in range(10):
        base = with_clips([clip("a", "V1", 0, 0, 6), clip("b", "A1", 0, 0, 6)])
        add_case(cases, base, {"op": "razor", "track": "V1", "time": S(1 + (i % 4))}, "razor #%s" % i)
        add_case(cases, base, {"op": "razor_all", "time": S(1 + (i % 4))}, "razor all #%s" % i)
        add_case(cases, base, {"op": "lift", "in": S(1), "out": S(2 + (i % 3))}, "lift #%s" % i)
        add_case(cases, base, {"op": "extract", "in": S(1), "out": S(2 + (i % 3))}, "extract #%s" % i)
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 2), clip("b", "V1", 2, 0, 2), clip("c", "V1", 4, 0, 2)]),
            {"op": "ripple_delete", "clip_ids": ["b"]},
            "ripple delete #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 2), clip("b", "V1", 5, 0, 2)]),
            {"op": "close_gap", "track": "V1", "time": "3"},
            "close gap #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 1, 0, 2)]),
            {"op": "nudge", "clip_ids": ["a"], "delta": S(1 if i % 2 == 0 else -1)},
            "nudge #%s" % i,
        )

    # link nest replace copy paste move
    for i in range(8):
        base = with_clips([clip("v", "V1", 0, 0, 3), clip("a", "A1", 0, 0, 3)])
        linked = apply_command(base, {"op": "link", "clip_ids": ["v", "a"]})
        add_case(cases, base, {"op": "link", "clip_ids": ["v", "a"]}, "link #%s" % i)
        add_case(cases, linked, {"op": "unlink", "clip_ids": ["v", "a"]}, "unlink #%s" % i)
        add_case(
            cases,
            with_clips([clip("a", "V1", 1, 0, 3), clip("b", "V1", 4, 0, 2)]),
            {"op": "nest", "clip_ids": ["a", "b"], "name": "N%s" % i},
            "nest #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 2, 0, 4, media=10)]),
            {"op": "replace", "clip_id": "a", "media_length": "20", "in": S(i % 4)},
            "replace #%s" % i,
        )
        copied = apply_command(with_clips([clip("a", "V1", 0, 0, 2)]), {"op": "copy", "clip_ids": ["a"]})
        add_case(cases, with_clips([clip("a", "V1", 0, 0, 2)]), {"op": "copy", "clip_ids": ["a"]}, "copy #%s" % i)
        add_case(cases, copied, {"op": "paste", "time": S(4 + (i % 3))}, "paste #%s" % i)
        add_case(cases, copied, {"op": "paste_insert", "time": "0"}, "paste insert #%s" % i)
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 2), clip("b", "V1", 5, 0, 2)]),
            {"op": "move_overwrite", "clip_id": "a", "start": S(5)},
            "move overwrite #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 2), clip("b", "V1", 2, 0, 2), clip("c", "V1", 4, 0, 2)]),
            {"op": "move_insert", "clip_id": "a", "start": "4"},
            "move insert #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 2), clip("b", "V1", 2, 0, 2), clip("c", "V1", 4, 0, 2)]),
            {"op": "move_rearrange", "clip_id": "a", "start": "5"},
            "move rearrange #%s" % i,
        )

    # sync lock and markers
    for i in range(10):
        st = with_clips([clip("a", "V1", 0, 0, 4), clip("b", "V2", 0, 0, 4)])
        st["tracks"]["V2"]["targeted"] = False
        st["tracks"]["V2"]["sync_lock"] = True
        st["markers"] = [{"id": "m1", "time": "3", "duration": "0", "name": "M"}]
        add_case(
            cases,
            st,
            {"op": "insert", "time": "0", "clips": [clip("n", "V1", 0, 0, 1)]},
            "sync lock insert #%s" % i,
        )

    # rejects
    rejects = [
        (empty_state(), {"op": "insert", "time": "0", "clips": [clip("z", "V1", 0, 0, 2, speed=0)]}, "speed 0"),
        (empty_state(), {"op": "insert", "time": "0", "clips": [clip("z", "V1", 0, 0, 12, media=10)]}, "media overrun"),
        (with_clips([clip("a", "V1", 0, 0, 2)]), {"op": "move_overwrite", "clip_id": "a", "start": "-1"}, "negative start"),
        (with_clips([clip("a", "V1", 0, 0, 3), clip("b", "V1", 3, 0, 3)]), {"op": "trim", "clip_id": "a", "edge": "tail", "to": "4"}, "trim overlap"),
        (with_clips([clip("a", "V1", 0, 0, 2), clip("b", "V1", 3, 0, 2)]), {"op": "roll", "left_id": "a", "right_id": "b", "to": "2"}, "roll gap"),
        (with_clips([clip("a", "V1", 0, 8, 10, media=10)]), {"op": "slip", "clip_id": "a", "delta": "1"}, "slip past media"),
        (with_clips([clip("a", "V1", 0, 0, 2), clip("b", "V1", 2, 0, 2)]), {"op": "nudge", "clip_ids": ["a"], "delta": "1"}, "nudge blocked"),
        (empty_state(), {"op": "three_point", "mode": "overwrite", "source_in": "0", "source_out": "2", "media_length": "10", "video_track": "V1"}, "three-point missing seq"),
        (empty_state(), {"op": "four_point", "mode": "overwrite", "source_in": "0", "source_out": "4", "seq_in": "1", "seq_out": "1", "media_length": "10", "video_track": "V1"}, "four-point zero"),
        (with_clips([clip("a", "V1", 0, 0, 4)]), {"op": "close_gap", "track": "V1", "time": "2"}, "close gap inside clip"),
    ]
    locked = empty_state()
    locked["tracks"]["V1"]["locked"] = True
    rejects.append((locked, {"op": "insert", "time": "0", "clips": [clip("z", "V1", 0, 0, 2)]}, "locked track"))

    for i in range(8):
        for before, command, why in rejects:
            add_case(cases, before, command, "reject %s #%s" % (why, i), reject=True)

    # reverse speed and fractions
    for i in range(12):
        add_case(
            cases,
            empty_state(),
            {"op": "insert", "time": S(i % 3), "clips": [clip("r%s" % i, "V1", 0, 1, 5, speed=-1, media=10)]},
            "insert reverse #%s" % i,
        )
        add_case(
            cases,
            with_clips([clip("a", "V1", 0, 0, 3, speed=1)]),
            {"op": "insert", "time": "1/3", "clips": [clip("f", "V1", 0, 0, "1/3")]},
            "fraction insert #%s" % i,
        )

    # fill to 600 with numbered overwrites on a two-clip timeline
    n = 0
    while len(cases) < 600:
        base = with_clips([
            clip("a", "V1", 0, 0, 4, media=20),
            clip("b", "V1", 6, 0, 3, media=20),
        ])
        t = n % 9
        d = 1 + (n % 3)
        add_case(
            cases,
            base,
            {"op": "overwrite", "time": S(t), "clips": [clip("x%s" % n, "V1", 0, 0, d)]},
            "fill overwrite #%s" % n,
        )
        n += 1

    if len(cases) > 600:
        cases = cases[:600]
    if len(cases) != 600:
        raise RuntimeError("expected 600 cases, got %s" % len(cases))
    return cases


def main():
    cases = build()
    path = os.path.join(ROOT, "cases.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(cases, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("wrote", path, "count", len(cases))


if __name__ == "__main__":
    main()
