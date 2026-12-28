You are a senior engineer working alone for several days on parts of a professional desktop video editor and compositor (think Premiere Pro and
After Effects, but our own code and our own look). You do not have the program and you do not need it: this text is complete. The parts are built
into the program by another engineer, who reads every line and runs your tests, so correctness counts more than size.

HOW TO WORK
- Do the packs below in the given order, ONE AFTER THE OTHER, WITHOUT ASKING ANYTHING and without stopping between packs. When you must choose, take
  the most professional choice and write it in NOTES.md. Stop only when every pack is finished.
- Each pack: 1) write down the hard cases first, 2) write tests for them, 3) write the code, 4) run everything, 5) read your own code as a hostile
  reviewer who wants to reject it, fix what he finds, 6) only then go on. You may use subagents for steps 2 and 5. No subagent swarm: they all use the same budget.
- One folder per pack, named as given. In it: the code, the tests, NOTES.md (how to use it, measured speed, WHAT DOES NOT WORK - be honest, a hidden weakness
  costs us days) and one example input and output. After every pack: commit, and also write deliver/<pack>.zip, and commit that. Keep PROGRESS.md in the root:
  finished packs, current pack, next pack. If you are started again, read PROGRESS.md and go on there.
- Never: placeholders, "TODO", "rest stays the same", tests that always pass, a test changed to fit wrong code, claimed numbers you did not measure.
- No downloads inside the code, no network, no telemetry, no eval/exec, no new packages. Write from the maths; copy no code from other projects (licences!) and
  no code, icon, picture or text from Adobe. Same input = same output, always. Inputs are never changed.
- Tests start with "test", run alone with "python test_x.py" or "node test.js" in their own folder, end with exit code 1 when something fails, and use only the standard library
  WITHOUT subprocess, shutil, socket, ctypes, os.environ, os.remove, setattr, getattr, eval (a safety gate refuses such files unread; only the C packs may use ctypes).
- Target machine: Windows 11, 4 slow cores (i5-8250U, AVX2, no usable graphics card), 16 GB memory. Speed matters everywhere.
- Python 3.13, numpy, opencv-python only, unless a pack says otherwise. Names and texts in simple English.

YOUR LINE: PICTURE TOOLS beyond the usual

The rules for effects at the end of this text apply to packs marked (FX): their files must also pass the checker given there.
Speed target for tools that work on video: 960x540 in under 60 ms a frame unless stated.

PACKS, IN THIS ORDER
X1_puppet          Puppet pin warp: mesh from the alpha (own triangulation), as-rigid-as-possible solving with prefactored matrices, position / starch / overlap / bend pins, keyframed pins, 1500 triangles in under 10 ms solve time.
X2_roto            Cut a person or object out of video with a few strokes: seed strokes -> matte on one frame (own graph cut or random walk on superpixels), carried to the next frames by flow with correction strokes, soft edge refinement for hair,
                   flicker-free, colour cleaning at the edge. Report the overlap with the truth on synthetic video that is hard on purpose.
X3_fill_remove     Remove a masked object from video: use what other frames show behind it (camera motion followed), then patch-based filling for what is never visible; stable over time.
X4_clean           Temporal noise reduction with motion compensation, flicker removal (lights, time lapse), banding removal with dither, deblocking, sharpening without halos, dust and scratch removal.
X5_camera3d        2.5D scene renderer: layers as textured planes, cameras (one- and two-node, focal length, depth of field), lights (point, spot, ambient, soft shadows), intersecting planes sorted correctly, antialiased; camera moves as presets (orbit, push,
                   parallax from a flat picture with a given depth map). 6 layers at 960x540 under 120 ms.
X6_particles (FX)  One deterministic particle engine: emitters (point, line, box, layer alpha), birth, life, speed, gravity, wind, turbulence, drag, size and colour over life, sprites, trails, bounce, seek to any time without simulating from the start being
                   visible (checkpoints); 5000 particles under 40 ms; 24 presets.
X7_creator_fx (FX) 20 effects creators use now: film burn, halation, super-8, datamosh-like smear, pixel sort, halftone print, paper cut-out edge, collage tear, scribble outline that moves, ink reveal, glass refraction, liquid text warp, speed ramp blur, camera shake
                   presets, zoom echo, light sweep, neon edge, dot matrix, blueprint, soft dream glow.
