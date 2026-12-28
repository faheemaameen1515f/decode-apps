"""Hard-case tests for the T1 edit oracle. Expected values are computed by hand."""

from __future__ import annotations

import copy
import json
import os
import sys
import unittest
from fractions import Fraction

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from apply import apply_command, dumps_state, loads_state
from checker import check_state
from generate import generate_commands
from model import clip_duration, empty_state, media_time_at
from shrink import shrink_commands
from timeutil import F


def C(**kwargs):
    clip = {
        "id": kwargs.get("id", "c1"),
        "track": kwargs.get("track", "V1"),
        "start": str(kwargs.get("start", 0)),
        "in": str(kwargs.get("in", 0)),
        "out": str(kwargs.get("out", 5)),
        "speed": str(kwargs.get("speed", 1)),
        "link": kwargs.get("link", None),
        "media_length": str(kwargs.get("media_length", 10)),
        "enabled": kwargs.get("enabled", True),
    }
    return clip


def state_with(clips, **extra):
    st = empty_state()
    for clip in clips:
        st["tracks"][clip["track"]]["clips"].append(clip)
    for key, value in extra.items():
        st[key] = value
    return st


def clips_on(st, track):
    return sorted(st["tracks"][track]["clips"], key=lambda c: F(c["start"]))


def starts(st, track):
    return [(c["id"], str(F(c["start"])), str(clip_duration(c))) for c in clips_on(st, track)]


class TestTimeAndMedia(unittest.TestCase):
    def test_fraction_thirds(self):
        self.assertEqual(F("1/3") + F("1/3") + F("1/3"), F(1))

    def test_duration_speed(self):
        clip = C(out=6, speed=2)
        self.assertEqual(clip_duration(clip), F(3))

    def test_duration_reverse(self):
        clip = C(out=4, speed=-1)
        self.assertEqual(clip_duration(clip), F(4))
        self.assertEqual(media_time_at(clip, F(0)), F(4))
        self.assertEqual(media_time_at(clip, F(4)), F(0))

    def test_speed_zero_rejected(self):
        st = empty_state()
        before = copy.deepcopy(st)
        with self.assertRaises(Exception):
            apply_command(st, {"op": "insert", "time": "0", "clips": [C(speed=0)]})
        self.assertEqual(st, before)

    def test_media_overrun_rejected(self):
        st = empty_state()
        with self.assertRaises(Exception):
            apply_command(st, {"op": "insert", "time": "0", "clips": [C(out=12, media_length=10)]})

    def test_negative_start_rejected(self):
        st = state_with([C()])
        with self.assertRaises(Exception):
            apply_command(st, {"op": "move_overwrite", "clip_id": "c1", "start": "-1"})


class TestOverlap(unittest.TestCase):
    def test_touching_ok(self):
        st = state_with([C(id="a", start=0, out=2), C(id="b", start=2, out=2)])
        self.assertEqual(check_state(st), [])

    def test_overlap_flagged(self):
        st = state_with([C(id="a", start=0, out=3), C(id="b", start=2, out=2)])
        problems = check_state(st)
        self.assertTrue(any("overlap" in p for p in problems))

    def test_other_track_ok(self):
        st = state_with([C(id="a", track="V1", out=3), C(id="b", track="V2", out=3)])
        self.assertEqual(check_state(st), [])

    def test_disabled_still_occupies(self):
        st = state_with([C(id="a", out=3, enabled=False), C(id="b", start=2, out=2)])
        problems = check_state(st)
        self.assertTrue(any("overlap" in p for p in problems))


