"use strict";

var fs = require("fs");
var path = require("path");
var vm = require("vm");

var failed = 0;
var passed = 0;

function assert(cond, msg) {
  if (cond) {
    passed++;
  } else {
    failed++;
    console.log("FAIL: " + msg);
  }
}

function almost(a, b, eps) {
  return Math.abs(a - b) <= (eps == null ? 1e-6 : eps);
}

/* Minimal DOM so the panel can run under node test.js with no packages. */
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
  this.width = 300;
  this.height = 150;
  this._w = 0;
  this._h = 0;
  this.src = "";
}
MiniNode.prototype.setAttribute = function (k, v) {
  this.attrs[k] = String(v);
  if (k === "class") this.className = String(v);
};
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
  get: function () { return this._html || ""; },
  set: function (v) {
    this._html = String(v);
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
  var list = this._listeners[type] || [];
  this._listeners[type] = list.filter(function (f) { return f !== fn; });
};
MiniNode.prototype.dispatchEvent = function (ev) {
  ev.target = ev.target || this;
  var list = (this._listeners[ev.type] || []).slice();
  var i;
  for (i = 0; i < list.length; i++) list[i](ev);
  if (this.parentNode && ev.bubbles !== false) this.parentNode.dispatchEvent(ev);
  return true;
};
MiniNode.prototype.getBoundingClientRect = function () {
  var w = this._w || (this.tagName === "CANVAS" ? 140 : 200);
  var h = this._h || (this.tagName === "CANVAS" ? 140 : 24);
  if (this.className === "dc-cp-curve") { w = 360; h = 220; }
  if (this.className === "dc-cp-track" || this.className === "dc-cp-wipe-track" || this.className === "dc-cp-luma") { w = 200; h = 10; }
  if (this.getAttribute && this.getAttribute("data-hsl")) { w = 360; h = 28; }
  return { left: 0, top: 0, width: w, height: h, right: w, bottom: h };
};
MiniNode.prototype.getContext = function () {
  var ctx = {
    canvas: this,
    fillStyle: "#000",
    strokeStyle: "#000",
    lineWidth: 1,
    font: "",
    textAlign: "left",
    textBaseline: "alphabetic",
    globalAlpha: 1,
    setTransform: function () {},
    clearRect: function () {},
    fillRect: function () {},
    strokeRect: function () {},
    beginPath: function () {},
    closePath: function () {},
    moveTo: function () {},
    lineTo: function () {},
    arc: function () {},
    fill: function () {},
    stroke: function () {},
    save: function () {},
    restore: function () {},
    clip: function () {},
    rect: function () {},
    fillText: function () {},
    drawImage: function () {},
    measureText: function (s) { return { width: String(s).length * 7 }; },
    createLinearGradient: function () { return { addColorStop: function () {} }; },
    createRadialGradient: function () { return { addColorStop: function () {} }; }
  };
  return ctx;
};
MiniNode.prototype.focus = function () { document.activeElement = this; };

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
    var list = this._listeners[type] || [];
    this._listeners[type] = list.filter(function (f) { return f !== fn; });
  },
  dispatch: function (ev) {
    var list = (this._listeners[ev.type] || []).slice();
    var i;
    for (i = 0; i < list.length; i++) list[i](ev);
  }
};

global.document = document;
global.window = windowObj;
global.devicePixelRatio = 1;
global.performance = windowObj.performance;
global.addEventListener = function (t, f) { windowObj.addEventListener(t, f); };
global.removeEventListener = function (t, f) { windowObj.removeEventListener(t, f); };

var code = fs.readFileSync(path.join(__dirname, "component.js"), "utf8");
vm.runInThisContext(code);

function makeHost() {
  var host = new MiniNode("div");
  host._w = 420;
  host._h = 640;
  return host;
}

function panel(state) {
  var host = makeHost();
  var c = DCUI.color_panel(host, {});
  if (state) c.set(state);
  return { host: host, c: c };
}

