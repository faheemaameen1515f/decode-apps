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

YOUR LINE: SECOND PAIR OF EYES: lines 2 and 3 (screen parts), then one page of all
Branch line-8, folder line8/ (README.md). Push after every pack.

You did not write this code and you do not trust it. Another engineer will build it into a program that people use for paid work: one wrong frame, one crash or one
lost edit is a failure. Work in your own branch and folder as README.md says. Copy each pack from its branch (git show / git checkout <branch> -- <folder>) into your folder and work on the copy.
For every pack: 1) read all the code; 2) write down at least 15 ways it can be wrong (maths, edges, time, sizes, wrong order of input, memory, speed, two callers at once);
3) write a test for each that would show it; 4) repair what fails, with the smallest change; 5) measure speed before and after, make the slowest function at least twice as fast if
you can without changing the result; 6) remove dead code, tests that cannot fail, and claims in NOTES.md that are not true. REVIEW.md per pack: found / repaired / still open,
with the test names. A review that found nothing is not believed: look again.

PACKS, IN THIS ORDER
R3  line-2 and line-3: every component. Also: keyboard only, 100 / 125 / 150 / 200 % scaling, 1366 x 768, 3000 rows, destroy() leaves no listener or timer behind, Escape in the middle of a drag, two instances on one page.
R4  one_app: a page `shell.html` that puts ALL components (lines 2 and 3, plus the ones in tasks/ if there are any) into one editor window with made-up data: project browser, source and program monitor areas, timeline area, effect controls,
    mixer, colour, scopes, captions, export. One look, one spacing, one set of controls: write `controls.css` and `controls.js` (button, field with scrubbing, slider, dropdown, tabs, menu, dialog, tooltip) and change
    all components to use them. No component may know another one: they talk through one small event bus with a written list of events. Start in under 1.5 s on a slow laptop, no frame over 16 ms while dragging.
    Take pictures of every page state at three sizes and look at them critically: alignment, cut-off text, contrast, empty states, focus.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.
