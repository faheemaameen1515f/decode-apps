"use strict";

var failed = 0, passed = 0;
function assert(cond, msg) {
  if (!cond) { failed += 1; console.log("FAIL " + msg); }
  else passed += 1;
}

function createDom() {
  var docListeners = {};
  function matchSel(node, sel) {
    if (!node || node.nodeType !== 1) return false;
    sel = String(sel).trim();
    if (sel.charAt(0) === ".") return (" " + (node.className || "") + " ").indexOf(" " + sel.slice(1) + " ") >= 0;
    if (sel.indexOf("[data-scrub=") === 0) {
      var m = sel.match(/data-scrub='([^']+)'/);
      return m && node.getAttribute("data-scrub") === m[1];
    }
    return node.tagName === sel.toUpperCase();
  }
  function walk(node, sel, out, all) {
    if (!node) return;
    if (node.nodeType === 1 && matchSel(node, sel)) { out.push(node); if (!all) return; }
    var kids = node.childNodes || [];
    for (var i = 0; i < kids.length; i++) { walk(kids[i], sel, out, all); if (!all && out.length) return; }
  }
  function El(tag, doc) {
    this.nodeType = 1; this.tagName = String(tag).toUpperCase(); this.childNodes = []; this.parentNode = null;
    this.ownerDocument = doc; this.attributes = {}; this.style = {}; this.listeners = {};
    this._className = ""; this._text = ""; this.value = ""; this.checked = false; this.selected = false;
    this.clientWidth = 400; this.clientHeight = 180; this.scrollTop = 0;
  }
  El.prototype.getAttribute = function (k) {
    if (k === "class") return this._className;
    return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null;
  };
  El.prototype.setAttribute = function (k, v) {
    this.attributes[k] = String(v);
    if (k === "class") this._className = String(v);
  };
  Object.defineProperty(El.prototype, "className", {
    get: function () { return this._className; },
    set: function (v) { this._className = String(v || ""); this.attributes["class"] = this._className; }
  });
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
    ev.target = ev.target || this;
    ev.preventDefault = ev.preventDefault || function () {};
    ev.stopPropagation = ev.stopPropagation || function () { ev.cancelBubble = true; };
    (this.listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
    if (!ev.cancelBubble && this.parentNode && this.parentNode.dispatchEvent) this.parentNode.dispatchEvent(ev);
  };
  El.prototype.querySelector = function (sel) { var out = []; walk(this, sel, out, false); return out[0] || null; };
  El.prototype.querySelectorAll = function (sel) { var out = []; walk(this, sel, out, true); return out; };
  var document = {
    createElement: function (tag) { return new El(tag, document); },
    createTextNode: function (t) { return { nodeType: 3, textContent: String(t), parentNode: null }; },
    addEventListener: function (type, fn) { if (!docListeners[type]) docListeners[type] = []; docListeners[type].push(fn); },
    removeEventListener: function (type, fn) { docListeners[type] = (docListeners[type] || []).filter(function (f) { return f !== fn; }); },
    dispatchEvent: function (ev) { ev.preventDefault = ev.preventDefault || function () {}; (docListeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); }); }
  };
  document.body = document.createElement("body");
  return document;
}

function load() {
  var document = createDom();
  global.document = document;
  global.window = global;
  delete require.cache[require.resolve("./component.js")];
  return { DCUI: require("./component.js"), document: document };
}

function hostOf(document) {
  var host = document.createElement("div");
  document.body.appendChild(host);
  return host;
}

function fonts3000() {
  var fonts = [];
  for (var i = 0; i < 3000; i++) fonts.push({ family: "Family " + String(i).padStart(4, "0"), favourite: i < 3 });
  fonts.push({ family: "नमस्ते Sans", favourite: false });
  return fonts;
}