function fire(node, type, extra) {
  var ev = {
    type: type,
    target: node,
    clientX: extra && extra.x != null ? extra.x : 10,
    clientY: extra && extra.y != null ? extra.y : 10,
    key: extra && extra.key,
    shiftKey: extra && extra.shiftKey,
    bubbles: true,
    preventDefault: function () {}
  };
  node.dispatchEvent(ev);
  return ev;
}

function test_empty_and_null_state() {
  var p = panel();
  p.c.set(null);
  var g = p.c.get();
  assert(g.section === "wheels", "null state uses default section");
  assert(g.basic.saturation === 100, "null state default saturation");
  p.c.set({});
  assert(p.c.get().wheels.midtones.x === 0, "empty object wheels at centre");
  p.c.destroy();
}

function test_nan_and_huge_values() {
  var p = panel();
  var input = {
    basic: { temperature: NaN, tint: Infinity, exposure: -400, contrast: "nope", saturation: 1e9 },
    wheels: { shadows: { x: 50, y: -50, luma: 9 }, midtones: { x: NaN, y: 0, luma: -8 } },
    wipe: { position: -3, mode: "wipe", enabled: true },
    lookIntensity: 4
  };
  var frozen = JSON.stringify(input);
  p.c.set(input);
  var g = p.c.get();
  assert(JSON.stringify(input) === frozen, "set does not mutate input");
  assert(g.basic.temperature === 0, "NaN temperature becomes 0");
  assert(g.basic.tint === 0, "Infinity tint becomes default");
  assert(g.basic.exposure === -5, "exposure clamped");
  assert(g.basic.saturation === 200, "saturation clamped");
  var r = Math.sqrt(g.wheels.shadows.x * g.wheels.shadows.x + g.wheels.shadows.y * g.wheels.shadows.y);
  assert(r <= 1 + 1e-9, "wheel stays inside rim");
  assert(g.wheels.shadows.luma === 1, "luma clamped");
  assert(g.wheels.midtones.luma === -1, "negative luma clamped");
  assert(g.wipe.position === 0, "wipe clamped to 0");
  assert(g.lookIntensity === 1, "look intensity clamped");
  p.c.destroy();
}

function test_same_state_same_get() {
  var p = panel();
  var s = DCUI.color_panel.defaultState();
  s.basic.exposure = 0.4;
  p.c.set(s);
  var a = JSON.stringify(p.c.get());
  p.c.set(s);
  var b = JSON.stringify(p.c.get());
  assert(a === b, "same state gives same get");
  p.c.destroy();
}

function test_curves_clean() {
  var p = panel();
  p.c.set({
    curves: {
      active: "rgb",
      rgb: [{ x: 0.8, y: 0.9 }, { x: 0.2, y: 0.1 }, { x: 0.2, y: 0.3 }, { x: NaN, y: 1 }, { x: 2, y: -1 }],
      r: [],
      hueHue: "bad"
    }
  });
  var g = p.c.get();
  assert(g.curves.rgb[0].x === 0 && g.curves.rgb[g.curves.rgb.length - 1].x === 1, "tone curve keeps ends");
  var i, sorted = true;
  for (i = 1; i < g.curves.rgb.length; i++) if (g.curves.rgb[i].x < g.curves.rgb[i - 1].x) sorted = false;
  assert(sorted, "curve points sorted");
  assert(g.curves.r.length === 2, "empty red curve becomes default");
  assert(g.curves.hueHue.length === 2, "wrong type hue curve becomes default");
  p.c.destroy();
}

