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
    ev.stopPropagation = ev.stopPropagation || function () { ev.cancelBubble = true; };
    (this.listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
    if (!ev.cancelBubble && this.parentNode && this.parentNode.dispatchEvent) this.parentNode.dispatchEvent(ev);
  };
  El.prototype.querySelector = function (sel) { var out = []; walk(this, sel, out, false); return out[0] || null; };
  El.prototype.querySelectorAll = function (sel) { var out = []; walk(this, sel, out, true); return out; };
  El.prototype.focus = function () {};
  var document = {
    createElement: function (tag) { return new El(tag, document); },
    createTextNode: function (t) { return { nodeType: 3, textContent: String(t), parentNode: null }; },
    addEventListener: function (type, fn) { if (!docListeners[type]) docListeners[type] = []; docListeners[type].push(fn); },
    removeEventListener: function (type, fn) { docListeners[type] = (docListeners[type] || []).filter(function (f) { return f !== fn; }); },
    dispatchEvent: function (ev) { (docListeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); }); }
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

function test_fuzzy() {
  var X = load().DCUI._effects;
  assert(X.fuzzyMatch("Gaussian Blur", "gausian") === true, "typo gausian");
  assert(X.fuzzyMatch("Gaussian Blur", "blur") === true, "substring");
  assert(X.fuzzyMatch("Gaussian Blur", "zzzz") === false, "no match");
  assert(X.fuzzyMatch("Gaussian Blur", "") === true, "empty query");
}

function test_favourites_folder() {
  var X = load().DCUI._effects;
  var s = X.correctState({});
  var rows = X.flattenVisible(s);
  assert(rows.some(function (r) { return r.node.id === "fx.gaussian"; }), "fav has gaussian");
}

function test_search_rows() {
  var X = load().DCUI._effects;
  var rows = X.flattenVisible({ query: "gausian" });
  assert(rows.some(function (r) { return r.node.id === "fx.gaussian"; }), "search finds typo");
  rows = X.flattenVisible({ query: "zzzz" });
  assert(rows.length === 0, "no rows");
}

function test_input_not_mutated() {
  var X = load().DCUI._effects;
  var s = { query: "blur" };
  var snap = JSON.stringify(s);
  X.correctState(s);
  X.flattenVisible(s);
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_apply_and_keys() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.effects_browser(host);
  c.set({});
  var applied = null;
  c.on("apply", function (e) { applied = e; });
  c.command("apply", { id: "fx.gaussian" });
  assert(applied && applied.id === "fx.gaussian", "apply");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-fx").dispatchEvent({ type: "keydown", key: "ArrowDown" });
  assert(ev && ev.type === "select", "arrow select");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_drag_and_folder() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.effects_browser(host);
  c.set({});
  var dragged = null;
  c.on("drag", function (e) { dragged = e; });
  var rows = host.querySelectorAll(".dc-fx-row");
  var effectRow = null;
  rows.forEach(function (r) { if (!effectRow && r.textContent.indexOf("Gaussian") >= 0) effectRow = r; });
  effectRow.dispatchEvent({ type: "mousedown", clientX: 10 });
  env.document.dispatchEvent({ type: "mousemove", clientX: 20 });
  env.document.dispatchEvent({ type: "mouseup", clientX: 20 });
  assert(dragged && dragged.id === "fx.gaussian", "drag out");
  assert(c.get().dragId == null, "drag does not write dragId into get()");
  dragged = null;
  effectRow = null;
  host.querySelectorAll(".dc-fx-row").forEach(function (r) { if (!effectRow && r.textContent.indexOf("Gaussian") >= 0) effectRow = r; });
  effectRow.dispatchEvent({ type: "mousedown", clientX: 10 });
  env.document.dispatchEvent({ type: "mousemove", clientX: 20 });
  env.document.dispatchEvent({ type: "keydown", key: "Escape" });
  env.document.dispatchEvent({ type: "mouseup", clientX: 20 });
  assert(dragged == null, "escape cancels effect drag");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("addFolder", { name: "Looks" });
  assert(ev.after.tree.some(function (n) { return n.name === "Looks"; }), "own folder");
  c.set(ev.after);
  c.command("deleteFolder", { id: "blur" });
  assert(c.get().tree.some(function (n) { return n.id === "blur"; }), "builtin stays");
  c.destroy();
}

function test_frame_and_badges() {
  var env = load();
  var c = env.DCUI.effects_browser(hostOf(env.document));
  c.set({ frameIndex: 1 });
  var X = env.DCUI._effects;
  var node = X.findNode(X.correctState({}).tree, "fx.gaussian");
  assert(node.frames.length === 3, "frames given");
  assert(node.badges.indexOf("gpu") >= 0, "gpu badge");
  var missing = X.findNode(X.correctState({ tree: X.correctState({}).tree }).tree, "fx.missing");
  assert(missing.frames.length === 0, "zero frames");
  c.destroy();
}

function test_many_effects() {
  var env = load();
  var children = [];
  for (var i = 0; i < 500; i++) children.push({ id: "e" + i, name: "Effect " + i, kind: "effect", badges: [], frames: ["#004b67"], favourite: false });
  var c = env.DCUI.effects_browser(hostOf(env.document));
  var t0 = Date.now();
  c.set({ tree: [{ id: "all", name: "All", kind: "folder", builtin: true, open: true, children: children }], selectedId: "e0" });
  var ms = Date.now() - t0;
  console.log("MEASURE set 500 effects: " + ms + " ms");
  assert(c.rows().length >= 500, "500 rows");
  c.destroy();
}

var tests = [test_fuzzy, test_favourites_folder, test_search_rows, test_input_not_mutated, test_apply_and_keys, test_drag_and_folder, test_frame_and_badges, test_many_effects];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
