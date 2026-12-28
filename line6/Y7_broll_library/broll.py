"""Index clips and pictures for b-roll search. Source files are never changed."""

from __future__ import annotations

import math
import os
import sqlite3

import cv2
import numpy as np

PARAM_LIMITS = {
    "face_skin": (0.045, 0.015, 0.20),
    "close_face": (0.12, 0.05, 0.40),
    "dup_hamming": (6.0, 0.0, 16.0),
    "similar_limit": (12.0, 1.0, 50.0),
    "text_limit": (12.0, 1.0, 50.0),
    "motion_min": (1.2, 0.2, 8.0),
    "max_side": (160.0, 64.0, 320.0),
    "clip_frames": (8.0, 3.0, 24.0),
}

IMAGE_EXT = {".ppm", ".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
VIDEO_EXT = {".avi", ".mp4", ".mov", ".mkv", ".webm"}

# Small roman lexicon so a search word can meet a file name in another language.
LEXICON = {
    "girl": ("girl", "ladki", "larki"),
    "ladki": ("girl", "ladki", "larki"),
    "larki": ("girl", "ladki", "larki"),
    "boy": ("boy", "ladka", "larka"),
    "ladka": ("boy", "ladka", "larka"),
    "larka": ("boy", "ladka", "larka"),
    "road": ("road", "sadak", "sarak", "rasta"),
    "sadak": ("road", "sadak", "sarak", "rasta"),
    "sarak": ("road", "sadak", "sarak", "rasta"),
    "night": ("night", "raat", "rat"),
    "raat": ("night", "raat", "rat"),
    "day": ("day", "din"),
    "din": ("day", "din"),
    "water": ("water", "paani", "pani"),
    "paani": ("water", "paani", "pani"),
    "pani": ("water", "paani", "pani"),
    "face": ("face", "chehra", "chehera"),
    "chehra": ("face", "chehra", "chehera"),
    "city": ("city", "shehar", "sheher"),
    "shehar": ("city", "shehar", "sheher"),
    "room": ("room", "kamra", "kamrah"),
    "kamra": ("room", "kamra", "kamrah"),
    "window": ("window", "khidki"),
    "khidki": ("window", "khidki"),
}


def clamp_params(params):
    src = params or {}
    out = {}
    for name, (default, lo, hi) in PARAM_LIMITS.items():
        v = src.get(name, default)
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = default
        if not math.isfinite(v):
            v = default
        if v < lo:
            v = lo
        if v > hi:
            v = hi
        out[name] = v
    return out


def _words_from_path(path, root):
    rel = os.path.relpath(path, root)
    raw = rel.replace("\\", "/").lower()
    bits = []
    cur = []
    for ch in raw:
        if ch.isalnum():
            cur.append(ch)
        else:
            if cur:
                bits.append("".join(cur))
                cur = []
    if cur:
        bits.append("".join(cur))
    extra = []
    for w in bits:
        extra.extend(LEXICON.get(w, ()))
    out = []
    seen = set()
    for w in bits + extra:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out


def _connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            path TEXT PRIMARY KEY,
            kind TEXT,
            size INTEGER,
            mtime REAL,
            width INTEGER,
            height INTEGER,
            bright REAL,
            colour TEXT,
            motion REAL,
            camera TEXT,
            face INTEGER,
            shot TEXT,
            ahash TEXT,
            words TEXT,
            hist TEXT
        )
        """
    )
    conn.commit()
    return conn


def _resize(img, max_side):
    h, w = img.shape[:2]
    m = max(h, w)
    if m <= max_side:
        return img
    scale = max_side / float(m)
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    return cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)


def _ahash(gray):
    small = cv2.resize(gray, (8, 8), interpolation=cv2.INTER_AREA)
    mean = float(np.mean(small))
    bits = (small >= mean).astype(np.uint8).reshape(-1)
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return "%016x" % val


def _hamming(a, b):
    try:
        x = int(a, 16) ^ int(b, 16)
    except (TypeError, ValueError):
        return 64
    n = 0
    while x:
        n += x & 1
        x >>= 1
    return n


def _hist(img):
    small = cv2.resize(img, (32, 32), interpolation=cv2.INTER_AREA)
    hist = cv2.calcHist([small], [0, 1, 2], None, [4, 4, 4], [0, 256, 0, 256, 0, 256])
    hist = hist.reshape(-1).astype(np.float64)
    s = float(np.sum(hist))
    if s > 0:
        hist /= s
    return hist


def _hist_text(hist):
    return ",".join("%.5f" % float(v) for v in hist)


def _hist_parse(text):
    if not text:
        return np.zeros(64, dtype=np.float64)
    parts = text.split(",")
    vals = [float(p) for p in parts]
    if len(vals) != 64:
        return np.zeros(64, dtype=np.float64)
    return np.array(vals, dtype=np.float64)


def _face_and_shot(img, params):
    ycrcb = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
    cr = ycrcb[:, :, 1]
    cb = ycrcb[:, :, 2]
    skin = (cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)
    frac = float(np.mean(skin))
    face = frac >= params["face_skin"]
    if face and frac >= params["close_face"]:
        shot = "close"
    elif face:
        shot = "medium"
    else:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 40, 120)
        fill = float(np.mean(edges > 0))
        shot = "medium" if fill > 0.08 else "wide"
    return face, shot, frac


def _features_from_frames(frames, params):
    use = [_resize(fr, int(params["max_side"])) for fr in frames]
    mid = use[len(use) // 2]
    gray = cv2.cvtColor(mid, cv2.COLOR_BGR2GRAY)
    bright = float(np.mean(gray))
    mean = np.mean(mid.reshape(-1, 3), axis=0)
    colour = "%d,%d,%d" % (int(mean[2]), int(mean[1]), int(mean[0]))
    face, shot, _frac = _face_and_shot(mid, params)
    motion = 0.0
    camera = "static"
    if len(use) >= 2:
        diffs = []
        flows = []
        prev = cv2.cvtColor(use[0], cv2.COLOR_BGR2GRAY)
        for fr in use[1:]:
            g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
            diffs.append(float(np.mean(np.abs(g.astype(np.float64) - prev.astype(np.float64)))))
            flow = cv2.calcOpticalFlowFarneback(prev, g, None, 0.5, 2, 9, 2, 5, 1.1, 0)
            flows.append((float(np.mean(flow[:, :, 0])), float(np.mean(flow[:, :, 1]))))
            prev = g
        motion = float(sum(diffs) / len(diffs))
        dx = float(sum(f[0] for f in flows) / len(flows))
        dy = float(sum(f[1] for f in flows) / len(flows))
        if motion < params["motion_min"] and abs(dx) < 0.25 and abs(dy) < 0.25:
            camera = "static"
        elif abs(dx) >= abs(dy) and abs(dx) >= 0.25:
            camera = "pan_right" if dx > 0 else "pan_left"
        elif abs(dy) > abs(dx) and abs(dy) >= 0.25:
            camera = "tilt_down" if dy > 0 else "tilt_up"
        else:
            camera = "move"
    return {
        "width": int(mid.shape[1]),
        "height": int(mid.shape[0]),
        "bright": bright,
        "colour": colour,
        "motion": motion,
        "camera": camera,
        "face": 1 if face else 0,
        "shot": shot,
        "ahash": _ahash(gray),
        "hist": _hist_text(_hist(mid)),
    }


def _read_image(path):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        return None
    return img


def _read_clip(path, n_frames):
    try:
        cap = cv2.VideoCapture(path)
    except cv2.error:
        return None
    if not cap.isOpened():
        return None
    frames = []
    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        want = max(2, int(n_frames))
        if total > 0:
            idxs = [int(round(i * (total - 1) / float(max(1, want - 1)))) for i in range(want)]
        else:
            idxs = list(range(want))
        last = -1
        for idx in idxs:
            if idx == last:
                continue
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, fr = cap.read()
            if ok and fr is not None:
                frames.append(fr)
            last = idx
        if not frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            for _ in range(want):
                ok, fr = cap.read()
                if not ok:
                    break
                frames.append(fr)
    except cv2.error:
        frames = []
    cap.release()
    if not frames:
        return None
    return frames


def _read_frame_folder(folder, n_frames):
    names = []
    for name in sorted(os.listdir(folder)):
        ext = os.path.splitext(name)[1].lower()
        if ext in IMAGE_EXT:
            names.append(os.path.join(folder, name))
    if len(names) < 2:
        return None
    want = max(2, int(n_frames))
    if len(names) <= want:
        pick = names
    else:
        pick = [names[int(round(i * (len(names) - 1) / float(want - 1)))] for i in range(want)]
    frames = []
    for path in pick:
        img = _read_image(path)
        if img is not None:
            frames.append(img)
    if len(frames) < 2:
        return None
    return frames


def _iter_media(folder):
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames.sort()
        keep = []
        for name in dirnames:
            if name.lower().endswith(".clip"):
                out.append(os.path.join(dirpath, name))
            else:
                keep.append(name)
        dirnames[:] = keep
        if dirpath.lower().endswith(".clip"):
            continue
        for name in sorted(filenames):
            ext = os.path.splitext(name)[1].lower()
            if ext in IMAGE_EXT or ext in VIDEO_EXT:
                out.append(os.path.join(dirpath, name))
    out.sort()
    return out


def index_folder(folder, db_path, params=None):
    params = clamp_params(params)
    folder = os.path.abspath(folder)
    conn = _connect(db_path)
    seen = 0
    indexed = 0
    skipped = 0
    failed = 0
    for path in _iter_media(folder):
        seen += 1
        try:
            if os.path.isdir(path):
                total = 0
                newest = 0.0
                for name in os.listdir(path):
                    fp = os.path.join(path, name)
                    if os.path.isfile(fp):
                        st1 = os.stat(fp)
                        total += int(st1.st_size)
                        if float(st1.st_mtime) > newest:
                            newest = float(st1.st_mtime)
                size = total
                mtime = newest
            else:
                st = os.stat(path)
                size = int(st.st_size)
                mtime = float(st.st_mtime)
        except OSError:
            failed += 1
            continue
        row = conn.execute("SELECT size, mtime FROM items WHERE path = ?", (path,)).fetchone()
        if row and int(row[0]) == int(size) and abs(float(row[1]) - float(mtime)) < 1e-6:
            skipped += 1
            continue
        if os.path.isdir(path):
            kind = "clip"
            frames = _read_frame_folder(path, params["clip_frames"])
        else:
            ext = os.path.splitext(path)[1].lower()
            kind = "clip" if ext in VIDEO_EXT else "picture"
            if kind == "picture":
                img = _read_image(path)
                frames = [img] if img is not None else None
            else:
                frames = _read_clip(path, params["clip_frames"])
        if not frames:
            failed += 1
            continue
        feat = _features_from_frames(frames, params)
        words = " ".join(_words_from_path(path, folder))
        conn.execute(
            """
            INSERT OR REPLACE INTO items
            (path, kind, size, mtime, width, height, bright, colour, motion, camera, face, shot, ahash, words, hist)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                path,
                kind,
                int(size),
                float(mtime),
                feat["width"],
                feat["height"],
                feat["bright"],
                feat["colour"],
                feat["motion"],
                feat["camera"],
                feat["face"],
                feat["shot"],
                feat["ahash"],
                words,
                feat["hist"],
            ),
        )
        indexed += 1
    conn.commit()
    conn.close()
    return {"seen": seen, "indexed": indexed, "skipped": skipped, "failed": failed, "db": db_path}


