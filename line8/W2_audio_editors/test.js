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
  this.value = "";
  this.width = 480;
  this.height = 220;
  this._w = 480;
  this._h = 220;
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
MiniNode.prototype.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; };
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
MiniNode.prototype.removeEventListener = function (type, fn) {
  this._listeners[type] = (this._listeners[type] || []).filter(function (f) { return f !== fn; });
};
MiniNode.prototype.dispatchEvent = function (ev) {
  ev.target = ev.target || this;
  (this._listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
  if (this.parentNode) this.parentNode.dispatchEvent(ev);
};
MiniNode.prototype.getBoundingClientRect = function () {
  return { left: 0, top: 0, width: this._w, height: this._h };
};
MiniNode.prototype.getContext = function () {
  return {
    setTransform: function () {}, fillRect: function () {}, beginPath: function () {},
    moveTo: function () {}, lineTo: function () {}, stroke: function () {}, arc: function () {},
    fill: function () {}, strokeRect: function () {}, fillStyle: "", strokeStyle: ""
  };
};

var windowObj = {
  _listeners: {},
  addEventListener: function (t, f) { if (!this._listeners[t]) this._listeners[t] = []; this._listeners[t].push(f); },
  removeEventListener: function (t, f) { this._listeners[t] = (this._listeners[t] || []).filter(function (x) { return x !== f; }); },
  dispatch: function (ev) { (this._listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); }); }
};
global.document = { createElement: function (tag) { return new MiniNode(tag); } };
global.devicePixelRatio = 1;
global.performance = { now: function () { return Date.now(); } };
global.addEventListener = function (t, f) { windowObj.addEventListener(t, f); };
global.removeEventListener = function (t, f) { windowObj.removeEventListener(t, f); };

vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));

function panel(state) {
  var host = new MiniNode("div");
  var c = DCUI.audio_editors(host);
  if (state) c.set(state);
  return { host: host, c: c };
}

function test_empty_nan() {
  var p = panel();
  p.c.set(null);
  assert(p.c.get().effect === "eq", "default eq");
  var input = { compressor: { ratio: NaN, threshold: -200 }, eq: { bands: [{ freq: -4, gain: 99, q: 0 }] } };
  var frozen = JSON.stringify(input);
  p.c.set(input);
  assert(JSON.stringify(input) === frozen, "no mutate");
  assert(p.c.get().compressor.ratio === 4, "NaN ratio default");
  assert(p.c.get().compressor.threshold === -60, "threshold clamp");
  assert(p.c.get().eq.bands[0].freq === 20, "freq min");
  assert(p.c.get().eq.bands[0].gain === 24, "gain max");
  assert(p.c.get().eq.bands[0].q === 0.1, "q min");
  p.c.destroy();
}

function test_eq_curve() {
  var bands = [{ freq: 1000, gain: 6, q: 1, type: "peak" }];
  var at = DCUI.audio_editors.eqGainAt(bands, 1000);
  var off = DCUI.audio_editors.eqGainAt(bands, 80);
  assert(at > 5, "peak near centre");
  assert(Math.abs(off) < 1, "far from peak near 0");
  var x = DCUI.audio_editors.freqToX(1000);
  var f = DCUI.audio_editors.xToFreq(x);
  assert(Math.abs(f - 1000) < 1, "freq map round trip");
}

function test_comp_curve() {
  var c = { threshold: -20, ratio: 1, knee: 0 };
  assert(DCUI.audio_editors.compOut(-10, c) === -10, "ratio 1 is straight");
  c.ratio = 4;
  var y = DCUI.audio_editors.compOut(-8, c);
  assert(y > -20 && y < -8, "ratio 4 reduces");
}

function test_bands_count() {
  var p = panel();
  p.c.set({ eq: { bands: [] } });
  assert(p.c.get().eq.bands.length === 0, "zero bands");
  p.c.set({ eq: { bands: [{ freq: 1000, gain: 1, q: 1 }] } });
  assert(p.c.get().eq.bands.length === 1, "one band");
  var many = [];
  var i;
  for (i = 0; i < 12; i++) many.push({ freq: 100 * (i + 1), gain: 0, q: 1 });
  p.c.set({ eq: { bands: many } });
  assert(p.c.get().eq.bands.length === 8, "max 8 bands");
  p.c.destroy();
}

function test_bypass_preset_param() {
  var p = panel();
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setBypass", { effect: "gate", bypass: true });
  assert(ev.after.bypass.gate === true, "bypass gate");
  p.c.command("setParam", { effect: "reverb", key: "mix", value: 0.5 });
  assert(ev.after.reverb.mix === 0.5, "reverb mix");
  p.c.command("loadPreset", { name: "Punch" });
  assert(ev.after.effect === "compressor", "preset switches effect");
  assert(ev.after.compressor.ratio === 3, "preset ratio");
  p.c.destroy();
}

function test_all_effects() {
  var p = panel();
  ["eq", "compressor", "limiter", "gate", "reverb", "deesser"].forEach(function (ef) {
    p.c.command("setEffect", { effect: ef });
    p.c.set(p.c.get());
    p.c.command("setEffect", { effect: ef });
  });
  p.c.set({ effect: "deesser", deesser: { freq: 7000, threshold: -20, range: -6 }, spectrum: [0.1, 0.4, 0.2] });
  assert(p.c.get().deesser.freq === 7000, "deesser");
  p.c.set({ effect: "limiter", limiter: { ceiling: -0.5, release: 40, gr: 3 } });
  assert(p.c.get().limiter.gr === 3, "limiter gr");
  p.c.destroy();
}