class TestInsert(unittest.TestCase):
    def test_insert_empty(self):
        st = empty_state()
        out = apply_command(st, {"op": "insert", "time": "0", "clips": [C(id="n", out=4)]})
        self.assertEqual(starts(out, "V1"), [("n", "0", "4")])
        self.assertEqual(check_state(out), [])

    def test_insert_at_clip_start_shifts(self):
        st = state_with([C(id="a", start=0, out=5)])
        out = apply_command(st, {"op": "insert", "time": "0", "clips": [C(id="n", out=2)]})
        self.assertEqual(starts(out, "V1"), [("n", "0", "2"), ("a", "2", "5")])

    def test_insert_middle_splits(self):
        st = state_with([C(id="a", start=0, **{"in": 0, "out": 6})])
        out = apply_command(st, {"op": "insert", "time": "2", "clips": [C(id="n", out=1)]})
        ids = [c["id"] for c in clips_on(out, "V1")]
        self.assertEqual(len(ids), 3)
        left, mid, right = clips_on(out, "V1")
        self.assertEqual(F(left["start"]), F(0))
        self.assertEqual(clip_duration(left), F(2))
        self.assertEqual(F(left["out"]), F(2))
        self.assertEqual(mid["id"], "n")
        self.assertEqual(F(mid["start"]), F(2))
        self.assertEqual(F(right["start"]), F(3))
        self.assertEqual(F(right["in"]), F(2))
        self.assertEqual(F(right["out"]), F(6))

    def test_untargeted_without_sync_stays(self):
        st = state_with([C(id="a", track="V1", out=4), C(id="b", track="V2", out=4)])
        st["tracks"]["V2"]["targeted"] = False
        st["tracks"]["V2"]["sync_lock"] = False
        out = apply_command(st, {"op": "insert", "time": "0", "clips": [C(id="n", out=1)]})
        self.assertEqual(starts(out, "V2"), [("b", "0", "4")])

    def test_sync_lock_shifts_untargeted(self):
        st = state_with([C(id="a", track="V1", out=4), C(id="b", track="V2", out=4)])
        st["tracks"]["V2"]["targeted"] = False
        st["tracks"]["V2"]["sync_lock"] = True
        out = apply_command(st, {"op": "insert", "time": "0", "clips": [C(id="n", out=1)]})
        self.assertEqual(starts(out, "V2"), [("b", "1", "4")])

    def test_sync_lock_splits_spanning(self):
        st = state_with([C(id="b", track="V2", start=0, out=6)])
        st["tracks"]["V1"]["targeted"] = True
        st["tracks"]["V2"]["targeted"] = False
        st["tracks"]["V2"]["sync_lock"] = True
        out = apply_command(st, {"op": "insert", "time": "2", "clips": [C(id="n", out=1)]})
        parts = clips_on(out, "V2")
        self.assertEqual(len(parts), 2)
        self.assertEqual(F(parts[0]["start"]), F(0))
        self.assertEqual(clip_duration(parts[0]), F(2))
        self.assertEqual(F(parts[1]["start"]), F(3))

    def test_locked_track_unchanged_on_sync(self):
        st = state_with([C(id="a", track="V1", out=4), C(id="b", track="V2", out=4)])
        st["tracks"]["V2"]["targeted"] = False
        st["tracks"]["V2"]["sync_lock"] = True
        st["tracks"]["V2"]["locked"] = True
        out = apply_command(st, {"op": "insert", "time": "0", "clips": [C(id="n", out=1)]})
        self.assertEqual(starts(out, "V2"), [("b", "0", "4")])

    def test_locked_target_rejected(self):
        st = empty_state()
        st["tracks"]["V1"]["locked"] = True
        before = dumps_state(st)
        with self.assertRaises(Exception):
            apply_command(st, {"op": "insert", "time": "0", "clips": [C()]})
        self.assertEqual(dumps_state(st), before)

    def test_linked_insert(self):
        st = empty_state()
        clips = [
            C(id="nv", track="V1", out=3, link="L9"),
            C(id="na", track="A1", out=3, link="L9"),
        ]
        out = apply_command(st, {"op": "insert", "time": "1", "clips": clips})
        v = clips_on(out, "V1")[0]
        a = clips_on(out, "A1")[0]
        self.assertEqual(F(v["start"]), F(1))
        self.assertEqual(F(a["start"]), F(1))
        self.assertEqual(clip_duration(v), clip_duration(a))
        self.assertEqual(v["link"], a["link"])

    def test_marker_ripples(self):
        st = empty_state()
        st["markers"] = [{"id": "m1", "time": "0", "duration": "0", "name": "A"},
                         {"id": "m2", "time": "2", "duration": "0", "name": "B"}]
        out = apply_command(st, {"op": "insert", "time": "1", "clips": [C(out=3)]})
        times = {m["id"]: str(F(m["time"])) for m in out["markers"]}
        self.assertEqual(times["m1"], "0")
        self.assertEqual(times["m2"], "5")


