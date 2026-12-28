"use strict";

var failed = 0;
var passed = 0;

function assert(cond, msg) {
  if (!cond) {
    failed += 1;
    console.log("FAIL " + msg);
  } else {
    passed += 1;
  }
}

function deepEqual(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

/* Minimal DOM so the component can run under node test.js */
function createDom() {
  var docListeners = {};

  function matchSel(node, sel) {
    if (!node || node.nodeType !== 1) return false;
    sel = String(sel).trim();
    if (sel.charAt(0) === ".") return (" " + (node.className || "") + " ").indexOf(" " + sel.slice(1) + " ") >= 0;
    if (sel.charAt(0) === "#") return node.getAttribute("id") === sel.slice(1);
    if (sel.charAt(0) === "[") {
      var m = sel.match(/^\[([^=\]]+)(?:=\"([^\"]*)\")?\]$/);
      if (!m) return false;
      if (m[2] == null) return node.getAttribute(m[1]) != null;
      return node.getAttribute(m[1]) === m[2];
    }
    return node.tagName === sel.toUpperCase();
  }

  function walk(node, sel, out, all) {
    if (!node) return;
    if (node.nodeType === 1 && matchSel(node, sel)) {
      out.push(node);
      if (!all) return;
    }
    var kids = node.childNodes || [];
    for (var i = 0; i < kids.length; i++) {
      walk(kids[i], sel, out, all);
      if (!all && out.length) return;
    }
  }

  function El(tag, doc) {
    this.nodeType = 1;
    this.tagName = String(tag).toUpperCase();
    this.childNodes = [];
    this.parentNode = null;
    this.ownerDocument = doc;
    this.attributes = {};
    this.style = {};
    this.listeners = {};
    this._className = "";
    this._text = "";
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.selected = false;
    this.clientWidth = 640;
    this.clientHeight = 360;
    this.width = 640;
    this.height = 360;
  }

  El.prototype.getAttribute = function (k) {
    if (k === "class") return this._className;
    return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null;
  };
  El.prototype.setAttribute = function (k, v) {
    this.attributes[k] = String(v);
    if (k === "class") this._className = String(v);
    if (k === "id") this.id = String(v);
  };
  Object.defineProperty(El.prototype, "className", {
    get: function () { return this._className; },
    set: function (v) { this._className = String(v || ""); this.attributes["class"] = this._className; }
  });
  Object.defineProperty(El.prototype, "textContent", {
    get: function () {
      if (!this.childNodes.length) return this._text;
      return this.childNodes.map(function (c) { return c.textContent; }).join("");
    },
    set: function (v) {
      this.childNodes = [];
      this._text = String(v == null ? "" : v);
    }
  });
  Object.defineProperty(El.prototype, "firstChild", {
    get: function () { return this.childNodes[0] || null; }
  });
  El.prototype.appendChild = function (c) {
    if (c.parentNode) c.parentNode.removeChild(c);
    c.parentNode = this;
    this.childNodes.push(c);
    return c;
  };
  El.prototype.removeChild = function (c) {
    var i = this.childNodes.indexOf(c);
    if (i >= 0) this.childNodes.splice(i, 1);
    c.parentNode = null;
    return c;
  };
  El.prototype.addEventListener = function (type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  };
  El.prototype.removeEventListener = function (type, fn) {
    var list = this.listeners[type] || [];
    this.listeners[type] = list.filter(function (f) { return f !== fn; });
  };
  El.prototype.dispatchEvent = function (ev) {
    ev.target = ev.target || this;
    ev.preventDefault = ev.preventDefault || function () { ev.defaultPrevented = true; };
    ev.stopPropagation = ev.stopPropagation || function () { ev.cancelBubble = true; };
    var list = (this.listeners[ev.type] || []).slice();
    for (var i = 0; i < list.length; i++) list[i](ev);
    if (!ev.cancelBubble && this.parentNode && this.parentNode.dispatchEvent) this.parentNode.dispatchEvent(ev);
    return !ev.defaultPrevented;
  };
  El.prototype.querySelector = function (sel) {
    var out = [];
    walk(this, sel, out, false);
    return out[0] || null;
  };
  El.prototype.querySelectorAll = function (sel) {
    var out = [];
    walk(this, sel, out, true);
    return out;
  };
  El.prototype.getBoundingClientRect = function () {
    return { left: 0, top: 0, width: 400, height: 28, right: 400, bottom: 28 };
  };
  El.prototype.getContext = function () {
    var self = this;
    return {
      setTransform: function () {},
      fillRect: function () {},
      fillText: function () {},
      createLinearGradient: function () {
        return { addColorStop: function () {} };
      },
      set fillStyle(v) { self._fill = v; },
      get fillStyle() { return self._fill; },
      set font(v) { self._font = v; },
      get font() { return self._font; }
    };
  };
  El.prototype.focus = function () { this.ownerDocument.activeElement = this; };

  var document = {
    listeners: docListeners,
    activeElement: null,
    createElement: function (tag) { return new El(tag, document); },
    createTextNode: function (t) {
      return { nodeType: 3, textContent: String(t), parentNode: null };
    },
    addEventListener: function (type, fn) {
      if (!docListeners[type]) docListeners[type] = [];
      docListeners[type].push(fn);
    },
    removeEventListener: function (type, fn) {
      docListeners[type] = (docListeners[type] || []).filter(function (f) { return f !== fn; });
    },
    dispatchEvent: function (ev) {
      ev.preventDefault = ev.preventDefault || function () { ev.defaultPrevented = true; };
      var list = (docListeners[ev.type] || []).slice();
      for (var i = 0; i < list.length; i++) list[i](ev);
    }
  };
  document.body = document.createElement("body");
  return document;
}

function installDom() {
  var document = createDom();
  global.document = document;
  global.window = global;
  global.devicePixelRatio = 1;
  return document;
}

function hostEl(document) {
  var host = document.createElement("div");
  document.body.appendChild(host);
  return host;
}

function sampleState() {
  return {
    source: {
      name: "Interview A",
      duration: 120,
      width: 1920,
      height: 1080,
      fps: 25,
      hasAudio: true,
      hasCaptions: true,
      workIn: 10,
      workOut: 80
    },
    inPoint: 5,
    outPoint: 90,
    playhead: 12,
    fileName: "Interview_A",
    folder: "D:/Exports",
    presetId: "yt1080",
    format: "h264",
    video: { width: 1920, height: 1080, fps: 25, field: "progressive", aspect: "wide", qualityMode: "vbr2", crf: 18, bitrate: 12, maxBitrate: 16 },
    audio: { enabled: true, codec: "aac", sampleRate: 48000, channels: 2, bitrate: 320 },
    captions: "none",
    loudness: { enabled: true, target: -14, truePeak: -1 },
    range: "inout",
    tab: "video",
    queue: [],
    queueSeq: 0
  };
}

function load() {
  installDom();
  var DCUI = require("./component.js");
  return DCUI;
}

function test_logic_timecode_and_clean_name() {
  var X = load()._export;
  assert(X.timecode(0, 25) === "00:00:00:00", "tc zero");
  assert(X.timecode(1, 25) === "00:00:01:00", "tc one second");
  assert(X.timecode(3661.04, 25) === "01:01:01:01", "tc hour");
  assert(X.cleanFileName('a/b:c*d?.mp4') === "a_b_c_d_.mp4", "clean illegal");
  assert(X.cleanFileName("   ") === "Untitled", "empty name");
  assert(X.cleanFileName("नमस्ते_🎬") === "नमस्ते_🎬", "hindi emoji kept");
}

function test_correct_inout_and_nan() {
  var X = load()._export;
  var s = sampleState();
  s.inPoint = 50;
  s.outPoint = 10;
  var c = X.correctState(s);
  assert(c.inPoint === 10 && c.outPoint === 50, "swap in out");
  s.inPoint = -4;
  s.outPoint = 999;
  c = X.correctState(s);
  assert(c.inPoint === 0 && c.outPoint === 120, "clamp in out");
  s.inPoint = NaN;
  s.outPoint = NaN;
  c = X.correctState(s);
  assert(c.inPoint === 0 && c.outPoint === 120, "nan in out uses defaults from merge? ");
  /* NaN is not finite, num() falls back to 0 and duration */
  assert(isFinite(c.inPoint) && isFinite(c.outPoint), "nan becomes finite");
}

function test_odd_size_h264() {
  var X = load()._export;
  var s = sampleState();
  s.video.width = 1921;
  s.video.height = 1081;
  var c = X.correctState(s);
  assert(c.video.width === 1922 && c.video.height === 1082, "even size");
  assert(c.notes.indexOf(X.TEXT.noteOdd) >= 0, "odd note");
}

function test_vertical_preset_on_landscape() {
  var X = load()._export;
  var s = sampleState();
  s.presetId = "shorts";
  s.video.width = 1920;
  s.video.height = 1080;
  var c = X.correctState(s);
  assert(c.video.width === 1080 && c.video.height === 1920, "shorts size");
  assert(c.notes.indexOf(X.TEXT.noteVertical) >= 0, "vertical note");
  assert(c.notes.indexOf(X.TEXT.noteAspect) >= 0, "aspect note");
}

function test_gif_strips_audio() {
  var X = load()._export;
  var s = sampleState();
  s.format = "gif";
  s.audio.enabled = true;
  s.loudness.enabled = true;
  s.video.fps = 60;
  var c = X.correctState(s);
  assert(c.audio.enabled === false, "gif audio off");
  assert(c.loudness.enabled === false, "gif loudness off");
  assert(c.video.fps === 50, "gif fps cap");
}

function test_captions_without_track() {
  var X = load()._export;
  var s = sampleState();
  s.source.hasCaptions = false;
  s.captions = "burn";
  var c = X.correctState(s);
  assert(c.captions === "none", "captions cleared");
  assert(c.notes.indexOf(X.TEXT.noteCaptions) >= 0, "captions note");
}

function test_vbr_missing_bitrate() {
  var X = load()._export;
  var s = sampleState();
  s.video.qualityMode = "vbr2";
  s.video.bitrate = 0;
  var c = X.correctState(s);
  assert(c.video.bitrate > 0, "bitrate filled");
  assert(c.notes.indexOf(X.TEXT.noteBitrate) >= 0, "bitrate note");
}

function test_interlace_on_h264() {
  var X = load()._export;
  var s = sampleState();
  s.video.field = "upper";
  var c = X.correctState(s);
  assert(c.video.field === "progressive", "progressive forced");
}

function test_work_area_missing() {
  var X = load()._export;
  var s = sampleState();
  s.range = "work";
  s.source.workIn = 10;
  s.source.workOut = 10;
  var c = X.correctState(s);
  assert(c.range === "entire", "work fallback");
}

function test_estimate_deterministic() {
  var X = load()._export;
  var s = sampleState();
  var a = X.estimateBytes(s);
  var b = X.estimateBytes(s);
  assert(a === b && a > 0, "estimate stable");
  s.video.qualityMode = "crf";
  s.video.crf = 18;
  var hi = X.estimateBytes(s);
  s.video.crf = 28;
  var lo = X.estimateBytes(s);
  assert(hi > lo, "higher crf smaller file");
  s.range = "entire";
  var full = X.estimateBytes(s);
  s.range = "inout";
  var part = X.estimateBytes(s);
  assert(full > part, "range changes estimate");
}

function test_three_hour_duration() {
  var X = load()._export;
  var s = sampleState();
  s.source.duration = 3 * 3600;
  s.inPoint = 0;
  s.outPoint = 3 * 3600;
  s.range = "entire";
  var c = X.correctState(s);
  assert(c.outPoint === 10800, "3h out");
  assert(X.estimateBytes(s) > X.estimateBytes(sampleState()), "3h larger");
  assert(X.timecode(10800, 25) === "03:00:00:00", "3h tc");
}

function test_input_not_mutated() {
  var X = load()._export;
  var s = sampleState();
  s.video.width = 1921;
  var snap = JSON.stringify(s);
  X.correctState(s);
  X.estimateBytes(s);
  assert(JSON.stringify(s) === snap, "correct does not mutate");
}

function test_preset_search_and_favourites() {
  var X = load()._export;
  var list = X.filterPresets(X.builtinPresets(), "tik");
  assert(list.length === 1 && list[0].id === "tiktok", "search tiktok");
  var none = X.filterPresets(X.builtinPresets(), "zzzz");
  assert(none.length === 0, "no match");
  var all = X.filterPresets(X.builtinPresets(), "");
  assert(all[0].favourite === true, "favourites first");
}

function test_component_set_get_clone() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  var s = sampleState();
  var snap = JSON.stringify(s);
  c.set(s);
  var g = c.get();
  assert(JSON.stringify(s) === snap, "set does not mutate input");
  g.fileName = "changed";
  assert(c.get().fileName === "Interview_A", "get returns clone");
  c.destroy();
}

function test_same_state_same_estimate() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  c.set(sampleState());
  var a = c.estimateBytes();
  c.set(sampleState());
  var b = c.estimateBytes();
  assert(a === b, "same state same estimate");
  c.destroy();
}

function test_command_emits_and_waits() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  c.set(sampleState());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setFileName", { fileName: "Cut 1" });
  assert(ev && ev.type === "setFileName", "emit type");
  assert(ev.after.fileName === "Cut 1", "after name");
  assert(c.get().fileName === "Interview_A", "waits for set");
  c.set(ev.after);
  assert(c.get().fileName === "Cut 1", "set applies");
  c.destroy();
}

