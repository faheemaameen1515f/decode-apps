"use strict";

var fs = require("fs");
var path = require("path");
var vm = require("vm");

var failed = 0, passed = 0;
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
  this.src = "";
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); if (k === "class") this.className = String(v); };
MiniNode.prototype.getAttribute = function (k) {
  if (k === "class") return this.className;
  return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null;
};
MiniNode.prototype.appendChild = function (c) { c.parentNode = this; this.children.push(c); return c; };
Object.defineProperty(MiniNode.prototype, "innerHTML", {
  get: function () { return ""; },
  set: function (v) { if (v === "") this.children = []; }
});
Object.defineProperty(MiniNode.prototype, "textContent", {
  get: function () { return this._text; },
  set: function (v) { this._text = String(v); }
});
MiniNode.prototype.addEventListener = function (type, fn) {
  if (!this._listeners[type]) this._listeners[type] = [];
  this._listeners[type].push(fn);
};
MiniNode.prototype.removeEventListener = function () {};
MiniNode.prototype.dispatchEvent = function (ev) {
  ev.target = ev.target || this;
  (this._listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
  if (this.parentNode) this.parentNode.dispatchEvent(ev);
};

global.document = { createElement: function (tag) { return new MiniNode(tag); } };
global.performance = { now: function () { return Date.now(); } };
var windowObj = {
  _listeners: {},
  addEventListener: function (type, fn) {
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push(fn);
  },
  removeEventListener: function (type, fn) {
    this._listeners[type] = (this._listeners[type] || []).filter(function (f) { return f !== fn; });
  }
};
global.addEventListener = function (t, f) { windowObj.addEventListener(t, f); };
global.removeEventListener = function (t, f) { windowObj.removeEventListener(t, f); };
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));

function cams(n) {
  var a = [], i;
  for (i = 0; i < n; i++) a.push({ id: "c" + i, name: i === 0 ? "कैमरा" : "Cam " + (i + 1), picture: "" });
  return a;
}
function panel(state) {
  var host = new MiniNode("div");
  var c = DCUI.multicam_viewer(host);
  if (state) c.set(state);
  return { host: host, c: c };
}

function test_empty_and_cap() {
  var p = panel();
  p.c.set(null);
  assert(p.c.get().cameras.length === 0, "empty");
  p.c.set({ cameras: cams(10), program: 8 });
  assert(p.c.get().cameras.length === 9, "cap 9");
  assert(p.c.get().cameras[0].name === "कैमरा", "Hindi name");
  p.c.destroy();
}

function test_switch_and_record() {
  var p = panel();
  p.c.set({ cameras: cams(4), playing: true, recording: true, time: 2.5, followAudio: true });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("switchCamera", { camera: 2 });
  assert(ev.after.program === 2, "program");
  assert(ev.after.audio === 2, "audio follows");
  assert(ev.after.cuts.length === 1 && ev.after.cuts[0].time === 2.5, "cut recorded");
  p.c.set(ev.after);
  p.c.command("switchCamera", { camera: 8 });
  assert(p.c.get().program === 2, "out of range ignored");
  p.c.destroy();
}

function test_audio_independent() {
  var p = panel();
  p.c.set({ cameras: cams(3), followAudio: false, audio: 1, program: 0 });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("switchCamera", { camera: 2 });
  assert(ev.after.program === 2, "video switch");
  assert(ev.after.audio === 1, "audio stays");
  p.c.command("setAudio", { camera: 0 });
  assert(ev.after.audio === 0, "set audio");
  p.c.destroy();
}

function test_change_cut() {
  var p = panel();
  p.c.set({ cameras: cams(3), cuts: [{ time: 1, camera: 0 }, { time: 4, camera: 1 }] });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("changeCut", { index: 1, camera: 2, time: 3.5 });
  assert(ev.after.cuts[1].time === 3.5, "cuts re-sorted");
  assert(ev.after.cuts[1].camera === 2, "cut camera changed");
  p.c.destroy();
}

function test_no_record_when_off() {
  var p = panel();
  p.c.set({ cameras: cams(2), recording: false, time: 1 });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("switchCamera", { camera: 1 });
  assert(ev.after.cuts.length === 0, "no cut when not recording");
  p.c.destroy();
}

