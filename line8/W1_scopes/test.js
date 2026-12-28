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
  this.width = 640;
  this.height = 320;
  this._w = 640;
  this._h = 360;
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
MiniNode.prototype.getAttribute = function (k) { return this.attrs[k] || null; };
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
};
MiniNode.prototype.getBoundingClientRect = function () {
  return { left: 0, top: 0, width: this._w, height: this._h };
};
MiniNode.prototype.getContext = function () {
  return {
    setTransform: function () {}, fillRect: function () {}, fillText: function () {},
    beginPath: function () {}, moveTo: function () {}, lineTo: function () {}, stroke: function () {},
    save: function () {}, restore: function () {}, rect: function () {}, clip: function () {},
    createImageData: function (w, h) { return { width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }; },
    putImageData: function () {}, drawImage: function () {},
    fillStyle: "", strokeStyle: ""
  };
};

global.document = { createElement: function (tag) { return new MiniNode(tag); } };
global.devicePixelRatio = 1;
global.performance = { now: function () { return Date.now(); } };

vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));

function solid(w, h, r, g, b, bytes) {
  var data = [];
  var i, n = w * h;
  for (i = 0; i < n; i++) {
    if (bytes) { data.push(r, g, b); }
    else { data.push(r, g, b); }
  }
  return { width: w, height: h, data: data, bytes: !!bytes };
}

function test_empty() {
  var a = DCUI.scopes.analyse(null);
  assert(a.count === 0, "empty count");
  a = DCUI.scopes.analyse({ width: 0, height: 0, data: [] });
  assert(a.count === 0, "zero size");
}

function test_one_pixel() {
  var img = { width: 1, height: 1, data: [1, 1, 1], bytes: false };
  var a = DCUI.scopes.analyse(img);
  assert(a.count === 1, "one pixel");
  assert(a.clipHigh === 1, "white clips high");
  var s = DCUI.scopes.sampleAt(img, 0, 0);
  assert(s && Math.abs(s.ire - 100) < 0.2, "white IRE 100");
}

function test_grey_vector_centre() {
  var img = solid(8, 8, 0.5, 0.5, 0.5, false);
  var a = DCUI.scopes.analyse(img);
  var cx = 128, cy = 128;
  var hit = 0, y, x;
  for (y = cy - 2; y <= cy + 2; y++) for (x = cx - 2; x <= cx + 2; x++) hit += a.vec[y * 256 + x];
  assert(hit === 64, "grey sits near vectorscope centre, got " + hit);
}

function test_bytes_and_float() {
  var f = DCUI.scopes.analyse(solid(4, 4, 0.25, 0.5, 0.75, false));
  var b = DCUI.scopes.analyse(solid(4, 4, 64, 128, 191, true));
  assert(f.count === 16 && b.count === 16, "both formats count");
  assert(f.histG[128] === 16, "float green bin");
}

function test_nan_skipped() {
  var img = { width: 2, height: 1, data: [NaN, 0, 0, 0.2, 0.2, 0.2], bytes: false };
  var a = DCUI.scopes.analyse(img);
  assert(a.count === 1, "NaN pixel skipped");
}

function test_input_not_mutated() {
  var img = solid(3, 2, 0.1, 0.2, 0.3, false);
  var frozen = JSON.stringify(img);
  DCUI.scopes.analyse(img);
  assert(JSON.stringify(img) === frozen, "analyse does not mutate");
}

function test_same_input() {
  var img = solid(6, 5, 0.3, 0.4, 0.5, false);
  var a = DCUI.scopes.analyse(img);
  var b = DCUI.scopes.analyse(img);
  assert(a.histY.join(",") === b.histY.join(","), "same histogram");
}

function test_wrong_length() {
  var a = DCUI.scopes.analyse({ width: 10, height: 10, data: [0, 0, 0] });
  assert(a.count === 0, "short data ignored");
}

function test_clip_low() {
  var a = DCUI.scopes.analyse(solid(2, 2, 0, 0, 0, false));
  assert(a.clipLow === 4, "black clips low");
}

function test_layout_and_commands() {
  var host = new MiniNode("div");
  var c = DCUI.scopes(host);
  c.set({ layout: ["waveform", "histogram"], image: solid(4, 4, 0.4, 0.4, 0.4, false) });
  assert(c.get().layout.length === 2, "layout 2");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setLayout", { layout: ["waveform", "parade", "vector", "histogram"] });
  assert(c.get().layout.length === 2, "command waits for set");
  assert(ev && ev.after.layout.length === 4, "layout 4 in event");
  c.set(ev.after);
  assert(c.get().layout.length === 4, "layout 4");
  c.command("setMode", { mode: "luma" });
  assert(c.get().mode !== "luma", "mode waits for set");
  c.set(ev.after);
  assert(c.get().mode === "luma", "luma mode");
  var list = c.commands();
  assert(list.length >= 3, "commands");
  c.destroy();
  c.set({ layout: ["parade"] });
  assert(c.get().layout[0] === "waveform", "destroy");
}