def _row_dict(row):
    return {
        "path": row[0],
        "kind": row[1],
        "size": row[2],
        "mtime": row[3],
        "width": row[4],
        "height": row[5],
        "bright": row[6],
        "colour": row[7],
        "motion": row[8],
        "camera": row[9],
        "face": bool(row[10]),
        "shot": row[11],
        "ahash": row[12],
        "words": row[13],
        "hist": row[14],
    }


def list_items(db_path):
    conn = _connect(db_path)
    rows = conn.execute(
        "SELECT path, kind, size, mtime, width, height, bright, colour, motion, camera, face, shot, ahash, words, hist FROM items ORDER BY path"
    ).fetchall()
    conn.close()
    return [_row_dict(r) for r in rows]


def _expand_query(query):
    toks = []
    cur = []
    for ch in str(query).lower():
        if ch.isalnum():
            cur.append(ch)
        else:
            if cur:
                toks.append("".join(cur))
                cur = []
    if cur:
        toks.append("".join(cur))
    out = []
    seen = set()
    for t in toks:
        group = LEXICON.get(t, (t,))
        for w in group:
            if w not in seen:
                seen.add(w)
                out.append(w)
    return toks, out


def search_text(db_path, query, params=None):
    params = clamp_params(params)
    raw, expanded = _expand_query(query)
    if not raw:
        return []
    items = list_items(db_path)
    hits = []
    for it in items:
        words = set((it["words"] or "").split())
        matched = [w for w in expanded if w in words]
        if not matched:
            continue
        score = len(matched) / float(len(expanded))
        hits.append(
            {
                "path": it["path"],
                "score": float(score),
                "why": "name words match %s" % ", ".join(matched),
                "shot": it["shot"],
                "face": it["face"],
            }
        )
    hits.sort(key=lambda h: (-h["score"], h["path"]))
    return hits[: int(params["text_limit"])]


