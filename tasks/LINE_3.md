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

YOUR LINE: SCREEN PARTS B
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
V1  export_window       Full-window export page: source with in/out bar and preview, file name, folder, presets (search, favourites, own), format, video (size, fps, field, aspect, quality CRF / VBR 1 and 2 pass with a
    file size estimate), audio, captions (none, burn in, file), loudness, range, queue button; settings that contradict each other are corrected with a visible note. YouTube, Shorts, Reels, TikTok presets.
V2  captions_panel      List of captions with times, text edit in place, split at the cursor, merge, search and replace, speaker, line breaking by length and speed with warnings, multi select, nudge, styles panel (font, size, colour,
    outline, shadow, box, position grid, highlight of the spoken word, word animation), 3000 captions smooth, undo as events.
V3  text_panels         Character, Paragraph, Align, Glyphs panels as in a compositor: scrubbable numbers, font list with own search, preview and favourites (3000 fonts), mixed values shown for mixed selection, distribute with spacing.
V4  shortcuts_editor    Coloured keyboard, list of commands by group and by search, several keys per command, conflicts shown and solved, per-panel keys, sets (own, "like Premiere", "like After Effects"), import / export JSON, printable sheet.
V5  effects_browser     Tree with folders, search (typing mistakes allowed), favourites, own folders, presets with animated thumbnails (frames given), badges, drag out as event, double click applies, keyboard only use.
V6  markers_history_info   Markers panel (colour, duration, comment, chapter, filter), History panel (jump, branch warning), Info panel, Progress panel for running jobs with cancel, message area that never covers the work.
V7  preferences         Settings window built from a schema (JSON): pages, search with highlight, checkbox, number, folder, colour, key; restore defaults per page, changed values marked, restart hints.
V8  start_and_palette   Start screen (recent projects with thumbnails, new, templates, recover after a crash), command search on Ctrl+K with fuzzy ranking and recent commands, guided tours (spotlight on a control, steps, leave any time), tooltips
    with small animation after a delay.
V9  template_controls   Properties panel for motion templates: groups, text, number, slider, colour, checkbox, media slot, dropdown, all with keyframe button; editor where a designer picks and orders the controls.
V10 review_page         One page to check an automatic edit: list of doubtful places with reason, video area given by the program, the possible takes side by side, one key per decision (1-9, Enter, Space = play, Z = undo), progress, never the mouse.

AFTER THAT, if budget is left: write 100 hostile inputs for each pack that nobody would expect (empty, one pixel, one word, huge, negative, NaN, wrong order, Hindi and emoji
text, 3 hours long), run them, repair what breaks.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.