function test_curve_eval_monotone() {
  var pts = [{ x: 0, y: 0 }, { x: 0.3, y: 0.2 }, { x: 0.7, y: 0.8 }, { x: 1, y: 1 }];
  var y1 = DCUI.color_panel.evalCurve(pts, 0.5, false);
  assert(y1 >= 0.2 && y1 <= 0.8, "monotone curve stays between neighbours");
  var y0 = DCUI.color_panel.evalCurve(pts, 0, false);
  var y2 = DCUI.color_panel.evalCurve(pts, 1, false);
  assert(almost(y0, 0) && almost(y2, 1), "curve ends match");
  var one = DCUI.color_panel.evalCurve([{ x: 0.4, y: 0.6 }], 0.1, false);
  assert(almost(one, 0.6), "single point curve is flat");
}

function test_hue_wrap_cubic() {
  var pts = [{ x: 0.2, y: 0.2 }, { x: 0.5, y: 0.8 }, { x: 0.8, y: 0.3 }];
  var y = DCUI.color_panel.evalCurve(pts, 0.05, true);
  var linear = 0.3 + (0.2 - 0.3) * ((0.05 + 1 - 0.8) / 0.4);
  assert(y >= 0.2 && y <= 0.3, "wrap stays between end values, got " + y);
  assert(Math.abs(y - linear) > 1e-4, "wrap is cubic, not the old straight line");
}

function test_wheel_command_and_reset() {
  var p = panel();
  var events = [];
  p.c.on("change", function (e) { events.push(e); });
  p.c.command("setWheel", { wheel: "shadows", x: 0.3, y: -0.2, luma: 0.1 });
  assert(events.length === 1, "command emits change");
  assert(events[0].type === "setWheel", "event type is command name");
  assert(events[0].before.wheels.shadows.x === 0, "before keeps old wheel");
  assert(almost(events[0].after.wheels.shadows.x, 0.3), "after has new x");
  assert(p.c.get().wheels.shadows.x === 0, "state waits for set");
  p.c.set(events[0].after);
  assert(almost(p.c.get().wheels.shadows.x, 0.3), "set applies after");
  p.c.command("setWheel", { wheel: "highlights", x: 2, y: 0, luma: 0 });
  var after = events[events.length - 1].after;
  var rad = Math.sqrt(after.wheels.highlights.x * after.wheels.highlights.x + after.wheels.highlights.y * after.wheels.highlights.y);
  assert(rad <= 1 + 1e-9, "command clamps wheel to rim");
  p.c.set(after);
  p.c.command("resetWheel", { wheel: "highlights" });
  assert(events[events.length - 1].after.wheels.highlights.x === 0, "reset wheel");
  assert(p.c.get().wheels.shadows.x !== 0, "reset one wheel leaves the other");
  p.c.destroy();
}

function test_hsl_wrap_and_order() {
  var p = panel();
  p.c.set({ hsl: { hue: { lo: 0.9, hi: 0.1, loSoft: 0.85, hiSoft: 0.15 }, sat: { lo: 0.8, hi: 0.2, loSoft: 0.9, hiSoft: 0.1 } } });
  var g = p.c.get();
  assert(g.hsl.hue.lo === 0.9 && g.hsl.hue.hi === 0.1, "hue wrap is kept");
  assert(g.hsl.sat.lo <= g.hsl.sat.hi, "sat range ordered");
  assert(g.hsl.sat.loSoft <= g.hsl.sat.lo, "sat soft low stays outside");
  p.c.command("setHslInvert", { invert: true });
  var ev = null;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setHslInvert", { invert: true });
  assert(ev.after.hsl.invert === true, "invert flag");
  assert(ev.after.hsl.hue.lo === 0.9, "invert does not move handles");
  p.c.destroy();
}

function test_looks_unicode_and_empty() {
  var p = panel();
  p.c.set({ looks: [] });
  assert(p.c.get().looks.length === 0, "empty looks");
  p.c.set({
    looks: [
      { id: "a", name: "दिन", thumb: "" },
      { id: "b", name: "Look 🎬", thumb: "" }
    ],
    lookId: "a"
  });
  var g = p.c.get();
  assert(g.looks[0].name === "दिन", "Hindi look name kept");
  assert(g.looks[1].name.indexOf("🎬") >= 0, "emoji look name kept");
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("applyLook", { id: "b" });
  assert(ev.after.lookId === "b", "apply look");
  p.c.destroy();
}

