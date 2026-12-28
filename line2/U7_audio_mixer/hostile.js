"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = []; this.parentNode = null; this.attrs = {}; this.style = {};
  this.className = ""; this._text = ""; this.value = ""; this.width = 18; this.height = 140; this._w = 22; this._h = 140;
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
MiniNode.prototype.getContext = function () { return { setTransform: function () {}, clearRect: function () {}, fillRect: function () {}, fillStyle: "" }; };
global.document = { activeElement: null, createElement: function (t) { return new MiniNode(t); } };
global.devicePixelRatio = 1;
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));
function hasNaN(o) {
  if (typeof o === "number") return !isFinite(o);
  if (!o || typeof o !== "object") return false;
  return Object.keys(o).some(function (k) { return hasNaN(o[k]); });
}
var inputs = [null, {}, [], "mix", { tracks: null }, { tracks: "x" }, { master: 3 }, { time: -9 }, { time: 3 * 3600 }];
var i, tracks;
for (i = 0; i < 91; i++) {
  tracks = [];
  var n = i % 12;
  var t;
  for (t = 0; t < n; t++) tracks.push({ id: "T" + t, name: t % 2 ? "ट्रैक " + t : "Track 🎚 " + t, faderDb: i === 3 ? NaN : (t - 6), pan: (t % 5) - 2, automation: ["off", "read", "latch", "touch", "write", "bad"][t % 6], meter: { l: t / 8, r: 1.2 } });
  inputs.push({ kind: i % 2 ? "clip" : "track", time: i * 120, tracks: tracks, master: { faderDb: i - 50, pan: i / 20 - 2 } });
}
var failed = 0;
var c = DCUI.audio_mixer(new MiniNode("div"));
inputs.forEach(function (inp, idx) {
  try {
    c.set(inp);
    if (hasNaN(c.get())) { failed++; console.log("FAIL NaN", idx); }
  } catch (err) { failed++; console.log("FAIL throw", idx, err.message); }
});
c.destroy();
console.log(inputs.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
