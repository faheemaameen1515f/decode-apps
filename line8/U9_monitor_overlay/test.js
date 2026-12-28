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
  this.tabIndex = 0;
  this.width = 640;
  this.height = 360;
  this._w = 640;
  this._h = 360;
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
  return { left: 0, top: 0, width: this._w || 640, height: this._h || 360 };
};
MiniNode.prototype.getContext = function () {
  return {
    setTransform: function () {}, clearRect: function () {}, fillRect: function () {}, strokeRect: function () {},
    beginPath: function () {}, closePath: function () {}, moveTo: function () {}, lineTo: function () {},
    arc: function () {}, ellipse: function () {}, bezierCurveTo: function () {}, fill: function () {}, stroke: function () {},
    fillText: function () {}, save: function () {}, restore: function () {}, rect: function () {}, clip: function () {},
    createImageData: function (w, h) { return { width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }; },
    putImageData: function () {}, drawImage: function () {},
    fillStyle: "", strokeStyle: ""
  };
};

var document = { activeElement: null, createElement: function (tag) { return new MiniNode(tag); } };
var windowObj = {
  _listeners: {},
  addEventListener: function (type, fn) {
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push(fn);
  },
  removeEventListener: function (type, fn) {
    this._listeners[type] = (this._listeners[type] || []).filter(function (f) { return f !== fn; });
  },
  dispatch: function (ev) { (this._listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); }); }
};
global.document = document;
global.devicePixelRatio = 1;
global.performance = { now: function () { return Date.now(); } };
global.addEventListener = function (t, f) { windowObj.addEventListener(t, f); };
global.removeEventListener = function (t, f) { windowObj.removeEventListener(t, f); };

vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));

function panel(state) {
  var host = new MiniNode("div");
  host._w = 640; host._h = 360;
  var c = DCUI.monitor_overlay(host, {});
  if (state) c.set(state);
  return { host: host, c: c };
}
function fire(node, type, extra) {
  node.dispatchEvent({
    type: type, target: node,
    clientX: extra && extra.x != null ? extra.x : 20,
    clientY: extra && extra.y != null ? extra.y : 20,
    key: extra && extra.key, shiftKey: extra && extra.shiftKey,
    deltaY: extra && extra.deltaY, bubbles: true, preventDefault: function () {}
  });
}

function test_empty_and_zoom() {
  var p = panel();
  p.c.set(null);
  assert(p.c.get().zoom === 1, "default zoom");
  p.c.set({ zoom: 0, panX: NaN });
  assert(p.c.get().zoom === 0.05, "zoom clamped");
  assert(p.c.get().panX === 0, "NaN pan");
  p.c.set({ zoom: 100 });
  assert(p.c.get().zoom === 32, "zoom max");
  p.c.destroy();
}

function test_transform_clamp() {
  var input = { transform: { scaleX: 0, scaleY: -2, rotation: 45, x: 0.4 } };
  var frozen = JSON.stringify(input);
  var p = panel();
  p.c.set(input);
  assert(JSON.stringify(input) === frozen, "no mutate");
  assert(p.c.get().transform.scaleX === 0.01, "scale min");
  assert(p.c.get().transform.scaleY === 0.01, "neg scale min");
  p.c.destroy();
}

function test_crop_order() {
  var p = panel();
  p.c.set({ crop: { l: 0.8, r: 0.2, t: 0.9, b: 0.1 } });
  var c = p.c.get().crop;
  assert(c.l <= c.r && c.t <= c.b, "crop ordered");
  p.c.destroy();
}

function test_masks_and_pen() {
  var p = panel();
  p.c.set({ masks: [{ type: "pen", name: "मुखौटा", points: [{ x: 0.1, y: 0.1 }, { x: 0.4, y: 0.2, outX: 0.5, outY: 0.3 }] }] });
  assert(p.c.get().masks[0].name === "मुखौटा", "Hindi mask name");
  assert(p.c.get().masks[0].points.length === 2, "pen points");
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("addPenPoint", { x: 0.6, y: 0.6 });
  assert(ev.after.masks[0].points.length === 3, "add pen point");
  var added = ev.after.masks[0].points[2];
  assert(added.outX !== added.x || added.outY !== added.y, "new pen point starts with a handle off the point");
  p.c.command("addMask", { type: "ellipse" });
  assert(ev.after.masks.length === 2, "add ellipse");
  p.c.destroy();
}

function test_motion_guides_grid() {
  var p = panel();
  p.c.set({
    time: 1,
    motion: [{ t: 2, x: 0.2, y: 0.2 }, { t: 0, x: 0.1, y: 0.1 }],
    guides: [{ axis: "v", pos: 1.4 }, { axis: "h", pos: -1 }],
    grid: 0
  });
  var g = p.c.get();
  assert(g.motion[0].t === 0, "motion sorted");
  assert(g.guides[0].pos === 1, "guide clamped");
  assert(g.guides[1].pos === 0, "guide min");
  assert(g.grid === 0.01, "grid min");
  p.c.destroy();
}