class TestOverwrite(unittest.TestCase):
    def test_overwrite_gap(self):
        st = empty_state()
        out = apply_command(st, {"op": "overwrite", "time": "2", "clips": [C(out=2)]})
        self.assertEqual(starts(out, "V1"), [("c1", "2", "2")])

    def test_overwrite_covers_whole(self):
        st = state_with([C(id="a", start=1, out=2)])
        out = apply_command(st, {"op": "overwrite", "time": "0", "clips": [C(id="n", out=5)]})
        self.assertEqual([c["id"] for c in clips_on(out, "V1")], ["n"])

    def test_overwrite_head(self):
        st = state_with([C(id="a", start=0, out=6)])
        out = apply_command(st, {"op": "overwrite", "time": "0", "clips": [C(id="n", out=2)]})
        left, right = clips_on(out, "V1")
        self.assertEqual(left["id"], "n")
        self.assertEqual(F(right["start"]), F(2))
        self.assertEqual(F(right["in"]), F(2))
        self.assertEqual(F(right["out"]), F(6))

    def test_overwrite_tail(self):
        st = state_with([C(id="a", start=0, out=6)])
        out = apply_command(st, {"op": "overwrite", "time": "4", "clips": [C(id="n", out=4)]})
        left, right = clips_on(out, "V1")
        self.assertEqual(F(left["start"]), F(0))
        self.assertEqual(clip_duration(left), F(4))
        self.assertEqual(F(left["out"]), F(4))
        self.assertEqual(right["id"], "n")

    def test_overwrite_middle(self):
        st = state_with([C(id="a", start=0, out=8)])
        out = apply_command(st, {"op": "overwrite", "time": "2", "clips": [C(id="n", out=3)]})
        parts = clips_on(out, "V1")
        self.assertEqual(len(parts), 3)
        self.assertEqual(clip_duration(parts[0]), F(2))
        self.assertEqual(parts[1]["id"], "n")
        self.assertEqual(F(parts[2]["start"]), F(5))
        self.assertEqual(F(parts[2]["in"]), F(5))

    def test_overwrite_does_not_ripple_other_track(self):
        st = state_with([C(id="b", track="V2", start=3, out=2)])
        st["tracks"]["V2"]["sync_lock"] = True
        out = apply_command(st, {"op": "overwrite", "time": "0", "clips": [C(id="n", out=2)]})
        self.assertEqual(starts(out, "V2"), [("b", "3", "2")])