function test_queue_corrects_then_emits() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  var s = sampleState();
  s.format = "gif";
  s.audio.enabled = true;
  s.fileName = "bad:name";
  c.set(s);
  var ev = null;
  var job = null;
  c.on("change", function (e) { ev = e; });
  c.on("queue", function (j) { job = j; });
  c.command("queue");
  assert(ev && ev.type === "queue", "queue change");
  assert(ev.after.queue.length === 1, "one job");
  assert(ev.after.queue[0].id === "job-1", "stable id");
  assert(ev.after.audio.enabled === false, "queued corrected audio");
  assert(ev.after.fileName === "bad_name", "queued clean name");
  assert(job && job.id === "job-1", "queue event");
  c.command("queue");
  /* still waiting, second queue uses old state */
  assert(c.get().queue.length === 0, "host has not applied");
  c.set(ev.after);
  c.command("queue");
  c.destroy();
}

function test_save_and_delete_own_preset() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  c.set(sampleState());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("savePreset", { name: "My Grade" });
  assert(ev.after.presets.some(function (p) { return p.name === "My Grade" && !p.builtin; }), "own preset");
  c.set(ev.after);
  var ownId = c.get().presetId;
  c.command("deletePreset", { id: "yt1080" });
  assert(c.get().presets.some(function (p) { return p.id === "yt1080"; }), "builtin stays");
  c.command("deletePreset", { id: ownId });
  assert(ev.after.presets.every(function (p) { return p.id !== ownId; }), "own deleted");
  c.destroy();
}

