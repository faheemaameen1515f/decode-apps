"""Hard-case tests for Y7 b-roll library. Standard library only."""

from __future__ import annotations

import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import broll  # noqa: E402


def _fail(msg):
    raise AssertionError(msg)


def _ppm(path, w, h, rgb_fn):
    raw = bytearray()
    for y in range(h):
        for x in range(w):
            r, g, b = rgb_fn(x, y, w, h)
            raw.extend((int(r) & 255, int(g) & 255, int(b) & 255))
    with open(path, "wb") as f:
        f.write(("P6\n%s %s\n255\n" % (w, h)).encode("ascii"))
        f.write(raw)


def _solid(path, w, h, rgb):
    _ppm(path, w, h, lambda x, y, ww, hh: rgb)


def _face(path, w, h, face_rgb=(196, 142, 110), bg=(30, 40, 80), radius=10):
    cx, cy = w // 2, h // 2

    def pix(x, y, ww, hh):
        if (x - cx) * (x - cx) + (y - cy) * (y - cy) <= radius * radius:
            return face_rgb
        return bg

    _ppm(path, w, h, pix)


def _shift_frames(w, h, n, dx):
    frames = []
    for i in range(n):
        fr = []
        for y in range(h):
            row = []
            for x in range(w):
                xx = x - i * dx
                if 4 <= xx <= 12 and 4 <= y <= 12:
                    row.append((220, 40, 40))
                else:
                    row.append((20, 20, 20))
            fr.append(row)
        frames.append(fr)
    return frames


def test_index_and_text_search():
    root = tempfile.mkdtemp(prefix="broll_")
    pics = os.path.join(root, "ladki_clips")
    os.makedirs(pics)
    _solid(os.path.join(pics, "girl_window.ppm"), 24, 24, (40, 80, 160))
    _solid(os.path.join(root, "sadak_night.ppm"), 24, 24, (10, 10, 12))
    db = os.path.join(root, "lib.sqlite")
    info = broll.index_folder(root, db)
    if info["indexed"] < 2:
        _fail("index missed files: %s" % info)
    hits = broll.search_text(db, "girl")
    if not hits or "girl_window" not in hits[0]["path"]:
        _fail("text search girl failed: %s" % hits)
    hits2 = broll.search_text(db, "ladki")
    if not hits2:
        _fail("folder word ladki missed: %s" % hits2)
    hits3 = broll.search_text(db, "road")
    paths = " ".join(h["path"] for h in hits3)
    if "sadak" not in paths:
        _fail("three-language road/sadak missed: %s" % hits3)
    for h in hits:
        if "why" not in h or "score" not in h:
            _fail("hit missing why/score")


def test_similar_and_match_shot():
    root = tempfile.mkdtemp(prefix="broll_")
    _solid(os.path.join(root, "blue.ppm"), 32, 32, (20, 40, 200))
    _solid(os.path.join(root, "blue2.ppm"), 32, 32, (24, 44, 196))
    _solid(os.path.join(root, "red.ppm"), 32, 32, (200, 30, 30))
    db = os.path.join(root, "lib.sqlite")
    broll.index_folder(root, db)
    query = os.path.join(root, "blue.ppm")
    hits = broll.search_similar(db, query)
    if not hits or "blue" not in hits[0]["path"]:
        _fail("similar search failed: %s" % hits)
    if hits[0]["path"].endswith("red.ppm") and len(hits) > 1:
        _fail("red ranked first for blue query")
    close = os.path.join(root, "face_close.ppm")
    wide = os.path.join(root, "room_wide.ppm")
    _face(close, 32, 32, radius=12)
    _solid(wide, 32, 32, (80, 80, 80))
    broll.index_folder(root, db)
    shot = broll.match_shot(db, close)
    if not shot:
        _fail("match shot empty")
    if "face_close" not in shot[0]["path"] and "blue" in shot[0]["path"]:
        _fail("match shot ignored the query picture: %s" % shot)