class TestThreeFourPoint(unittest.TestCase):
    def test_three_point_seq_in(self):
        st = empty_state()
        out = apply_command(st, {
            "op": "three_point",
            "mode": "overwrite",
            "source_in": "1",
            "source_out": "4",
            "seq_in": "2",
            "media_length": "10",
            "speed": "1",
            "video_track": "V1",
        })
        clip = clips_on(out, "V1")[0]
        self.assertEqual(F(clip["start"]), F(2))
        self.assertEqual(F(clip["in"]), F(1))
        self.assertEqual(F(clip["out"]), F(4))

    def test_three_point_backtimed(self):
        st = empty_state()
        out = apply_command(st, {
            "op": "three_point",
            "mode": "overwrite",
            "source_in": "0",
            "source_out": "3",
            "seq_out": "10",
            "media_length": "10",
            "speed": "1",
            "video_track": "V1",
        })
        clip = clips_on(out, "V1")[0]
        self.assertEqual(F(clip["start"]), F(7))
        self.assertEqual(clip_duration(clip), F(3))

    def test_three_point_missing_seq_rejected(self):
        st = empty_state()
        with self.assertRaises(Exception):
            apply_command(st, {
                "op": "three_point",
                "mode": "overwrite",
                "source_in": "0",
                "source_out": "3",
                "media_length": "10",
                "video_track": "V1",
            })

    def test_four_point_fit(self):
        st = empty_state()
        out = apply_command(st, {
            "op": "four_point",
            "mode": "overwrite",
            "source_in": "0",
            "source_out": "4",
            "seq_in": "1",
            "seq_out": "3",
            "media_length": "10",
            "video_track": "V1",
        })
        clip = clips_on(out, "V1")[0]
        self.assertEqual(F(clip["start"]), F(1))
        self.assertEqual(clip_duration(clip), F(2))
        self.assertEqual(F(clip["speed"]), F(2))

    def test_four_point_zero_rejected(self):
        st = empty_state()
        with self.assertRaises(Exception):
            apply_command(st, {
                "op": "four_point",
                "mode": "overwrite",
                "source_in": "0",
                "source_out": "4",
                "seq_in": "1",
                "seq_out": "1",
                "media_length": "10",
                "video_track": "V1",
            })


class TestMove(unittest.TestCase):
    def test_move_overwrite_leaves_gap(self):
        st = state_with([C(id="a", start=0, out=2), C(id="b", start=4, out=2)])
        out = apply_command(st, {"op": "move_overwrite", "clip_id": "a", "start": "4"})
        parts = clips_on(out, "V1")
        ids = [c["id"] for c in parts]
        self.assertIn("a", ids)
        moved = [c for c in parts if c["id"] == "a"][0]
        self.assertEqual(F(moved["start"]), F(4))

    def test_move_insert_adjusts_later_dest(self):
        st = state_with([
            C(id="a", start=0, out=2),
            C(id="b", start=2, out=2),
            C(id="c", start=4, out=2),
        ])
        # extract a (duration 2) from 0; dest 4 becomes 2; insert a at 2
        out = apply_command(st, {"op": "move_insert", "clip_id": "a", "start": "4"})
        order = [c["id"] for c in clips_on(out, "V1")]
        self.assertEqual(order[0], "b")
        self.assertEqual(F(clips_on(out, "V1")[0]["start"]), F(0))

    def test_linked_move(self):
        st = state_with([
            C(id="v", track="V1", start=0, out=2, link="L1"),
            C(id="a", track="A1", start=0, out=2, link="L1"),
        ])
        st["linked_selection"] = True
        out = apply_command(st, {"op": "move_overwrite", "clip_id": "v", "start": "3"})
        self.assertEqual(F(clips_on(out, "V1")[0]["start"]), F(3))
        self.assertEqual(F(clips_on(out, "A1")[0]["start"]), F(3))


