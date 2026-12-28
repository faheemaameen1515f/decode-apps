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

YOUR LINE: SCREEN PARTS A
=== WHAT THE PROGRAM IS ===
Two programs that share one look: a video editor that works like Premiere Pro, and a compositor that works like After Effects. The screen is HTML in
an embedded Chromium inside a desktop window (1366x768 to 1920x1080, 100-200 % scaling, weak laptop: 4 slow cores, integrated graphics, no 3D
canvas). A professional who uses Premiere / After Effects daily must find his way without learning anything: same places, same mouse behaviour,
same modifier keys, same names of standard controls. But: own drawing, own icons (simple SVG paths you draw), no Adobe icons, logos, pictures or text.

=== CONTRACT FOR U PACKS ===
One folder per component: component.js, component.css, demo.html (opens by double click, with realistic made-up data), test.js (runs with
"node test.js", no packages), NOTES.md. Plain JavaScript, no framework, no build step, no download, no CDN, no eval.
  const c = DCUI.timeline(hostElement, options);  c.set(state);  c.get();  c.on("change", fn);  c.command(name, args);  c.destroy();
- The component never changes data by itself for good: while the mouse moves it draws a preview; on release it emits
  {type, args, before, after} and waits for set(newState). Escape during a drag cancels.
- State in, picture out: the same state always gives the same picture. No global names besides DCUI. No layout reading inside draw loops.
- Canvas 2D where there are more than about 200 moving things, DOM elsewhere. Sharp at every devicePixelRatio. A gesture frame under 8 ms on a slow laptop,
  measured in demo.html and written in NOTES.md. Works with 3000 clips / 200 layers with 40 keys each.
- Every action also by keyboard, and as c.command(...), with a list c.commands() of {name, label, keys, args}. Visible focus. Tooltips with the key.
- Colours, sizes and font only from these CSS variables (put them in demo.css with these values):
  --gap #000 (between panels) --panel #1d1d1d --field #0e0e0e --line #303030 --hover #303030 --on #4b4b4b --t1 #d0d0d0 (active text) --t2 #b0b0b0
  (text, icons) --t3 #6a6a6a (disabled) --blue #4096f3 (values, timecode, playhead, focus) --tool #066ce7 (chosen tool) --patch #005cc8 (track on)
  --cta #1473e6 --ok #5cbf74 --warn #e0a03a --bad #ff6b6b --clip #004b67 --clip-edge #195d76 --clip-sel #005576 --wave #5fc2fe --adj #751187
  --render #f0f000 --range #5c5c5c --bar-thumb #4b4b4b --fs 12px --h-ctl 24px --h-tab 24px --h-row 32px --r 4px; font "Source Sans 3", "Segoe UI".
- Text is English in a table at the top of the file, so that it can be translated.

PACKS, IN THIS ORDER
U6  color_panel         Wheels with luminance, curves (RGB, R, G, B and hue-vs-hue / sat / luma, luma-vs-sat, sat-vs-sat) with eyedropper points, sliders with coloured tracks, HSL
    secondary with range handles, before/after wipe control, look browser with thumbnails given as images.
U7  audio_mixer         Track mixer and clip mixer: faders with dB scale, pan, meters with peak hold and clip lights at 60 fps, automation modes (off, read, latch, touch, write),
    sends, effect slots, master; keyframe recording as events.
U8  project_browser     Bins, list with metadata columns, icon view with hover scrub (frames given), sort, search with filters, labels, in/out on thumbnails, drag out as event,
    usage count, rename, missing media state, 5000 items smooth.
U9  monitor_overlay     Over a picture: transform box with rotation and anchor, crop, mask paths (rect, ellipse, pen with bezier), motion path with keys, guides, rulers, grid, safe areas for
    16:9 and for Shorts / Reels / TikTok, snapping lines, zoom and pan, trim monitor with two pictures, JKL shuttle state.
U10 own_icons           About 220 own icons, 20x20 grid, one colour, as one icons.js {name: path}, for everything named in this file; contact sheet at 100, 125, 150, 200 %.
W1  scopes              Waveform (luma, RGB), parade, vectorscope with skin line, histogram, from a given small RGB array; drawn in a Web Worker-free way under 12 ms at 480x270 input; scale 0-100, brightness,
    layout of 1-4 scopes, clipping warnings, reads the value under the mouse.
W2  audio_editors       Parametric EQ with draggable points and spectrum behind it, compressor with curve and gain reduction meter, limiter, gate, reverb, de-esser: one common look, numbers editable, bypass, presets.
W3  multicam_viewer     Up to 9 cameras as pictures given by the program, switch with 1-9 while playing, yellow/red frames, record a list of cuts as events, change a cut afterwards, audio follows video or not.

AFTER THAT, if budget is left: write 100 hostile inputs for each pack that nobody would expect (empty, one pixel, one word, huge, negative, NaN, wrong order, Hindi and emoji
text, 3 hours long), run them, repair what breaks.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.
