# shortcuts_editor

Keyboard shortcut editor with a coloured keyboard, command list, conflicts, sets, JSON import/export, and a printable sheet.

## Use

```html
<link rel="stylesheet" href="component.css">
<script src="component.js"></script>
<script>
  var c = DCUI.shortcuts_editor(document.getElementById("host"));
  c.set(state);
  c.on("change", function (ev) {
    // exportJson / printSheet / importError are notices
    // other events: store ev.after, then c.set(newState)
  });
</script>
```

Open `demo.html` by double click.

Sets: Like Premiere, Like After Effects, Own. `saveOwn` copies the current bindings into Own.

Add Key starts listening. The next real key is assigned. Escape cancels. Modifier-only presses are ignored.

Conflicts are keys used by two commands in the same panel. Solve keeps the selected command and clears the key from the others.

Import JSON must contain `bindings`. Bad JSON emits `importError`.

## Example

`example_input.json` uses the Premiere-like set with Export selected.

`example_output.json` lists the Ctrl+M conflict between Export and Export Window, plus the sheet and JSON.

## Measured speed

Machine: this Windows VM, Edge headless, `demo.html`.

- redraw `set`, 30 times: median 0.70 ms, max 2.60 ms

Node mock 40 redraws: 41 ms.

`node test.js`: 30 passed, 0 failed.
Review repairs: Clear the other command removes the key from the others and does not add it to the kept command. A modified conflict such as Ctrl+M also marks the M cap.

## WHAT DOES NOT WORK

- The coloured keyboard still paints one cap per bare letter. Ctrl+C and C share that cap. The tooltip lists every command on the letter, a shared key gets a warning bar, and the selected command wins the colour when it uses that letter.
- The built-in Premiere-like set ships with a Ctrl+M conflict on purpose, so the conflict tools have something to show.
- Import reads `state.importText` or `args.text`. There is no file picker.
- Print uses a hidden sheet and a `printSheet` event. The host should call `window.print` if it wants the browser dialog.
- The command list is a short built-in set, not every command in the full program.
- Numpad keys and media keys are not drawn on the keyboard picture.
- Per-panel keys treat `global` as visible in every panel filter.
