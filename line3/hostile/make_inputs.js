"use strict";

var fs = require("fs");
var path = require("path");

var HINDI = "नमस्ते दुनिया";
var EMOJI = "😀🎬🔥";
var LONG = new Array(400).join("word ");
var HUGE_TIME = 3 * 60 * 60;

function push(list, name, state) {
  list.push({ name: name, state: state });
}

function fillTo100(list, maker) {
  var i = 0;
  while (list.length < 100) {
    maker(list, i);
    i += 1;
  }
  return list.slice(0, 100);
}

function exportInputs() {
  var list = [];
  push(list, "empty object", {});
  push(list, "null-like missing source", { source: null });
  push(list, "one pixel", { width: 1, height: 1, source: { width: 1, height: 1, duration: 1, fps: 1 } });
  push(list, "one word name", { fileName: "A" });
  push(list, "huge size", { width: 99999, height: 99999 });
  push(list, "negative size", { width: -1920, height: -1080 });
  push(list, "nan fps", { fps: null, source: { fps: null, duration: null } });
  push(list, "wrong in out", { inPoint: 90, outPoint: 10, range: "inout" });
  push(list, "hindi name", { fileName: HINDI + ".mp4" });
  push(list, "emoji name", { fileName: EMOJI });
  push(list, "3 hours", { source: { duration: HUGE_TIME, fps: 24, width: 1920, height: 1080 }, range: "entire" });
  push(list, "empty presets", { presets: [] });
  push(list, "bad format", { format: "???" });
  push(list, "gif with audio", { format: "gif", audio: { enabled: true }, loudness: { enabled: true } });
  push(list, "captions no source caps", { captions: { mode: "burn" }, source: { hasCaptions: false } });
  push(list, "odd h264", { format: "h264", width: 1921, height: 1081 });
  push(list, "shorts landscape", { presetId: "shorts", width: 1920, height: 1080 });
  push(list, "illegal filename", { fileName: "a/b:c*.mp4" });
  push(list, "empty location", { location: "" });
  push(list, "vbr no bitrate", { rateMode: "vbr1", videoBitrate: null });
  return fillTo100(list, function (out, i) {
    out.push({
      name: "mix " + i,
      state: {
        fileName: i % 2 ? HINDI : (i % 3 ? EMOJI : LONG.slice(0, 20 + i)),
        width: i % 5 === 0 ? -i : (i % 7 === 0 ? 1 : 640 + i),
        height: i % 4 === 0 ? 1 : 360,
        fps: i % 6 === 0 ? 0 : (i % 11 === 0 ? 120 : 24),
        format: ["h264", "hevc", "prores", "gif", "png", "nope"][i % 6],
        inPoint: i % 2 ? HUGE_TIME : -i,
        outPoint: i % 2 ? 0 : HUGE_TIME,
        range: ["entire", "inout", "work", "bad"][i % 4],
        source: { duration: i % 9 === 0 ? HUGE_TIME : i, fps: 24, width: 1920, height: 1080, hasCaptions: i % 2 === 0 },
        captions: { mode: ["none", "burn", "file", "x"][i % 4] },
        audio: { enabled: i % 2 === 0 },
        search: i % 3 ? "you" : HINDI
      }
    });
  });
}

function captionInputs() {
  var list = [];
  push(list, "empty", { captions: [] });
  push(list, "one caption", { captions: [{ id: "c1", start: 0, end: 1, text: "Hi" }] });
  push(list, "one word", { captions: [{ text: "Word" }] });
  push(list, "hindi emoji", { captions: [{ text: HINDI + " " + EMOJI, start: 0, end: 2 }] });
  push(list, "negative times", { captions: [{ start: -4, end: -1, text: "x" }] });
  push(list, "wrong order", { captions: [{ start: 8, end: 2, text: "back" }] });
  push(list, "3 hours", { duration: HUGE_TIME, captions: [{ start: HUGE_TIME - 2, end: HUGE_TIME, text: "end" }] });
  push(list, "huge text", { captions: [{ text: LONG, start: 0, end: 1 }] });
  push(list, "null caption", { captions: [null] });
  push(list, "size 0", { style: { size: 0 } });
  return fillTo100(list, function (out, i) {
    var caps = [];
    var n = i % 17 === 0 ? 80 : (i % 5);
    for (var k = 0; k < n; k++) {
      caps.push({
        id: "c" + k,
        start: i % 2 ? k * 2 : (n - k),
        end: i % 3 ? k * 2 + 1 : k,
        text: k % 2 ? HINDI : (k % 3 ? EMOJI : LONG.slice(0, 10 + k)),
        speaker: k % 2 ? "A" : HINDI
      });
    }
    out.push({
      name: "mix " + i,
      state: {
        captions: caps,
        duration: i % 8 === 0 ? HUGE_TIME : 30,
        playhead: i % 4 === 0 ? -1 : i,
        search: i % 2 ? "a" : HINDI,
        style: { size: i % 6 === 0 ? -12 : 42, colour: i % 5 ? "#ffffff" : "red" }
      }
    });
  });
}