function test_sample_clamp() {
  var img = solid(4, 4, 0.2, 0.3, 0.4, false);
  var s = DCUI.scopes.sampleAt(img, 99, -3);
  assert(s.x === 3 && s.y === 0, "sample clamps");
}

function test_hover_reads_scope() {
  var host = new MiniNode("div");
  var c = DCUI.scopes(host);
  c.set({ layout: ["waveform"], image: solid(4, 4, 0.5, 0.5, 0.5, false) });
  c.canvas.dispatchEvent({ type: "pointermove", target: c.canvas, clientX: 100, clientY: 40 });
  var h = c.get().hover;
  assert(h && h.scope === "waveform", "hover names the scope");
  assert(h.ire >= 0 && h.ire <= 100, "hover IRE from the plot");
  c.destroy();
}

function test_hover_does_not_write_state() {
  var host = new MiniNode("div");
  var c = DCUI.scopes(host);
  var input = { layout: ["waveform"], image: solid(4, 4, 0.5, 0.5, 0.5, false), hover: null };
  var snap = JSON.stringify(input);
  c.set(input);
  c.canvas.dispatchEvent({ type: "pointermove", target: c.canvas, clientX: 100, clientY: 40 });
  assert(JSON.stringify(input) === snap, "hover does not mutate input");
  assert(c.get().hover && c.get().hover.scope === "waveform", "hover still readable");
  c.destroy();
}

function test_command_layout_invalid() {
  var host = new MiniNode("div");
  var c = DCUI.scopes(host);
  c.set({ layout: ["waveform"] });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setLayout", { layout: ["bogus"] });
  assert(ev && ev.after.layout.length >= 1, "invalid layout cleaned in event");
  assert(c.get().layout[0] === "waveform", "get stays until set");
  c.destroy();
}

function test_analyse_independent() {
  var a = DCUI.scopes.analyse(solid(2, 2, 0.2, 0.2, 0.2, false));
  var b = DCUI.scopes.analyse(solid(2, 2, 0.8, 0.8, 0.8, false));
  assert(a.histY !== b.histY, "separate bins");
  assert(a.count === 4 && b.count === 4, "both counted");
}

function test_speed_480() {
  var w = 480, h = 270;
  var data = new Array(w * h * 3);
  var i;
  for (i = 0; i < data.length; i++) data[i] = (i % 255) / 255;
  var img = { width: w, height: h, data: data, bytes: false };
  DCUI.scopes.analyse(img);
  var t0 = Date.now();
  var a = DCUI.scopes.analyse(img);
  var t1 = Date.now();
  assert(a.count === w * h, "full count");
  assert(t1 - t0 < 12, "480x270 analyse under 12 ms, got " + (t1 - t0));
}

function test_analyse_reuse_same_bins() {
  var img = solid(8, 4, 0.2, 0.4, 0.6, false);
  var bins = DCUI.scopes.analyse(img);
  var first = bins.histY[Math.round(0.2 * 0.2126 * 255 + 0.4 * 0.7152 * 255 + 0.6 * 0.0722 * 255)];
  var again = DCUI.scopes.analyse(img, bins);
  assert(again === bins, "reuse returns the same bins object");
  assert(again.count === 32, "reuse recounts");
  var img2 = solid(8, 4, 1, 1, 1, false);
  DCUI.scopes.analyse(img2, bins);
  assert(bins.clipHigh === 32, "reuse clears old bins");
  assert(first >= 0, "first hist kept a number");
}

[
  test_empty, test_one_pixel, test_grey_vector_centre, test_bytes_and_float,
  test_nan_skipped, test_input_not_mutated, test_same_input, test_wrong_length,
  test_clip_low, test_layout_and_commands, test_sample_clamp, test_hover_reads_scope, test_hover_does_not_write_state, test_command_layout_invalid, test_analyse_independent, test_speed_480,
  test_analyse_reuse_same_bins
].forEach(function (fn) {
  try { fn(); }
  catch (err) { failed++; console.log("FAIL: " + fn.name + " threw " + err.stack); }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
