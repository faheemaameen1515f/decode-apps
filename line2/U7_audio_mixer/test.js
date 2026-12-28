"use strict";

var fs = require("fs");
var path = require("path");
var vm = require("vm");

var failed = 0;
var passed = 0;
function assert(cond, msg) {
  if (cond) passed++;
  else { failed++; console.log("FAIL: " + msg); }
}

function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = [];
  this.parentNode = null;
  this.attrs = {};
  this.style = {};
  this.className = "";
  this._listeners = {};
  this._text = "";
  this.value = "";
  this.tabIndex = 0;
  this.width = 18;
  this.height = 140;
  this._w = 0;
  this._h = 0;
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); if (k === "class") this.className = String(v); };
MiniNode.prototype.getAttribute = function (k) {
  if (k === "class") return this.className;
  return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null;
};
MiniNode.prototype.appendChild = function (c) {
  if (c.parentNode) c.parentNode.removeChild(c);
  c.parentNode = this;
  this.children.push(c);
  return c;
};
MiniNode.prototype.removeChild = function (c) {
  var i = this.children.indexOf(c);
  if (i >= 0) this.children.splice(i, 1);
  c.parentNode = null;
  return c;
};
Object.defineProperty(MiniNode.prototype, "innerHTML", {
  get: function () { return ""; },
  set: function (v) {
    if (v === "") {
      this.children.forEach(function (c) { c.parentNode = null; });
      this.children = [];
    }
  }
});
Object.defineProperty(MiniNode.prototype, "textContent", {
  get: function () { return this._text; },
  set: function (v) { this._text = String(v); }
});
MiniNode.prototype.addEventListener = function (type, fn) {
  if (!this._listeners[type]) this._listeners[type] = [];
  this._listeners[type].push(fn);
};
MiniNode.prototype.removeEventListener = function (type, fn) {
  this._listeners[type] = (this._listeners[type] || []).filter(function (f) { return f !== fn; });
};
MiniNode.prototype.dispatchEvent = function (ev) {
  ev.target = ev.target || this;
  (this._listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
  if (this.parentNode && ev.bubbles !== false) this.parentNode.dispatchEvent(ev);
};
MiniNode.prototype.getBoundingClientRect = function () {
  var w = this._w || 22;
  var h = this._h || 24;
  if (this.className === "dc-mx-fader") { w = 22; h = 140; }
  if (this.className === "dc-mx-pan") { w = 58; h = 10; }
  if (this.className === "dc-mx-meter") { w = this._w || 18; h = this._h || 140; }
  return { left: 0, top: 0, width: w, height: h };
};
MiniNode.prototype.getContext = function () {
  return {
    setTransform: function () {}, clearRect: function () {}, fillRect: function () {},
    beginPath: function () {}, moveTo: function () {}, lineTo: function () {}, stroke: function () {},
    fillStyle: "", strokeStyle: ""
  };
};

function walk(node, fn) {
  fn(node);
  (node.children || []).forEach(function (c) { walk(c, fn); });
}
function findAttr(root, key, val) {
  var hit = null;
  walk(root, function (n) {
    if (!hit && n.getAttribute && n.getAttribute(key) === val) hit = n;
  });
  return hit;
}

var document = {
  activeElement: null,
  createElement: function (tag) { return new MiniNode(tag); }
};
var windowObj = {
  document: document,
  devicePixelRatio: 1,
  performance: { now: function () { return Date.now(); } },
  _listeners: {},
  addEventListener: function (type, fn) {
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push(fn);
  },
  removeEventListener: function (type, fn) {
    this._listeners[type] = (this._listeners[type] || []).filter(function (f) { return f !== fn; });
  },
  dispatch: function (ev) {
    (this._listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
  }
};
global.document = document;
global.window = windowObj;
global.devicePixelRatio = 1;
global.performance = windowObj.performance;
global.addEventListener = function (t, f) { windowObj.addEventListener(t, f); };
global.removeEventListener = function (t, f) { windowObj.removeEventListener(t, f); };

vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));

function makeHost() { return new MiniNode("div"); }
function panel(state) {
  var host = makeHost();
  var c = DCUI.audio_mixer(host, {});
  if (state) c.set(state);
  return { host: host, c: c };
}
function fire(node, type, extra) {
  node.dispatchEvent({
    type: type, target: node,
    clientX: extra && extra.x != null ? extra.x : 10,
    clientY: extra && extra.y != null ? extra.y : 10,
    key: extra && extra.key, shiftKey: extra && extra.shiftKey,
    bubbles: true, preventDefault: function () {}
  });
}

