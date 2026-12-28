"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");

function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = []; this.parentNode = null; this.attrs = {}; this.style = {};
  this.className = ""; this._listeners = {}; this._text = ""; this.value = "";
  this.width = 140; this.height = 140; this._w = 140; this._h = 140;
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); if (k === "class") this.className = String(v); };
MiniNode.prototype.getAttribute = function (k) { return k === "class" ? this.className : (this.attrs[k] || null); };
MiniNode.prototype.appendChild = function (c) { c.parentNode = this; this.children.push(c); return c; };
MiniNode.prototype.removeChild = function () {};
Object.defineProperty(MiniNode.prototype, "innerHTML", { get: function () { return ""; }, set: function (v) { if (v === "") this.children = []; } });
Object.defineProperty(MiniNode.prototype, "textContent", { get: function () { return this._text; }, set: function (v) { this._text = String(v); } });
MiniNode.prototype.addEventListener = function () {};
MiniNode.prototype.removeEventListener = function () {};
MiniNode.prototype.getBoundingClientRect = function () { return { left: 0, top: 0, width: this._w, height: this._h }; };
MiniNode.prototype.getContext = function () {
  return { setTransform: function () {}, clearRect: function () {}, fillRect: function () {}, beginPath: function () {}, closePath: function () {}, moveTo: function () {}, lineTo: function () {}, arc: function () {}, fill: function () {}, stroke: function () {}, fillStyle: "", strokeStyle: "", lineWidth: 1 };
};
global.document = { activeElement: null, createElement: function (t) { return new MiniNode(t); } };
global.devicePixelRatio = 1;
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));

function hasNaN(o) {
  if (typeof o === "number") return !isFinite(o);
  if (!o || typeof o !== "object") return false;
  return Object.keys(o).some(function (k) { return hasNaN(o[k]); });
}

var inputs = [
  null, undefined, {}, [], "", 0, "color", { section: "nope" },
  { basic: null }, { basic: { exposure: NaN, saturation: -9 } },
  { wheels: { shadows: { x: 1e9, y: -1e9, luma: Infinity } } },
  { curves: { rgb: "x" } }, { curves: { rgb: [{ x: 1, y: 0 }, { x: 0, y: 1 }] } },
  { hsl: { hue: { lo: 2, hi: -1 } } }, { wipe: { position: NaN, mode: "spin" } },
  { looks: [{ name: "दिन 🎬" }] }, { looks: "no" }, { sample: { r: "x" } },
  { lookIntensity: -4 }, { section: "curves", curves: { active: "hueHue", hueHue: [] } }
];
var i;
for (i = 0; i < 80; i++) {
  inputs.push({
    section: ["basic", "wheels", "curves", "hsl", "looks"][i % 5],
    basic: { exposure: (i - 40) / 3, temperature: i * 7 - 200 },
    wheels: { midtones: { x: Math.sin(i), y: Math.cos(i), luma: (i % 9) / 4 - 1 } },
    curves: { active: "rgb", rgb: [{ x: 0, y: 0 }, { x: (i % 10) / 10, y: (i % 7) / 7 }, { x: 1, y: 1 }] },
    looks: [{ id: "L" + i, name: i % 2 ? "Look " + i : "नाम " + i, thumb: "" }],
    wipe: { enabled: i % 2 === 0, position: (i % 11) / 10, mode: "wipe" },
    timeHint: 3 * 3600
  });
}

var failed = 0;
var host = new MiniNode("div");
var c = DCUI.color_panel(host);
inputs.forEach(function (inp, idx) {
  try {
    c.set(inp);
    var g = c.get();
    if (hasNaN(g)) { failed++; console.log("FAIL NaN at", idx); }
  } catch (err) {
    failed++;
    console.log("FAIL throw at", idx, err.message);
  }
});
c.destroy();
console.log(inputs.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
