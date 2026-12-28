# export_window

Full-window export page for the editor. The host owns the data. The page draws a preview, corrects settings that fight each other, and asks to queue a job.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.export_window(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) {
    // ev = { type, args, before, after }
    // write ev.after into the project, then c.set(newState)
  });
  c.on("queue", function (job) { /* job.id, estimateBytes, settings */ });
</script>
```

Open `demo.html` by double click. It uses made-up interview footage data.

`c.get()` returns the last `set` state, not the corrected view. `c.corrected()` returns the view with notes. `c.estimateBytes()` is the size guess for the current state. `c.command(name, args)` and `c.commands()` cover every action. `c.destroy()` removes the page.

The page never writes the project. A drag of In, Out, or the playhead paints a preview. Mouse up emits `{type, args, before, after}`. Escape cancels the drag.

## Settings

Formats: H.264, HEVC, ProRes, DNxHD, GIF, PNG sequence.

Video: size, fps, field, aspect, CRF or VBR 1 / 2 pass.

Audio, captions (none / burn in / sidecar), loudness, range (entire / in-out / work area).

Built-in presets: Match Source, YouTube 1080p, YouTube 4K, Shorts, Reels, TikTok, GIF, ProRes. Search, favourites, own presets.

## Corrections

Shown in a yellow note list:

- odd size on H.264 / HEVC made even
- size clamped to 16–8192
- bad fps replaced
- Shorts / Reels / TikTok forced to 1080×1920
- source aspect vs export frame (bars)
- GIF / PNG: audio, loudness off; GIF fps capped at 50
- captions cleared when the source has none
- loudness off when audio is off
- interlaced field on a progressive format
- missing VBR bitrate filled from size and fps
- In / Out swapped or clamped
- file name cleaned (`\ / : * ? " < > |`)
- empty location
- missing work area falls back to entire source

## Size estimate

VBR: `(video Mbps + audio kbps) * duration * 1.01`.

CRF: bits per pixel from codec and CRF (`0.07 * 2^((23-crf)/6)` for H.264), times width × height × fps × duration, plus audio, plus 1% mux.

This is a planning number, not an encoder result.

## Example

`example_input.json` is a landscape interview sent to the Shorts preset with an illegal colon in the file name and upper field order.

`example_output.json` is the corrected state: 1080×1920, progressive, cleaned name, four notes, estimate 243.3 MB, duration 164 s.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

Playhead `set` (preview + bar only), 40 frames:

- median 0.30 ms
- p95 1.10 ms
- max 1.10 ms

Full rebuild `set` (file name change), 20 frames:

- median 3.90 ms
- max 4.70 ms

`correctState` × 2000 in Node: 96–169 ms.

`node test.js`: 77 passed, 0 failed.
Review repairs: document drag listeners bind only while a drag is live, so two export pages do not share a drag. Play and the empty-folder note now force a full redraw.

## WHAT DOES NOT WORK

- The preview is a drawn stand-in. The host does not pass frames, so the picture is not the real source.
- Play only flips `playing`. The host must advance `playhead`.
- Browse Location only emits `browseFolder`. There is no folder dialog.
- Timecode is non-drop. 29.97 is shown as 30 frames per second.
- Size estimate will not match a real H.264 / HEVC file.
- Own preset ids use the preset count, so two saves with the same name after a delete can collide if the host does not keep the list.
- Queue is blocked while Location is empty. The empty-location note appears only after a queue attempt.
- Search is substring match, not fuzzy.
- No audio waveform on the in/out bar.
- Keyboard Space / I / O are ignored while a text field is focused, which is intended, but there is no separate shortcut map editor here.
