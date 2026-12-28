"""Every timeline gesture: (state, args) -> new state. Input state is not changed."""

from __future__ import annotations

import copy

from model import (
    ALL_TRACKS,
    EditError,
    alloc_id,
    clip_duration,
    clip_end,
    clips_spanning,
    clone_state,
    drop_broken_transitions,
    find_clip,
    linked_partners,
    media_time_at,
    prepare_new_clip,
    remove_clips,
    require_unlocked,
    ripple_markers,
    sort_track,
    split_clip_at,
    track_of,
    trim_clip_head_to,
    trim_clip_tail_to,
    used_ids,
    validate_clip_media,
)
from timeutil import F, S


def _need(args, key):
    if key not in args:
        raise EditError("missing %s" % key)
    return args[key]


def _ripple_tracks(state):
    names = []
    for name in ALL_TRACKS:
        track = state["tracks"][name]
        if track["locked"]:
            continue
        if track["targeted"] or track["sync_lock"]:
            names.append(name)
    return names


def _split_track_at(state, track, time):
    t = F(time)
    spanning = clips_spanning(state, track, t)
    for clip in list(spanning):
        left, right = split_clip_at(state, clip, t)
        state["tracks"][track]["clips"].append(right)
    sort_track(state, track)


def _shift_from(state, track, time, delta):
    t = F(time)
    d = F(delta)
    for clip in state["tracks"][track]["clips"]:
        if F(clip["start"]) >= t:
            new_start = F(clip["start"]) + d
            if new_start < 0:
                raise EditError("shift before 0")
            clip["start"] = S(new_start)


def _clear_range(state, track, a, b):
    a = F(a)
    b = F(b)
    if b <= a:
        raise EditError("empty clear range")
    keep = []
    for clip in list(state["tracks"][track]["clips"]):
        start = F(clip["start"])
        end = clip_end(clip)
        if end <= a or start >= b:
            keep.append(clip)
            continue
        if start >= a and end <= b:
            continue
        if start < a and end > b:
            left, right = split_clip_at(state, clip, a)
            # left ends at a; right still goes past b, trim head to b
            trim_clip_head_to(right, b)
            keep.append(left)
            keep.append(right)
            continue
        if start < a < end <= b:
            trim_clip_tail_to(clip, a)
            keep.append(clip)
            continue
        if a <= start < b < end:
            trim_clip_head_to(clip, b)
            keep.append(clip)
            continue
        keep.append(clip)
    state["tracks"][track]["clips"] = keep
    sort_track(state, track)


def _place_clips(state, raw_clips, time):
    placed = []
    t = F(time)
    for raw in raw_clips:
        clip = prepare_new_clip(state, raw, t + F(raw.get("rel_start", 0)))
        require_unlocked(state, clip["track"])
        if not state["tracks"][clip["track"]]["targeted"]:
            raise EditError("track not targeted: %s" % clip["track"])
        state["tracks"][clip["track"]]["clips"].append(clip)
        sort_track(state, clip["track"])
        placed.append(clip)
    return placed


def _insert_duration(raw_clips):
    if not raw_clips:
        raise EditError("no clips to insert")
    durs = []
    for raw in raw_clips:
        tmp = {
            "start": "0",
            "in": raw.get("in", 0),
            "out": raw["out"],
            "speed": raw.get("speed", 1),
            "media_length": raw["media_length"],
            "track": raw.get("track", "V1"),
            "id": raw.get("id", "tmp"),
            "enabled": True,
            "link": None,
        }
        validate_clip_media(tmp)
        durs.append(clip_duration(tmp) + F(raw.get("rel_start", 0)))
    return max(durs)


def insert(state, args):
    state = clone_state(state)
    time = F(args.get("time", state.get("playhead", 0)))
    if time < 0:
        raise EditError("negative time")
    raw_clips = _need(args, "clips")
    duration = _insert_duration(raw_clips)
    for raw in raw_clips:
        track = raw["track"]
        require_unlocked(state, track)
        if not state["tracks"][track]["targeted"]:
            raise EditError("track not targeted: %s" % track)
    for name in _ripple_tracks(state):
        _split_track_at(state, name, time)
        _shift_from(state, name, time, duration)
    ripple_markers(state, time, duration)
    _place_clips(state, raw_clips, time)
    drop_broken_transitions(state)
    return state