var sample = {
  kind: "track",
  time: 4,
  tracks: [
    { id: "A1", name: "Dialogue", faderDb: -1.5, pan: 0, automation: "touch",
      meter: { l: 0.4, r: 0.3, peakL: 0.6, peakR: 0.5 },
      sends: [{ id: "S1", name: "Reverb", db: -12 }],
      inserts: [{ id: "I1", name: "EQ", bypass: false }] },
    { id: "A2", name: "Music", faderDb: -8, automation: "read", meter: { l: 0.2, r: 0.2 } }
  ],
  master: { id: "master", name: "Master", faderDb: 0, meter: { l: 0.5, r: 0.5 } }
};

function test_empty() {
  var p = panel();
  p.c.set(null);
  assert(p.c.get().master.faderDb === 0, "null state master at 0");
  assert(p.c.get().tracks.length === 0, "null state no tracks");
  p.c.destroy();
}

function test_nan_clamp() {
  var input = {
    tracks: [{ id: "A1", faderDb: NaN, pan: 9, meter: { l: 9, r: -2 }, automation: "nope" }],
    master: { faderDb: 80, pan: -4 }
  };
  var frozen = JSON.stringify(input);
  var p = panel();
  p.c.set(input);
  var g = p.c.get();
  assert(JSON.stringify(input) === frozen, "set does not mutate");
  assert(g.tracks[0].faderDb === 0, "NaN fader becomes 0");
  assert(g.tracks[0].pan === 1, "pan clamped");
  assert(g.tracks[0].automation === "read", "bad automation becomes read");
  assert(g.tracks[0].meter.l === 4, "meter l clamped high");
  p.c.set({ tracks: [{ id: "A1", meter: { l: Infinity, r: 0.2 } }] });
  assert(p.c.get().tracks[0].meter.l === 0, "Infinity meter becomes 0");
  assert(g.tracks[0].meter.r === 0, "meter r clamped low");
  assert(g.master.faderDb === 12, "master fader max");
  assert(g.master.pan === -1, "master pan min");
  p.c.destroy();
}

function test_inf_fader() {
  var p = panel(sample);
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setFader", { id: "A2", db: -80 });
  assert(ev.after.tracks[1].faderDb === -96, "below floor stores -inf value");
  p.c.destroy();
}

function test_fader_scale() {
  var y0 = DCUI.audio_mixer.dbToY(0);
  var yTop = DCUI.audio_mixer.dbToY(12);
  var yBot = DCUI.audio_mixer.dbToY(-60);
  assert(yTop < y0 && y0 < yBot, "0 dB sits between top and bottom");
  assert(Math.abs(DCUI.audio_mixer.yToDb(y0) - 0) < 0.6, "round trip near 0 dB");
}

function test_same_state() {
  var p = panel();
  p.c.set(sample);
  var a = JSON.stringify(p.c.get());
  p.c.set(sample);
  assert(a === JSON.stringify(p.c.get()), "same state same get");
  p.c.destroy();
}

function test_peak_from_state() {
  var p = panel();
  p.c.set({ tracks: [{ id: "A1", meter: { l: 0.2, r: 0.2 } }] });
  var g = p.c.get();
  assert(g.tracks[0].meter.peakL === 0.2, "missing peak uses level");
  p.c.set({ tracks: [{ id: "A1", meter: { l: 0.1, r: 0.1, peakL: 0.9, peakR: 0.8, clip: true } }] });
  g = p.c.get();
  assert(g.tracks[0].meter.peakL === 0.9, "given peak kept");
  assert(g.tracks[0].meter.clip === true, "clip flag kept");
  p.c.set({ tracks: [{ id: "A1", meter: { l: 1.2, r: 0.1 } }] });
  assert(p.c.get().tracks[0].meter.clip === true, "level at or over 1 lights clip");
  p.c.destroy();
}

function test_automation_keyframe() {
  var p = panel(sample);
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setFader", { id: "A1", db: -3 });
  assert(ev.type === "keyframe", "touch mode records keyframe");
  assert(ev.args.time === 4, "keyframe uses state time");
  assert(ev.args.value === -3, "keyframe value");
  assert(ev.after.tracks[0].keys.length === 1 && ev.after.tracks[0].keys[0].value === -3, "touch stores the key");
  assert(p.c.get().tracks[0].faderDb === -1.5, "waits for set");
  p.c.command("setFader", { id: "A2", db: -6 });
  assert(ev.type === "setFader", "read mode is a mix change");
  p.c.command("setAutomation", { id: "A2", mode: "off" });
  p.c.set(ev.after);
  p.c.command("setFader", { id: "A2", db: -4 });
  assert(ev.type === "setFader", "off mode does not keyframe");
  p.c.destroy();
}

