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
    this._className = ""; this._text = ""; this.value = ""; this.checked = false; this.selected = false;
  }
  El.prototype.getAttribute = function (k) { return k === "class" ? this._className : (this.attributes[k] || null); };
  El.prototype.setAttribute = function (k, v) { this.attributes[k] = String(v); };
  Object.defineProperty(El.prototype, "className", { get: function () { return this._className; }, set: function (v) { this._className = String(v || ""); } });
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
    tab: "markers", duration: 60, fps: 25, playhead: 5,
    markers: [
      { id: "a", time: 1, duration: 0, colour: "#5cbf74", comment: "Start", chapter: true, name: "Open" },
      { id: "b", time: 10, duration: 2, colour: "#4096f3", comment: "नमस्ते", chapter: false, name: "Note" },
      { id: "c", time: 10, duration: -4, colour: "pink", comment: "Bad", chapter: false, name: "" }
    ],
    history: [{ id: "h1", label: "Open" }, { id: "h2", label: "Cut" }, { id: "h3", label: "Title" }],
    historyIndex: 2,
    jobs: [{ id: "j1", label: "Export", progress: 0.4 }, { id: "j2", label: "Proxy", progress: null }, { id: "j3", label: "Done", progress: 1, done: true }],
    info: { name: "Clip A", size: [1920, 1080] },
    message: { text: "Ready", kind: "info" }
  };
}

function test_correct_markers() {
  var X = load().DCUI._mhi;
  var c = X.correctState(sample());
  assert(c.markers[2].duration === 0, "neg duration");
  assert(c.markers[2].colour === "#5cbf74", "bad colour");
  var s = sample();
  s.markers[0].time = 99;
  s.markers[0].duration = 10;
  c = X.correctState(s);
  var m = c.markers.filter(function (x) { return x.id === "a"; })[0];
  assert(m.time === 60 && m.duration === 0, "clamp to duration");
}

function test_filter() {
  var X = load().DCUI._mhi;
  var s = sample();
  s.markerFilter = { text: "नमस्ते", colour: "", chapter: false };
  assert(X.filterMarkers(s).length === 1, "hindi filter");
  s.markerFilter = { text: "", colour: "", chapter: true };
  assert(X.filterMarkers(s).every(function (m) { return m.chapter; }), "chapter filter");
}

function test_history_index() {
  var X = load().DCUI._mhi;
  var s = sample();
  s.historyIndex = 99;
  assert(X.correctState(s).historyIndex === 2, "clamp history");
  s.history = [];
  assert(X.correctState(s).historyIndex === -1, "empty history");
}

function test_input_not_mutated() {
  var X = load().DCUI._mhi;
  var s = sample();
  var snap = JSON.stringify(s);
  X.correctState(s);
  X.filterMarkers(s);
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_add_jump_cancel() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.markers_history_info(host);
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("addMarker");
  assert(ev.after.markers.length === 4, "add marker");
  c.set(sample());
  c.command("jumpHistory", { index: 0 });
  assert(ev.after.historyIndex === 0 && ev.after.message.kind === "warn", "branch warn");
  c.set(sample());
  c.command("cancelJob", { id: "j1" });
  assert(ev.after.jobs[0].cancelled === true, "cancel running");
  c.set(ev.after);
  c.command("cancelJob", { id: "j3" });
  assert(c.get().jobs[2].cancelled !== true, "done not cancelled");
  host.querySelector(".dc-mhi").dispatchEvent({ type: "keydown", key: "m" });
  assert(ev.type === "addMarker", "M key");
  assert(!!host.querySelector(".dc-msg"), "message area");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_edit_marker_ignores_extra_args() {
  var env = load();
  var c = env.DCUI.markers_history_info(hostOf(env.document));
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("editMarker", { id: "a", comment: "Open now", extra: "nope" });
  var m = ev.after.markers.filter(function (x) { return x.id === "a"; })[0];
  assert(m.comment === "Open now", "comment edited");
  assert(m.extra == null, "unknown arg not stored");
  c.set(ev.after);
  c.command("addMarker");
  var ids = ev.after.markers.map(function (x) { return x.id; });
  var uniq = {};
  ids.forEach(function (id) { uniq[id] = true; });
  assert(Object.keys(uniq).length === ids.length, "new marker id is unique");
  c.destroy();
}

function test_measure() {
  var env = load();
  var c = env.DCUI.markers_history_info(hostOf(env.document));
  var markers = [];
  for (var i = 0; i < 400; i++) markers.push({ id: "m" + i, time: i * 0.2, duration: 0, colour: "#5cbf74", comment: "c" + i, chapter: false, name: "M" });
  var t0 = Date.now();
  c.set({ duration: 200, markers: markers, tab: "markers" });
  var ms = Date.now() - t0;
  console.log("MEASURE set 400 markers: " + ms + " ms");
  assert(ms < 250, "speed");
  c.destroy();
}

function test_three_thousand_markers() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.markers_history_info(host);
  var markers = [];
  for (var i = 0; i < 3000; i++) markers.push({ id: "m" + i, time: i * 0.05, duration: 0, colour: "#5cbf74", comment: "c" + i, chapter: false, name: "M" + i });
  var t0 = Date.now();
  c.set({ duration: 200, markers: markers, tab: "markers" });
  var ms = Date.now() - t0;
  console.log("MEASURE set 3000 markers: " + ms + " ms");
  console.log("MEASURE visible marker rows: " + c.visibleCount());
  assert(c.visibleCount() > 0 && c.visibleCount() < 80, "3000 markers stay virtualised, got " + c.visibleCount());
  assert(ms < 400, "3000 marker set under 400 ms, got " + ms);
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-mhi").dispatchEvent({ type: "keydown", key: "ArrowDown" });
  assert(ev && ev.after.selectedMarker, "arrow selects a marker");
  c.destroy();
}

var tests = [test_correct_markers, test_filter, test_history_index, test_input_not_mutated, test_add_jump_cancel, test_edit_marker_ignores_extra_args, test_measure, test_three_thousand_markers];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