function textInputs() {
  var list = [];
  push(list, "empty layers", { layers: [] });
  push(list, "one layer", { layers: [{ id: "l1", text: "A", selected: true }] });
  push(list, "mixed fonts", { layers: [{ id: "a", font: "Arial", selected: true }, { id: "b", font: "Times", selected: true }] });
  push(list, "hindi", { layers: [{ id: "h", text: HINDI, selected: true }] });
  push(list, "emoji", { layers: [{ id: "e", text: EMOJI, selected: true }] });
  push(list, "negative size", { layers: [{ id: "n", size: -20, selected: true }] });
  push(list, "no fonts", { fonts: [] });
  push(list, "one font", { fonts: ["Only"] });
  return fillTo100(list, function (out, i) {
    var fonts = [];
    var n = i % 13 === 0 ? 200 : (i % 9);
    for (var k = 0; k < n; k++) fonts.push(k % 2 ? ("Font " + k) : HINDI + k);
    out.push({
      name: "mix " + i,
      state: {
        layers: [
          { id: "l1", text: i % 2 ? HINDI : EMOJI, font: "Arial", size: i % 4 === 0 ? 0 : 24 + i, selected: true, x: -i, y: i },
          { id: "l2", text: "B", font: i % 3 ? "Times" : "Arial", size: 18, selected: i % 2 === 0, x: i, y: -i }
        ],
        fonts: fonts,
        fontQuery: i % 2 ? "ari" : HINDI,
        tab: ["character", "paragraph", "align", "glyphs", "nope"][i % 5]
      }
    });
  });
}

function shortcutInputs() {
  var list = [];
  push(list, "empty", {});
  push(list, "own empty", { setId: "own", bindings: {} });
  push(list, "bad set", { setId: "nope" });
  push(list, "hindi search", { query: HINDI });
  push(list, "emoji search", { query: EMOJI });
  push(list, "import junk", { importText: "{not json" });
  push(list, "import empty", { importText: "{}" });
  return fillTo100(list, function (out, i) {
    out.push({
      name: "mix " + i,
      state: {
        setId: ["premiere", "ae", "own", "x"][i % 4],
        query: i % 2 ? "exp" : (i % 3 ? HINDI : EMOJI),
        panel: ["all", "timeline", "global", "nope"][i % 4],
        selectedId: i % 2 ? "file.export" : "missing",
        importText: i % 7 === 0 ? "{\"bindings\":{}}" : ""
      }
    });
  });
}

function effectInputs() {
  var list = [];
  push(list, "empty tree", { tree: [] });
  push(list, "one effect", { tree: [{ id: "fx.a", name: "A", type: "effect" }] });
  push(list, "typo search", { query: "gausian" });
  push(list, "hindi search", { query: HINDI });
  push(list, "emoji", { query: EMOJI });
  push(list, "missing fav", { favourites: ["nope"] });
  return fillTo100(list, function (out, i) {
    var kids = [];
    var n = i % 11 === 0 ? 60 : (i % 8);
    for (var k = 0; k < n; k++) kids.push({ id: "fx." + k, name: k % 2 ? ("Blur " + k) : HINDI, type: "effect", frames: i % 3 ? ["#004b67"] : [] });
    out.push({
      name: "mix " + i,
      state: {
        tree: [{ id: "folder", name: "Video", type: "folder", open: i % 2 === 0, children: kids }],
        query: i % 2 ? "blu" : (i % 3 ? "gausian" : EMOJI),
        favourites: i % 2 ? ["fx.0"] : [],
        frameIndex: i
      }
    });
  });
}