function test_eyedropper() {
  var p = panel();
  p.c.set({ section: "curves", curves: { active: "rgb" }, sample: { r: 0.8, g: 0.2, b: 0.1 } });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("eyedrop", {});
  assert(ev && ev.after.curves.rgb.length >= 3, "eyedropper adds a point from sample");
  var beforeLen = p.c.get().curves.rgb.length;
  p.c.set({ section: "curves", curves: { active: "rgb" } });
  ev = null;
  p.c.command("eyedrop", { r: NaN, g: 0, b: 0 });
  assert(ev && ev.after.curves.rgb.length === beforeLen || (ev && ev.after.curves.rgb.length === 2), "NaN sample does not add a wild point");
  p.c.destroy();
}

function test_delete_curve_ends() {
  var p = panel();
  p.c.set({ curves: { active: "rgb", rgb: [{ x: 0, y: 0 }, { x: 0.5, y: 0.6 }, { x: 1, y: 1 }] } });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("deleteCurvePoint", { curve: "rgb", index: 0 });
  assert(ev.after.curves.rgb[0].x === 0, "cannot delete first tone point");
  p.c.command("deleteCurvePoint", { curve: "rgb", index: 1 });
  assert(ev.after.curves.rgb.length === 2, "middle point can be deleted");
  p.c.destroy();
}

function test_wipe_and_commands_list() {
  var p = panel();
  var list = p.c.commands();
  assert(list.length >= 10, "commands listed");
  var names = {};
  list.forEach(function (c) { names[c.name] = 1; assert(c.label && c.keys != null, "command has label and keys"); });
  ["setSection", "setWheel", "setWipe", "applyLook", "eyedrop"].forEach(function (n) {
    assert(names[n], "has command " + n);
  });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setWipe", { enabled: true, position: 1.7, mode: "wipe" });
  assert(ev.after.wipe.position === 1, "wipe position clamped");
  p.c.command("setWipe", { mode: "before" });
  assert(ev.after.wipe.mode === "before", "before mode");
  p.c.destroy();
}

function test_escape_cancels_drag() {
  var p = panel();
  p.c.set({ section: "wheels" });
  var events = [];
  p.c.on("change", function (e) { events.push(e); });
  var canvas = findAttr(p.host, "data-wheel", "midtones");
  assert(!!canvas, "wheel canvas exists");
  fire(canvas, "pointerdown", { x: 100, y: 40 });
  windowObj.dispatch({ type: "pointermove", clientX: 110, clientY: 50, target: canvas });
  fire(p.c.rootEl, "keydown", { key: "Escape" });
  windowObj.dispatch({ type: "pointerup", clientX: 110, clientY: 50, target: canvas });
  assert(events.length === 0, "escape cancels drag with no event");
  assert(p.c.get().wheels.midtones.x === 0, "escape keeps old wheel");
  p.c.destroy();
}

function test_drag_emits_on_release() {
  var p = panel();
  p.c.set({ section: "basic" });
  var events = [];
  p.c.on("change", function (e) { events.push(e); });
  var track = findAttr(p.host, "data-basic", "exposure");
  fire(track, "pointerdown", { x: 150, y: 5 });
  windowObj.dispatch({ type: "pointermove", clientX: 160, clientY: 5, target: track });
  assert(p.c.get().basic.exposure === 0, "preview does not change committed state");
  windowObj.dispatch({ type: "pointerup", clientX: 160, clientY: 5, target: track });
  assert(events.length === 1, "release emits one change");
  assert(events[0].after.basic.exposure !== 0, "after has preview exposure");
  assert(p.c.get().basic.exposure === 0, "still waits for set");
  p.c.destroy();
}

