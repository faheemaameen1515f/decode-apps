"use strict";

var fs = require("fs");
var path = require("path");
var vm = require("vm");

var failed = 0, passed = 0;
function assert(cond, msg) {
  if (cond) passed++;
  else { failed++; console.log("FAIL: " + msg); }
}

vm.runInThisContext(fs.readFileSync(path.join(__dirname, "icons.js"), "utf8"));

function numbersIn(d) {
  var m = String(d).match(/-?\d+(\.\d+)?/g) || [];
  return m.map(Number);
}

function test_count_and_unique() {
  var icons = DCUI.icons;
  var names = Object.keys(icons);
  assert(names.length >= 220, "at least 220 icons, got " + names.length);
  var seen = {};
  names.forEach(function (n) {
    assert(!seen[n], "unique " + n);
    seen[n] = 1;
    assert(typeof icons[n] === "string" && icons[n].length > 0, "path for " + n);
  });
}

function test_grid_bounds() {
  var icons = DCUI.icons;
  Object.keys(icons).forEach(function (n) {
    var nums = numbersIn(icons[n]);
    assert(nums.length >= 2, n + " has coordinates");
    nums.forEach(function (v) {
      assert(v >= 0 && v <= 20, n + " coord in 0..20, got " + v);
    });
  });
}

function test_required_names() {
  var need = [
    "play", "pause", "razor", "pen", "wheel", "curve", "eyedropper", "fader",
    "mute", "bin", "missing", "crop", "mask", "guide", "safeShorts",
    "waveform", "vectorscope", "eq", "compressor", "multicam", "camera"
  ];
  need.forEach(function (n) {
    assert(!!DCUI.icons[n], "has " + n);
  });
}

function test_unknown() {
  assert(DCUI.iconPath("play") === DCUI.icons.play, "known path");
  assert(DCUI.iconPath("no-such-icon") === "", "unknown empty");
  assert(DCUI.iconPath("play") === DCUI.iconPath("play"), "stable");
}

function test_no_color_in_path() {
  Object.keys(DCUI.icons).forEach(function (n) {
    var d = DCUI.icons[n];
    assert(d.indexOf("#") < 0 && d.toLowerCase().indexOf("rgb") < 0, n + " has no colour");
  });
}

function test_paths_mostly_distinct() {
  var seen = {};
  var n = 0;
  Object.keys(DCUI.icons).forEach(function (name) {
    var d = DCUI.icons[name];
    if (!seen[d]) { seen[d] = 1; n++; }
  });
  assert(n >= 280, "at least 280 distinct paths, got " + n);
}

function test_hostile_names() {
  assert(DCUI.iconPath("") === "", "empty name");
  assert(DCUI.iconPath("PLAY") === "", "case sensitive");
}

function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = [];
  this.attrs = {};
  this.className = "";
  this._text = "";
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
MiniNode.prototype.getAttribute = function (k) { return this.attrs[k] || null; };
MiniNode.prototype.appendChild = function (c) { this.children.push(c); return c; };
Object.defineProperty(MiniNode.prototype, "innerHTML", {
  get: function () { return ""; },
  set: function (v) { if (v === "") this.children = []; }
});
Object.defineProperty(MiniNode.prototype, "textContent", {
  get: function () { return this._text; },
  set: function (v) { this._text = String(v); }
});

function test_sheet_scale_and_destroy() {
  global.document = {
    createElement: function (tag) { return new MiniNode(tag); },
    createElementNS: function (ns, tag) { return new MiniNode(tag); }
  };
  vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));
  var host = new MiniNode("div");
  var sheet = DCUI.own_icons(host, { scale: NaN });
  assert(sheet.get().scale === 1, "NaN scale becomes 1");
  sheet.command("setScale", { scale: 99 });
  assert(sheet.get().scale === 4, "scale clamped to 4");
  sheet.set({ scale: 0 });
  assert(sheet.get().scale === 1, "zero scale becomes 1");
  sheet.destroy();
  sheet.destroy();
  assert(host.children.length === 0, "destroy clears host");
}

[
  test_count_and_unique, test_grid_bounds, test_required_names,
  test_unknown, test_no_color_in_path, test_paths_mostly_distinct, test_hostile_names,
  test_sheet_scale_and_destroy
].forEach(function (fn) {
  try { fn(); }
  catch (err) { failed++; console.log("FAIL: " + fn.name + " threw " + err.stack); }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
