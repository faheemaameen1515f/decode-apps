"use strict";

var failed = 0, passed = 0;
function assert(cond, msg) {
  if (!cond) { failed += 1; console.log("FAIL " + msg); }
  else passed += 1;
}

function createDom() {
  function matchSel(node, sel) {
    if (!node || node.nodeType !== 1) return false;
    if (sel.charAt(0) === ".") return (" " + (node.className || "") + " ").indexOf(" " + sel.slice(1) + " ") >= 0;
    if (sel.charAt(0) === "#") return node.getAttribute("id") === sel.slice(1);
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
    this._className = ""; this._text = ""; this.value = "";
  }
  El.prototype.getAttribute = function (k) { return k === "class" ? this._className : (Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null); };
  El.prototype.setAttribute = function (k, v) { this.attributes[k] = String(v); if (k === "id") this.id = String(v); };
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
  El.prototype.focus = function () {};
  var document = {
    createElement: function (tag) { return new El(tag, document); },
    createTextNode: function (t) { return { nodeType: 3, textContent: String(t), parentNode: null }; },
    addEventListener: function () {}, removeEventListener: function () {}
  };
  document.body = document.createElement("body");
  return document;
}

function load() {
  var document = createDom();
  global.document = document; global.window = global;
  delete require.cache[require.resolve("./component.js")];
  return { DCUI: require("./component.js"), document: document };
}
function hostOf(document) { var h = document.createElement("div"); document.body.appendChild(h); return h; }

function sample() {
  return {
    index: 0,
    playhead: 1.2,
    places: [
      { id: "a", time: 1.2, reason: "Cut may jump", takes: [{ id: "a1", label: "Keep" }, { id: "a2", label: "Trim" }] },
      { id: "b", time: 4.5, reason: "नमस्ते 😀", takes: [{ id: "b1", label: "A" }, { id: "b2", label: "B" }, { id: "b3", label: "C" }] },
      { id: "c", time: 9, reason: "No take", takes: [] }
    ]
  };
}

function test_correct() {
  var X = load().DCUI._rev;
  var c = X.correctState({
    index: 99,
    playhead: NaN,
    places: [
      { reason: "नमस्ते 😀", takes: [{ label: "One" }], chosen: "missing" },
      null
    ]
  });
  assert(c.index === 1, "index clamp");
  assert(c.playhead === 0, "nan playhead");
  assert(c.places[0].reason === "नमस्ते 😀", "hindi emoji");
  assert(c.places[0].chosen === "", "bad chosen");
  assert(c.places[1].takes.length === 0, "null place");
  var empty = X.correctState({ places: [] });
  assert(empty.index === 0 && X.progressOf(empty).total === 0, "empty");
}

function test_keys() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.review_page(host);
  c.set(sample());
  var ev = null;
  var play = null;
  c.on("change", function (e) { ev = e; });
  c.on("play", function (e) { play = e; });
  var root = host.querySelector(".dc-rev");
  root.dispatchEvent({ type: "keydown", key: "2" });
  assert(ev.after.places[0].chosen === "a2", "key 2");
  c.set(ev.after);
  root.dispatchEvent({ type: "keydown", key: "9" });
  assert(ev.after.places[0].chosen === "a2", "missing take ignored");
  root.dispatchEvent({ type: "keydown", key: "Enter" });
  assert(ev.after.index === 1, "enter next");
  c.set(ev.after);
  root.dispatchEvent({ type: "keydown", key: " " });
  assert(ev.after.playing === true && play && play.playing === true, "space play");
  c.set(ev.after);
  root.dispatchEvent({ type: "keydown", key: "Z" });
  assert(ev.after.index === 0 && ev.after.places[0].chosen === "", "undo");
  c.set(sample());
  c.command("goto", { index: 2 });
  c.set(ev.after);
  assert(host.textContent.indexOf("No takes") >= 0, "no takes");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_progress_and_same() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.review_page(host);
  var s = sample();
  s.places[0].chosen = "a1";
  c.set(s);
  assert(host.querySelector(".dc-rev-prog").textContent.indexOf("1 of 3") >= 0, "progress");
  var snap = host.textContent;
  c.set(s);
  assert(host.textContent === snap, "same picture");
  c.set({ places: [] });
  assert(host.textContent.indexOf("No doubtful") >= 0, "empty list");
  assert(c.videoSlot() && c.videoSlot().className.indexOf("dc-rev-video") >= 0, "video slot");
  c.destroy();
}

function test_input_not_mutated() {
  var X = load().DCUI._rev;
  var s = sample();
  var snap = JSON.stringify(s);
  X.correctState(s);
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_ten_takes() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.review_page(host);
  var takes = [];
  for (var i = 1; i <= 10; i++) takes.push({ id: "t" + i, label: "T" + i });
  c.set({ places: [{ id: "p", time: 0, reason: "many", takes: takes }] });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("choose", { take: 10 });
  assert(ev.after.places[0].chosen === "t10", "tenth take");
  c.set(ev.after);
  host.querySelector(".dc-rev").dispatchEvent({ type: "keydown", key: "]" });
  assert(ev.after.places[0].chosen === "t1", "bracket wraps");
  c.destroy();
}

function test_commands() {
  var env = load();
  var c = env.DCUI.review_page(hostOf(env.document));
  var names = c.commands().map(function (x) { return x.name; });
  assert(names.indexOf("choose") >= 0 && names.indexOf("undo") >= 0, "commands");
  c.destroy();
}

function test_partial_set_keeps_places() {
  var env = load();
  var c = env.DCUI.review_page(hostOf(env.document));
  c.set(sample());
  c.set({ playhead: 3 });
  assert(c.get().places.length >= 1, "partial set keeps places");
  assert(c.get().playhead === 3, "playhead updated");
  c.destroy();
}

function test_measure() {
  var env = load();
  var places = [];
  for (var i = 0; i < 80; i++) {
    places.push({ id: "p" + i, time: i, reason: "Doubt " + i, takes: [{ id: "t1", label: "A" }, { id: "t2", label: "B" }] });
  }
  var c = env.DCUI.review_page(hostOf(env.document));
  var t0 = Date.now();
  for (var n = 0; n < 40; n++) c.set({ places: places, index: n % 80, playhead: n });
  var ms = Date.now() - t0;
  console.log("MEASURE 40 redraws: " + ms + " ms");
  assert(ms < 1000, "speed");
  c.destroy();
}

var tests = [test_correct, test_keys, test_progress_and_same, test_input_not_mutated, test_ten_takes, test_commands, test_partial_set_keeps_places, test_measure];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