function test_escape_and_keys() {
  var p = panel();
  p.c.set({ effect: "eq" });
  var events = [];
  p.c.on("change", function (e) { events.push(e); });
  var band = p.c.get().eq.bands[2];
  var x = DCUI.audio_editors.freqToX(band.freq) * 480;
  var y = (0.5 - band.gain / 24) * 220;
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: x, clientY: y, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: x + 20, clientY: y - 10 });
  p.c.rootEl.dispatchEvent({ type: "keydown", target: p.c.rootEl, key: "Escape", bubbles: true });
  windowObj.dispatch({ type: "pointerup", clientX: x + 20, clientY: y - 10 });
  assert(events.length === 0, "escape cancels eq drag");
  p.c.rootEl.dispatchEvent({ type: "keydown", target: p.c.rootEl, key: "2", bubbles: true });
  assert(events.length === 1 && events[0].after.effect === "compressor", "key 2 compressor");
  p.c.destroy();
}

function test_alt_drag_q() {
  var p = panel();
  p.c.set({ effect: "eq" });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  var band = p.c.get().eq.bands[2];
  var x = DCUI.audio_editors.freqToX(band.freq) * 480;
  var y = (0.5 - band.gain / 24) * 220;
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: x, clientY: y, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: x, clientY: 40, altKey: true });
  windowObj.dispatch({ type: "pointerup", clientX: x, clientY: 40, altKey: true });
  assert(ev && ev.after.eq.bands[2].q !== band.q, "alt drag changes Q");
  p.c.destroy();
}

function test_commands_destroy() {
  var p = panel();
  var list = p.c.commands();
  assert(list.length >= 5, "commands");
  list.forEach(function (c) { assert(c.name && c.label && c.keys != null && c.args, "fields"); });
  var g = p.c.get();
  g.effect = "gate";
  assert(p.c.get().effect === "eq", "copy");
  p.c.destroy();
  p.c.set({ effect: "gate" });
  assert(p.c.get().effect === "eq", "destroy");
}

function test_gate_gr() {
  var p = panel();
  p.c.set({ effect: "gate", gate: { gr: 12 } });
  assert(p.c.get().gate.gr === 12, "gate gr kept");
  p.c.set({ gate: { gr: 99 } });
  assert(p.c.get().gate.gr === 36, "gate gr clamped");
  p.c.destroy();
}

function test_eq_hit_matches_draw_scale() {
  var p = panel();
  p.c.set({ effect: "eq", eq: { bands: [{ freq: 1000, gain: 12, q: 1, type: "peak" }] } });
  var ev = null;
  p.c.on("change", function (e) { ev = e; });
  var x = DCUI.audio_editors.freqToX(1000) * 480;
  var yDraw = (0.5 - 12 / 24) * 220;
  var yOldWrong = (0.5 - 12 / 48) * 220;
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: x, clientY: yOldWrong, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: x, clientY: yOldWrong - 8 });
  windowObj.dispatch({ type: "pointerup", clientX: x, clientY: yOldWrong - 8 });
  assert(!ev, "old gain/48 hit point is not the drawn handle");
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: x, clientY: yDraw, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: x, clientY: yDraw - 10 });
  windowObj.dispatch({ type: "pointerup", clientX: x, clientY: yDraw - 10 });
  assert(ev && ev.after.eq.bands[0].gain !== 12, "drawn handle at gain/24 can be dragged");
  p.c.destroy();
}

function test_wrong_effect() {
  var p = panel();
  p.c.set({ effect: "flanger", spectrum: "no" });
  assert(p.c.get().effect === "eq", "bad effect");
  assert(p.c.get().spectrum.length === 0, "bad spectrum");
  p.c.destroy();
}

function editorListeners(type) {
  return (windowObj._listeners[type] || []).length;
}

function test_destroy_unbinds_window() {
  var before = editorListeners("pointermove") + editorListeners("pointerup");
  var p = panel();
  p.c.set({ effect: "eq" });
  assert(editorListeners("pointermove") + editorListeners("pointerup") === before, "idle editor binds no window drag listeners");
  var band = p.c.get().eq.bands[2];
  var x = DCUI.audio_editors.freqToX(band.freq) * 480;
  var y = (0.5 - band.gain / 24) * 220;
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: x, clientY: y, bubbles: true });
  assert(editorListeners("pointermove") > before, "drag binds window move");
  p.c.destroy();
  assert(editorListeners("pointermove") + editorListeners("pointerup") === before, "destroy leaves no window drag listener");
}

function test_two_instances_drag_isolated() {
  var a = panel();
  var b = panel();
  a.c.set({ effect: "eq" });
  b.c.set({ effect: "eq" });
  var band = a.c.get().eq.bands[2];
  var x = DCUI.audio_editors.freqToX(band.freq) * 480;
  var y = (0.5 - band.gain / 24) * 220;
  var beforeB = b.c.get().eq.bands[2].gain;
  a.c.canvas.dispatchEvent({ type: "pointerdown", target: a.c.canvas, clientX: x, clientY: y, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: x + 20, clientY: y - 10 });
  windowObj.dispatch({ type: "pointerup", clientX: x + 20, clientY: y - 10 });
  assert(b.c.get().eq.bands[2].gain === beforeB, "second editor ignores the first drag");
  a.c.destroy();
  b.c.destroy();
}

[
  test_empty_nan, test_eq_curve, test_comp_curve, test_bands_count, test_bypass_preset_param,
  test_all_effects, test_escape_and_keys, test_alt_drag_q, test_commands_destroy, test_gate_gr, test_eq_hit_matches_draw_scale, test_wrong_effect,
  test_destroy_unbinds_window, test_two_instances_drag_isolated
].forEach(function (fn) {
  try { fn(); }
  catch (err) { failed++; console.log("FAIL: " + fn.name + " threw " + err.stack); }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