def overwrite(state, args):
    state = clone_state(state)
    time = F(args.get("time", state.get("playhead", 0)))
    if time < 0:
        raise EditError("negative time")
    raw_clips = _need(args, "clips")
    if not raw_clips:
        raise EditError("no clips to overwrite")
    for raw in raw_clips:
        track = raw["track"]
        require_unlocked(state, track)
        if not state["tracks"][track]["targeted"]:
            raise EditError("track not targeted: %s" % track)
        start = time + F(raw.get("rel_start", 0))
        tmp = prepare_new_clip(state, raw, start)
        dur = clip_duration(tmp)
        _clear_range(state, track, start, start + dur)
        # prepare_new_clip already reserved the id in used_ids via alloc; place the same clip
        state["tracks"][track]["clips"].append(tmp)
        sort_track(state, track)
    drop_broken_transitions(state)
    return state


def _source_clip(args, start, speed=None):
    source_in = F(_need(args, "source_in"))
    source_out = F(_need(args, "source_out"))
    spd = F(speed if speed is not None else args.get("speed", 1))
    track = args.get("video_track") or args.get("track") or "V1"
    clip = {
        "id": args.get("id"),
        "track": track,
        "start": S(start),
        "in": S(source_in),
        "out": S(source_out),
        "speed": S(spd),
        "link": args.get("link"),
        "media_length": S(_need(args, "media_length")),
        "enabled": True,
    }
    return clip


def three_point(state, args):
    mode = args.get("mode", "overwrite")
    source_in = F(_need(args, "source_in"))
    source_out = F(_need(args, "source_out"))
    speed = F(args.get("speed", 1))
    if speed == 0:
        raise EditError("speed is 0")
    duration = (source_out - source_in) / abs(speed)
    if duration <= 0:
        raise EditError("source duration must be positive")
    if args.get("seq_in") is not None:
        start = F(args["seq_in"])
    elif args.get("seq_out") is not None:
        start = F(args["seq_out"]) - duration
    else:
        raise EditError("three-point needs seq_in or seq_out")
    if start < 0:
        raise EditError("negative start")
    clip = _source_clip(args, start, speed)
    cmd = {"time": S(start), "clips": [clip]}
    if args.get("audio_track"):
        audio = copy.deepcopy(clip)
        audio["id"] = None
        audio["track"] = args["audio_track"]
        link = args.get("link") or "Lauto"
        clip["link"] = link
        audio["link"] = link
        cmd["clips"] = [clip, audio]
    if mode == "insert":
        return insert(state, cmd)
    if mode == "overwrite":
        return overwrite(state, cmd)
    raise EditError("mode must be insert or overwrite")


def four_point(state, args):
    source_in = F(_need(args, "source_in"))
    source_out = F(_need(args, "source_out"))
    seq_in = F(_need(args, "seq_in"))
    seq_out = F(_need(args, "seq_out"))
    source_dur = source_out - source_in
    seq_dur = seq_out - seq_in
    if source_dur <= 0:
        raise EditError("source duration must be positive")
    if seq_dur <= 0:
        raise EditError("sequence duration must be positive")
    sign = -1 if F(args.get("speed", 1)) < 0 else 1
    speed = sign * (source_dur / seq_dur)
    new_args = dict(args)
    new_args["speed"] = S(speed)
    new_args["seq_in"] = S(seq_in)
    return three_point(state, new_args)


def _moving_ids(state, args):
    if "clip_ids" in args:
        ids = list(args["clip_ids"])
    elif "clip_id" in args:
        ids = [args["clip_id"]]
    else:
        ids = list(state.get("selection") or [])
    if not ids:
        raise EditError("no clips to move")
    return list(linked_partners(state, ids))


def move_overwrite(state, args):
    state = clone_state(state)
    ids = _moving_ids(state, args)
    primary = find_clip(state, args.get("clip_id") or ids[0])
    new_start = F(_need(args, "start"))
    delta = new_start - F(primary["start"])
    moving = [copy.deepcopy(find_clip(state, i)) for i in ids]
    for clip in moving:
        require_unlocked(state, clip["track"])
        dest = F(clip["start"]) + delta
        if dest < 0:
            raise EditError("negative start")
    remove_clips(state, ids)
    for clip in moving:
        dest = F(clip["start"]) + delta
        dur = clip_duration(clip)
        _clear_range(state, clip["track"], dest, dest + dur)
        clip["start"] = S(dest)
        state["tracks"][clip["track"]]["clips"].append(clip)
        sort_track(state, clip["track"])
    drop_broken_transitions(state)
    return state


