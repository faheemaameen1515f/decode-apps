import importlib.util, sys, time
import cv2, numpy as np
spec = importlib.util.spec_from_file_location("pack", sys.argv[1]); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def picture(w, h, s, pad):
    W, H = int(round(w * s)), int(round(h * s)); q = int(round(pad * s))
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); u, v = (x + .5) / W, (y + .5) / H
    im = np.dstack([u, v, .5 + .5 * np.sin(12 * u) * np.cos(9 * v), np.ones_like(u)]).astype(np.float32)
    im[(u - .5) ** 2 * 3 + (v - .5) ** 2 < .03] = (1, .85, .7, 1); im[:, :, 3] *= np.clip((u - .02) * 40, 0, 1); im[:, :, :3] *= im[:, :, 3:]
    im = cv2.copyMakeBorder(im, q, q, q, q, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    return im, {"s": s, "ox": -q / s, "oy": -q / s, "rect": (q, q, W, H), "fps": 25.0}

def params(e, ctx, **over):
    p = {**e["defaults"], **over}; x, y, w, h = ctx["rect"]
    for k in e.get("px", ()): p[k] = float(p[k]) * ctx["s"]
    for k, (a, b) in e.get("pts", {}).items():
        p[k] = [x + a * w, y + b * h] if p[k] is None else [(p[k][0] - ctx["ox"]) * ctx["s"], (p[k][1] - ctx["oy"]) * ctx["s"]]
    return p

bad = 0
def say(ok, text):
    global bad
    if not ok: bad += 1; print("  PROBLEM:", text)
for name, e in mod.EFFECTS.items():
    pad = 40 + (int(e["pad"](e["defaults"])) if "pad" in e else 0); out = {}
    print(name)
    for s in (1.0, .5, .25):
        im, c = picture(640, 360, s, pad); keep = im.copy(); c["t"] = .52
        o = e["fn"](im, params(e, c), c); out[s] = o
        say(np.array_equal(im, keep), "changes its input"); say(o.shape == im.shape and o.dtype == np.float32, "wrong shape or type")
        say(np.isfinite(o).all() and o.min() > -1e-3 and o[..., 3].max() < 1.001 and (o[..., :3] - o[..., 3:]).max() < 2e-3, "values outside premultiplied 0..1")
        say(np.array_equal(o, e["fn"](im, params(e, c), c)), "not the same on a second run")
    im, c = picture(640, 360, 1.0, pad); c["t"] = .52
    say(np.abs(out[1.0] - im).mean() > 1e-3, "does nothing with its defaults")
    if e.get("off") is not None: say(np.abs(e["fn"](im, params(e, c, **e["off"]), c) - im).max() < 2e-3, "not unchanged with the off values")
    else: say(False, "no off values")
    for s in (.5, .25):
        small = cv2.resize(out[1.0], out[s].shape[1::-1], interpolation=cv2.INTER_AREA); d = float(np.abs(small - out[s]).mean())
        say(d < (.05 if e.get("grainy") else .025), f"preview at {s} looks different from the full picture ({d:.3f})")
    for (w, h, lim) in ((960, 540, 80), (1920, 1080, 300)):
        im, c = picture(w, h, 1.0, 0); c["t"] = .52; p = params(e, c); ms = []
        for _ in range(4): t = time.perf_counter(); e["fn"](im, p, c); ms.append((time.perf_counter() - t) * 1000)
        print(f"  {w}x{h}: {min(ms):.0f} ms"); say(min(ms) < lim, "too slow")
print("ALL GOOD" if not bad else f"{bad} problems")