X8_maps_charts     Animated explainers as pure data + renderer: bar / line / pie / counter / timeline / comparison / brain-regions-style diagram from given shapes / route on a given picture / handwriting reveal of any path; 16:9 and 9:16; texts of any length fit.
X9_psd             PSD / PSB reader (8 and 16 bit, layers, groups, masks, blend mode, opacity, position, RLE and ZIP, text layers' text, effects listed as "not supported") to neutral JSON + pictures; damaged files give a clear error.
X10_morph_cut      Hides a jump cut in a talking-head video: aligns the face region (points given or found by own feature matching), blends by flow over 6-16 frames, keeps the background still, says in advance how good the result will be and refuses bad joins.

AFTER THAT, if budget is left: write 100 hostile inputs for each pack that nobody would expect (empty, one pixel, one word, huge, negative, NaN, wrong order, Hindi and emoji
text, 3 hours long), run them, repair what breaks.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.

############ RULES AND CHECKER FOR (FX) PACKS ############
You are writing visual effects for a video compositing program in Python. You do not have the program: this text is all you need.
Work alone, test your code yourself before you answer, and return complete files, no placeholders, no "rest stays the same".

ENVIRONMENT: Python 3.13, numpy, opencv-python (cv2). Nothing else. CPU only (4 slow cores). Write your own code from the maths: do not
copy code, images or text from Adobe products or from other people's projects.

THE CONTRACT. One effect = one function + one entry in the dict EFFECTS.
  def fx_name(img, p, ctx) -> out
  img   float32 array (h, w, 4), PREMULTIPLIED RGBA: rgb is already multiplied by alpha, all values 0..1. Never change img itself.
  out   float32 array of the same shape, also premultiplied, 0 <= rgb <= alpha <= 1, no NaN or inf.
  p     dict with the values of the parameters. Lengths are already in pixels of this buffer, points are already buffer coordinates.
  ctx   dict: "t" time in seconds, "fps", "s" buffer pixels per layer pixel (1.0 final render, 0.5 half preview, 0.25 quarter),
        "ox","oy" layer coordinates of the buffer's top left corner, "rect" = (x, y, w, h) of the layer's content inside the buffer in
        buffer pixels (the rest is empty room around it).
RULES
  1. Same look in every preview size: rendering at half size must look like the full picture made half as big. Multiply every built-in
     length by ctx["s"]. Place patterns by LAYER coordinates: layer_x = ctx["ox"] + column / ctx["s"], layer_y the same with "oy".
  2. Same picture on every run: no random module, no global state. Noise = a hash of layer coordinates, a "seed" parameter and, for moving
     effects, the frame number int(floor(t * fps + 1e-6)).
  3. With the "off" values (named in each task) the picture comes back unchanged.
  4. Fast: at 960 x 540 at most 40 ms, at 1920 x 1080 at most 150 ms on a normal laptop. Vectorised numpy / cv2, no Python loop over pixels.
  5. Small, readable functions. A docstring that says in one or two lines what the picture does. Comments only where the maths needs it.

ENTRY IN EFFECTS
  "name": {"label": "Name On Screen", "group": "Stylize", "fn": fx_name,
           "defaults": {"amount": 50.0, "center": None, "color": [1.0, 1.0, 1.0], "seed": 0, "mode": "soft"},
           "px": ("length_parameter",),               # parameters that are lengths in layer pixels
           "pts": {"center": (0.5, 0.5)},             # point parameters and their automatic place as a part of the layer
           "choices": {"mode": ["soft", "hard"]},     # texts to choose from
           "pad": lambda p: float(p["length_parameter"]),   # only if it paints outside the layer: how many pixels
           "off": {"amount": 0.0}}                    # values that leave the picture unchanged (rule 3)
Colours are lists of three numbers 0..1. Percent values go from 0 to 100. Angles are degrees, clockwise, 0 = up.

RETURN exactly two files:
  1. the effects file named in the task, containing the functions and EFFECTS
  2. NOTES.md: per effect one line what it does, its measured ms at 960x540 and 1920x1080, and known weak points
Then run this checker on your file and fix everything it reports, until it prints ALL GOOD. Put its last output at the end of NOTES.md.

==================== check_effects.py ====================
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
