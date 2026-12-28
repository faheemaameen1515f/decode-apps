"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = []; this.parentNode = null; this.attrs = {}; this.style = {};
  this.className = ""; this._text = ""; this.value = ""; this.scrollTop = 0; this._w = 640; this._h = 480;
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
global.document = { activeElement: null, createElement: function (t) { return new MiniNode(t); }, createTextNode: function (t) { var n = new MiniNode("#text"); n.textContent = t; return n; } };
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));
function hasNaN(o) {
  if (typeof o === "number") return !isFinite(o);
  if (!o || typeof o !== "object") return false;
  return Object.keys(o).some(function (k) { return hasNaN(o[k]); });
}
var inputs = [null, {}, { items: null }, { items: [{ name: "एक 🎞", duration: NaN, usage: -2 }] }, { bins: [{ id: "a", parent: "b" }, { id: "b", parent: "a" }] }, { search: "🎬" }, { view: "icon", items: [] }];
var i, items;
for (i = 0; i < 93; i++) {
  items = [];
  var n = i === 0 ? 1 : (i % 40);
  var k;
  for (k = 0; k < n; k++) items.push({ id: "i" + k, name: k % 3 ? "Clip " + k : "नाम " + k, duration: k === 1 ? -5 : k * 10, missing: k % 7 === 0, bin: k % 2 ? "b1" : "root" });
  inputs.push({ items: items, bins: [{ id: "b1", name: "Bin", parent: "root" }], search: i % 5 === 0 ? "Clip" : "", view: i % 2 ? "icon" : "list", sort: { column: ["name", "duration", "usage"][i % 3], dir: i % 2 ? "desc" : "asc" } });
}
var failed = 0;
var c = DCUI.project_browser(new MiniNode("div"));
inputs.forEach(function (inp, idx) {
  try {
    c.set(inp);
    c.visible();
    if (hasNaN(c.get())) { failed++; console.log("FAIL NaN", idx); }
  } catch (err) { failed++; console.log("FAIL throw", idx, err.message); }
});
c.destroy();
console.log(inputs.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
