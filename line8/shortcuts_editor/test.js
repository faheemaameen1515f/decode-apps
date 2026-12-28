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
    this._className = ""; this._text = ""; this.value = ""; this.selected = false;
  }
  El.prototype.getAttribute = function (k) { return k === "class" ? this._className : (this.attributes[k] || null); };
  El.prototype.setAttribute = function (k, v) { this.attributes[k] = String(v); if (k === "class") this._className = String(v); };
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

function test_norm_and_dupes() {
  var X = load().DCUI._shortcuts;
  assert(X.normKey("shift+ctrl+s") === "Ctrl+Shift+S", "norm order");
  assert(X.normKey("Control") === "", "modifier only");
  var s = X.correctState({ sets: [{ id: "premiere", name: "P", builtin: true, bindings: { "file.save": ["Ctrl+S", "ctrl+s", "Ctrl+S"] } }] });
  var set = s.sets.filter(function (x) { return x.id === "premiere"; })[0];
  assert(set.bindings["file.save"].length === 1, "dupes collapsed");
}

function test_conflicts_same_panel() {
  var X = load().DCUI._shortcuts;
  var s = X.correctState({});
  var cf = X.findConflicts(s);
  assert(cf.some(function (c) { return c.key === "Ctrl+M"; }), "premiere Ctrl+M conflict");
  s.sets[0].bindings["tool.select"] = ["V"];
  s.sets[0].bindings["play.shuttleBack"] = ["V"];
  cf = X.findConflicts(s);
  assert(!cf.some(function (c) { return c.key === "V" && c.commands.indexOf("tool.select") >= 0 && c.commands.indexOf("play.shuttleBack") >= 0; }), "different panels no conflict");
}

function test_search_and_panel() {
  var X = load().DCUI._shortcuts;
  var s = X.correctState({ query: "razor" });
  var list = X.filterCommands(s);
  assert(list.length >= 1 && list.every(function (c) { return /razor/i.test(c.label + c.id); }), "search razor");
  s = X.correctState({ query: "zzzz" });
  assert(X.filterCommands(s).length === 0, "no match");
  s = X.correctState({ panel: "composition" });
  assert(X.filterCommands(s).every(function (c) { return c.panel === "composition" || c.panel === "global"; }), "panel filter");
}

function test_import_export() {
  var X = load().DCUI._shortcuts;
  var s = X.correctState({});
  var json = X.exportJson(s);
  var back = X.importJson(s, json);
  assert(back.ok, "round trip");
  assert(X.importJson(s, "{").ok === false, "truncated");
  assert(X.importJson(s, "{}").ok === false, "no bindings");
  assert(X.importJson(s, "").ok === false, "empty");
}

function test_unknown_binding_dropped() {
  var X = load().DCUI._shortcuts;
  var s = X.correctState({ sets: [{ id: "own", name: "Own", bindings: { "no.such": ["A"], "file.save": ["Ctrl+S"] } }] });
  var own = s.sets.filter(function (x) { return x.id === "own"; })[0];
  assert(!own.bindings["no.such"], "unknown dropped");
}