function sample() {
  return {
    tab: "character",
    fonts: fonts3000(),
    fontQuery: "",
    layers: [
      { id: "t1", selected: true, x: 10, y: 20, w: 100, h: 40, font: "Family 0001", size: 48, leading: 58, leadingAuto: true, tracking: 0, kerning: 0, baseline: 0, fill: "#ffffff", stroke: "#000000", strokeWidth: 0, text: "Title" },
      { id: "t2", selected: true, x: 200, y: 80, w: 80, h: 30, font: "Family 0002", size: 36, leading: 44, leadingAuto: true, tracking: 10, kerning: 0, baseline: 0, fill: "#ffffff", stroke: "#000000", strokeWidth: 0, text: "Sub" },
      { id: "t3", selected: false, x: 400, y: 10, w: 50, h: 20, font: "Family 0003", size: 24, text: "Off" }
    ],
    paragraph: { align: "left", indentLeft: 0, indentRight: 0, firstLine: 0, spaceBefore: 0, spaceAfter: 0 },
    alignRelative: "selection",
    spacing: 12,
    composition: { width: 1920, height: 1080 }
  };
}

function test_mixed_values() {
  var X = load().DCUI._text;
  var s = X.correctState(sample());
  var sel = X.selectedLayers(s);
  assert(X.mixedValue(sel, "size").mixed === true, "size mixed");
  assert(X.mixedValue(sel, "fill").mixed === false && X.mixedValue(sel, "fill").value === "#ffffff", "fill same");
  assert(X.mixedValue([], "size").empty === true, "empty mixed");
}

function test_correct_limits() {
  var X = load().DCUI._text;
  var s = sample();
  s.layers[0].size = 0;
  s.layers[0].tracking = 5000;
  s.layers[0].fill = "red";
  var c = X.correctState(s);
  assert(c.layers[0].size === 1, "min size");
  assert(c.layers[0].tracking === 1000, "tracking clamp");
  assert(c.layers[0].fill === "#ffffff", "bad fill");
}

function test_font_search() {
  var X = load().DCUI._text;
  var fonts = X.correctState(sample()).fonts;
  var hit = X.filterFonts(fonts, "family 0001");
  assert(hit.length === 1 && hit[0].family === "Family 0001", "search case");
  assert(X.filterFonts(fonts, "zzzz").length === 0, "no match");
  assert(X.filterFonts(fonts, "नमस्ते").length === 1, "hindi font");
  var all = X.filterFonts(fonts, "");
  assert(all[0].favourite === true, "fav first");
}

function test_align_and_distribute() {
  var X = load().DCUI._text;
  var s = sample();
  var left = X.alignLayers(s, "left");
  assert(left[0].x === 10 && left[1].x === 10, "align left to selection");
  s.alignRelative = "composition";
  var right = X.alignLayers(s, "right");
  assert(right[0].x === 1920 - 100, "align right to comp");
  s.layers[2].selected = true;
  s.alignRelative = "selection";
  var dist = X.distributeLayers(s, "h", null);
  assert(dist[0].x === 10, "first stays");
  var spaced = X.distributeLayers(s, "h", 12);
  assert(spaced[1].x === spaced[0].x + spaced[0].w + 12, "spacing gap");
  var two = sample();
  var same = X.distributeLayers(two, "h", null);
  assert(same[0].x === 10 && same[1].x === 200, "two layers no even distribute");
}

function test_input_not_mutated() {
  var X = load().DCUI._text;
  var s = sample();
  var snap = JSON.stringify(s);
  X.correctState(s);
  X.alignLayers(s, "left");
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_component_mixed_and_set() {
  var env = load();
  var c = env.DCUI.text_panels(hostOf(env.document));
  var s = sample();
  var snap = JSON.stringify(s);
  c.set(s);
  assert(JSON.stringify(s) === snap, "set no mutate");
  assert(c.mixed("size").mixed === true, "ui mixed");
  c.destroy();
}

function test_set_char_waits() {
  var env = load();
  var c = env.DCUI.text_panels(hostOf(env.document));
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setChar", { key: "size", value: 60 });
  assert(ev.after.layers[0].size === 60 && ev.after.layers[1].size === 60, "both selected");
  assert(c.get().layers[0].size === 48, "waits");
  c.destroy();
}

function test_scrub_escape_and_release() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.text_panels(host);
  var s = sample();
  s.layers[1].selected = false;
  c.set(s);
  var scrub = host.querySelector("[data-scrub='size']");
  var n = 0;
  c.on("change", function () { n += 1; });
  scrub.dispatchEvent({ type: "mousedown", clientX: 10, preventDefault: function () {} });
  env.document.dispatchEvent({ type: "mousemove", clientX: 30 });
  assert(n === 0, "no emit while scrub");
  env.document.dispatchEvent({ type: "keydown", key: "Escape" });
  env.document.dispatchEvent({ type: "mouseup", clientX: 30 });
  assert(n === 0, "escape cancels scrub");
  scrub = host.querySelector("[data-scrub='size']");
  scrub.dispatchEvent({ type: "mousedown", clientX: 10, preventDefault: function () {} });
  env.document.dispatchEvent({ type: "mousemove", clientX: 20 });
  env.document.dispatchEvent({ type: "mouseup", clientX: 20 });
  assert(n === 1, "release emits");
  c.destroy();
}

