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
  var document = {
    createElement: function (tag) { return new El(tag, document); },
    createTextNode: function (t) { return { nodeType: 3, textContent: String(t), parentNode: null }; },
    listeners: {},
    addEventListener: function (type, fn) { if (!this.listeners[type]) this.listeners[type] = []; this.listeners[type].push(fn); },
    removeEventListener: function (type, fn) { this.listeners[type] = (this.listeners[type] || []).filter(function (f) { return f !== fn; }); },
    dispatchEvent: function (ev) { (this.listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); }); }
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

function test_rank() {
  var X = load().DCUI._start;
  var ranked = X.rankCommands({ query: "expt" });
  assert(ranked[0] && ranked[0].id === "file.export", "expt finds Export");
  ranked = X.rankCommands({ query: "exp" });
  assert(ranked[0].label.toLowerCase().indexOf("exp") === 0, "prefix first");
  ranked = X.rankCommands({ query: "zzzz" });
  assert(ranked.length === 0, "no match");
  ranked = X.rankCommands({ query: "", recentCommands: ["edit.undo"] });
  assert(ranked[0].id === "edit.undo", "recent first");
}

function test_correct() {
  var X = load().DCUI._start;
  var c = X.correctState({ recents: [{ name: "नमस्ते" }], tour: { active: true, steps: [], index: 4 } });
  assert(c.recents[0].name === "नमस्ते", "hindi name");
  assert(c.tour.active === false, "empty tour stays off");
}

function test_palette_and_tour() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.start_and_palette(host);
  c.set({
    recents: [{ id: "p1", name: "Harbour", path: "D:/Harbour.proj", thumb: "#004b67", modified: "Today" }],
    templates: [{ id: "t1", name: "Interview" }],
    crash: { name: "Harbour" },
    tour: { active: false, index: 0, steps: [{ title: "New", text: "Start here", rect: { x: 10, y: 10, w: 80, h: 24 } }] }
  });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-start").dispatchEvent({ type: "keydown", key: "k", ctrlKey: true });
  assert(ev.after.paletteOpen === true, "ctrl k");
  c.set(ev.after);
  c.command("setQuery", { query: "expt" });
  c.set(ev.after);
  var ran = null;
  c.on("run", function (e) { ran = e; });
  c.command("runCommand", { id: "file.export" });
  assert(ran && ran.id === "file.export", "run export");
  c.set({ tour: { active: false, index: 0, steps: [{ title: "New", text: "Start", rect: { x: 1, y: 1, w: 10, h: 10 } }] } });
  c.command("startTour");
  assert(ev.after.tour.active === true, "tour on");
  c.set(ev.after);
  c.command("leaveTour");
  assert(ev.after.tour.active === false, "leave tour");
  c.command("showTip", { text: "Hello", x: 4, y: 4, delay: 0 });
  assert(ev.after.tooltip.visible === true, "tip now");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_input_not_mutated() {
  var X = load().DCUI._start;
  var s = { query: "save", recents: [] };
  var snap = JSON.stringify(s);
  X.correctState(s);
  X.rankCommands(s);
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_measure() {
  var env = load();
  var c = env.DCUI.start_and_palette(hostOf(env.document));
  var t0 = Date.now();
  for (var i = 0; i < 40; i++) c.set({ paletteOpen: true, query: i % 2 ? "ex" : "" });
  var ms = Date.now() - t0;
  console.log("MEASURE 40 redraws: " + ms + " ms");
  assert(ms < 1000, "speed");
  c.destroy();
}

function test_ctrl_k_from_document_and_destroy() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.start_and_palette(host);
  c.set({ recents: [{ id: "p1", name: "Harbour" }] });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  env.document.dispatchEvent({ type: "keydown", key: "k", ctrlKey: true, target: env.document.body, preventDefault: function () {} });
  assert(ev && ev.after.paletteOpen === true, "ctrl k works without focusing the page");
  assert(c.get().recents[0].id === "p1", "get returns corrected recents");
  c.set({ paletteOpen: true, paletteIndex: 99, commands: [{ id: "a", label: "A" }] });
  assert(c.get().paletteIndex === 99, "index stored");
  var before = (env.document.listeners.keydown || []).length;
  assert(before >= 1, "document key listener bound");
  c.destroy();
  assert((env.document.listeners.keydown || []).length === before - 1, "destroy removes document key listener");
}

var tests = [test_rank, test_correct, test_palette_and_tour, test_input_not_mutated, test_measure, test_ctrl_k_from_document_and_destroy];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