function test_hsl_arrow() {
  var p = panel();
  p.c.set({ section: "hsl", hsl: { hue: { lo: 0.2, hi: 0.6, loSoft: 0.1, hiSoft: 0.1 } } });
  p.c.focusHsl = "hue";
  p.c.focusHslEdge = "hi";
  var ev;
  p.c.on("change", function (e) { ev = e; });
  fire(p.c.rootEl, "keydown", { key: "ArrowRight" });
  assert(ev && ev.after.hsl.hue.hi > 0.6, "arrow moves HSL hue high edge");
  p.c.set(ev.after);
  fire(p.c.rootEl, "keydown", { key: "Tab" });
  fire(p.c.rootEl, "keydown", { key: "ArrowRight" });
  assert(ev.after.hsl.hue.hiSoft > p.c.get().hsl.hue.hiSoft, "tab then arrow moves the high soft handle");
  p.c.destroy();
}

function test_keyboard_sections() {
  var p = panel();
  var ev;
  p.c.on("change", function (e) { ev = e; });
  fire(p.c.rootEl, "keydown", { key: "3" });
  assert(ev.after.section === "curves", "key 3 opens curves");
  fire(p.c.rootEl, "keydown", { key: "1" });
  assert(ev.after.section === "basic", "key 1 opens basic");
  p.c.destroy();
}

function test_destroy_and_unknown_command() {
  var p = panel();
  p.c.destroy();
  p.c.set({ basic: { exposure: 1 } });
  assert(p.c.get().basic.exposure === 0, "set after destroy is a no-op");
  var q = panel();
  var g = q.c.command("notACommand", {});
  assert(g.section === "wheels", "unknown command returns state");
  q.c.destroy();
}

function test_input_not_changed_by_get() {
  var p = panel();
  var s = { basic: { exposure: 0.2 }, looks: [{ id: "x", name: "X", thumb: "" }] };
  p.c.set(s);
  var g = p.c.get();
  g.basic.exposure = 9;
  g.looks[0].name = "Y";
  assert(p.c.get().basic.exposure === 0.2, "get returns a copy");
  assert(s.basic.exposure === 0.2, "original input stays");
  p.c.destroy();
}

function test_wrong_types() {
  var p = panel();
  p.c.set({
    section: 12,
    basic: "no",
    wheels: [],
    curves: [],
    hsl: 5,
    wipe: "wipe",
    looks: { a: 1 },
    sample: { r: "0.2", g: 2, b: -1 }
  });
  var g = p.c.get();
  assert(g.section === "wheels", "bad section ignored");
  assert(g.looks.length === 0, "looks object ignored");
  assert(g.sample.g === 1 && g.sample.b === 0, "sample channels clamped");
  p.c.destroy();
}

function test_two_hundred_looks() {
  var p = panel();
  var looks = [];
  var i;
  for (i = 0; i < 200; i++) looks.push({ id: "L" + i, name: "Look " + i, thumb: "" });
  var t0 = Date.now();
  p.c.set({ section: "looks", looks: looks, lookId: "L3" });
  var t1 = Date.now();
  assert(p.c.get().looks.length === 200, "200 looks kept");
  assert(t1 - t0 < 250, "200 looks set+draw under 250 ms in the test host, got " + (t1 - t0));
  var first = p.c.lookGrid.children[0];
  p.c.draw();
  assert(p.c.lookGrid.children[0] === first, "same looks reuse the grid cards");
  p.c.destroy();
}

