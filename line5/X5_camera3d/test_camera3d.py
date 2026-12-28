"""Tests for the 2.5D camera renderer. Run: python test_camera3d.py"""
import sys
import time
import traceback

import numpy as np

import camera3d as c3


FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)
    else:
        print("ok:", msg)


def solid(h, w, color):
    img = np.zeros((h, w, 4), np.float32)
    img[:, :] = color
    return img


def test_empty_and_one_layer():
    cam = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=35, width=64, height=36)
    empty = c3.render([], cam)
    check(empty.shape == (36, 64, 4) and float(empty[:, :, 3].max()) == 0.0, "empty scene is clear")
    layer = c3.Layer(solid(16, 16, (1, 0, 0, 1)), position=(0, 0, 0), size=(2, 2))
    img = c3.render([layer], cam)
    check(float(img[:, :, 0].max()) > 0.5, "one red layer is visible")
    check(np.isfinite(img).all(), "render is finite")


def test_input_and_determinism():
    tex = solid(12, 12, (0, 1, 0, 1))
    before = tex.copy()
    layer = c3.Layer(tex, position=(0, 0, 0), size=(2, 2))
    cam = c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=48, height=32)
    a = c3.render([layer], cam)
    b = c3.render([layer], cam)
    check(np.array_equal(tex, before), "texture is not changed")
    check(np.array_equal(a, b), "same scene gives same picture")


def test_focal_and_nodes():
    layer = c3.Layer(solid(20, 20, (0.2, 0.4, 1, 1)), position=(0, 0, 0), size=(2, 2))
    wide = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=20, width=80, height=45)
    tele = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=80, width=80, height=45)
    a = c3.render([layer], wide)
    b = c3.render([layer], tele)
    check(float(b[:, :, 3].sum()) > float(a[:, :, 3].sum()) * 1.3, "longer focal length zooms in")
    one = c3.Camera(position=(0, 0, -4), rotation=(0, 0, 0), focal=40, width=80, height=45, mode="one")
    two = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=40, width=80, height=45, mode="two")
    d = float(np.mean(np.abs(c3.render([layer], one) - c3.render([layer], two))))
    check(d < 0.08, "one-node looking down -Z matches two-node POI (diff %.4f)" % d)


def test_depth_and_intersect():
    near = c3.Layer(solid(16, 16, (1, 0, 0, 1)), position=(0, 0, 0.0), size=(1.6, 1.6))
    far = c3.Layer(solid(16, 16, (0, 0, 1, 1)), position=(0, 0, 1.0), size=(1.6, 1.6))
    cam = c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=64, height=64)
    img = c3.render([far, near], cam)
    cy, cx = 32, 32
    check(img[cy, cx, 0] > img[cy, cx, 2], "near red covers far blue")

    # Two planes crossing: one tilted.
    a = c3.Layer(solid(16, 16, (1, 1, 0, 1)), position=(0, 0, 0), size=(2, 2), rotation=(0, 35, 0))
    b = c3.Layer(solid(16, 16, (0, 1, 1, 1)), position=(0, 0, 0), size=(2, 2), rotation=(0, -35, 0))
    img2 = c3.render([a, b], cam)
    img3 = c3.render([b, a], cam)
    check(float(img2[:, :, 3].sum()) > 10, "intersecting planes still draw")
    check(np.isfinite(img2).all(), "intersecting planes stay finite")
    check(float(np.mean(np.abs(img2 - img3))) < 0.01, "intersecting plane order does not change the picture")
    # Left of the cross, the plane whose left edge is nearer should win.
    check(img2[32, 16, 2] > img2[32, 16, 0], "left of the cross the nearer cyan plane wins")
    check(img2[32, 48, 0] > img2[32, 48, 2], "right of the cross the nearer yellow plane wins")