class TestTrimFamily(unittest.TestCase):
    def test_trim_tail(self):
        st = state_with([C(id="a", start=0, out=6, media_length=10)])
        out = apply_command(st, {"op": "trim", "clip_id": "a", "edge": "tail", "to": "4"})
        clip = clips_on(out, "V1")[0]
        self.assertEqual(F(clip["start"]), F(0))
        self.assertEqual(clip_duration(clip), F(4))
        self.assertEqual(F(clip["out"]), F(4))

    def test_trim_head(self):
        st = state_with([C(id="a", start=0, out=6, media_length=10)])
        out = apply_command(st, {"op": "trim", "clip_id": "a", "edge": "head", "to": "2"})
        clip = clips_on(out, "V1")[0]
        self.assertEqual(F(clip["start"]), F(2))
        self.assertEqual(F(clip["in"]), F(2))
        self.assertEqual(F(clip["out"]), F(6))

    def test_trim_cannot_overlap_neighbour(self):
        st = state_with([C(id="a", start=0, out=3), C(id="b", start=3, out=3)])
        with self.assertRaises(Exception):
            apply_command(st, {"op": "trim", "clip_id": "a", "edge": "tail", "to": "4"})

    def test_ripple_trim_tail(self):
        st = state_with([C(id="a", start=0, out=4, media_length=10), C(id="b", start=4, out=2)])
        out = apply_command(st, {"op": "ripple_trim", "clip_id": "a", "edge": "tail", "to": "2"})
        a, b = clips_on(out, "V1")
        self.assertEqual(clip_duration(a), F(2))
        self.assertEqual(F(b["start"]), F(2))

    def test_ripple_trim_head_keeps_start(self):
        st = state_with([C(id="a", start=0, out=6, media_length=10), C(id="b", start=6, out=2)])
        out = apply_command(st, {"op": "ripple_trim", "clip_id": "a", "edge": "head", "to": "2"})
        a, b = clips_on(out, "V1")
        self.assertEqual(F(a["start"]), F(0))
        self.assertEqual(F(a["in"]), F(2))
        self.assertEqual(clip_duration(a), F(4))
        self.assertEqual(F(b["start"]), F(4))

    def test_roll(self):
        st = state_with([
            C(id="a", start=0, **{"in": 1, "out": 4, "media_length": 10}),
            C(id="b", start=3, **{"in": 2, "out": 5, "media_length": 10}),
        ])
        out = apply_command(st, {"op": "roll", "left_id": "a", "right_id": "b", "to": "4"})
        a, b = clips_on(out, "V1")
        self.assertEqual(F(a["start"]), F(0))
        self.assertEqual(clip_duration(a), F(4))
        self.assertEqual(F(a["out"]), F(5))
        self.assertEqual(F(b["start"]), F(4))
        self.assertEqual(F(b["in"]), F(3))
        self.assertEqual(F(b["out"]), F(5))

    def test_roll_gap_rejected(self):
        st = state_with([C(id="a", start=0, out=2), C(id="b", start=3, out=2)])
        with self.assertRaises(Exception):
            apply_command(st, {"op": "roll", "left_id": "a", "right_id": "b", "to": "2"})

    def test_slip(self):
        st = state_with([C(id="a", start=1, **{"in": 2, "out": 5, "media_length": 10})])
        out = apply_command(st, {"op": "slip", "clip_id": "a", "delta": "1"})
        clip = clips_on(out, "V1")[0]
        self.assertEqual(F(clip["start"]), F(1))
        self.assertEqual(F(clip["in"]), F(3))
        self.assertEqual(F(clip["out"]), F(6))

    def test_slip_past_media_rejected(self):
        st = state_with([C(id="a", **{"in": 8, "out": 10, "media_length": 10})])
        with self.assertRaises(Exception):
            apply_command(st, {"op": "slip", "clip_id": "a", "delta": "1"})

    def test_slide(self):
        st = state_with([
            C(id="a", start=0, **{"in": 0, "out": 4, "media_length": 10}),
            C(id="b", start=4, **{"in": 0, "out": 3, "media_length": 10}),
            C(id="c", start=7, **{"in": 2, "out": 6, "media_length": 10}),
        ])
        out = apply_command(st, {"op": "slide", "clip_id": "b", "to": "5"})
        a, b, c = clips_on(out, "V1")
        self.assertEqual(clip_duration(a), F(5))
        self.assertEqual(F(b["start"]), F(5))
        self.assertEqual(clip_duration(b), F(3))
        self.assertEqual(F(c["start"]), F(8))
        self.assertEqual(F(c["in"]), F(3))

    def test_rate_stretch(self):
        st = state_with([C(id="a", start=0, out=4, media_length=10)])
        out = apply_command(st, {"op": "rate_stretch", "clip_id": "a", "duration": "8"})
        clip = clips_on(out, "V1")[0]
        self.assertEqual(clip_duration(clip), F(8))
        self.assertEqual(F(clip["speed"]), F("1/2"))
        self.assertEqual(F(clip["in"]), F(0))
        self.assertEqual(F(clip["out"]), F(4))


