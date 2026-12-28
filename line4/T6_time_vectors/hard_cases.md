# T6 hard cases (written before tests and code)

1. 29.97 drop-frame: 00:00:59;29 next is 00:01:00;02. Frames 00 and 01 are skipped at the start of most minutes.
2. Drop-frame does not skip at minutes 00, 10, 20, 30, 40, 50.
3. 29.97 non-drop counts every frame label.
4. 23.976, 24, 25, 30, 59.94, 60 all convert frame <-> timecode.
5. 24 h wrap: the frame after 23:59:59:xx is 00:00:00:00.
6. Feet+frames: 16 frames = 1 foot for 35mm 4-perf. 0+0 and 1+0.
7. Frame to sample at 48 kHz: frame n at 24 fps is sample n * 48000/24.
8. Tick conversion uses a stated tick rate, exact fractions.
9. Mixed-rate timeline: a 24 fps clip on a 30 fps timeline maps by time, not by frame number.
10. SRT: comma milliseconds, blank line between cues, last cue without extra blank still parses.
11. VTT: dot milliseconds, optional header WEBVTT.
12. ASS: Dialogue line, centisecond times.
13. SRT hour overflow and missing hours are edge cases.
14. 3000 rows, each with inputs and expected outputs.
15. Same input, same output. Fractions, not float drift.