def test_lights_shadow_dof():
    layer = c3.Layer(solid(16, 16, (0.8, 0.8, 0.8, 1)), position=(0, 0, 0), size=(2, 2))
    cam = c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=48, height=48)
    amb = c3.render([layer], cam, lights=[c3.Light("ambient", intensity=0.2)])
    pt = c3.render([layer], cam, lights=[c3.Light("ambient", intensity=0.1),
                                         c3.Light("point", position=(0, 0, -1), intensity=1.2)])
    check(float(pt[:, :, :3].mean()) > float(amb[:, :, :3].mean()) + 0.02, "point light brightens the plane")
    spot_on = c3.render([layer], cam, lights=[c3.Light("spot", position=(0, 0, -1), direction=(0, 0, 1),
                                                     intensity=1.2, cone=40)])
    spot_off = c3.render([layer], cam, lights=[c3.Light("spot", position=(2, 0, -1), direction=(1, 0, 0),
                                                      intensity=1.2, cone=10)])
    check(float(spot_on[:, :, :3].mean()) > float(spot_off[:, :, :3].mean()) + 0.05, "spot light lights inside the cone")

    caster = c3.Layer(solid(12, 12, (1, 1, 1, 1)), position=(0, 0, 0), size=(1, 1))
    ground = c3.Layer(solid(16, 16, (0.7, 0.7, 0.7, 1)), position=(0, -0.8, 0.4), size=(3, 3), rotation=(70, 0, 0))
    lit = [c3.Light("ambient", intensity=0.15),
           c3.Light("point", position=(0, 1.5, -1), intensity=1.0, shadow=True)]
    sh = c3.render([caster, ground], cam, lights=lit)
    nosh = c3.render([caster, ground], cam, lights=[c3.Light("ambient", intensity=0.15),
                                                    c3.Light("point", position=(0, 1.5, -1), intensity=1.0, shadow=False)])
    check(np.isfinite(sh).all() and float(sh[:, :, 3].max()) > 0, "shadow pass stays finite")
    check(float(sh[:, :, :3].mean()) < float(nosh[:, :, :3].mean()) - 0.005, "shadow darkens the ground")

    hole = solid(16, 16, (1, 0, 0, 1))
    hole[4:12, 4:12, 3] = 0.0
    fg = c3.Layer(hole, position=(0, 0, 0), size=(1.6, 1.6))
    bg = c3.Layer(solid(16, 16, (0, 0, 1, 1)), position=(0, 0, 1.0), size=(1.6, 1.6))
    thru = c3.render([bg, fg], cam)
    check(thru[24, 24, 2] > 0.7 and thru[24, 24, 0] < 0.3, "transparent texel shows the layer behind")

    near = c3.Layer(solid(16, 16, (1, 0, 0, 1)), position=(0, 0, 0), size=(1.2, 1.2))
    far = c3.Layer(solid(16, 16, (0, 1, 0, 1)), position=(0.8, 0, 2.5), size=(1.2, 1.2))
    sharp = c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=64, height=48,
                      focus=3.0, aperture=0.0)
    dof = c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=64, height=48,
                    focus=3.0, aperture=0.35)
    a = c3.render([near, far], sharp)
    b = c3.render([near, far], dof)
    check(float(np.mean(np.abs(a - b))) > 0.002, "depth of field changes the picture")


