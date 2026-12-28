"""Rules that must always hold on a finished timeline."""

from __future__ import annotations

from model import ALL_TRACKS, clip_duration, clip_end, media_time_at
from timeutil import F


def check_state(state):
    problems = []
    seen_ids = set()
    link_groups = {}

    for name in ALL_TRACKS:
        if name not in state.get("tracks", {}):
            problems.append("missing track %s" % name)
            continue
        clips = list(state["tracks"][name]["clips"])
        clips_sorted = sorted(clips, key=lambda c: (F(c["start"]), c["id"]))
        prev = None
        for clip in clips_sorted:
            cid = clip.get("id")
            if cid in seen_ids:
                problems.append("duplicate id %s" % cid)
            seen_ids.add(cid)
            if clip.get("track") != name:
                problems.append("clip %s track field does not match %s" % (cid, name))
            try:
                start = F(clip["start"])
                inn = F(clip["in"])
                out = F(clip["out"])
                speed = F(clip["speed"])
                media = F(clip["media_length"])
                dur = clip_duration(clip)
                end = start + dur
            except Exception as exc:
                problems.append("clip %s bad time: %s" % (cid, exc))
                continue
            if start < 0:
                problems.append("clip %s negative time" % cid)
            if inn < 0 or out > media:
                problems.append("clip %s media never read beyond its end" % cid)
            if inn >= out:
                problems.append("clip %s in/out empty" % cid)
            if speed == 0:
                problems.append("clip %s speed 0" % cid)
            if dur <= 0:
                problems.append("clip %s duration not positive" % cid)
            # media window at both ends must lie inside the media
            try:
                m0 = media_time_at(clip, start)
                m1 = media_time_at(clip, end)
                lo = min(m0, m1)
                hi = max(m0, m1)
                if lo < 0 or hi > media:
                    problems.append("clip %s media never read beyond its end" % cid)
            except Exception as exc:
                problems.append("clip %s media map: %s" % (cid, exc))
            if prev is not None:
                if start < clip_end(prev):
                    problems.append("overlap on %s between %s and %s" % (name, prev["id"], cid))
            prev = clip
            if clip.get("link"):
                link_groups.setdefault(clip["link"], []).append(clip)

    for marker in state.get("markers", []):
        try:
            if F(marker["time"]) < 0:
                problems.append("marker %s negative time" % marker.get("id"))
        except Exception as exc:
            problems.append("marker bad time: %s" % exc)

    for link, group in link_groups.items():
        if len(group) < 2:
            continue
        # After a razor, one link id can hold several pairs. Each pair shares start, duration, speed.
        buckets = {}
        for clip in group:
            key = (F(clip["start"]), clip_duration(clip), F(clip["speed"]))
            buckets.setdefault(key, []).append(clip)
        if any(len(bucket) == 1 for bucket in buckets.values()):
            problems.append("linked parts out of sync: %s" % link)

    ids = {c["id"]: c for name in ALL_TRACKS for c in state["tracks"][name]["clips"]}
    for tr in state.get("transitions", []):
        left = ids.get(tr.get("left_clip"))
        right = ids.get(tr.get("right_clip"))
        if left is None or right is None:
            problems.append("transition %s missing clip" % tr.get("id"))
            continue
        if clip_end(left) != F(right["start"]):
            problems.append("transition %s is not on a cut" % tr.get("id"))
        if F(tr["duration"]) <= 0:
            problems.append("transition %s duration not positive" % tr.get("id"))
        if F(tr["start"]) < 0:
            problems.append("transition %s negative time" % tr.get("id"))

    return problems