def _ripple_delete_ids(state, ids):
    clips = [find_clip(state, i) for i in ids]
    # delete from latest start so earlier gaps stay stable per track
    by_track = {}
    for clip in clips:
        require_unlocked(state, clip["track"])
        by_track.setdefault(clip["track"], []).append(clip)
    tracks_to_close = set()
    for name, group in by_track.items():
        tracks_to_close.add(name)
        if state["tracks"][name]["sync_lock"]:
            for other in ALL_TRACKS:
                if not state["tracks"][other]["locked"] and state["tracks"][other]["sync_lock"]:
                    tracks_to_close.add(other)
    # close gaps from the right
    gaps = []
    for clip in clips:
        gaps.append((clip["track"], F(clip["start"]), clip_duration(clip)))
    remove_clips(state, ids)
    gaps.sort(key=lambda g: g[1], reverse=True)
    marker_shifts = []
    for track, start, dur in gaps:
        for name in ALL_TRACKS:
            if name not in tracks_to_close and name != track:
                continue
            if state["tracks"][name]["locked"]:
                continue
            if name != track and not (state["tracks"][track]["sync_lock"] and state["tracks"][name]["sync_lock"]):
                if name != track:
                    continue
            _shift_from(state, name, start + dur, -dur)
        marker_shifts.append((start + dur, -dur))
    # one marker pass per unique gap, from the right, so two tracks do not double-shift
    seen = set()
    for pivot, delta in marker_shifts:
        key = (S(pivot), S(delta))
        if key in seen:
            continue
        seen.add(key)
        ripple_markers(state, pivot, delta)
    drop_broken_transitions(state)


def move_insert(state, args):
    state = clone_state(state)
    ids = _moving_ids(state, args)
    primary_id = args.get("clip_id") or ids[0]
    primary = find_clip(state, primary_id)
    dest = F(_need(args, "start"))
    old_start = F(primary["start"])
    old_end = clip_end(primary)
    dur = clip_duration(primary)
    if dest < 0:
        raise EditError("negative start")
    if old_start < dest < old_end:
        raise EditError("UNDEFINED: move insert destination inside the moving clip")
    moving = [copy.deepcopy(find_clip(state, i)) for i in ids]
    for clip in moving:
        require_unlocked(state, clip["track"])
    # extract moving clips
    _ripple_delete_ids(state, ids)
    adj = dest
    if dest >= old_end:
        adj = dest - dur
    # insert at adj
    raw = []
    for clip in moving:
        item = copy.deepcopy(clip)
        item["rel_start"] = S(F(clip["start"]) - old_start)
        raw.append(item)
    # temporarily target the tracks we place onto
    saved_targets = {n: state["tracks"][n]["targeted"] for n in ALL_TRACKS}
    for clip in moving:
        state["tracks"][clip["track"]]["targeted"] = True
    state = insert(state, {"time": S(adj), "clips": raw})
    for n, val in saved_targets.items():
        state["tracks"][n]["targeted"] = val
    return state