function test_sends_inserts() {
  var p = panel(sample);
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setSend", { id: "A1", send: "S1", db: -20 });
  assert(ev.after.tracks[0].sends[0].db === -20, "send db");
  p.c.command("setSendMute", { id: "A1", send: "S1", mute: true });
  assert(ev.after.tracks[0].sends[0].mute === true, "send mute");
  p.c.command("setInsertBypass", { id: "A1", insert: "I1", bypass: true });
  assert(ev.after.tracks[0].inserts[0].bypass === true, "insert bypass");
  p.c.destroy();
}

function test_click_send_and_insert() {
  var p = panel(sample);
  var ev;
  p.c.on("change", function (e) { ev = e; });
  var send = findAttr(p.host, "data-send", "A1:S1");
  var ins = findAttr(p.host, "data-insert", "A1:I1");
  assert(!!send && !!ins, "send and insert rows exist");
  fire(send, "pointerdown", { x: 4, y: 4 });
  windowObj.dispatch({ type: "pointerup", clientX: 4, clientY: 4 });
  assert(ev.after.tracks[0].sends[0].mute === true, "click mutes send");
  p.c.set(ev.after);
  fire(findAttr(p.host, "data-insert", "A1:I1"), "pointerdown", { x: 4, y: 4 });
  assert(ev.after.tracks[0].inserts[0].bypass === true, "click bypasses insert");
  p.c.destroy();
}

function test_send_drag() {
  var p = panel(sample);
  var ev;
  p.c.on("change", function (e) { ev = e; });
  var send = findAttr(p.host, "data-send", "A1:S1");
  fire(send, "pointerdown", { x: 4, y: 4 });
  windowObj.dispatch({ type: "pointermove", clientX: 40, clientY: 4 });
  windowObj.dispatch({ type: "pointerup", clientX: 40, clientY: 4 });
  assert(ev && ev.type === "send", "send drag emits");
  assert(ev.after.tracks[0].sends[0].db !== sample.tracks[0].sends[0].db, "send level changed");
  p.c.destroy();
}

function test_solo_does_not_mute_others() {
  var p = panel(sample);
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setSolo", { id: "A1", solo: true });
  assert(ev.after.tracks[0].solo === true, "solo on");
  assert(ev.after.tracks[1].mute === false, "other mute flag unchanged");
  p.c.set(ev.after);
  var other = findAttr(p.host, "data-fader", "A2");
  var box = other;
  while (box && String(box.className).indexOf("dc-mx-strip") < 0) box = box.parentNode;
  assert(box && String(box.className).indexOf("dim") >= 0, "solo dims the other strip");
  p.c.destroy();
}

function test_unicode_names() {
  var p = panel();
  p.c.set({ tracks: [{ id: "A1", name: "संवाद 🎙" }] });
  assert(p.c.get().tracks[0].name.indexOf("🎙") >= 0, "emoji name kept");
  p.c.destroy();
}

function test_thirty_two_tracks() {
  var tracks = [];
  var i;
  for (i = 0; i < 32; i++) tracks.push({ id: "T" + i, name: "T" + i, meter: { l: 0.1 * (i % 10), r: 0.2 } });
  var p = panel();
  var t0 = Date.now();
  p.c.set({ tracks: tracks });
  var t1 = Date.now();
  assert(p.c.get().tracks.length === 32, "32 tracks");
  assert(t1 - t0 < 250, "32 track set under 250 ms, got " + (t1 - t0));
  p.c.destroy();
}

function test_escape_and_drag() {
  var p = panel(sample);
  var events = [];
  p.c.on("change", function (e) { events.push(e); });
  var fader = findAttr(p.host, "data-fader", "A2");
  assert(!!fader, "fader exists");
  fire(fader, "pointerdown", { x: 10, y: 40 });
  windowObj.dispatch({ type: "pointermove", clientX: 10, clientY: 80 });
  fire(p.c.rootEl, "keydown", { key: "Escape" });
  windowObj.dispatch({ type: "pointerup", clientX: 10, clientY: 80 });
  assert(events.length === 0, "escape writes no event");
  fire(fader, "pointerdown", { x: 10, y: 40 });
  windowObj.dispatch({ type: "pointermove", clientX: 10, clientY: 90 });
  assert(p.c.get().tracks[1].faderDb === -8, "preview does not commit");
  windowObj.dispatch({ type: "pointerup", clientX: 10, clientY: 90 });
  assert(events.length === 1, "release emits");
  assert(events[0].after.tracks[1].faderDb !== -8, "after fader moved");
  p.c.destroy();
}

function test_touch_drag_keyframe() {
  var p = panel(sample);
  var ev;
  p.c.on("change", function (e) { ev = e; });
  var fader = findAttr(p.host, "data-fader", "A1");
  fire(fader, "pointerdown", { x: 10, y: 30 });
  windowObj.dispatch({ type: "pointermove", clientX: 10, clientY: 70 });
  windowObj.dispatch({ type: "pointerup", clientX: 10, clientY: 70 });
  assert(ev && ev.type === "keyframe", "touch drag records keyframe");
  assert(ev.args.value !== -1.5, "touch keyframe keeps the moved value");
  assert(ev.after.tracks[0].faderDb === -1.5, "touch returns the fader on release");
  p.c.destroy();
}