function test_no_cut_when_paused() {
  var p = panel();
  p.c.set({ cameras: cams(3), playing: false, recording: true, time: 1 });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("switchCamera", { camera: 1 });
  assert(ev.after.program === 1, "paused switch still changes program");
  assert(ev.after.cuts.length === 0, "paused switch does not record a cut");
  p.c.destroy();
}

function test_cut_drag() {
  var p = panel();
  p.c.set({ cameras: cams(2), cuts: [{ time: 1, camera: 0 }] });
  var row = p.c.cutsEl.children[0];
  assert(!!row, "cut row");
  var ev;
  p.c.on("change", function (e) { ev = e; });
  row.dispatchEvent({ type: "pointerdown", target: row, clientX: 10, clientY: 4, bubbles: true });
  p.c.set(ev.after);
  p.c.rootEl.dispatchEvent({ type: "pointermove", target: p.c.rootEl, clientX: 50, clientY: 4, bubbles: true });
  p.c.rootEl.dispatchEvent({ type: "pointerup", target: p.c.rootEl, clientX: 50, clientY: 4, bubbles: true });
  assert(ev && ev.type === "changeCut", "cut drag emits changeCut");
  assert(ev.after.cuts[0].time > 1, "cut drag moves time later");
  p.c.destroy();
}

function test_keys() {
  var p = panel();
  p.c.set({ cameras: cams(4), recording: true, time: 1 });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.rootEl.dispatchEvent({ type: "keydown", target: p.c.rootEl, key: "3", bubbles: true, preventDefault: function () {} });
  assert(ev.after.program === 2, "key 3");
  p.c.set(ev.after);
  p.c.rootEl.dispatchEvent({ type: "keydown", target: p.c.rootEl, key: "r", bubbles: true, preventDefault: function () {} });
  assert(ev.after.recording === false, "R toggles record");
  p.c.destroy();
}

function test_input_copy_destroy() {
  var input = { cameras: cams(2), program: 1 };
  var frozen = JSON.stringify(input);
  var p = panel();
  p.c.set(input);
  assert(JSON.stringify(input) === frozen, "no mutate");
  var g = p.c.get();
  g.program = 0;
  assert(p.c.get().program === 1, "copy");
  var list = p.c.commands();
  assert(list.length >= 8, "commands");
  p.c.destroy();
  p.c.set({ cameras: cams(2) });
  assert(p.c.get().cameras.length === 0, "destroy");
}

function test_delete_cut_command() {
  var p = panel();
  p.c.set({ cameras: cams(2), cuts: [{ time: 1, camera: 0 }, { time: 2, camera: 1 }], selectedCut: 0 });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  var names = p.c.commands().map(function (c) { return c.name; });
  assert(names.indexOf("deleteCut") >= 0, "deleteCut listed");
  p.c.command("deleteCut", { index: 0 });
  assert(ev && ev.type === "deleteCut" && ev.after.cuts.length === 1, "deleteCut removes one");
  assert(ev.args.index === 0, "deleteCut keeps the index");
  p.c.destroy();
}

function test_wrong_types() {
  var p = panel();
  p.c.set({ cameras: "no", cuts: 4, program: NaN, time: -2 });
  var g = p.c.get();
  assert(g.cameras.length === 0 && g.cuts.length === 0, "bad arrays");
  assert(g.time === 0, "neg time");
  p.c.destroy();
}

function test_destroy_unbinds_window() {
  var before = (windowObj._listeners.pointermove || []).length + (windowObj._listeners.pointerup || []).length;
  var p = panel();
  p.c.set({ cameras: cams(2), cuts: [{ time: 1, camera: 0 }] });
  assert((windowObj._listeners.pointermove || []).length + (windowObj._listeners.pointerup || []).length === before, "idle viewer binds no window drag listeners");
  p.c.destroy();
  assert((windowObj._listeners.pointermove || []).length + (windowObj._listeners.pointerup || []).length === before, "destroy leaves no window drag listener");
}

[
  test_empty_and_cap, test_switch_and_record, test_audio_independent, test_change_cut, test_cut_drag, test_no_cut_when_paused,
  test_no_record_when_off, test_keys, test_input_copy_destroy, test_delete_cut_command, test_wrong_types,
  test_destroy_unbinds_window
].forEach(function (fn) {
  try { fn(); }
  catch (err) { failed++; console.log("FAIL: " + fn.name + " threw " + err.stack); }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