function test_input_not_mutated() {
  var X = load().DCUI._shortcuts;
  var s = { query: "Save", setId: "premiere" };
  var snap = JSON.stringify(s);
  X.correctState(s);
  X.findConflicts(s);
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_assign_and_solve() {
  var env = load();
  var c = env.DCUI.shortcuts_editor(hostOf(env.document));
  c.set({});
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("select", { id: "edit.undo" });
  c.set(ev.after);
  c.command("assign", { id: "edit.undo", key: "Ctrl+S" });
  c.set(ev.after);
  assert(c.conflicts().some(function (x) { return x.key === "Ctrl+S"; }), "new conflict");
  c.command("solve", { key: "Ctrl+S", keep: "edit.undo" });
  var after = ev.after;
  var set = after.sets.filter(function (x) { return x.id === after.setId; })[0];
  assert((set.bindings["file.save"] || []).indexOf("Ctrl+S") < 0, "old cleared");
  assert((set.bindings["edit.undo"] || []).indexOf("Ctrl+S") >= 0, "kept");
  c.destroy();
}

function test_solve_clear_does_not_assign() {
  var env = load();
  var c = env.DCUI.shortcuts_editor(hostOf(env.document));
  c.set({});
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("select", { id: "edit.undo" });
  c.set(ev.after);
  c.command("assign", { id: "file.save", key: "Ctrl+S" });
  c.set(ev.after);
  var beforeKeep = (c.get().sets.filter(function (x) { return x.id === c.get().setId; })[0].bindings["edit.undo"] || []).slice();
  c.command("solve", { key: "Ctrl+S", keep: "edit.undo", clearOthers: true });
  var after = ev.after;
  var set = after.sets.filter(function (x) { return x.id === after.setId; })[0];
  assert((set.bindings["file.save"] || []).indexOf("Ctrl+S") < 0, "other command lost the key");
  assert(JSON.stringify(set.bindings["edit.undo"] || []) === JSON.stringify(beforeKeep), "clearOthers does not add the key to keep");
  c.destroy();
}

function test_listen_escape_and_key() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.shortcuts_editor(host);
  c.set({ selectedId: "file.save", listening: true });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-keys").dispatchEvent({ type: "keydown", key: "Escape" });
  assert(ev.type === "listen" && ev.after.listening === false, "escape cancels listen");
  c.set({ selectedId: "file.save", listening: true });
  host.querySelector(".dc-keys").dispatchEvent({ type: "keydown", key: "Control", ctrlKey: true });
  assert(c.get().listening === true, "modifier ignored waits");
  host.querySelector(".dc-keys").dispatchEvent({ type: "keydown", key: "p", ctrlKey: true });
  assert(ev.type === "assign" && ev.after.sets.filter(function (s) { return s.id === "premiere"; })[0].bindings["file.save"].indexOf("Ctrl+P") >= 0, "assign Ctrl+P");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_sheet_and_sets() {
  var env = load();
  var c = env.DCUI.shortcuts_editor(hostOf(env.document));
  c.set({});
  var sheet = c.sheet();
  assert(sheet.indexOf("Save") >= 0 && sheet.indexOf("Ctrl+S") >= 0, "sheet");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setSet", { setId: "aftereffects" });
  assert(ev.after.setId === "aftereffects", "ae set");
  c.set(ev.after);
  c.command("saveOwn");
  assert(ev.after.setId === "own", "own set");
  c.destroy();
}

function test_shared_key_title() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.shortcuts_editor(host);
  c.set({ setId: "premiere", selectedId: "tool.razor" });
  var keys = host.querySelectorAll(".dc-kb-key");
  var cKey = null;
  for (var i = 0; i < keys.length; i++) if (keys[i].textContent === "C") cKey = keys[i];
  assert(cKey, "C key drawn");
  assert((" " + cKey.className + " ").indexOf(" shared ") >= 0, "C is shared");
  assert(cKey.getAttribute("title").indexOf("Copy") >= 0 && cKey.getAttribute("title").indexOf("Razor Tool") >= 0, "title lists both");
  c.destroy();
}

function test_measure_draw() {
  var env = load();
  var c = env.DCUI.shortcuts_editor(hostOf(env.document));
  var t0 = Date.now();
  for (var i = 0; i < 40; i++) c.set({ query: i % 2 ? "e" : "" });
  var ms = Date.now() - t0;
  console.log("MEASURE 40 redraws: " + ms + " ms");
  assert(ms < 1000, "redraw speed");
  c.destroy();
}

var tests = [
  test_norm_and_dupes, test_conflicts_same_panel, test_search_and_panel, test_import_export,
  test_unknown_binding_dropped, test_input_not_mutated, test_assign_and_solve,
  test_solve_clear_does_not_assign, test_listen_escape_and_key, test_sheet_and_sets, test_shared_key_title, test_measure_draw
];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