function test_keyboard_i_o_nudge_space() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  c.set(sampleState());
  var root = host.querySelector(".dc-export");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  root.dispatchEvent({ type: "keydown", key: "i" });
  assert(ev && ev.type === "setIn" && ev.after.inPoint === 12, "I sets in");
  c.set(Object.assign(sampleState(), { inPoint: 12 }));
  root = host.querySelector(".dc-export");
  root.dispatchEvent({ type: "keydown", key: "o" });
  assert(ev.type === "setOut", "O sets out");
  root.dispatchEvent({ type: "keydown", key: "ArrowRight" });
  assert(ev.type === "nudge", "nudge");
  root.dispatchEvent({ type: "keydown", key: " " });
  assert(ev.type === "play", "space play");
  c.destroy();
}

function test_drag_preview_escape_and_release() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  c.set(sampleState());
  var bar = host.querySelector(".dc-export-bar");
  var inn = bar.querySelector(".dc-export-bar-in");
  var changes = 0;
  c.on("change", function () { changes += 1; });
  inn.dispatchEvent({ type: "mousedown", clientX: 40, preventDefault: function () {} });
  document.dispatchEvent({ type: "mousemove", clientX: 80 });
  assert(changes === 0, "no emit while dragging");
  document.dispatchEvent({ type: "keydown", key: "Escape" });
  document.dispatchEvent({ type: "mouseup", clientX: 80 });
  assert(changes === 0, "escape cancels");
  inn = host.querySelector(".dc-export-bar-in");
  inn.dispatchEvent({ type: "mousedown", clientX: 40, preventDefault: function () {} });
  document.dispatchEvent({ type: "mousemove", clientX: 100 });
  document.dispatchEvent({ type: "mouseup", clientX: 100 });
  assert(changes === 1, "release emits");
  c.destroy();
}