def test_face_shot_duplicate_incremental():
    root = tempfile.mkdtemp(prefix="broll_")
    a = os.path.join(root, "face.ppm")
    b = os.path.join(root, "face_copy.ppm")
    c = os.path.join(root, "plain_blue.ppm")
    _face(a, 32, 32, radius=11)
    _face(b, 32, 32, radius=11)
    _solid(c, 32, 32, (10, 20, 180))
    db = os.path.join(root, "lib.sqlite")
    info = broll.index_folder(root, db)
    rows = broll.list_items(db)
    faces = [r for r in rows if r["path"].endswith("face.ppm")]
    plains = [r for r in rows if r["path"].endswith("plain_blue.ppm")]
    if not faces or not faces[0]["face"]:
        _fail("face missed: %s" % faces)
    if not plains or plains[0]["face"]:
        _fail("plain blue called a face: %s" % plains)
    dups = broll.duplicates(db)
    grouped = False
    for g in dups:
        names = " ".join(g)
        if "face.ppm" in names and "face_copy.ppm" in names:
            grouped = True
    if not grouped:
        _fail("duplicate faces not grouped: %s" % dups)
    info2 = broll.index_folder(root, db)
    if info2["skipped"] < info["indexed"]:
        _fail("incremental did not skip unchanged files: %s then %s" % (info, info2))
    if info2["indexed"] != 0:
        _fail("second index rewrote unchanged files: %s" % info2)


def test_clip_motion_and_camera():
    root = tempfile.mkdtemp(prefix="broll_")
    path = os.path.join(root, "pan_right.clip")
    os.makedirs(path)
    frames = _shift_frames(24, 24, 6, 1)
    for i, fr in enumerate(frames):
        _ppm(os.path.join(path, "f%02d.ppm" % i), 24, 24, lambda x, y, ww, hh, fr=fr: fr[y][x])
    db = os.path.join(root, "lib.sqlite")
    info = broll.index_folder(root, db)
    if info["indexed"] < 1:
        _fail("clip not indexed: %s" % info)
    rows = broll.list_items(db)
    clip = [r for r in rows if r["path"].endswith(".clip")]
    if not clip:
        _fail("clip row missing: %s" % rows)
    if clip[0]["motion"] <= 0.0:
        _fail("clip motion not measured: %s" % clip[0])
    if clip[0]["camera"] not in ("pan_right", "pan_left", "tilt_up", "tilt_down", "move", "static"):
        _fail("bad camera label: %s" % clip[0])


def test_edges_and_determinism():
    root = tempfile.mkdtemp(prefix="broll_")
    db = os.path.join(root, "lib.sqlite")
    info = broll.index_folder(root, db)
    if info["indexed"] != 0:
        _fail("empty folder indexed items")
    _solid(os.path.join(root, "one.ppm"), 8, 8, (1, 2, 3))
    with open(os.path.join(root, "notes.txt"), "w", encoding="utf-8") as f:
        f.write("skip me")
    a = broll.index_folder(root, db)
    b = broll.index_folder(root, db)
    if a["seen"] != b["seen"]:
        _fail("seen count changed")
    rows1 = broll.list_items(db)
    rows2 = broll.list_items(db)
    if rows1 != rows2:
        _fail("list not deterministic")
    hits = broll.search_text(db, "")
    if hits:
        _fail("empty query invented hits")


def test_precision_recall():
    root = tempfile.mkdtemp(prefix="broll_")
    _solid(os.path.join(root, "green_field.ppm"), 16, 16, (20, 180, 40))
    _solid(os.path.join(root, "red_wall.ppm"), 16, 16, (180, 20, 20))
    db = os.path.join(root, "lib.sqlite")
    broll.index_folder(root, db)
    hits = broll.search_text(db, "green")
    tp = 1 if hits and "green_field" in hits[0]["path"] else 0
    fp = 0 if hits and "green_field" in hits[0]["path"] else 1
    miss = broll.search_text(db, "unicorn")
    if miss:
        fp += 1
    prec = tp / float(tp + fp) if (tp + fp) else 1.0
    rec = float(tp)
    print("precision=%.3f recall=%.3f" % (prec, rec))
    if prec < 0.80 or rec < 0.80:
        _fail("precision/recall too low")


def _run():
    tests = [
        test_index_and_text_search,
        test_similar_and_match_shot,
        test_face_shot_duplicate_incremental,
        test_clip_motion_and_camera,
        test_edges_and_determinism,
        test_precision_recall,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as exc:
            failed += 1
            print("FAIL", fn.__name__, ":", exc)
    if failed:
        print("%s failed" % failed)
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(_run())
