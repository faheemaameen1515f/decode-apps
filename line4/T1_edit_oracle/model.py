"""Timeline state, clip geometry, split and trim helpers."""

from __future__ import annotations

import copy
import json

from timeutil import F, S, TimeError

VIDEO_TRACKS = ["V%d" % i for i in range(1, 9)]
AUDIO_TRACKS = ["A%d" % i for i in range(1, 9)]
ALL_TRACKS = VIDEO_TRACKS + AUDIO_TRACKS


class EditError(ValueError):
    pass


def empty_state():
    tracks = {}
    for name in ALL_TRACKS:
        tracks[name] = {
            "locked": False,
            "sync_lock": True,
            "targeted": name in ("V1", "A1"),
            "clips": [],
        }
    return {
        "tracks": tracks,
        "markers": [],
        "transitions": [],
        "clipboard": [],
        "nests": {},
        "linked_selection": True,
        "selection": [],
        "playhead": "0",
        "seq_in": None,
        "seq_out": None,
        "next_id": 1,
    }


def clone_state(state):
    return copy.deepcopy(state)


def dumps_state(state):
    return json.dumps(normalize_state(state), sort_keys=True, separators=(",", ":"))


def loads_state(data):
    if isinstance(data, str):
        data = json.loads(data)
    return normalize_state(data)


def normalize_clip(clip):
    if not isinstance(clip, dict):
        raise EditError("clip must be an object")
    for key in ("id", "track", "start", "in", "out", "media_length"):
        if key not in clip:
            raise EditError("clip missing %s" % key)
    out = {
        "id": str(clip["id"]),
        "track": str(clip["track"]),
        "start": S(clip["start"]),
        "in": S(clip["in"]),
        "out": S(clip["out"]),
        "speed": S(clip.get("speed", 1)),
        "link": clip.get("link", None),
        "media_length": S(clip["media_length"]),
        "enabled": bool(clip.get("enabled", True)),
    }
    if clip.get("nest"):
        out["nest"] = clip["nest"]
    if out["link"] is not None:
        out["link"] = str(out["link"])
    return out


def normalize_state(state):
    base = empty_state()
    if not isinstance(state, dict) or "tracks" not in state:
        raise EditError("state has no tracks")
    for name in ALL_TRACKS:
        src = state["tracks"].get(name, {})
        base["tracks"][name]["locked"] = bool(src.get("locked", False))
        base["tracks"][name]["sync_lock"] = bool(src.get("sync_lock", True))
        default_target = name in ("V1", "A1")
        base["tracks"][name]["targeted"] = bool(src.get("targeted", default_target))
        clips = [normalize_clip(c) for c in src.get("clips", [])]
        clips.sort(key=lambda c: (F(c["start"]), c["id"]))
        base["tracks"][name]["clips"] = clips
    markers = []
    for marker in state.get("markers", []):
        markers.append({
            "id": str(marker["id"]),
            "time": S(marker["time"]),
            "duration": S(marker.get("duration", 0)),
            "name": str(marker.get("name", "")),
        })
    markers.sort(key=lambda m: (F(m["time"]), m["id"]))
    base["markers"] = markers
    transitions = []
    for tr in state.get("transitions", []):
        transitions.append({
            "id": str(tr["id"]),
            "track": str(tr["track"]),
            "start": S(tr["start"]),
            "duration": S(tr["duration"]),
            "kind": str(tr.get("kind", "cross_dissolve")),
            "left_clip": str(tr["left_clip"]),
            "right_clip": str(tr["right_clip"]),
        })
    transitions.sort(key=lambda t: (t["track"], F(t["start"]), t["id"]))
    base["transitions"] = transitions
    base["clipboard"] = [normalize_clip(c) for c in state.get("clipboard", [])]
    nests = {}
    for nest_id, nest in state.get("nests", {}).items():
        nest_clips = [normalize_clip(c) for c in nest.get("clips", [])]
        nest_clips.sort(key=lambda c: (c["track"], F(c["start"]), c["id"]))
        nests[str(nest_id)] = {
            "name": str(nest.get("name", nest_id)),
            "duration": S(nest["duration"]),
            "clips": nest_clips,
        }
    base["nests"] = nests
    base["linked_selection"] = bool(state.get("linked_selection", True))
    base["selection"] = [str(x) for x in state.get("selection", [])]
    base["playhead"] = S(state.get("playhead", 0))
    base["seq_in"] = None if state.get("seq_in") is None else S(state["seq_in"])
    base["seq_out"] = None if state.get("seq_out") is None else S(state["seq_out"])
    base["next_id"] = int(state.get("next_id", 1))
    return base


