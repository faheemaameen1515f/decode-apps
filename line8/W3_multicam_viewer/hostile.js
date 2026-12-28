"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = []; this.parentNode = null; this.attrs = {}; this.style = {};
  this.className = ""; this._text = ""; this.src = "";
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); if (k === "class") this.className = String(v); };
MiniNode.prototype.getAttribute = function (k) { return k === "class" ? this.className : (this.attrs[k] || null); };
MiniNode.prototype.appendChild = function (c) { c.parentNode = this; this.children.push(c); return c; };
Object.defineProperty(MiniNode.prototype, "innerHTML", { get: function () { return ""; }, set: function (v) { if (v === "") this.children = []; } });
Object.defineProperty(MiniNode.prototype, "textContent", { get: function () { return this._text; }, set: function (v) { this._text = String(v); } });
MiniNode.prototype.addEventListener = function () {};
MiniNode.prototype.removeEventListener = function () {};
global.document = { createElement: function (t) { return new MiniNode(t); } };
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));
function hasNaN(o) {
  if (typeof o === "number") return !isFinite(o);
  if (!o || typeof o !== "object") return false;
  return Object.keys(o).some(function (k) { return hasNaN(o[k]); });
}
var inputs = [null, {}, { cameras: "x" }, { cameras: [] }, { cameras: [{ name: "कैमरा 🎥" }], program: 9 }, { time: 3 * 3600 }, { cuts: [{ time: 5, camera: 0 }, { time: 1, camera: 2 }] }];
var i, cams, n, k;
for (i = 0; i < 93; i++) {
  n = i % 11; cams = [];
  for (k = 0; k < n; k++) cams.push({ id: "c" + k, name: "Cam " + k, picture: "" });
  inputs.push({ cameras: cams, program: i, preview: -2, audio: 99, followAudio: i % 2 === 0, recording: true, time: i * 30, cuts: [{ time: i, camera: i }] });
}
var failed = 0;
var c = DCUI.multicam_viewer(new MiniNode("div"));
inputs.forEach(function (inp, idx) {
  try {
    c.set(inp);
    if (hasNaN(c.get())) { failed++; console.log("FAIL NaN", idx); }
  } catch (err) { failed++; console.log("FAIL throw", idx, err.message); }
});
c.destroy();
console.log(inputs.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