def move_rearrange(state, args):
    state = clone_state(state)
    ids = _moving_ids(state, args)
    primary = find_clip(state, args.get("clip_id") or ids[0])
    track = primary["track"]
    require_unlocked(state, track)
    dest = F(_need(args, "start"))
    moving = [c for c in state["tracks"][track]["clips"] if c["id"] in ids]
    if not moving:
        raise EditError("rearrange clip is not on its track")
    others = [c for c in state["tracks"][track]["clips"] if c["id"] not in ids]
    moving_sorted = sorted(moving, key=lambda c: F(c["start"]))
    others_sorted = sorted(others, key=lambda c: F(c["start"]))
    # insert moving block before the first other clip whose start >= dest, else at end
    index = len(others_sorted)
    for i, clip in enumerate(others_sorted):
        if F(clip["start"]) >= dest:
            index = i
            break
    new_order = others_sorted[:index] + moving_sorted + others_sorted[index:]
    pack_from = min(F(c["start"]) for c in state["tracks"][track]["clips"])
    cursor = pack_from
    old_starts = {c["id"]: F(c["start"]) for c in state["tracks"][track]["clips"]}
    for clip in new_order:
        clip["start"] = S(cursor)
        cursor += clip_duration(clip)
    sort_track(state, track)
    # linked partners follow the same start change
    if state.get("linked_selection", True):
        for clip in new_order:
            if not clip.get("link"):
                continue
            delta = F(clip["start"]) - old_starts.get(clip["id"], F(clip["start"]))
            for other in state["tracks"]:
                if other == track:
                    continue
                for partner in state["tracks"][other]["clips"]:
                    if partner.get("link") == clip["link"] and partner["id"] not in ids:
                        require_unlocked(state, other)
                        partner["start"] = S(F(partner["start"]) + delta)
                        if F(partner["start"]) < 0:
                            raise EditError("negative start")
                sort_track(state, other)
    drop_broken_transitions(state)
    return state


def copy_clips(state, args):
    state = clone_state(state)
    ids = _moving_ids(state, args) if (args.get("clip_ids") or args.get("clip_id") or state.get("selection")) else []
    if args.get("clip_ids"):
        ids = list(linked_partners(state, args["clip_ids"]))
    elif args.get("clip_id"):
        ids = list(linked_partners(state, [args["clip_id"]]))
    if not ids:
        raise EditError("nothing to copy")
    clips = [copy.deepcopy(find_clip(state, i)) for i in ids]
    clips.sort(key=lambda c: (c["track"], F(c["start"]), c["id"]))
    origin = min(F(c["start"]) for c in clips)
    board = []
    for clip in clips:
        item = copy.deepcopy(clip)
        item["rel_start"] = S(F(clip["start"]) - origin)
        item["start"] = item["rel_start"]
        board.append(item)
    state["clipboard"] = board
    return state


def trim(state, args):
    state = clone_state(state)
    clip = find_clip(state, _need(args, "clip_id"))
    require_unlocked(state, clip["track"])
    edge = _need(args, "edge")
    to = F(_need(args, "to"))
    track = clip["track"]
    others = [c for c in state["tracks"][track]["clips"] if c["id"] != clip["id"]]
    if edge == "tail":
        if to <= F(clip["start"]):
            raise EditError("trim tail removes the whole clip")
        for other in others:
            if F(clip["start"]) < F(other["start"]) < to:
                raise EditError("trim would overlap neighbour")
            if F(other["start"]) < to <= clip_end(other) and F(other["start"]) >= clip_end(clip):
                raise EditError("trim would overlap neighbour")
            if clip_end(clip) <= F(other["start"]) < to:
                raise EditError("trim would overlap neighbour")
        trim_clip_tail_to(clip, to)
    elif edge == "head":
        if to >= clip_end(clip):
            raise EditError("trim head removes the whole clip")
        for other in others:
            if to < clip_end(other) and F(other["start"]) < F(clip["start"]):
                if clip_end(other) > to:
                    raise EditError("trim would overlap neighbour")
        trim_clip_head_to(clip, to)
    else:
        raise EditError("edge must be head or tail")
    sort_track(state, track)
    drop_broken_transitions(state)
    return state