function test_two_instances_drag_isolated() {
  var DCUI = load();
  var hostA = hostEl(document);
  var hostB = hostEl(document);
  var a = DCUI.export_window(hostA);
  var b = DCUI.export_window(hostB);
  a.set(sampleState());
  b.set(sampleState());
  var aChanges = 0, bChanges = 0;
  a.on("change", function () { aChanges += 1; });
  b.on("change", function () { bChanges += 1; });
  var inn = hostA.querySelector(".dc-export-bar-in");
  inn.dispatchEvent({ type: "mousedown", clientX: 40, preventDefault: function () {} });
  document.dispatchEvent({ type: "mousemove", clientX: 100 });
  document.dispatchEvent({ type: "mouseup", clientX: 100 });
  assert(aChanges === 1, "first export drag emits");
  assert(bChanges === 0, "second export does not steal the drag");
  a.destroy();
  b.destroy();
}

function test_destroy_twice() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  c.set(sampleState());
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "host cleared");
}

function test_commands_list() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  var cmds = c.commands();
  assert(cmds.length >= 10, "has commands");
  assert(cmds.every(function (x) { return x.name && x.label && Array.isArray(x.keys); }), "command shape");
  c.destroy();
}

function test_empty_and_one_pixel_source() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  c.set({
    source: { name: "", duration: 0, width: 1, height: 1, fps: 0, hasAudio: false, hasCaptions: false },
    fileName: "",
    folder: "",
    video: { width: 1, height: 1, fps: -3, field: "progressive", aspect: "square", qualityMode: "crf", crf: 99, bitrate: 0, maxBitrate: 0 }
  });
  var v = c.corrected();
  assert(v.video.width >= 16 && v.video.height >= 16, "min size");
  assert(v.video.fps > 0, "fps fixed");
  assert(v.fileName === "Untitled", "empty name");
  c.destroy();
}