function markerInputs() {
  var list = [];
  push(list, "empty", { markers: [] });
  push(list, "one marker", { markers: [{ id: "m1", time: 0, comment: "A" }] });
  push(list, "hindi", { markers: [{ comment: HINDI, time: 1 }] });
  push(list, "emoji", { markers: [{ comment: EMOJI, name: EMOJI }] });
  push(list, "negative duration", { markers: [{ duration: -3, colour: "nope", time: -1 }] });
  push(list, "3 hours", { markers: [{ time: HUGE_TIME, duration: 10, comment: "end" }] });
  push(list, "empty history", { history: [] });
  push(list, "jobs null", { jobs: [{ id: "j", progress: null }] });
  return fillTo100(list, function (out, i) {
    var markers = [];
    var n = i % 9;
    for (var k = 0; k < n; k++) markers.push({ id: "m" + k, time: i % 2 ? k : -k, duration: k % 3 ? 1 : -1, comment: k % 2 ? HINDI : EMOJI, colour: k % 2 ? "blue" : "zzz", chapter: k % 2 === 0 });
    out.push({
      name: "mix " + i,
      state: {
        tab: ["markers", "history", "info", "progress", "x"][i % 5],
        markers: markers,
        filter: i % 2 ? HINDI : "",
        history: [{ id: "h1", label: "Open" }, { id: "h2", label: HINDI }],
        historyIndex: i % 5,
        jobs: [{ id: "j1", name: "Export", progress: i % 3 === 0 ? null : (i % 7) / 6 }],
        message: i % 2 ? EMOJI : ""
      }
    });
  });
}

function prefInputs() {
  var list = [];
  push(list, "empty pages", { schema: { pages: [] } });
  push(list, "no schema", {});
  push(list, "bad colour", { values: { uiColour: "red" } });
  push(list, "hindi search", { query: HINDI });
  push(list, "emoji", { query: EMOJI });
  push(list, "nan number", { values: { autosave: null } });
  return fillTo100(list, function (out, i) {
    out.push({
      name: "mix " + i,
      state: {
        query: i % 2 ? "auto" : (i % 3 ? HINDI : EMOJI),
        pageId: i % 2 ? "general" : "missing",
        values: { autosave: i % 4 === 0 ? -i : i, scale: i % 5 === 0 ? 0 : 100 + i, uiColour: i % 3 ? "#4096f3" : "nope" }
      }
    });
  });
}

function startInputs() {
  var list = [];
  push(list, "empty", { recents: [] });
  push(list, "one recent", { recents: [{ id: "p1", name: "A" }] });
  push(list, "hindi name", { recents: [{ name: HINDI }] });
  push(list, "emoji", { recents: [{ name: EMOJI }] });
  push(list, "palette empty query", { paletteOpen: true, query: "" });
  push(list, "fuzzy", { paletteOpen: true, query: "expt" });
  push(list, "no match", { paletteOpen: true, query: "zzzzzz" });
  push(list, "tour empty", { tour: { active: true, steps: [] } });
  push(list, "crash", { crash: { name: HINDI } });
  return fillTo100(list, function (out, i) {
    var recents = [];
    var n = i % 8;
    for (var k = 0; k < n; k++) recents.push({ id: "p" + k, name: k % 2 ? HINDI : EMOJI, path: "D:/" + k, thumb: k % 2 ? "#004b67" : "", modified: "Day " + k });
    out.push({
      name: "mix " + i,
      state: {
        recents: recents,
        templates: i % 2 ? [{ id: "t1", name: "Interview" }] : [],
        crash: i % 3 === 0 ? { name: "X" } : null,
        paletteOpen: i % 2 === 0,
        query: i % 2 ? "ex" : (i % 3 ? HINDI : ""),
        tour: { active: i % 5 === 0, index: i, steps: i % 4 ? [{ title: "A", text: EMOJI, rect: { x: 1, y: 1, w: 1, h: 1 } }] : [] }
      }
    });
  });
}