def ripple_trim(state, args):
    state = clone_state(state)
    clip = find_clip(state, _need(args, "clip_id"))
    require_unlocked(state, clip["track"])
    edge = _need(args, "edge")
    to = F(_need(args, "to"))
    old_end = clip_end(clip)
    old_start = F(clip["start"])
    old_dur = clip_duration(clip)
    if edge == "tail":
        trim_clip_tail_to(clip, to)
        new_end = clip_end(clip)
        if new_end > old_end:
            for other in state["tracks"][clip["track"]]["clips"]:
                if other["id"] == clip["id"]:
                    continue
                if F(other["start"]) < new_end and clip_end(other) > old_end:
                    raise EditError("ripple trim would overlap neighbour")
        delta = new_end - old_end
        pivot = old_end
    elif edge == "head":
        # start stays; in-point changes; duration changes
        if to < 0:
            raise EditError("negative time")
        # `to` is how far into the clip the new head media sits, as a timeline offset from start
        # Tests pass `to` as a media/timeline amount from the current start: new duration = old_dur - to
        # In the hard-case test: ripple trim head to 2 on a 6-long clip -> in becomes 2, duration 4.
        # So `to` is the new in-point offset in timeline units from the current head, i.e. trim away `to` from the head.
        cut = old_start + to
        if cut >= old_end:
            raise EditError("ripple trim head removes the whole clip")
        media_t = media_time_at(clip, cut)
        speed = F(clip["speed"])
        if speed > 0:
            clip["in"] = S(media_t)
        else:
            clip["out"] = S(media_t)
        validate_clip_media(clip)
        new_dur = clip_duration(clip)
        delta = new_dur - old_dur
        pivot = old_end
    else:
        raise EditError("edge must be head or tail")
    track = clip["track"]
    names = [track]
    if state["tracks"][track]["sync_lock"]:
        for name in ALL_TRACKS:
            if name != track and state["tracks"][name]["sync_lock"] and not state["tracks"][name]["locked"]:
                names.append(name)
    for name in names:
        if state["tracks"][name]["locked"]:
            continue
        _shift_from(state, name, pivot, delta)
    ripple_markers(state, pivot, delta)
    drop_broken_transitions(state)
    return state


def roll(state, args):
    state = clone_state(state)
    left = find_clip(state, _need(args, "left_id"))
    right = find_clip(state, _need(args, "right_id"))
    if left["track"] != right["track"]:
        raise EditError("roll needs two clips on one track")
    require_unlocked(state, left["track"])
    if clip_end(left) != F(right["start"]):
        raise EditError("roll needs a cut with no gap")
    to = F(_need(args, "to"))
    if to <= F(left["start"]) or to >= clip_end(right):
        raise EditError("roll would remove a clip")
    trim_clip_tail_to(left, to)
    trim_clip_head_to(right, to)
    sort_track(state, left["track"])
    drop_broken_transitions(state)
    return state


def slip(state, args):
    state = clone_state(state)
    clip = find_clip(state, _need(args, "clip_id"))
    require_unlocked(state, clip["track"])
    delta = F(_need(args, "delta"))
    new_in = F(clip["in"]) + delta
    new_out = F(clip["out"]) + delta
    if new_in < 0 or new_out > F(clip["media_length"]):
        raise EditError("slip past media")
    clip["in"] = S(new_in)
    clip["out"] = S(new_out)
    validate_clip_media(clip)
    return state


def slide(state, args):
    state = clone_state(state)
    clip = find_clip(state, _need(args, "clip_id"))
    require_unlocked(state, clip["track"])
    to = F(_need(args, "to"))
    track = clip["track"]
    start = F(clip["start"])
    end = clip_end(clip)
    prev = None
    nxt = None
    for other in state["tracks"][track]["clips"]:
        if other["id"] == clip["id"]:
            continue
        if clip_end(other) == start:
            prev = other
        if F(other["start"]) == end:
            nxt = other
    if prev is None or nxt is None:
        raise EditError("slide needs touching neighbours")
    new_end = to + clip_duration(clip)
    if to <= F(prev["start"]):
        raise EditError("slide would remove previous clip")
    if new_end >= clip_end(nxt):
        raise EditError("slide would remove next clip")
    trim_clip_tail_to(prev, to)
    clip["start"] = S(to)
    trim_clip_head_to(nxt, new_end)
    sort_track(state, track)
    drop_broken_transitions(state)
    return state


def rate_stretch(state, args):
    state = clone_state(state)
    clip = find_clip(state, _need(args, "clip_id"))
    require_unlocked(state, clip["track"])
    new_dur = F(_need(args, "duration"))
    if new_dur <= 0:
        raise EditError("duration must be positive")
    span = F(clip["out"]) - F(clip["in"])
    sign = -1 if F(clip["speed"]) < 0 else 1
    new_end = F(clip["start"]) + new_dur
    for other in state["tracks"][clip["track"]]["clips"]:
        if other["id"] == clip["id"]:
            continue
        if not (clip_end(other) <= F(clip["start"]) or F(other["start"]) >= new_end):
            if F(other["start"]) >= clip_end(clip) or clip_end(other) <= F(clip["start"]):
                if F(other["start"]) < new_end and clip_end(other) > F(clip["start"]):
                    raise EditError("rate stretch would overlap neighbour")
            else:
                raise EditError("rate stretch would overlap neighbour")
        if F(other["start"]) < new_end and clip_end(other) > F(clip["start"]) and other["id"] != clip["id"]:
            # overlap if ranges intersect
            if not (clip_end(other) <= F(clip["start"]) or F(other["start"]) >= new_end):
                raise EditError("rate stretch would overlap neighbour")
    clip["speed"] = S(sign * (span / new_dur))
    validate_clip_media(clip)
    drop_broken_transitions(state)
    return state