def _query_feat(image, params):
    if isinstance(image, str):
        img = _read_image(image)
        if img is None:
            frames = _read_clip(image, params["clip_frames"])
            if not frames:
                return None
            return _features_from_frames(frames, params)
        return _features_from_frames([img], params)
    arr = np.array(image, copy=True)
    if arr.ndim == 2:
        arr = cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_GRAY2BGR)
    return _features_from_frames([arr], params)


def search_similar(db_path, image, params=None):
    params = clamp_params(params)
    feat = _query_feat(image, params)
    if feat is None:
        return []
    qh = _hist_parse(feat["hist"])
    hits = []
    for it in list_items(db_path):
        ih = _hist_parse(it["hist"])
        dist = float(np.sum(np.abs(qh - ih)))
        ham = _hamming(feat["ahash"], it["ahash"])
        score = 1.0 / (1.0 + dist + ham / 64.0)
        hits.append(
            {
                "path": it["path"],
                "score": float(score),
                "why": "colour distance %.3f, hash distance %s" % (dist, ham),
                "shot": it["shot"],
                "face": it["face"],
            }
        )
    hits.sort(key=lambda h: (-h["score"], h["path"]))
    return hits[: int(params["similar_limit"])]


def match_shot(db_path, shot, params=None):
    params = clamp_params(params)
    feat = _query_feat(shot, params)
    if feat is None:
        return []
    qh = _hist_parse(feat["hist"])
    hits = []
    for it in list_items(db_path):
        ih = _hist_parse(it["hist"])
        dist = float(np.sum(np.abs(qh - ih)))
        bright_gap = abs(float(it["bright"]) - float(feat["bright"])) / 255.0
        shot_bonus = 0.25 if it["shot"] == feat["shot"] else 0.0
        face_bonus = 0.10 if bool(it["face"]) == bool(feat["face"]) else 0.0
        score = 1.0 / (1.0 + dist + bright_gap) + shot_bonus + face_bonus
        hits.append(
            {
                "path": it["path"],
                "score": float(score),
                "why": "shot %s vs %s, bright gap %.2f" % (it["shot"], feat["shot"], bright_gap),
                "shot": it["shot"],
                "face": it["face"],
            }
        )
    hits.sort(key=lambda h: (-h["score"], h["path"]))
    return hits[: int(params["similar_limit"])]


def duplicates(db_path, params=None):
    params = clamp_params(params)
    items = list_items(db_path)
    used = set()
    groups = []
    lim = int(params["dup_hamming"])
    for i, a in enumerate(items):
        if a["path"] in used:
            continue
        group = [a["path"]]
        for b in items[i + 1 :]:
            if b["path"] in used:
                continue
            if _hamming(a["ahash"], b["ahash"]) <= lim:
                group.append(b["path"])
        if len(group) > 1:
            for p in group:
                used.add(p)
            groups.append(group)
    return groups