class TestCutAndDelete(unittest.TestCase):
    def test_razor_edge_noop(self):
        st = state_with([C(id="a", start=0, out=4)])
        out = apply_command(st, {"op": "razor", "track": "V1", "time": "0"})
        self.assertEqual(len(clips_on(out, "V1")), 1)

    def test_razor_middle(self):
        st = state_with([C(id="a", start=0, out=4)])
        out = apply_command(st, {"op": "razor", "track": "V1", "time": "1"})
        left, right = clips_on(out, "V1")
        self.assertEqual(clip_duration(left), F(1))
        self.assertEqual(F(right["start"]), F(1))
        self.assertEqual(F(right["in"]), F(1))

    def test_razor_all(self):
        st = state_with([C(id="a", track="V1", out=4), C(id="b", track="A1", out=4)])
        out = apply_command(st, {"op": "razor_all", "time": "2"})
        self.assertEqual(len(clips_on(out, "V1")), 2)
        self.assertEqual(len(clips_on(out, "A1")), 2)

    def test_razor_reverse_media(self):
        st = state_with([C(id="a", start=0, **{"in": 0, "out": 4, "speed": -1, "media_length": 10})])
        out = apply_command(st, {"op": "razor", "track": "V1", "time": "1"})
        left, right = clips_on(out, "V1")
        self.assertEqual(F(left["in"]), F(3))
        self.assertEqual(F(left["out"]), F(4))
        self.assertEqual(F(right["in"]), F(0))
        self.assertEqual(F(right["out"]), F(3))
        self.assertEqual(F(right["start"]), F(1))

    def test_linked_razor_stays_in_sync(self):
        st = state_with([
            C(id="v", track="V1", out=4, link="L1"),
            C(id="a", track="A1", out=4, link="L1"),
        ])
        out = apply_command(st, {"op": "razor_all", "time": "2"})
        self.assertEqual(check_state(out), [])

    def test_lift(self):
        st = state_with([C(id="a", start=0, out=6)])
        out = apply_command(st, {"op": "lift", "in": "2", "out": "4"})
        parts = clips_on(out, "V1")
        self.assertEqual(len(parts), 2)
        self.assertEqual(clip_duration(parts[0]), F(2))
        self.assertEqual(F(parts[1]["start"]), F(4))

    def test_extract(self):
        st = state_with([C(id="a", start=0, out=6)])
        out = apply_command(st, {"op": "extract", "in": "2", "out": "4"})
        parts = clips_on(out, "V1")
        self.assertEqual(len(parts), 2)
        self.assertEqual(F(parts[1]["start"]), F(2))

    def test_ripple_delete(self):
        st = state_with([C(id="a", start=0, out=2), C(id="b", start=2, out=2), C(id="c", start=4, out=2)])
        out = apply_command(st, {"op": "ripple_delete", "clip_ids": ["b"]})
        parts = clips_on(out, "V1")
        self.assertEqual([c["id"] for c in parts], ["a", "c"])
        self.assertEqual(F(parts[1]["start"]), F(2))

    def test_close_gap(self):
        st = state_with([C(id="a", start=0, out=2), C(id="b", start=5, out=2)])
        out = apply_command(st, {"op": "close_gap", "track": "V1", "time": "3"})
        self.assertEqual(F(clips_on(out, "V1")[1]["start"]), F(2))

    def test_nudge_blocked(self):
        st = state_with([C(id="a", start=0, out=2), C(id="b", start=2, out=2)])
        with self.assertRaises(Exception):
            apply_command(st, {"op": "nudge", "clip_ids": ["a"], "delta": "1"})

    def test_nudge_ok(self):
        st = state_with([C(id="a", start=0, out=2)])
        out = apply_command(st, {"op": "nudge", "clip_ids": ["a"], "delta": "1"})
        self.assertEqual(F(clips_on(out, "V1")[0]["start"]), F(1))