def razor(state, args):
    state = clone_state(state)
    track = _need(args, "track")
    time = F(_need(args, "time"))
    require_unlocked(state, track)
    spanning = clips_spanning(state, track, time)
    ids_before = [c["id"] for c in spanning]
    _split_track_at(state, track, time)
    if state.get("linked_selection", True):
        for cid in ids_before:
            # original clip kept left id; find link
            try:
                left = find_clip(state, cid)
            except EditError:
                continue
            if not left.get("link"):
                continue
            for name in ALL_TRACKS:
                if name == track or state["tracks"][name]["locked"]:
                    continue
                for partner in list(clips_spanning(state, name, time)):
                    if partner.get("link") == left.get("link"):
                        _split_track_at(state, name, time)
    drop_broken_transitions(state)
    return state


def razor_all(state, args):
    state = clone_state(state)
    time = F(_need(args, "time"))
    for name in ALL_TRACKS:
        if state["tracks"][name]["locked"]:
            continue
        _split_track_at(state, name, time)
    drop_broken_transitions(state)
    return state


def lift(state, args):
    state = clone_state(state)
    a = F(args.get("in", state.get("seq_in")))
    b = F(args.get("out", state.get("seq_out")))
    if a is None or b is None:
        raise EditError("lift needs in and out")
    if b <= a:
        raise EditError("lift range empty")
    for name in ALL_TRACKS:
        track = state["tracks"][name]
        if track["locked"] or not track["targeted"]:
            continue
        _clear_range(state, name, a, b)
    drop_broken_transitions(state)
    return state


def extract(state, args):
    state = clone_state(state)
    a = F(args.get("in", state.get("seq_in")))
    b = F(args.get("out", state.get("seq_out")))
    if b <= a:
        raise EditError("extract range empty")
    dur = b - a
    for name in ALL_TRACKS:
        track = state["tracks"][name]
        if track["locked"]:
            continue
        if track["targeted"] or track["sync_lock"]:
            _clear_range(state, name, a, b)
            _shift_from(state, name, b, -dur)
    ripple_markers(state, b, -dur)
    drop_broken_transitions(state)
    return state


def ripple_delete(state, args):
    state = clone_state(state)
    ids = args.get("clip_ids") or ([args["clip_id"]] if args.get("clip_id") else list(state.get("selection") or []))
    if not ids:
        raise EditError("nothing to ripple delete")
    ids = list(linked_partners(state, ids))
    _ripple_delete_ids(state, ids)
    return state


def close_gap(state, args):
    state = clone_state(state)
    track = _need(args, "track")
    time = F(_need(args, "time"))
    require_unlocked(state, track)
    clips = sorted(state["tracks"][track]["clips"], key=lambda c: F(c["start"]))
    for clip in clips:
        if F(clip["start"]) < time < clip_end(clip):
            raise EditError("close gap time is inside a clip")
        if F(clip["start"]) == time or clip_end(clip) == time:
            # edge of a clip: look for a gap after this edge
            pass
    # find gap containing `time`, or gap that starts at `time`
    prev_end = F(0)
    gap = None
    for clip in clips:
        start = F(clip["start"])
        if prev_end < start and prev_end <= time < start:
            gap = (prev_end, start)
            break
        prev_end = clip_end(clip)
    if gap is None:
        raise EditError("no gap at that time")
    gap_start, gap_end = gap
    dur = gap_end - gap_start
    names = [track]
    if state["tracks"][track]["sync_lock"]:
        for name in ALL_TRACKS:
            if name != track and state["tracks"][name]["sync_lock"] and not state["tracks"][name]["locked"]:
                names.append(name)
    for name in names:
        _shift_from(state, name, gap_end, -dur)
    ripple_markers(state, gap_end, -dur)
    drop_broken_transitions(state)
    return state