function test_two_instances_scrub_isolated() {
  var env = load();
  var hostA = hostOf(env.document);
  var hostB = hostOf(env.document);
  var a = env.DCUI.text_panels(hostA);
  var b = env.DCUI.text_panels(hostB);
  var s = sample();
  s.layers[1].selected = false;
  a.set(s);
  b.set(s);
  var na = 0, nb = 0;
  a.on("change", function () { na += 1; });
  b.on("change", function () { nb += 1; });
  var scrub = hostA.querySelector("[data-scrub='size']");
  scrub.dispatchEvent({ type: "mousedown", clientX: 10, preventDefault: function () {} });
  env.document.dispatchEvent({ type: "mousemove", clientX: 30 });
  env.document.dispatchEvent({ type: "mouseup", clientX: 30 });
  assert(na === 1, "first text panel scrub emits");
  assert(nb === 0, "second text panel does not steal the scrub");
  a.destroy();
  b.destroy();
}

function test_fonts_virtualized() {
  var env = load();
  var c = env.DCUI.text_panels(hostOf(env.document));
  var t0 = Date.now();
  c.set(sample());
  var ms = Date.now() - t0;
  console.log("MEASURE set 3000 fonts: " + ms + " ms");
  var vis = c.visibleFonts();
  console.log("MEASURE visible fonts: " + vis);
  assert(vis > 0 && vis < 30, "virtual fonts");
  c.destroy();
}

function test_glyphs_and_paragraph_align() {
  var env = load();
  var c = env.DCUI.text_panels(hostOf(env.document));
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("insertGlyph", { glyph: "★" });
  assert(ev.after.layers[0].text === "Title★", "glyph inserted");
  assert(ev.after.recentGlyphs[0] === "★", "recent");
  c.set(ev.after);
  c.command("insertGlyph", { glyph: "★" });
  assert(ev.after.recentGlyphs.filter(function (g) { return g === "★"; }).length === 1, "recent unique");
  c.command("setParagraph", { align: "center" });
  assert(ev.after.paragraph.align === "center", "para align");
  c.command("align", { edge: "top" });
  assert(ev.after.layers[0].y === ev.after.layers[1].y, "align top");
  c.destroy();
}

function test_keyboard_size() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.text_panels(host);
  var s = sample();
  s.layers[1].selected = false;
  c.set(s);
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-text").dispatchEvent({ type: "keydown", key: "ArrowRight" });
  assert(ev.after.layers[0].size === 49, "arrow size");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_distribute_negative_spacing() {
  var X = load().DCUI._text;
  var s = sample();
  s.layers[2].selected = true;
  var out = X.distributeLayers(s, "h", -4);
  assert(out[1].x === out[0].x + out[0].w - 4, "negative spacing");
}

var tests = [
  test_mixed_values, test_correct_limits, test_font_search, test_align_and_distribute,
  test_input_not_mutated, test_component_mixed_and_set, test_set_char_waits,
  test_scrub_escape_and_release, test_two_instances_scrub_isolated, test_fonts_virtualized, test_glyphs_and_paragraph_align,
  test_keyboard_size, test_distribute_negative_spacing
];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
