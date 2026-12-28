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
    this._className = ""; this._text = ""; this.value = ""; this.checked = false;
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

function test_correct_numbers_and_unknown() {
  var X = load().DCUI._pref;
  var schema = X.defaultSchema();
  schema.pages[0].fields.push({ id: "bad", label: "Bad", type: "slider", default: 1 });
  var c = X.correctState({ schema: schema, values: { autosave: 0, uiScale: NaN, labelColour: "red" } });
  assert(c.values.autosave === 1, "min autosave");
  assert(c.values.uiScale === 100, "nan scale");
  assert(c.values.labelColour === "#4096f3", "bad colour");
  assert(c.notes.length >= 1, "unknown type note");
}

function test_search_and_changed() {
  var X = load().DCUI._pref;
  var hits = X.searchHits({ query: "cache" });
  assert(hits.length === 1 && hits[0].field.id === "cacheFolder", "search cache");
  assert(X.searchHits({ query: "zzzz" }).length === 0, "no match");
  var s = X.correctState({ values: { autosave: 9 } });
  var field = s.schema.pages[0].fields.filter(function (f) { return f.id === "autosave"; })[0];
  assert(X.fieldChanged(s, field) === true, "changed marked");
}

function test_restore_page() {
  var env = load();
  var c = env.DCUI.preferences(hostOf(env.document));
  c.set({ pageId: "general", values: { autosave: 12, cacheFolder: "E:/X" } });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("restorePage");
  assert(ev.after.values.autosave === 5, "page restored");
  assert(ev.after.values.cacheFolder === "E:/X", "other page kept");
  c.destroy();
}

function test_input_and_keys() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.preferences(host);
  var s = { values: { autosave: 8 } };
  var snap = JSON.stringify(s);
  c.set(s);
  assert(JSON.stringify(s) === snap, "no mutate");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-pref").dispatchEvent({ type: "keydown", key: "ArrowDown" });
  assert(ev.after.pageId === "media", "arrow page");
  c.set({ listeningId: "playKey", pageId: "keys" });
  host.querySelector(".dc-pref").dispatchEvent({ type: "keydown", key: "Escape" });
  assert(ev.type === "listenKey" && ev.after.listeningId == null, "escape listen");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_empty_schema() {
  var X = load().DCUI._pref;
  var c = X.correctState({ schema: { pages: [] } });
  assert(c.schema.pages.length === 0, "empty pages stay empty");
  assert(c.pageId == null || c.pageId === "" || typeof c.pageId === "string", "page id is a string or empty");
}

function test_listen_key_normalizes() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.preferences(host);
  c.set({ listeningId: "playKey", pageId: "keys" });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-pref").dispatchEvent({ type: "keydown", key: "p", ctrlKey: true });
  assert(ev && ev.after.values.playKey === "Ctrl+P", "key stored as Ctrl+P, got " + (ev && ev.after.values.playKey));
  c.destroy();
}

function test_measure() {
  var env = load();
  var c = env.DCUI.preferences(hostOf(env.document));
  var t0 = Date.now();
  for (var i = 0; i < 40; i++) c.set({ query: i % 2 ? "a" : "", pageId: "general" });
  var ms = Date.now() - t0;
  console.log("MEASURE 40 redraws: " + ms + " ms");
  assert(ms < 1000, "speed");
  c.destroy();
}

var tests = [test_correct_numbers_and_unknown, test_search_and_changed, test_restore_page, test_input_and_keys, test_empty_schema, test_listen_key_normalizes, test_measure];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
