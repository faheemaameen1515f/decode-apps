"use strict";

var fs = require("fs");
var path = require("path");

function createDom() {
  function matchSel(node, sel) {
    if (!node || node.nodeType !== 1) return false;
    sel = String(sel).trim();
    if (sel.charAt(0) === ".") return (" " + (node.className || "") + " ").indexOf(" " + sel.slice(1) + " ") >= 0;
    if (sel.charAt(0) === "#") return node.getAttribute("id") === sel.slice(1);
    if (sel.indexOf("[data-scrub=") === 0) {
      var m = sel.match(/data-scrub='([^']+)'/);
      return m && node.getAttribute("data-scrub") === m[1];
    }
    if (sel.charAt(0) === "[") {
      var a = sel.match(/^\[([^=\]]+)(?:=\"([^\"]*)\")?\]$/);
      if (!a) return false;
      if (a[2] == null) return node.getAttribute(a[1]) != null;
      return node.getAttribute(a[1]) === a[2];
    }
    return node.tagName === sel.toUpperCase();
  }
  function walk(node, sel, out, all) {
    if (!node) return;
    if (node.nodeType === 1 && matchSel(node, sel)) { out.push(node); if (!all) return; }
    (node.childNodes || []).forEach(function (c) { walk(c, sel, out, all); if (!all && out.length) return; });
  }
  function El(tag, doc) {
    this.nodeType = 1; this.tagName = String(tag).toUpperCase(); this.childNodes = []; this.parentNode = null;
    this.ownerDocument = doc; this.attributes = {}; this.style = {}; this.listeners = {};
    this._className = ""; this._text = ""; this.value = ""; this.checked = false; this.disabled = false; this.selected = false;
    this.clientWidth = 640; this.clientHeight = 360; this.scrollTop = 0; this.selectionStart = 0;
    this.width = 640; this.height = 360;
  }
  El.prototype.getAttribute = function (k) { return k === "class" ? this._className : (Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null); };
  El.prototype.setAttribute = function (k, v) { this.attributes[k] = String(v); if (k === "class") this._className = String(v); if (k === "id") this.id = String(v); };
  Object.defineProperty(El.prototype, "className", { get: function () { return this._className; }, set: function (v) { this._className = String(v || ""); this.attributes["class"] = this._className; } });
  Object.defineProperty(El.prototype, "textContent", {
    get: function () { return this.childNodes.length ? this.childNodes.map(function (c) { return c.textContent; }).join("") : this._text; },
    set: function (v) { this.childNodes = []; this._text = String(v == null ? "" : v); }
  });
  Object.defineProperty(El.prototype, "firstChild", { get: function () { return this.childNodes[0] || null; } });
  El.prototype.appendChild = function (c) { if (c.parentNode) c.parentNode.removeChild(c); c.parentNode = this; this.childNodes.push(c); return c; };
  El.prototype.removeChild = function (c) { var i = this.childNodes.indexOf(c); if (i >= 0) this.childNodes.splice(i, 1); c.parentNode = null; return c; };
  El.prototype.addEventListener = function (type, fn) { if (!this.listeners[type]) this.listeners[type] = []; this.listeners[type].push(fn); };
  El.prototype.removeEventListener = function (type, fn) { this.listeners[type] = (this.listeners[type] || []).filter(function (f) { return f !== fn; }); };
  El.prototype.dispatchEvent = function (ev) {
    ev.target = ev.target || this; ev.preventDefault = ev.preventDefault || function () {};
    (this.listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
    if (this.parentNode && this.parentNode.dispatchEvent) this.parentNode.dispatchEvent(ev);
  };
  El.prototype.querySelector = function (sel) { var out = []; walk(this, sel, out, false); return out[0] || null; };
  El.prototype.querySelectorAll = function (sel) { var out = []; walk(this, sel, out, true); return out; };
  El.prototype.getBoundingClientRect = function () { return { left: 0, top: 0, width: 400, height: 28, right: 400, bottom: 28 }; };
  El.prototype.getContext = function () {
    var self = this;
    return {
      setTransform: function () {}, fillRect: function () {}, fillText: function () {},
      createLinearGradient: function () { return { addColorStop: function () {} }; },
      set fillStyle(v) { self._fill = v; }, get fillStyle() { return self._fill; },
      set font(v) { self._font = v; }, get font() { return self._font; }
    };
  };
  El.prototype.focus = function () { this.ownerDocument.activeElement = this; };
  El.prototype.blur = function () {};
  var document = {
    createElement: function (tag) { return new El(tag, document); },
    createTextNode: function (t) { return { nodeType: 3, textContent: String(t), parentNode: null }; },
    addEventListener: function () {}, removeEventListener: function () {},
    activeElement: null
  };
  document.body = document.createElement("body");
  return document;
}

var packs = [
  { name: "export_window", api: "export_window", helper: "_export" },
  { name: "captions_panel", api: "captions_panel", helper: "_captions" },
  { name: "text_panels", api: "text_panels", helper: "_text" },
  { name: "shortcuts_editor", api: "shortcuts_editor", helper: "_shortcuts" },
  { name: "effects_browser", api: "effects_browser", helper: "_effects" },
  { name: "markers_history_info", api: "markers_history_info", helper: "_mhi" },
  { name: "preferences", api: "preferences", helper: "_pref" },
  { name: "start_and_palette", api: "start_and_palette", helper: "_start" },
  { name: "template_controls", api: "template_controls", helper: "_tpl" },
  { name: "review_page", api: "review_page", helper: "_rev" }
];

var failed = 0;
packs.forEach(function (pack) {
  var inputs = JSON.parse(fs.readFileSync(path.join(__dirname, pack.name + ".json"), "utf8"));
  if (inputs.length !== 100) {
    failed += 1;
    console.log("FAIL " + pack.name + " count " + inputs.length);
    return;
  }
  var document = createDom();
  global.document = document;
  global.window = global;
  var modPath = path.join(__dirname, "..", pack.name, "component.js");
  delete require.cache[require.resolve(modPath)];
  var DCUI = require(modPath);
  var host = document.createElement("div");
  document.body.appendChild(host);
  var c;
  try {
    c = DCUI[pack.api](host);
  } catch (err) {
    failed += 1;
    console.log("FAIL " + pack.name + " construct " + err.message);
    return;
  }
  var helper = DCUI[pack.helper];
  inputs.forEach(function (item, i) {
    var snap = JSON.stringify(item.state);
    try {
      if (helper && helper.correctState) helper.correctState(item.state);
      if (JSON.stringify(item.state) !== snap) throw new Error("mutated input");
      c.set(item.state);
      c.get();
    } catch (err) {
      failed += 1;
      console.log("FAIL " + pack.name + " #" + i + " " + item.name + " " + (err && err.message ? err.message : err));
    }
  });
  var live = [
    { playhead: NaN, fps: NaN, width: NaN, duration: Infinity },
    { playhead: Infinity, index: -1, size: -0 },
    { captions: [{ start: NaN, end: Infinity, text: "नमस्ते" }], duration: Infinity },
    { layers: [{ size: NaN, x: Infinity, y: -Infinity, selected: true }], fonts: ["A"] },
    { places: [{ time: NaN, takes: null }], index: NaN }
  ];
  live.forEach(function (state, i) {
    try {
      if (helper && helper.correctState) helper.correctState(state);
      c.set(state);
    } catch (err) {
      failed += 1;
      console.log("FAIL " + pack.name + " live #" + i + " " + (err && err.message ? err.message : err));
    }
  });
  if (pack.name === "captions_panel") {
    var many = [];
    for (var n = 0; n < 3000; n++) many.push({ id: "c" + n, start: n, end: n + 0.5, text: n % 2 ? "नमस्ते" : "😀" });
    try { c.set({ captions: many, duration: 10800 }); } catch (err) {
      failed += 1;
      console.log("FAIL captions 3000 " + err.message);
    }
  }
  if (pack.name === "text_panels") {
    var fonts = [];
    for (var f = 0; f < 3000; f++) fonts.push("Font " + f);
    try { c.set({ fonts: fonts, layers: [{ id: "l", selected: true, text: "A" }] }); } catch (err) {
      failed += 1;
      console.log("FAIL fonts 3000 " + err.message);
    }
  }
  try { c.destroy(); c.destroy(); } catch (err) {
    failed += 1;
    console.log("FAIL " + pack.name + " destroy " + err.message);
  }
  console.log(pack.name + " ran " + inputs.length);
});

if (failed) {
  console.log(failed + " failed");
  process.exit(1);
}
console.log("all hostile inputs passed");
