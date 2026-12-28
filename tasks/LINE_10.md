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

YOUR LINE: WHAT AN EDITOR STILL NEEDS
Branch line-10, folder line10/ (README.md). Push after every pack.

Python 3.13 + standard library + numpy + opencv-python; ffmpeg may be called only in tests and only by a path given as an argument. Time is always an exact fraction.

PACKS, IN THIS ORDER
E1_project_store   Crash-safe project file: append-only journal + snapshots, opens after a cut-off write at ANY byte (test every byte), versions with names, autosave, two windows on one file, migration steps, compare and merge two versions, no lost edit in 10 000 random kills.
E2_undo_engine     Undo / redo with branches, grouped gestures, memory limit, names for the History panel, equality check after every undo; 100 000 random commands on a timeline of 3000 clips in little memory.
E3_media_library   Watches a folder (polling, given listings), fingerprints that survive renames and moves, relink proposals with reasons, duplicates, missing media, proxies: which are needed, in which order, which may be deleted; sqlite3.
E4_export_planner  From a timeline to the shortest work: which parts can be copied without re-encoding, which are cached, in which order and pieces to render with 4 slow cores, resume after a crash, honest time estimate that learns; pure planning, no encoding.
E5_playback_planner  Which frames to decode, keep and drop so that playback stays in sync with sound on a slow computer: scrub, JKL, loops, reverse, cuts every 10 frames; simulator with slow disk and slow decoder; quality steps that change without flicker.
E6_auto_multicam   From 2-4 synchronised cameras and who is speaking: a proposed list of cuts with rules (no cut inside a word, minimum length, reaction shots), every cut with a reason.
E7_caption_engine  Words with times -> captions: line breaking by sense, reading speed, no orphan words, karaoke timing, position away from faces (boxes given), styles, SRT / VTT / ASS / burn-in data; edits keep the timing of the rest.
E8_macro_language  A small safe command language ("remove all pauses over 0.6 s", "zoom in 6 % on every question", Roman Hinglish too: "har sawal par thoda zoom karo") -> list of commands from a given table; asks back when unclear, never guesses a destructive one; 1500 test sentences.
E9_quality_gate    Before upload: black or frozen frames, clipped or too quiet sound, loudness, lip sync, captions, safe areas, typing mistakes against the script, wrong frame rate or colour tags; reads the finished file through given frames and samples; one short list, worst first.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.
