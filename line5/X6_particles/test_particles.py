"""Tests for the particle engine. Run: python test_particles.py"""
import sys
import time
import traceback

import numpy as np

import particles as P


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


def picture(h=90, w=160):
    img = np.zeros((h, w, 4), np.float32)
    img[:, :, 0] = 0.2
    img[:, :, 1] = 0.3
    img[:, :, 2] = 0.4
    img[:, :, 3] = 1.0
    img[:, :, :3] *= img[:, :, 3:]
    return img


def test_empty_and_off():
    img = picture()
    before = img.copy()
    spec = dict(P.PRESETS["snow"])
    spec["count"] = 0
    ov, st, _ = P.render_engine(img, spec, 0.5)
    check(st["x"].size == 0 and float(ov[:, :, 3].max()) == 0.0, "zero count makes no particles")
    out = P.EFFECTS["snow"]["fn"](img, {**P.EFFECTS["snow"]["defaults"], "amount": 0.0},
                                  {"t": 0.5, "fps": 25, "s": 1, "ox": 0, "oy": 0, "rect": (0, 0, 160, 90)})
    check(np.array_equal(img, before), "effect does not change its input")
    check(np.max(np.abs(out - img)) < 1e-6, "amount 0 leaves the picture unchanged")


def test_emitters():
    img = picture(80, 120)
    img[:, :, 3] = 0.0
    img[20:40, 30:70, 3] = 1.0
    img[:, :, :3] *= img[:, :, 3:]
    rect = (0, 0, 120, 80)
    for kind, pred in (
        ("point", lambda s: np.mean(np.abs(s["x"] - 60)) < 8),
        ("line", lambda s: np.mean(s["y"]) < 20),
        ("box", lambda s: (s["x"].min() >= -1) and (s["x"].max() <= 121)),
        ("alpha", lambda s: np.mean((s["x"] > 25) & (s["x"] < 75) & (s["y"] > 15) & (s["y"] < 45)) > 0.7),
    ):
        spec = dict(P.PRESETS["dust"])
        spec["emitter"] = kind
        spec["count"] = 80
        spec["jitter"] = 4
        spec["speed"] = 0
        spec["gravity"] = 0
        spec["wind"] = 0
        spec["turbulence"] = 0
        eng = P.ParticleEngine(spec)
        st = eng.seek(0.4, rect, img)
        check(pred(st), "emitter %s places particles" % kind)


def test_determinism_and_seek():
    img = picture()
    spec = dict(P.PRESETS["sparks"])
    spec["count"] = 120
    rect = (0, 0, 160, 90)
    a = P.ParticleEngine(spec).seek(0.64, rect, img)
    b = P.ParticleEngine(spec).seek(0.64, rect, img)
    check(np.array_equal(a["x"], b["x"]) and np.array_equal(a["y"], b["y"]), "same seed and time match")

    stepped = P.ParticleEngine(spec)
    # Step through time with one engine, then compare a fresh seek.
    for t in (0.1, 0.2, 0.4, 0.64):
        mid = stepped.seek(t, rect, img)
    fresh = P.ParticleEngine(spec).seek(0.64, rect, img)
    check(float(np.max(np.abs(mid["x"] - fresh["x"]))) < 1e-4, "seek matches stepping forward")

    back = stepped.seek(0.2, rect, img)
    fresh_back = P.ParticleEngine(spec).seek(0.2, rect, img)
    check(float(np.max(np.abs(back["x"] - fresh_back["x"]))) < 1e-4, "checkpoint seek backward matches a fresh seek")
    check(len(stepped.checkpoints) > 0, "seek stores checkpoints")