function test_commands_and_keys() {
  var p = panel(sample);
  var list = p.c.commands();
  assert(list.length >= 10, "commands listed");
  list.forEach(function (c) { assert(c.name && c.label && c.keys != null && c.args, "command fields"); });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  fire(p.c.rootEl, "keydown", { key: "2" });
  assert(ev.after.kind === "clip", "key 2 clip mixer");
  p.c.set(ev.after);
  p.c.command("select", { id: "A2" });
  p.c.set(ev.after);
  fire(p.c.rootEl, "keydown", { key: "ArrowUp" });
  assert(ev.after.tracks[1].faderDb > -8, "arrow raises focused fader");
  p.c.destroy();
}

function test_destroy_copy_kind() {
  var p = panel(sample);
  var g = p.c.get();
  g.tracks[0].faderDb = 9;
  assert(p.c.get().tracks[0].faderDb === -1.5, "get is a copy");
  p.c.destroy();
  p.c.set(sample);
  assert(p.c.get().tracks.length === 0, "set after destroy ignored");
}

function test_wrong_types() {
  var p = panel();
  p.c.set({ kind: 3, tracks: "no", master: 5, selected: "A1", time: -9 });
  var g = p.c.get();
  assert(g.kind === "track", "bad kind");
  assert(g.tracks.length === 0, "bad tracks");
  assert(g.time === 0, "negative time clamped");
  p.c.destroy();
}

function test_measure() {
  var p = panel(sample);
  var t = p.c.measureDraw();
  assert(typeof t === "number" && t >= 0, "measureDraw");
  p.c.destroy();
}

function test_meter_uses_box() {
  var p = panel(sample);
  var m = findAttr(p.host, "data-meter", "A1");
  assert(!!m, "meter exists");
  m._w = 24;
  m._h = 180;
  p.c.draw();
  assert(m.width === 24 && m.height === 180, "meter canvas follows the laid-out box");
  global.getComputedStyle = function () {
    return { getPropertyValue: function (name) { return name === "--ok" ? "#112233" : ""; } };
  };
  p.c.draw();
  assert(p.c._paint.ok === "#112233", "meter reads the ok colour from CSS");
  global.getComputedStyle = undefined;
  p.c.destroy();
}

function test_clip_wave() {
  var p = panel(sample);
  p.c.set({ kind: "clip", tracks: [{ id: "A1", name: "Dialogue", wave: [0, 0.5, -0.5, 0.2] }, sample.tracks[1]] });
  assert(p.c.get().tracks[0].wave.length === 4, "clip wave kept");
  var cv = findAttr(p.host, "data-wave", "A1");
  assert(!!cv && cv.style.display === "block", "clip mixer shows the waveform");
  p.c.command("setKind", { kind: "track" });
  p.c.set({ kind: "track", tracks: p.c.get().tracks });
  assert(findAttr(p.host, "data-wave", "A1").style.display === "none", "track mixer hides the waveform");
  p.c.destroy();
}

function test_read_automation() {
  var p = panel();
  p.c.set({
    time: 1,
    tracks: [{ id: "A1", faderDb: 0, automation: "read", keys: [{ time: 0, param: "fader", value: -12 }, { time: 2, param: "fader", value: 0 }] }]
  });
  var fader = findAttr(p.host, "data-fader", "A1");
  var mid = fader.children[0].style.top;
  p.c.set({
    time: 0,
    tracks: [{ id: "A1", faderDb: 0, automation: "read", keys: [{ time: 0, param: "fader", value: -12 }, { time: 2, param: "fader", value: 0 }] }]
  });
  var start = findAttr(p.host, "data-fader", "A1").children[0].style.top;
  assert(p.c.get().tracks[0].faderDb === 0, "stored fader stays");
  assert(mid !== start, "read mode moves the cap between keys");
  p.c.destroy();
}

[
  test_empty, test_nan_clamp, test_inf_fader, test_fader_scale, test_same_state,
  test_peak_from_state, test_automation_keyframe, test_sends_inserts,
  test_click_send_and_insert, test_send_drag, test_solo_does_not_mute_others, test_unicode_names, test_thirty_two_tracks,
  test_escape_and_drag, test_touch_drag_keyframe, test_commands_and_keys,
  test_destroy_copy_kind, test_wrong_types, test_measure, test_meter_uses_box, test_clip_wave, test_read_automation
].forEach(function (fn) {
  try { fn(); }
  catch (err) { failed++; console.log("FAIL: " + fn.name + " threw " + err.stack); }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
