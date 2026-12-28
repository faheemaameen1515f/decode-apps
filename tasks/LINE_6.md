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

YOUR LINE: SOUND AND FEATURES THAT NO EDITOR HAS

CONTEXT: made for a creator who explains psychology on YouTube: one speaker, Hindi / Urdu / English mix written in Roman letters, clean room, phone or lavalier microphone. Everything offline, no language model, no training data but what you make.
Shared input: words = [{"w","a","b","line","conf"}], lines = [{"i","text","a","b","section"}], audio = mono float32 16 or 48 kHz, frames as an iterator. Every proposal has a "why" and a score, every number is a parameter with a limit,
and it is better to propose nothing than something wrong: report precision and recall on hard made-up data.

PACKS, IN THIS ORDER
Y1_voice_repair    Mouth clicks, plosives, sibilance, hum with harmonics, clipped peaks, room echo, broadband noise with a print taken from pauses; never hollow or watery: measure speech damage on clean voice and leave clean voice alone.
Y2_sync            Align 2-6 recordings of the same moment by sound (different devices, levels, noise, drift of up to 200 ppm, gaps, recorder started later): offset to 1 ms, drift curve, confidence, "does not belong together".
Y3_music_bed       Fits music to a given length by finding joins that cannot be heard, ends on a real ending, ducks under speech with natural times, lifts at section changes, avoids voices in the music fighting the speaker.
Y4_mistake_finder  In raw recordings of a script read in many tries: false starts, repeated beginnings, restarts in the middle, coughs, "again" words, breaths, lip smacks, off-topic remarks, from words + audio; result = spans with class and confidence.
                   A real sentence said twice on purpose must survive.
Y5_pace_doctor     Rhythm of the finished cut: pauses by kind (breath, thought, effect), too tight, too loose, monotony of speed / pitch / loudness by section, a proposal list that shortens or lengthens pauses without ever touching a word.
Y6_attention_map   Minute by minute map of the finished video from sound, words, cuts, picture change: open questions raised and answered, promises made in the hook and whether they are kept, long stretches without news, repeated ideas; one page of JSON for a chart.
Y7_broll_library   Index of a folder of clips and pictures: colour, brightness, motion, camera move, faces yes / no by simple means, shot size, duplicates, words of file and folder names in three languages; search by text, by similar picture, "matches this shot"; incremental,
                   20 000 files, small database file (sqlite3 from the standard library allowed).
Y8_caption_motion  40 calm to strong caption animations as pure data (per word / letter / line: position, scale, rotation, opacity, blur, colour, box) with renderer for preview, timed on given word times, readable at phone size, safe areas of Shorts / Reels / TikTok.
Y9_thumbnail_lab   From frames + face boxes: best frames, cut-out and layout proposals with text places, contrast and small-size readability check, 12 layouts, warns where the YouTube time label covers something.
Y10_version_compare  Compares two finished cuts or two project files: what was added, removed, moved, changed (words, times, colour, loudness), matched by sound and picture, as a short list in human words.
Y11_publish_pack   Chapters, description skeleton, search words and pinned-comment question taken only from words really said, subtitle files in Roman and as time-shifted versions for every Short, a checklist of what is missing before upload.

AFTER THAT, if budget is left: write 100 hostile inputs for each pack that nobody would expect (empty, one pixel, one word, huge, negative, NaN, wrong order, Hindi and emoji
text, 3 hours long), run them, repair what breaks.

WHEN ALL PACKS ARE DONE: go back to the pack whose NOTES.md lists the most serious weakness and improve it, then the next one, until the budget ends.
Start now with the first pack. Do not answer with a plan or a question: begin.