function test_empty_folder_blocks_queue() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  var s = sampleState();
  s.folder = "";
  c.set(s);
  assert(c.corrected().notes.indexOf("Location is empty.") < 0, "no note before queue");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("queue");
  assert(ev && ev.type === "queueBlocked", "queue blocked");
  assert(ev.after.showFolderNote === true, "note flag");
  c.set(ev.after);
  assert(c.corrected().notes.indexOf("Location is empty.") >= 0, "note after queue");
  assert(c.get().queue.length === 0, "no job");
  c.destroy();
}

function test_notes_visible_in_dom() {
  var DCUI = load();
  var host = hostEl(document);
  var c = DCUI.export_window(host);
  var s = sampleState();
  s.presetId = "tiktok";
  s.video.width = 1920;
  s.video.height = 1080;
  c.set(s);
  var notes = host.querySelector(".dc-export-notes");
  assert(!!notes, "notes box");
  assert(notes.textContent.indexOf("1080") >= 0, "note text");
  c.destroy();
}

function test_apply_preset_match_source() {
  var X = load()._export;
  var s = sampleState();
  s.source.width = 1280;
  s.source.height = 720;
  s.source.fps = 30;
  var snap = JSON.stringify(s);
  var n = X.applyPreset(s, "match");
  assert(JSON.stringify(s) === snap, "applyPreset does not mutate");
  assert(n.video.width === 1280 && n.video.height === 720, "match size");
  assert(n.video.fps === 30, "match fps");
}

function test_measure_correct_speed() {
  var X = load()._export;
  var s = sampleState();
  var t0 = Date.now();
  for (var i = 0; i < 2000; i++) X.correctState(s);
  var ms = Date.now() - t0;
  console.log("MEASURE correctState x2000: " + ms + " ms");
  assert(ms < 2000, "correctState speed");
}

var tests = [
  test_logic_timecode_and_clean_name,
  test_correct_inout_and_nan,
  test_odd_size_h264,
  test_vertical_preset_on_landscape,
  test_gif_strips_audio,
  test_captions_without_track,
  test_vbr_missing_bitrate,
  test_interlace_on_h264,
  test_work_area_missing,
  test_estimate_deterministic,
  test_three_hour_duration,
  test_input_not_mutated,
  test_preset_search_and_favourites,
  test_component_set_get_clone,
  test_same_state_same_estimate,
  test_command_emits_and_waits,
  test_queue_corrects_then_emits,
  test_save_and_delete_own_preset,
  test_keyboard_i_o_nudge_space,
  test_drag_preview_escape_and_release,
  test_two_instances_drag_isolated,
  test_destroy_twice,
  test_commands_list,
  test_empty_and_one_pixel_source,
  test_empty_folder_blocks_queue,
  test_notes_visible_in_dom,
  test_apply_preset_match_source,
  test_measure_correct_speed
];

for (var i = 0; i < tests.length; i++) {
  try {
    tests[i]();
  } catch (err) {
    failed += 1;
    console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err));
  }
}

console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
