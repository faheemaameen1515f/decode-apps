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

YOUR LINE: WHAT A COMPOSITOR STILL NEEDS
Branch line-9, folder line9/ (README.md). Push after every pack.

Python 3.13 + numpy + opencv-python. Pictures: float32 (h, w, 4) premultiplied RGBA 0..1. Everything is a pure function of its input and of time.

PACKS, IN THIS ORDER
Z1_text_layout     Kinetic typography engine on given glyph outlines (dict: glyph -> bezier paths, advance, kerning): paragraph layout, text on a path, per character / word / line transforms with range selectors (all shapes, random order,
                   wiggly), text that fits any box, highlight behind words, underline and marker strokes that draw themselves, number counters; 60 designed presets as data for psychology videos (calm, clean) with preview pictures.
Z2_layer_styles    Drop shadow, inner shadow, outer and inner glow, bevel and emboss, satin, colour / gradient / pattern overlay, stroke, in the fixed order of layer styles, with knock-out and global light; each also for soft alpha.
Z3_shape_ops       Shape layer operators on bezier paths in the order they stand: merge, offset, pucker and bloat, repeater with transform and composite order, round corners, trim (simultaneous / individually), twist, wiggle paths, wiggle transform, zig zag; exact under animation.
Z4_audio_react     Beat, bar, loudness, band energy and speech rhythm from audio to keyframes (smooth, no jitter, few keys), spectrum / waveform / circle / dots visuals driven by REAL samples given for the time.
Z5_time_tools      Time remap with speed graph, freeze, echo with all operators, posterize time, frame blending, pixel motion blur from flow, time displacement by a map; one interface frame_at(t) -> picture, with a small cache.
Z6_presets_look    40 colour looks as 33-point LUTs made from maths (film-like, clean, moody, warm interview, phone footage repair), skin tone safe, each with strength; before / after sheet; automatic white balance and exposure proposal from faces.
Z7_transitions     60 transitions between picture A and B with progress 0..1: dissolves (additive, film, dip), wipes, slides, pushes, zooms, whip pans with real blur, light, glitch, paper, ink, shape masks, 3D page and cube; own easing, optional sound cue name.
Z8_scene_templates 40 complete animated scenes as pure data (layers, keys, exposed fields) + renderer: title, chapter card, quote, list that builds up, comparison of two columns, myth / truth, study result with source, timeline, big number, question to the viewer,
                   phone screen mock-up with messages, end screen; 16:9 and 9:16, any text length in Roman Hindi / Urdu / English.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.