function tplInputs() {
  var list = [];
  push(list, "empty controls", { controls: [] });
  push(list, "one text", { controls: [{ id: "t", type: "text", value: "A" }] });
  push(list, "hindi emoji", { controls: [{ id: "t", type: "text", value: HINDI + EMOJI, label: HINDI }] });
  push(list, "nan number", { controls: [{ id: "n", type: "number", value: null, min: 0, max: 4 }] });
  push(list, "slider out", { controls: [{ id: "s", type: "slider", value: 999, min: 0, max: 5 }] });
  push(list, "bad colour", { controls: [{ id: "c", type: "colour", value: "red" }] });
  push(list, "missing dropdown", { controls: [{ id: "d", type: "dropdown", value: "x", options: [{ id: "a", label: "A" }] }] });
  push(list, "empty group", { controls: [{ id: "g", type: "group", children: [] }] });
  push(list, "nested group", { controls: [{ id: "g", type: "group", children: [{ id: "g2", type: "group", children: [{ id: "t", type: "text", value: EMOJI }] }] }] });
  push(list, "edit mode", { mode: "edit", controls: [{ id: "t", type: "text", value: "" }] });
  return fillTo100(list, function (out, i) {
    var controls = [];
    var n = i % 12;
    for (var k = 0; k < n; k++) {
      var type = ["text", "number", "slider", "colour", "checkbox", "media", "dropdown"][k % 7];
      controls.push({ id: "c" + k, type: type, label: k % 2 ? HINDI : "C" + k, value: type === "text" ? EMOJI : (type === "checkbox" ? k % 2 === 0 : (type === "colour" ? "#112233" : k)), min: 0, max: 10, options: [{ id: "a", label: "A" }] });
    }
    out.push({ name: "mix " + i, state: { mode: i % 3 === 0 ? "edit" : "user", controls: controls, playhead: i % 4 === 0 ? -i : i, keys: { c0: [i, -1, "x"] } } });
  });
}

function reviewInputs() {
  var list = [];
  push(list, "empty", { places: [] });
  push(list, "one place", { places: [{ id: "p", time: 0, reason: "A", takes: [{ id: "t", label: "T" }] }] });
  push(list, "no takes", { places: [{ reason: "none", takes: [] }] });
  push(list, "nine takes", { places: [{ takes: [1, 2, 3, 4, 5, 6, 7, 8, 9].map(function (n) { return { id: "t" + n, label: "T" + n }; }) }] });
  push(list, "ten takes", { places: [{ takes: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map(function (n) { return { id: "t" + n, label: "T" + n }; }) }] });
  push(list, "hindi emoji", { places: [{ reason: HINDI + " " + EMOJI, takes: [{ label: EMOJI }] }] });
  push(list, "3 hours", { places: [{ time: HUGE_TIME, reason: "end", takes: [] }], playhead: HUGE_TIME });
  push(list, "bad index", { index: 99, places: [{ reason: "x", takes: [] }] });
  push(list, "null place", { places: [null] });
  return fillTo100(list, function (out, i) {
    var places = [];
    var n = i % 10;
    for (var k = 0; k < n; k++) {
      places.push({
        id: "p" + k,
        time: i % 2 ? k : HUGE_TIME - k,
        reason: k % 2 ? HINDI : EMOJI,
        takes: [{ id: "a", label: "A" }, { id: "b", label: HINDI }],
        chosen: k % 3 === 0 ? "a" : (k % 3 === 1 ? "missing" : "")
      });
    }
    out.push({ name: "mix " + i, state: { places: places, index: i, playhead: i % 4 === 0 ? -1 : i, playing: i % 2 === 0 } });
  });
}

var packs = {
  export_window: exportInputs,
  captions_panel: captionInputs,
  text_panels: textInputs,
  shortcuts_editor: shortcutInputs,
  effects_browser: effectInputs,
  markers_history_info: markerInputs,
  preferences: prefInputs,
  start_and_palette: startInputs,
  template_controls: tplInputs,
  review_page: reviewInputs
};

Object.keys(packs).forEach(function (name) {
  var inputs = packs[name]();
  if (inputs.length !== 100) throw new Error(name + " has " + inputs.length);
  fs.writeFileSync(path.join(__dirname, name + ".json"), JSON.stringify(inputs, null, 2) + "\n");
  console.log(name + " " + inputs.length);
});
