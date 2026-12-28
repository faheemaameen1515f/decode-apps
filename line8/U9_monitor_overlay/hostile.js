"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = []; this.parentNode = null; this.attrs = {}; this.style = {};
  this.className = ""; this._text = ""; this.width = 640; this.height = 360; this._w = 640; this._h = 360;
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
MiniNode.prototype.getAttribute = function (k) { return this.attrs[k] || null; };
MiniNode.prototype.appendChild = function (c) { c.parentNode = this; this.children.push(c); return c; };
Object.defineProperty(MiniNode.prototype, "innerHTML", { get: function () { return ""; }, set: function (v) { if (v === "") this.children = []; } });
Object.defineProperty(MiniNode.prototype, "textContent", { get: function () { return this._text; }, set: function (v) { this._text = String(v); } });
MiniNode.prototype.addEventListener = function () {};
MiniNode.prototype.removeEventListener = function () {};
MiniNode.prototype.getBoundingClientRect = function () { return { left: 0, top: 0, width: this._w, height: this._h }; };
MiniNode.prototype.getContext = function () {
  return { setTransform: function () {}, clearRect: function () {}, fillRect: function () {}, strokeRect: function () {}, beginPath: function () {}, closePath: function () {}, moveTo: function () {}, lineTo: function () {}, arc: function () {}, ellipse: function () {}, bezierCurveTo: function () {}, stroke: function () {}, fillText: function () {}, fillStyle: "", strokeStyle: "" };
};
global.document = { createElement: function (t) { return new MiniNode(t); } };
global.devicePixelRatio = 1;
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));
function hasNaN(o) {
  if (typeof o === "number") return !isFinite(o);
  if (!o || typeof o !== "object") return false;
  return Object.keys(o).some(function (k) { return hasNaN(o[k]); });
}
var inputs = [null, {}, { zoom: 0 }, { zoom: NaN }, { masks: [{ type: "pen", name: "मुखौटा", points: [] }] }, { crop: { l: 2, r: -1 } }, { time: 3 * 3600 }];
var i;
for (i = 0; i < 93; i++) {
  inputs.push({
    zoom: (i % 20) / 4, panX: i - 40, tool: ["select", "crop", "mask", "pen", "hand", "bad"][i % 6],
    transform: { x: Math.sin(i), y: Math.cos(i), scaleX: (i % 5) / 2, rotation: i * 17, anchorX: 0.5, anchorY: 0.5 },
    masks: [{ type: i % 3 === 0 ? "rect" : i % 3 === 1 ? "ellipse" : "pen", points: [{ x: 0.1, y: 0.2 }, { x: 0.4, y: 0.5 }] }],
    motion: [{ t: i, x: 0.2, y: 0.3 }, { t: 0, x: 0.8, y: 0.7 }],
    guides: [{ axis: i % 2 ? "h" : "v", pos: i / 90 }],
    shuttle: { rate: (i % 17) - 8 },
    trim: { enabled: i % 2 === 0, cut: i / 80 }
  });
}
var failed = 0;
var host = new MiniNode("div");
var c = DCUI.monitor_overlay(host);
inputs.forEach(function (inp, idx) {
  try {
    c.set(inp);
    if (hasNaN(c.get())) { failed++; console.log("FAIL NaN", idx); }
  } catch (err) { failed++; console.log("FAIL throw", idx, err.message); }
});
c.destroy();
console.log(inputs.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