function test_hsl_correction_input_and_split_key() {
  var p = panel({ section: "hsl" });
  var ev = null;
  p.c.on("change", function (e) { ev = e; });
  var inp = null;
  function walk(n) {
    if (!inp && n.getAttribute && n.getAttribute("data-hslcorr-num") === "exposure") inp = n;
    (n.children || []).forEach(walk);
  }
  walk(p.host);
  assert(!!inp, "hsl exposure field exists");
  inp.value = "1.5";
  p.c.rootEl.dispatchEvent({ type: "change", target: inp, bubbles: true });
  assert(ev && ev.after.hsl.correction.exposure === 1.5, "hsl correction input commits");
  p.c.set(ev.after);
  p.c.rootEl.dispatchEvent({ type: "keydown", target: p.c.rootEl, key: "s", bubbles: true, preventDefault: function () {} });
  assert(ev.after.wipe.mode === "split" && ev.after.wipe.enabled === true, "S sets split wipe");
  p.c.destroy();
}

function test_measure_draw() {
  var p = panel();
  p.c.set(DCUI.color_panel.defaultState());
  var t = p.c.measureDraw();
  assert(typeof t === "number" && t >= 0, "measureDraw returns a time");
  p.c.destroy();
}

function test_rapid_set_during_drag() {
  var p = panel();
  p.c.set({ section: "wheels" });
  var canvas = findAttr(p.host, "data-wheel", "shadows");
  fire(canvas, "pointerdown", { x: 80, y: 80 });
  p.c.set({ section: "wheels", wheels: { shadows: { x: 0.1, y: 0.1, luma: 0 } } });
  windowObj.dispatch({ type: "pointerup", clientX: 80, clientY: 80, target: canvas });
  assert(almost(p.c.get().wheels.shadows.x, 0.1), "set during drag wins");
  p.c.destroy();
}

function listenerCount(type) {
  return (windowObj._listeners[type] || []).length;
}

function test_destroy_unbinds_window() {
  var before = listenerCount("pointermove") + listenerCount("pointerup");
  var p = panel();
  p.c.set({ section: "wheels" });
  assert(listenerCount("pointermove") + listenerCount("pointerup") === before, "idle panel binds no window drag listeners");
  var canvas = findAttr(p.host, "data-wheel", "shadows");
  fire(canvas, "pointerdown", { x: 80, y: 80 });
  assert(listenerCount("pointermove") > 0, "drag binds window move");
  p.c.destroy();
  assert(listenerCount("pointermove") + listenerCount("pointerup") === before, "destroy leaves no window drag listener");
}

function test_two_instances_drag_isolated() {
  var a = panel();
  var b = panel();
  a.c.set({ section: "wheels" });
  b.c.set({ section: "wheels" });
  var canvas = findAttr(a.host, "data-wheel", "shadows");
  var beforeB = JSON.stringify(b.c.get().wheels.shadows);
  fire(canvas, "pointerdown", { x: 80, y: 80 });
  windowObj.dispatch({ type: "pointermove", clientX: 140, clientY: 40, target: canvas });
  windowObj.dispatch({ type: "pointerup", clientX: 140, clientY: 40, target: canvas });
  assert(JSON.stringify(b.c.get().wheels.shadows) === beforeB, "second panel ignores the first drag");
  a.c.destroy();
  b.c.destroy();
}

var tests = [
  test_empty_and_null_state,
  test_nan_and_huge_values,
  test_same_state_same_get,
  test_curves_clean,
  test_curve_eval_monotone,
  test_hue_wrap_cubic,
  test_wheel_command_and_reset,
  test_hsl_wrap_and_order,
  test_looks_unicode_and_empty,
  test_eyedropper,
  test_delete_curve_ends,
  test_wipe_and_commands_list,
  test_escape_cancels_drag,
  test_drag_emits_on_release,
  test_hsl_arrow,
  test_keyboard_sections,
  test_hsl_correction_input_and_split_key,
  test_destroy_and_unknown_command,
  test_input_not_changed_by_get,
  test_wrong_types,
  test_two_hundred_looks,
  test_measure_draw,
  test_rapid_set_during_drag,
  test_destroy_unbinds_window,
  test_two_instances_drag_isolated
];

tests.forEach(function (fn) {
  try { fn(); }
  catch (err) {
    failed++;
    console.log("FAIL: " + fn.name + " threw " + err.stack);
  }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