function test_shuttle() {
  var p = panel();
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("shuttle", { key: "l" });
  assert(ev.after.shuttle.rate === 1, "L starts 1");
  p.c.set(ev.after);
  p.c.command("shuttle", { key: "l" });
  assert(ev.after.shuttle.rate === 2, "L doubles");
  p.c.set(ev.after);
  p.c.command("shuttle", { key: "k" });
  assert(ev.after.shuttle.rate === 0, "K pause");
  p.c.set(ev.after);
  p.c.command("shuttle", { key: "j" });
  assert(ev.after.shuttle.rate === -1, "J reverse");
  p.c.destroy();
}

function test_trim_and_show() {
  var p = panel();
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setTrim", { enabled: true, cut: 1.7 });
  assert(ev.after.trim.enabled === true, "trim on");
  assert(ev.after.trim.cut === 1, "cut clamped");
  p.c.command("setShow", { safeShorts: true, grid: true });
  assert(ev.after.show.safeShorts === true, "shorts safe");
  p.c.destroy();
}

function test_map_roundtrip() {
  var p = panel();
  p.c.set({ zoom: 1, panX: 0, panY: 0, compW: 1920, compH: 1080 });
  var s = p.c.toScreen(0.5, 0.5);
  var c = p.c.toComp(s.x, s.y);
  assert(Math.abs(c.x - 0.5) < 1e-6 && Math.abs(c.y - 0.5) < 1e-6, "map round trip");
  p.c.destroy();
}

function test_escape_drag() {
  var p = panel();
  p.c.set({ transform: { x: 0.5, y: 0.5, scaleX: 1, scaleY: 1, rotation: 0, anchorX: 0.5, anchorY: 0.5 } });
  var events = [];
  p.c.on("change", function (e) { events.push(e); });
  fire(p.c.canvas, "pointerdown", { x: 320, y: 180 });
  windowObj.dispatch({ type: "pointermove", clientX: 340, clientY: 190 });
  fire(p.c.rootEl, "keydown", { key: "Escape" });
  windowObj.dispatch({ type: "pointerup", clientX: 340, clientY: 190 });
  assert(events.length === 0, "escape cancels");
  assert(p.c.get().transform.x === 0.5, "transform unchanged");
  p.c.destroy();
}

function test_keys_commands() {
  var p = panel();
  var list = p.c.commands();
  assert(list.length >= 10, "commands");
  list.forEach(function (c) { assert(c.name && c.label && c.keys != null && c.args, "fields"); });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  fire(p.c.rootEl, "keydown", { key: "c" });
  assert(ev.after.tool === "crop", "C crop tool");
  p.c.set(ev.after);
  fire(p.c.rootEl, "keydown", { key: "l" });
  assert(ev.after.shuttle.rate === 1, "L key");
  p.c.destroy();
}

function test_destroy_copy() {
  var p = panel();
  p.c.set({ zoom: 2 });
  var g = p.c.get();
  g.zoom = 9;
  assert(p.c.get().zoom === 2, "copy");
  p.c.destroy();
  p.c.set({ zoom: 3 });
  assert(p.c.get().zoom === 1, "destroy");
}

function test_wrong_types() {
  var p = panel();
  p.c.set({ masks: "no", guides: 4, motion: {}, show: 1, trim: "x", tool: "zoom" });
  var g = p.c.get();
  assert(g.masks.length === 0 && g.guides.length === 0, "bad arrays");
  assert(g.tool === "select", "bad tool");
  p.c.destroy();
}

function test_bounds_and_mask_tool() {
  var p = panel();
  p.c.set({ bounds: { w: 0.6, h: 0.3 }, tool: "mask", masks: [] });
  assert(p.c.get().bounds.w === 0.6, "layer bounds kept");
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: 200, clientY: 120, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: 280, clientY: 180 });
  windowObj.dispatch({ type: "pointerup", clientX: 280, clientY: 180 });
  assert(ev && ev.after.masks.length === 1, "mask drag adds a rect");
  assert(ev.after.masks[0].w > 0.05 && ev.after.masks[0].h > 0.05, "mask drag sizes the rect");
  p.c.destroy();
}

function test_crop_and_ruler_guide() {
  var p = panel();
  p.c.set({ tool: "crop", crop: { l: 0, t: 0, r: 1, b: 1 }, show: { rulers: true, grid: false, safe169: true, safeShorts: false, snap: false } });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: 200, clientY: 120, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: 280, clientY: 180 });
  windowObj.dispatch({ type: "pointerup", clientX: 280, clientY: 180 });
  assert(ev && ev.after.crop.l < ev.after.crop.r && ev.after.crop.t < ev.after.crop.b, "crop drag sets a box");
  assert(ev.after.crop.r < 0.99 || ev.after.crop.b < 0.99, "crop drag is not the full frame");
  p.c.set(ev.after);
  p.c.set({ tool: "select", guides: [], show: { rulers: true, grid: false, safe169: true, safeShorts: false, snap: false } });
  ev = null;
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: 200, clientY: 32, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: 200, clientY: 140 });
  windowObj.dispatch({ type: "pointerup", clientX: 200, clientY: 140 });
  assert(ev && ev.after.guides.length === 1 && ev.after.guides[0].axis === "h", "ruler drag adds a horizontal guide");
  p.c.destroy();
}