def test_presets_and_parallax():
    layer = c3.Layer(solid(16, 16, (1, 0.5, 0, 1)), position=(0, 0, 0), size=(2, 2))
    cam = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=35, width=64, height=36)
    orbit = c3.preset_camera("orbit", cam, t=0.25, radius=4)
    push = c3.preset_camera("push", cam, t=0.5)
    a = c3.render([layer], cam)
    b = c3.render([layer], orbit)
    c = c3.render([layer], push)
    check(float(np.mean(np.abs(a - b))) > 0.005, "orbit changes the view")
    check(float(np.mean(np.abs(a - c))) > 0.005, "push changes the view")

    pic = solid(24, 32, (0.3, 0.6, 0.9, 1))
    pic[:, 16:, :] = (0.9, 0.3, 0.2, 1)
    depth = np.zeros((24, 32), np.float32)
    depth[:, :16] = 0.2
    depth[:, 16:] = 0.8
    para = c3.parallax_layers(pic, depth, slices=4)
    check(len(para) >= 2, "parallax builds more than one layer")
    cam2 = c3.preset_camera("parallax", cam, t=0.4)
    img = c3.render(para, cam2)
    check(float(img[:, :, 3].sum()) > 5, "parallax render is not empty")

    pic2 = solid(48, 64, (0.2, 0.2, 0.9, 1))
    pic2[:, 32:, :] = (0.9, 0.2, 0.2, 1)
    depth2 = np.zeros((48, 64), np.float32)
    depth2[:, :32] = 0.15
    depth2[:, 32:] = 0.9
    para2 = c3.parallax_layers(pic2, depth2, slices=6)
    cam0 = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=35, width=160, height=90)
    cam1 = c3.preset_camera("parallax", cam0, t=0.25)
    a0 = c3.render(para2, cam0)
    a1 = c3.render(para2, cam1)

    def _cx(im, pred):
        ys, xs = np.where(pred)
        return float(xs.mean()) if len(xs) else float("nan")

    far0 = _cx(a0, (a0[:, :, 2] > 0.4) & (a0[:, :, 0] < 0.45))
    far1 = _cx(a1, (a1[:, :, 2] > 0.4) & (a1[:, :, 0] < 0.45))
    near0 = _cx(a0, (a0[:, :, 0] > 0.4) & (a0[:, :, 2] < 0.45))
    near1 = _cx(a1, (a1[:, :, 0] > 0.4) & (a1[:, :, 2] < 0.45))
    check(abs(near1 - near0) > abs(far1 - far0) + 0.2, "near parallax slice moves more than the far slice")


def test_aa_and_speed():
    layer = c3.Layer(solid(20, 20, (1, 1, 1, 1)), position=(0, 0, 0), size=(1.5, 1.5), rotation=(0, 0, 25))
    cam = c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=80, height=45)
    img = c3.render([layer], cam, aa=2)
    # Edge pixels should include partial alpha.
    edge = (img[:, :, 3] > 0.05) & (img[:, :, 3] < 0.95)
    check(np.any(edge), "antialias makes partial edge alpha")

    layers = []
    for i in range(6):
        layers.append(c3.Layer(solid(32, 32, (0.2 * i, 0.5, 0.8, 1)),
                               position=(0.15 * i - 0.4, 0, 0.2 * i), size=(1.4, 1.0)))
    cam = c3.Camera(position=(0, 0, -4), poi=(0, 0, 0), focal=35, width=960, height=540)
    lights = [c3.Light("ambient", intensity=0.3), c3.Light("point", position=(1, 1, -2), intensity=0.8)]
    c3.render(layers, cam, lights=lights, aa=1)
    ts = []
    for _ in range(4):
        t0 = time.perf_counter()
        c3.render(layers, cam, lights=lights, aa=1)
        ts.append((time.perf_counter() - t0) * 1000.0)
    ms = min(ts)
    print("6 layers 960x540 ms", round(ms, 1))
    check(ms < 120.0, "6 layers under 120 ms (got %.1f)" % ms)
    return ms


def test_bad_values():
    layer = c3.Layer(solid(8, 8, (1, 0, 0, 1)), position=(0, 0, 0), size=(0, -1))
    cam = c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=0, width=16, height=16)
    img = c3.render([layer], cam)
    check(np.isfinite(img).all(), "bad focal and size stay finite")
    nan_layer = c3.Layer(solid(8, 8, (1, 0, 0, 1)), position=(np.nan, 0, 0), size=(1, 1))
    img2 = c3.render([nan_layer], c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=16, height=16))
    check(np.isfinite(img2).all(), "NaN layer position stays finite")
    cross = c3.Layer(solid(8, 8, (1, 0, 0, 1)), position=(0, 0, -2.9), size=(4, 4), rotation=(0, 80, 0))
    img3 = c3.render([cross], c3.Camera(position=(0, 0, -3), poi=(0, 0, 0), focal=40, width=64, height=64))
    check(np.isfinite(img3).all() and float(img3[:, :, 3].max()) > 0.2, "plane crossing the near plane still draws the front part")


def main():
    tests = [
        test_empty_and_one_layer,
        test_input_and_determinism,
        test_focal_and_nodes,
        test_depth_and_intersect,
        test_lights_shadow_dof,
        test_presets_and_parallax,
        test_aa_and_speed,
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