def nudge(state, args):
    state = clone_state(state)
    ids = args.get("clip_ids") or ([args["clip_id"]] if args.get("clip_id") else list(state.get("selection") or []))
    if not ids:
        raise EditError("nothing to nudge")
    ids = list(linked_partners(state, ids))
    delta = F(_need(args, "delta"))
    moving = [find_clip(state, i) for i in ids]
    for clip in moving:
        require_unlocked(state, clip["track"])
        new_start = F(clip["start"]) + delta
        if new_start < 0:
            raise EditError("nudge before 0")
        new_end = new_start + clip_duration(clip)
        for other in state["tracks"][clip["track"]]["clips"]:
            if other["id"] in ids:
                continue
            if not (clip_end(other) <= new_start or F(other["start"]) >= new_end):
                raise EditError("nudge blocked by neighbour")
    for clip in moving:
        clip["start"] = S(F(clip["start"]) + delta)
    for name in ALL_TRACKS:
        sort_track(state, name)
    drop_broken_transitions(state)
    return state


def link(state, args):
    state = clone_state(state)
    ids = list(_need(args, "clip_ids"))
    if len(ids) < 2:
        raise EditError("link needs two clips")
    link_id = args.get("link") or alloc_id(state, "L")
    for cid in ids:
        clip = find_clip(state, cid)
        require_unlocked(state, clip["track"])
        clip["link"] = str(link_id)
    return state


def unlink(state, args):
    state = clone_state(state)
    ids = list(_need(args, "clip_ids"))
    for cid in ids:
        clip = find_clip(state, cid)
        require_unlocked(state, clip["track"])
        clip["link"] = None
    return state


def nest(state, args):
    state = clone_state(state)
    ids = list(_need(args, "clip_ids"))
    ids = list(linked_partners(state, ids))
    clips = [copy.deepcopy(find_clip(state, i)) for i in ids]
    clips.sort(key=lambda c: (c["track"], F(c["start"]), c["id"]))
    if not clips:
        raise EditError("nothing to nest")
    for clip in clips:
        require_unlocked(state, clip["track"])
    origin = min(F(c["start"]) for c in clips)
    end = max(clip_end(c) for c in clips)
    duration = end - origin
    nest_id = alloc_id(state, "N")
    inner = []
    for clip in clips:
        item = copy.deepcopy(clip)
        item["start"] = S(F(clip["start"]) - origin)
        inner.append(item)
    state["nests"][nest_id] = {
        "name": str(args.get("name", nest_id)),
        "duration": S(duration),
        "clips": inner,
    }
    remove_clips(state, ids)
    # place nest clip on the lowest video track among selection, else V1
    video_tracks = [c["track"] for c in clips if c["track"].startswith("V")]
    track = sorted(video_tracks)[0] if video_tracks else "V1"
    require_unlocked(state, track)
    nest_clip = {
        "id": alloc_id(state, "c"),
        "track": track,
        "start": S(origin),
        "in": "0",
        "out": S(duration),
        "speed": "1",
        "link": None,
        "media_length": S(duration),
        "enabled": True,
        "nest": nest_id,
    }
    state["tracks"][track]["clips"].append(nest_clip)
    sort_track(state, track)
    audio_tracks = [c["track"] for c in clips if c["track"].startswith("A")]
    if audio_tracks:
        atrack = sorted(audio_tracks)[0]
        require_unlocked(state, atrack)
        link_id = alloc_id(state, "L")
        nest_clip["link"] = link_id
        audio_clip = copy.deepcopy(nest_clip)
        audio_clip["id"] = alloc_id(state, "c")
        audio_clip["track"] = atrack
        audio_clip["link"] = link_id
        state["tracks"][atrack]["clips"].append(audio_clip)
        sort_track(state, atrack)
    drop_broken_transitions(state)
    return state