function test_pen_handle_drag() {
  var p = panel();
  p.c.set({
    tool: "pen",
    masks: [{ type: "pen", points: [{ x: 0.3, y: 0.3, outX: 0.4, outY: 0.3 }, { x: 0.6, y: 0.5 }] }]
  });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  var s = p.c.toScreen(0.4, 0.3);
  p.c.canvas.dispatchEvent({ type: "pointerdown", target: p.c.canvas, clientX: s.x, clientY: s.y, bubbles: true });
  windowObj.dispatch({ type: "pointermove", clientX: s.x + 20, clientY: s.y + 10 });
  windowObj.dispatch({ type: "pointerup", clientX: s.x + 20, clientY: s.y + 10 });
  assert(ev && ev.after.masks[0].points[0].outX !== 0.4, "pen handle drag moves out handle");
  p.c.destroy();
}

function test_trim_pictures() {
  var p = panel();
  var pic = { width: 2, height: 2, data: [255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255], bytes: true };
  p.c.set({ trim: { enabled: true, cut: 0.4, outPicture: pic, inPicture: pic } });
  var g = p.c.get();
  assert(g.trim.enabled === true, "trim on");
  assert(g.trim.outPicture && g.trim.outPicture.width === 2, "out picture kept");
  assert(g.trim.inPicture && g.trim.inPicture.height === 2, "in picture kept");
  pic.data[0] = 1;
  assert(p.c.get().trim.outPicture.data[0] === 255, "picture data is copied, not aliased");
  p.c.set({ trim: { enabled: true, cut: 0.5, outPicture: { width: 2, height: 2, data: [1] } } });
  assert(p.c.get().trim.outPicture == null, "short picture dropped");
  p.c.destroy();
}

function test_measure() {
  var p = panel();
  p.c.set({
    show: { rulers: true, grid: true, safe169: true, safeShorts: true, snap: true },
    masks: [{ type: "rect" }, { type: "ellipse" }, { type: "pen", points: [{ x: 0.2, y: 0.2 }, { x: 0.5, y: 0.4 }, { x: 0.3, y: 0.6 }] }],
    motion: [{ t: 0, x: 0.2, y: 0.2 }, { t: 1, x: 0.8, y: 0.7 }],
    guides: [{ axis: "v", pos: 0.3 }]
  });
  var t = p.c.measureDraw();
  assert(t >= 0, "measure");
  p.c.destroy();
}

function overlayListeners(type) {
  return (windowObj._listeners[type] || []).length;
}

function test_destroy_unbinds_window() {
  var before = overlayListeners("pointermove") + overlayListeners("pointerup");
  var p = panel();
  p.c.set({ transform: { x: 0.5, y: 0.5, scaleX: 1, scaleY: 1, rotation: 0, anchorX: 0.5, anchorY: 0.5 } });
  assert(overlayListeners("pointermove") + overlayListeners("pointerup") === before, "idle overlay binds no window drag listeners");
  fire(p.c.canvas, "pointerdown", { x: 320, y: 180 });
  assert(overlayListeners("pointermove") > before, "drag binds window move");
  p.c.destroy();
  assert(overlayListeners("pointermove") + overlayListeners("pointerup") === before, "destroy leaves no window drag listener");
}

function test_two_instances_drag_isolated() {
  var a = panel();
  var b = panel();
  a.c.set({ transform: { x: 0.5, y: 0.5, scaleX: 1, scaleY: 1, rotation: 0, anchorX: 0.5, anchorY: 0.5 } });
  b.c.set({ transform: { x: 0.5, y: 0.5, scaleX: 1, scaleY: 1, rotation: 0, anchorX: 0.5, anchorY: 0.5 } });
  fire(a.c.canvas, "pointerdown", { x: 320, y: 180 });
  windowObj.dispatch({ type: "pointermove", clientX: 340, clientY: 190 });
  windowObj.dispatch({ type: "pointerup", clientX: 340, clientY: 190 });
  assert(b.c.get().transform.x === 0.5 && b.c.get().transform.y === 0.5, "second overlay ignores the first drag");
  a.c.destroy();
  b.c.destroy();
}

[
  test_empty_and_zoom, test_transform_clamp, test_crop_order, test_masks_and_pen,
  test_motion_guides_grid, test_shuttle, test_trim_and_show, test_map_roundtrip,
  test_escape_drag, test_keys_commands, test_destroy_copy, test_wrong_types,
  test_bounds_and_mask_tool, test_crop_and_ruler_guide, test_pen_handle_drag, test_trim_pictures, test_measure,
  test_destroy_unbinds_window, test_two_instances_drag_isolated
].forEach(function (fn) {
  try { fn(); }
  catch (err) { failed++; console.log("FAIL: " + fn.name + " threw " + err.stack); }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