class TestLinkNestReplacePaste(unittest.TestCase):
    def test_link_unlink(self):
        st = state_with([C(id="v", track="V1", out=2), C(id="a", track="A1", out=2)])
        linked = apply_command(st, {"op": "link", "clip_ids": ["v", "a"]})
        self.assertEqual(clips_on(linked, "V1")[0]["link"], clips_on(linked, "A1")[0]["link"])
        self.assertIsNotNone(clips_on(linked, "V1")[0]["link"])
        unlinked = apply_command(linked, {"op": "unlink", "clip_ids": ["v", "a"]})
        self.assertIsNone(clips_on(unlinked, "V1")[0]["link"])

    def test_checker_desync(self):
        st = state_with([
            C(id="v", track="V1", start=0, out=3, link="L1"),
            C(id="a", track="A1", start=1, out=3, link="L1"),
        ])
        problems = check_state(st)
        self.assertTrue(any("sync" in p for p in problems))

    def test_nest(self):
        st = state_with([C(id="a", start=1, out=3), C(id="b", start=4, out=2)])
        out = apply_command(st, {"op": "nest", "clip_ids": ["a", "b"], "name": "Nest1"})
        self.assertEqual(len(out["nests"]), 1)
        nest_id = list(out["nests"].keys())[0]
        nest_clips = clips_on(out, "V1")
        self.assertEqual(len(nest_clips), 1)
        self.assertEqual(F(nest_clips[0]["start"]), F(1))
        self.assertEqual(clip_duration(nest_clips[0]), F(5))
        self.assertEqual(nest_clips[0].get("nest"), nest_id)

    def test_nest_writes_audio_when_audio_selected(self):
        st = state_with([
            C(id="v", track="V1", start=0, out=2),
            C(id="a", track="A1", start=0, out=2),
        ])
        out = apply_command(st, {"op": "nest", "clip_ids": ["v", "a"], "name": "AV"})
        self.assertEqual(len(clips_on(out, "V1")), 1)
        self.assertEqual(len(clips_on(out, "A1")), 1)
        self.assertEqual(clips_on(out, "V1")[0]["link"], clips_on(out, "A1")[0]["link"])
        self.assertEqual(check_state(out), [])

    def test_add_transition(self):
        st = state_with([
            C(id="a", start=0, **{"in": 1, "out": 4, "media_length": 10}),
            C(id="b", start=3, **{"in": 2, "out": 5, "media_length": 10}),
        ])
        out = apply_command(st, {"op": "add_transition", "left_id": "a", "right_id": "b", "duration": "1"})
        self.assertEqual(len(out["transitions"]), 1)
        self.assertEqual(F(out["transitions"][0]["start"]), F("5/2"))
        self.assertEqual(check_state(out), [])

    def test_transition_needs_handles(self):
        st = state_with([
            C(id="a", start=0, **{"in": 0, "out": 4, "media_length": 4}),
            C(id="b", start=4, **{"in": 0, "out": 3, "media_length": 10}),
        ])
        with self.assertRaises(Exception):
            apply_command(st, {"op": "add_transition", "left_id": "a", "right_id": "b", "duration": "1"})

    def test_replace(self):
        st = state_with([C(id="a", start=2, out=4, media_length=10)])
        out = apply_command(st, {
            "op": "replace",
            "clip_id": "a",
            "media_length": "20",
            "in": "5",
        })
        clip = clips_on(out, "V1")[0]
        self.assertEqual(F(clip["start"]), F(2))
        self.assertEqual(clip_duration(clip), F(4))
        self.assertEqual(F(clip["in"]), F(5))
        self.assertEqual(F(clip["out"]), F(9))
        self.assertEqual(F(clip["media_length"]), F(20))

    def test_copy_paste_overwrite(self):
        st = state_with([C(id="a", start=0, out=2)])
        copied = apply_command(st, {"op": "copy", "clip_ids": ["a"]})
        self.assertEqual(len(copied["clipboard"]), 1)
        pasted = apply_command(copied, {"op": "paste", "time": "5"})
        parts = clips_on(pasted, "V1")
        self.assertEqual(len(parts), 2)
        self.assertEqual(F(parts[1]["start"]), F(5))

    def test_paste_keeps_relative_start(self):
        st = state_with([C(id="a", start=0, out=2), C(id="b", start=3, out=2)])
        copied = apply_command(st, {"op": "copy", "clip_ids": ["a", "b"]})
        pasted = apply_command(copied, {"op": "paste", "time": "10"})
        parts = clips_on(pasted, "V1")
        starts_only = [F(c["start"]) for c in parts]
        self.assertIn(F(10), starts_only)
        self.assertIn(F(13), starts_only)

    def test_paste_insert(self):
        st = state_with([C(id="a", start=0, out=4)])
        copied = apply_command(st, {"op": "copy", "clip_ids": ["a"]})
        pasted = apply_command(copied, {"op": "paste_insert", "time": "0"})
        parts = clips_on(pasted, "V1")
        self.assertEqual(len(parts), 2)
        self.assertEqual(F(parts[1]["start"]), F(4))


