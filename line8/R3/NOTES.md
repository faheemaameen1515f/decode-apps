# R3 review of line-2 and line-3

## What it does

Second pair of eyes on every screen component from line-2 and line-3. Each pack was copied into `line8/`, read, tested, and repaired with the smallest change that made a failing test pass.

Each pack folder has `REVIEW.md` with found / repaired / still open and the test names.

## How to run

In each pack folder:

```
node test.js
```

Line-2 packs also have:

```
node hostile.js
```

Then in this folder:

```
node test.js
```

## Measured speed

Machine: this Windows VM, Node 22.24.0, not the i5-8250U.

Last full run, all passed:

| Pack | Checks |
| --- | --- |
| U6_color_panel | 101 |
| U7_audio_mixer | 74 |
| U8_project_browser | 78 |
| U9_monitor_overlay | 64 |
| U10_own_icons | 6343 |
| W1_scopes | 36 |
| W2_audio_editors | 42 |
| W3_multicam_viewer | 31 |
| export_window | 77 |
| captions_panel | 57 |
| text_panels | 34 |
| shortcuts_editor | 30 |
| effects_browser | 20 |
| markers_history_info | 22 |
| preferences | 17 |
| start_and_palette | 19 |
| template_controls | 32 |
| review_page | 24 |
| R3 | 207 |

Hostile inputs: 100 per line-2 pack, 0 failed.

W1 analyse 480×270, 10 runs after warm-up: 4, 4, 7, 4, 4, 3, 3, 3, 3, 3 ms. Not twice as fast as the source 3–5 ms run.

Captions `set` of 3000: 24 ms, 14 visible rows.
Markers `set` of 3000: 17 ms, 14 visible rows.
Text fonts `set` of 3000: 3 ms, 11 visible rows.
Export `correctState` x2000: 94 ms.

## WHAT DOES NOT WORK

- Tests use stub DOMs. They do not open Edge or check pixels, contrast, or 1366×768 layout.
- Canvas packs size from `devicePixelRatio` in code. This review did not photograph 100 / 125 / 150 / 200 % pages.
- Many actions still have no key and no tooltip with the key. Each pack NOTES lists its own gaps.
- W1 hover IRE still comes from the plot height, not from a lit trace.
- W2 knobs still rebuild on every draw. The EQ canvas stays 480×220.
- Export timecode is still non-drop. The size estimate is still a planning number.
- Markers history jump still only warns. It does not cut the branch.
- Start tour still uses a given rectangle. It does not find a live control.
- Speed was not doubled. The repairs were correctness repairs. W1 analyse stayed about 3–7 ms.