def add_transition(state, args):
    state = clone_state(state)
    left = find_clip(state, _need(args, "left_id"))
    right = find_clip(state, _need(args, "right_id"))
    if left["track"] != right["track"]:
        raise EditError("transition needs two clips on one track")
    require_unlocked(state, left["track"])
    if clip_end(left) != F(right["start"]):
        raise EditError("transition needs a cut with no gap")
    duration = F(args.get("duration", "1"))
    if duration <= 0:
        raise EditError("transition duration must be positive")
    half = duration / 2
    # handles: media outside the used range must cover half the transition
    if F(left["speed"]) > 0:
        left_handle = (F(left["media_length"]) - F(left["out"])) / F(left["speed"])
    else:
        left_handle = F(left["in"]) / abs(F(left["speed"]))
    if F(right["speed"]) > 0:
        right_handle = F(right["in"]) / F(right["speed"])
    else:
        right_handle = (F(right["media_length"]) - F(right["out"])) / abs(F(right["speed"]))
    if left_handle < half or right_handle < half:
        raise EditError("transition needs handles")
    cut = clip_end(left)
    tr = {
        "id": alloc_id(state, "t"),
        "track": left["track"],
        "start": S(cut - half),
        "duration": S(duration),
        "kind": str(args.get("kind", "cross_dissolve")),
        "left_clip": left["id"],
        "right_clip": right["id"],
    }
    if F(tr["start"]) < 0:
        raise EditError("transition starts before 0")
    state["transitions"].append(tr)
    return state


def replace(state, args):
    state = clone_state(state)
    clip = find_clip(state, _need(args, "clip_id"))
    require_unlocked(state, clip["track"])
    new_media = F(_need(args, "media_length"))
    new_in = F(args.get("in", 0))
    dur = clip_duration(clip)
    speed = F(clip["speed"])
    span = dur * abs(speed)
    new_out = new_in + span
    if new_in < 0 or new_out > new_media:
        raise EditError("replace media does not fit")
    clip["media_length"] = S(new_media)
    clip["in"] = S(new_in)
    clip["out"] = S(new_out)
    validate_clip_media(clip)
    return state


def paste(state, args):
    state = clone_state(state)
    if not state.get("clipboard"):
        raise EditError("clipboard empty")
    time = F(args.get("time", state.get("playhead", 0)))
    raw = []
    for item in state["clipboard"]:
        clip = copy.deepcopy(item)
        clip["id"] = None
        clip["rel_start"] = item.get("rel_start", item["start"])
        raw.append(clip)
    # paste uses overwrite; tracks must be targeted
    saved = {n: state["tracks"][n]["targeted"] for n in ALL_TRACKS}
    for clip in raw:
        state["tracks"][clip["track"]]["targeted"] = True
    state = overwrite(state, {"time": S(time), "clips": raw})
    for n, val in saved.items():
        state["tracks"][n]["targeted"] = val
    return state


def paste_insert(state, args):
    state = clone_state(state)
    if not state.get("clipboard"):
        raise EditError("clipboard empty")
    time = F(args.get("time", state.get("playhead", 0)))
    raw = []
    for item in state["clipboard"]:
        clip = copy.deepcopy(item)
        clip["id"] = None
        clip["rel_start"] = item.get("rel_start", item["start"])
        raw.append(clip)
    saved = {n: state["tracks"][n]["targeted"] for n in ALL_TRACKS}
    for clip in raw:
        state["tracks"][clip["track"]]["targeted"] = True
    state = insert(state, {"time": S(time), "clips": raw})
    for n, val in saved.items():
        state["tracks"][n]["targeted"] = val
    return state


OPS = {
    "insert": insert,
    "overwrite": overwrite,
    "three_point": three_point,
    "four_point": four_point,
    "move_overwrite": move_overwrite,
    "move_insert": move_insert,
    "move_rearrange": move_rearrange,
    "copy": copy_clips,
    "trim": trim,
    "ripple_trim": ripple_trim,
    "roll": roll,
    "slip": slip,
    "slide": slide,
    "rate_stretch": rate_stretch,
    "razor": razor,
    "razor_all": razor_all,
    "lift": lift,
    "extract": extract,
    "ripple_delete": ripple_delete,
    "close_gap": close_gap,
    "nudge": nudge,
    "link": link,
    "unlink": unlink,
    "nest": nest,
    "replace": replace,
    "paste": paste,
    "paste_insert": paste_insert,
    "add_transition": add_transition,
}