def clip_duration(clip):
    speed = F(clip["speed"])
    if speed == 0:
        raise EditError("speed is 0")
    span = F(clip["out"]) - F(clip["in"])
    if span <= 0:
        raise EditError("clip out must be after in")
    return span / abs(speed)


def clip_end(clip):
    return F(clip["start"]) + clip_duration(clip)


def media_time_at(clip, timeline_t):
    t = F(timeline_t)
    start = F(clip["start"])
    speed = F(clip["speed"])
    offset = t - start
    if speed > 0:
        return F(clip["in"]) + offset * speed
    return F(clip["out"]) + offset * speed


def all_clips(state):
    found = []
    for name in ALL_TRACKS:
        for clip in state["tracks"][name]["clips"]:
            found.append(clip)
    return found


def find_clip(state, clip_id):
    for clip in all_clips(state):
        if clip["id"] == clip_id:
            return clip
    raise EditError("clip not found: %s" % clip_id)


def used_ids(state):
    ids = set()
    for clip in all_clips(state):
        ids.add(clip["id"])
    for marker in state["markers"]:
        ids.add(marker["id"])
    for tr in state["transitions"]:
        ids.add(tr["id"])
    for item in state["clipboard"]:
        ids.add(item["id"])
    for nest_id in state["nests"]:
        ids.add(nest_id)
    return ids


def alloc_id(state, prefix="c"):
    while True:
        candidate = "%s%s" % (prefix, state["next_id"])
        state["next_id"] += 1
        if candidate not in used_ids(state):
            return candidate


def track_of(state, name):
    if name not in state["tracks"]:
        raise EditError("unknown track: %s" % name)
    return state["tracks"][name]


def require_unlocked(state, name):
    track = track_of(state, name)
    if track["locked"]:
        raise EditError("track locked: %s" % name)
    return track


def validate_clip_media(clip):
    if clip["track"] not in ALL_TRACKS:
        raise EditError("unknown track: %s" % clip["track"])
    if clip["track"].startswith("V") and clip.get("kind") == "audio":
        raise EditError("audio clip on video track")
    speed = F(clip["speed"])
    if speed == 0:
        raise EditError("speed is 0")
    start = F(clip["start"])
    inn = F(clip["in"])
    out = F(clip["out"])
    media = F(clip["media_length"])
    if start < 0:
        raise EditError("negative start")
    if inn < 0:
        raise EditError("negative in")
    if out > media:
        raise EditError("out past media end")
    if inn >= out:
        raise EditError("in must be before out")
    if media <= 0:
        raise EditError("media_length must be positive")
    clip_duration(clip)


def sort_track(state, name):
    state["tracks"][name]["clips"].sort(key=lambda c: (F(c["start"]), c["id"]))


def split_clip_at(state, clip, time):
    """Split clip at timeline time. Returns (left, right). Left keeps the old id."""
    t = F(time)
    start = F(clip["start"])
    end = clip_end(clip)
    if t <= start or t >= end:
        raise EditError("split time is not inside the clip")
    media_t = media_time_at(clip, t)
    speed = F(clip["speed"])
    right = copy.deepcopy(clip)
    right["id"] = alloc_id(state, "c")
    right["start"] = S(t)
    if speed > 0:
        clip["out"] = S(media_t)
        right["in"] = S(media_t)
    else:
        clip["in"] = S(media_t)
        right["out"] = S(media_t)
    validate_clip_media(clip)
    validate_clip_media(right)
    return clip, right


