"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = []; this.parentNode = null; this.attrs = {}; this.style = {};
  this.className = ""; this._text = ""; this.value = ""; this.width = 480; this.height = 220; this._w = 480; this._h = 220;
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
MiniNode.prototype.getAttribute = function (k) { return this.attrs[k] || null; };
MiniNode.prototype.appendChild = function (c) { c.parentNode = this; this.children.push(c); return c; };
Object.defineProperty(MiniNode.prototype, "innerHTML", { get: function () { return ""; }, set: function (v) { if (v === "") this.children = []; } });
Object.defineProperty(MiniNode.prototype, "textContent", { get: function () { return this._text; }, set: function (v) { this._text = String(v); } });
MiniNode.prototype.addEventListener = function () {};
MiniNode.prototype.removeEventListener = function () {};
MiniNode.prototype.getBoundingClientRect = function () { return { left: 0, top: 0, width: 480, height: 220 }; };
MiniNode.prototype.getContext = function () {
  return { setTransform: function () {}, fillRect: function () {}, beginPath: function () {}, moveTo: function () {}, lineTo: function () {}, stroke: function () {}, arc: function () {}, fill: function () {}, strokeRect: function () {}, fillStyle: "", strokeStyle: "" };
};
global.document = { createElement: function (t) { return new MiniNode(t); } };
global.devicePixelRatio = 1;
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));
function hasNaN(o) {
  if (typeof o === "number") return !isFinite(o);
  if (!o || typeof o !== "object") return false;
  return Object.keys(o).some(function (k) { return hasNaN(o[k]); });
}
var inputs = [null, {}, { effect: "flanger" }, { eq: { bands: [] } }, { compressor: { ratio: NaN } }, { spectrum: "x" }, { deesser: { freq: -1 } }];
var i;
for (i = 0; i < 93; i++) {
  inputs.push({
    effect: ["eq", "compressor", "limiter", "gate", "reverb", "deesser"][i % 6],
    eq: { bands: [{ freq: i * 300 - 100, gain: (i % 50) - 25, q: i % 7 }] },
    compressor: { threshold: -i, ratio: i % 25, knee: i % 10, attack: i, release: i * 3, makeup: i - 20, gr: i % 30 },
    reverb: { size: i / 50, decay: i / 10, mix: i / 80, predelay: i },
    spectrum: [0.1, i / 90, 2, -1],
    preset: i % 2 ? "Voice" : "दिन"
  });
}
var failed = 0;
var c = DCUI.audio_editors(new MiniNode("div"));
inputs.forEach(function (inp, idx) {
  try {
    c.set(inp);
    if (hasNaN(c.get())) { failed++; console.log("FAIL NaN", idx); }
  } catch (err) { failed++; console.log("FAIL throw", idx, err.message); }
});
c.destroy();
console.log(inputs.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