def test_forces_life_bounce():
    img = picture()
    rect = (0, 0, 160, 90)
    base = dict(P.PRESETS["dust"])
    base.update(count=40, emitter="point", jitter=0, speed=0, wind=0, turbulence=0, drag=0, gravity=0, life=2.0)
    still = P.ParticleEngine(base).seek(0.5, rect, img)
    grav = dict(base)
    grav["gravity"] = 80
    fallen = P.ParticleEngine(grav).seek(0.5, rect, img)
    check(float(np.mean(fallen["y"][fallen["alive"]])) > float(np.mean(still["y"][still["alive"]])) + 2.0,
          "gravity pulls particles down")

    windy = dict(base)
    windy["wind"] = 60
    blown = P.ParticleEngine(windy).seek(0.5, rect, img)
    check(float(np.mean(blown["x"][blown["alive"]])) > float(np.mean(still["x"][still["alive"]])) + 2.0,
          "wind pushes particles sideways")

    bounce = dict(P.PRESETS["hail"])
    bounce["count"] = 50
    bounce["bounce"] = True
    st = P.ParticleEngine(bounce).seek(0.8, rect, img)
    floor = 90 * 0.92
    check(float(np.max(st["y"])) <= floor + 1.5, "bounce keeps particles on the floor")

    young = dict(base)
    young["life"] = 0.3
    young["speed"] = 20
    st0 = P.ParticleEngine(young).seek(0.05, rect, img)
    check(np.any(st0["alive"]), "young particles are alive")


def test_draw_trails_presets():
    img = picture(120, 200)
    spec = dict(P.PRESETS["rain"])
    spec["count"] = 80
    spec["trail"] = 3
    ov, st, _ = P.render_engine(img, spec, 0.5, {"rect": (0, 0, 200, 120), "s": 1, "fps": 25, "t": 0.5})
    check(float(ov[:, :, 3].sum()) > 5, "rain draws visible particles")
    check(len(P.EFFECTS) == 24, "24 presets")
    looks = []
    ctx = {"t": 0.52, "fps": 25, "s": 1.0, "ox": 0, "oy": 0, "rect": (0, 0, 200, 120)}
    for name, e in P.EFFECTS.items():
        out = e["fn"](img, e["defaults"], ctx)
        check(out.shape == img.shape and out.dtype == np.float32, name + " shape")
        check(np.isfinite(out).all(), name + " finite")
        check(float(np.mean(np.abs(out - img))) > 1e-4, name + " changes the picture")
        looks.append(float(out[:, :, 0].mean()))
    check(max(looks) - min(looks) > 0.002, "presets do not all look the same")


def test_speed_5000():
    img = picture(540, 960)
    spec = dict(P.PRESETS["snow"])
    spec["count"] = 5000
    spec["trail"] = 0
    ctx = {"rect": (0, 0, 960, 540), "s": 1, "fps": 30, "t": 0.4}
    P.render_engine(img, spec, 0.4, ctx)
    ts = []
    for _ in range(3):
        t0 = time.perf_counter()
        P.render_engine(img, spec, 0.4, ctx)
        ts.append((time.perf_counter() - t0) * 1000.0)
    ms = min(ts)
    print("5000 particles 960x540 ms", round(ms, 1))
    check(ms < 40.0, "5000 particles under 40 ms (got %.1f)" % ms)


def test_bad_values():
    img = np.zeros((1, 1, 4), np.float32)
    img[:, :, 3] = 1
    spec = dict(P.PRESETS["snow"])
    spec["count"] = -5
    spec["life"] = float("nan")
    ov, st, _ = P.render_engine(img, spec, float("nan"))
    check(np.isfinite(ov).all(), "bad values stay finite")


def main():
    tests = [
        test_empty_and_off,
        test_emitters,
        test_determinism_and_seek,
        test_forces_life_bounce,
        test_draw_trails_presets,
        test_speed_5000,
        test_bad_values,
    ]
    for fn in tests:
        try:
            fn()
        except Exception:
            FAILS.append(fn.__name__ + " raised")
            print("FAIL:", fn.__name__, "raised")
            traceback.print_exc()
    print("%d failed" % len(FAILS))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