def trim_clip_head_to(clip, new_start):
    new_start = F(new_start)
    end = clip_end(clip)
    if new_start < 0:
        raise EditError("negative start")
    if new_start >= end:
        raise EditError("trim head removes the whole clip")
    if new_start < F(clip["start"]):
        # extend head: need earlier media
        delta = F(clip["start"]) - new_start
        speed = F(clip["speed"])
        if speed > 0:
            new_in = F(clip["in"]) - delta * speed
            if new_in < 0:
                raise EditError("trim past media start")
            clip["in"] = S(new_in)
        else:
            new_out = F(clip["out"]) + delta * abs(speed)
            if new_out > F(clip["media_length"]):
                raise EditError("trim past media end")
            clip["out"] = S(new_out)
        clip["start"] = S(new_start)
    elif new_start > F(clip["start"]):
        media_t = media_time_at(clip, new_start)
        speed = F(clip["speed"])
        clip["start"] = S(new_start)
        if speed > 0:
            clip["in"] = S(media_t)
        else:
            clip["out"] = S(media_t)
    validate_clip_media(clip)


def trim_clip_tail_to(clip, new_end):
    new_end = F(new_end)
    start = F(clip["start"])
    if new_end <= start:
        raise EditError("trim tail removes the whole clip")
    old_end = clip_end(clip)
    if new_end > old_end:
        delta = new_end - old_end
        speed = F(clip["speed"])
        if speed > 0:
            new_out = F(clip["out"]) + delta * speed
            if new_out > F(clip["media_length"]):
                raise EditError("trim past media end")
            clip["out"] = S(new_out)
        else:
            new_in = F(clip["in"]) - delta * abs(speed)
            if new_in < 0:
                raise EditError("trim past media start")
            clip["in"] = S(new_in)
    elif new_end < old_end:
        media_t = media_time_at(clip, new_end)
        speed = F(clip["speed"])
        if speed > 0:
            clip["out"] = S(media_t)
        else:
            clip["in"] = S(media_t)
    validate_clip_media(clip)


def linked_partners(state, clip_ids):
    ids = set(clip_ids)
    if not state.get("linked_selection", True):
        return sorted(ids)
    links = set()
    for clip in all_clips(state):
        if clip["id"] in ids and clip.get("link"):
            links.add(clip["link"])
    if not links:
        return sorted(ids)
    for clip in all_clips(state):
        if clip.get("link") in links:
            ids.add(clip["id"])
    return sorted(ids)


def remove_clips(state, clip_ids):
    wanted = set(clip_ids)
    removed = []
    for name in ALL_TRACKS:
        keep = []
        for clip in state["tracks"][name]["clips"]:
            if clip["id"] in wanted:
                removed.append(clip)
            else:
                keep.append(clip)
        state["tracks"][name]["clips"] = keep
    return removed


def clips_spanning(state, track, time):
    t = F(time)
    found = []
    for clip in state["tracks"][track]["clips"]:
        if F(clip["start"]) < t < clip_end(clip):
            found.append(clip)
    return found


def ripple_markers(state, time, delta):
    t = F(time)
    d = F(delta)
    for marker in state["markers"]:
        if F(marker["time"]) >= t:
            marker["time"] = S(F(marker["time"]) + d)
            if F(marker["time"]) < 0:
                raise EditError("marker moved before 0")


def drop_broken_transitions(state):
    ids = {c["id"]: c for c in all_clips(state)}
    kept = []
    for tr in state["transitions"]:
        left = ids.get(tr["left_clip"])
        right = ids.get(tr["right_clip"])
        if left is None or right is None:
            continue
        if left["track"] != tr["track"] or right["track"] != tr["track"]:
            continue
        if clip_end(left) != F(right["start"]):
            continue
        kept.append(tr)
    state["transitions"] = kept


def prepare_new_clip(state, raw, start, track=None):
    clip = {
        "id": str(raw["id"]) if raw.get("id") else alloc_id(state, "c"),
        "track": track or raw["track"],
        "start": S(start),
        "in": S(raw.get("in", 0)),
        "out": S(raw["out"]),
        "speed": S(raw.get("speed", 1)),
        "link": raw.get("link", None),
        "media_length": S(raw["media_length"]),
        "enabled": bool(raw.get("enabled", True)),
    }
    if raw.get("nest"):
        clip["nest"] = raw["nest"]
    if clip["id"] in used_ids(state):
        clip["id"] = alloc_id(state, "c")
    if clip["link"] is not None:
        clip["link"] = str(clip["link"])
    validate_clip_media(clip)
    return clip