class TestInputSafety(unittest.TestCase):
    def test_input_not_mutated(self):
        st = state_with([C(id="a", out=3)])
        before = dumps_state(st)
        apply_command(st, {"op": "insert", "time": "0", "clips": [C(id="n", out=1)]})
        self.assertEqual(dumps_state(st), before)

    def test_same_input_same_output(self):
        st = state_with([C(id="a", out=3)])
        cmd = {"op": "razor", "track": "V1", "time": "1"}
        a = dumps_state(apply_command(st, cmd))
        b = dumps_state(apply_command(st, cmd))
        self.assertEqual(a, b)


class TestGenerateShrinkCases(unittest.TestCase):
    def test_generator_repeatable(self):
        a = generate_commands(7, 20)
        b = generate_commands(7, 20)
        self.assertEqual(a, b)
        c = generate_commands(8, 20)
        self.assertNotEqual(a, c)

    def test_shrinker_shortens(self):
        commands = [
            {"op": "insert", "time": "0", "clips": [C(id="a", out=2)]},
            {"op": "nudge", "clip_ids": ["missing"], "delta": "1"},
            {"op": "insert", "time": "0", "clips": [C(id="b", out=1)]},
        ]

        def fails(cmds):
            st = empty_state()
            try:
                for cmd in cmds:
                    st = apply_command(st, cmd)
                return False
            except Exception:
                return True

        self.assertTrue(fails(commands))
        short = shrink_commands(commands, fails)
        self.assertTrue(fails(short))
        self.assertLess(len(short), len(commands))

    def test_six_hundred_cases(self):
        path = os.path.join(ROOT, "cases.json")
        self.assertTrue(os.path.isfile(path), "cases.json must exist")
        with open(path, "r", encoding="utf-8") as fh:
            cases = json.load(fh)
        self.assertEqual(len(cases), 600)
        for i, case in enumerate(cases):
            self.assertIn("before", case)
            self.assertIn("command", case)
            self.assertIn("after", case)
            self.assertIn("why", case)
            before = loads_state(case["before"])
            frozen = dumps_state(before)
            if case.get("reject"):
                with self.assertRaises(Exception):
                    apply_command(before, case["command"])
                self.assertEqual(dumps_state(before), frozen)
                self.assertEqual(dumps_state(loads_state(case["after"])), frozen)
            else:
                after = apply_command(before, case["command"])
                self.assertEqual(dumps_state(before), frozen)
                self.assertEqual(dumps_state(after), dumps_state(loads_state(case["after"])), msg="case %s %s" % (i, case["why"]))
                self.assertEqual(check_state(after), [], msg="case %s checker %s" % (i, case["why"]))


if __name__ == "__main__":
    unittest.main()
