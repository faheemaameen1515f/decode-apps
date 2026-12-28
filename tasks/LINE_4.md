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

YOUR LINE: TEST MACHINES (independent judges for our program)

CONTRACT: these packs are used to find mistakes in our program. They must be simple, slow and obviously right, not clever. Write them from public
documentation of how such programs behave; where documentation is silent write "UNDEFINED" and leave the case out of the comparison. Use exact fractions for time.

PACKS, IN THIS ORDER
T1_edit_oracle   A tiny reference model of an editor's timeline in pure Python: tracks V1..V8, A1..A8, clips {id, track, start, in, out, speed, link, media_length, enabled}, transitions, markers, locks, sync locks,
                 targets, linked selection. Every gesture as one function (state, args) -> new state: insert, overwrite, three- and four-point edits, move with overwrite / insert / rearrange, copy, trim, ripple trim, roll, slip, slide,
                 rate stretch, razor one / all tracks, lift, extract, ripple delete, close gap, nudge, link / unlink, nest, replace, paste, paste insert. Plus a checker for rules that must always hold (no overlap, no negative time, linked
                 parts in sync unless changed, media never read beyond its end), a generator of random command lists with a seed, a shrinker that makes a failing list short, and 600 fixed cases as JSON {before, command, after, why}.
T2_layer_oracle  The same for a compositor: transform matrices with anchor and parents (chains of 20, scale 0, negative scale), keyframe interpolation (linear, bezier with influence and speed, hold, auto and continuous bezier, spatial bezier with
                 arc length, roving), time stretch, time remap, nested comps with collapse, layer order, track mattes, adjustment layers, motion blur sample times. 500 fixed cases with numbers to 1e-9.
T3_media_zoo     A Python script that makes about 150 difficult test media files with a local ffmpeg (path given): variable frame rate, 23.976 / 29.97 / 59.94, rotated phone video, odd sizes, no sound, sound later than picture, sound longer, 5.1, mono,
                 44.1 kHz, 10-bit, HLG, alpha, only one frame, cut-off file, wrong header, long GOP, open GOP, B-frames, edit lists, negative first time, spaces / Hindi / emoji in names, zero bytes. Each picture carries its frame number as a readable
                 bar code and each second a beep, with a reader for both, so that sync and exact seek can be measured. expected.json per file.
T4_picture_oracle  Reference pictures (float, slow, exact maths) for 38 blend modes, premultiplied edges, transforms with area-exact sampling, gaussian blur, 3D LUT, sRGB / linear, YUV matrices; a comparer that says WHERE and WHY
                 two pictures differ (shift, colour matrix, range, gamma, edge halo, half pixel), tested on pictures damaged on purpose.
T5_expression_cases  800 cases for layer expressions as creators use them (wiggle with seed, loopIn / loopOut all kinds, valueAtTime, linear, ease, easeIn, easeOut, clamp, random with seedRandom, toComp / fromComp, sourceRectAtTime, posterizeTime, key, nearestKey,
                 text per character, arrays, units): expression, scene as JSON, expected value or expected class of error, source link, certainty. Where the exact random numbers are private to a vendor test only the properties (range, smoothness, repeatable).
T6_time_vectors  Timecode and rounding vectors: drop frame and non-drop at all rates, 24 h wrap, feet + frames, frame <-> sample <-> tick conversions, mixed-rate timelines, SRT / VTT / ASS edge cases, 3000 rows, with the reference functions.
T7_ui_monkey     One JavaScript file for an embedded Chromium: finds every visible control by itself, presses, drags, types, uses keys at random with a seed, watches for errors, for controls that do nothing, for overlapping or cut-off
                 text, for lost focus, for frames over 50 ms; report as JSON with a replay list; never leaves the page; a list of forbidden controls can be given. Demo page with 25 planted mistakes: it must find at least 22.

AFTER THAT, if budget is left: write 100 hostile inputs for each pack that nobody would expect (empty, one pixel, one word, huge, negative, NaN, wrong order, Hindi and emoji
text, 3 hours long), run them, repair what breaks.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.
