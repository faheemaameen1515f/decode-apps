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

function test_correct() {
  var X = load().DCUI._tpl;
  var c = X.correctState({
    controls: [
      { id: "t", type: "text", label: "नमस्ते", value: "😀" },
      { id: "n", type: "number", value: NaN, min: 0, max: 10 },
      { id: "s", type: "slider", value: 999, min: 0, max: 5 },
      { id: "col", type: "colour", value: "red" },
      { id: "d", type: "dropdown", value: "missing", options: [{ id: "a", label: "A" }] },
      { id: "g", type: "group", label: "Empty", children: [] },
      { id: "m", type: "media", value: "" }
    ],
    playhead: "x",
    keys: { n: [2, "bad", 1] }
  });
  assert(c.controls[0].value === "😀", "emoji text");
  assert(c.controls[0].label === "नमस्ते", "hindi label");
  assert(c.controls[1].value === 0, "nan number");
  assert(c.controls[2].value === 5, "slider clamp");
  assert(c.controls[3].value === "#ffffff", "bad colour");
  assert(c.controls[4].value === "a", "missing dropdown");
  assert(c.controls[5].children.length === 0, "empty group");
  assert(c.playhead === 0, "bad playhead");
  assert(c.keys.n.join(",") === "1,2", "keys sorted");
}

function test_empty_and_same() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.template_controls(host);
  c.set({ controls: [] });
  assert(host.querySelector(".dc-tpl-body").textContent.indexOf("No controls") >= 0, "empty");
  var snap = host.textContent;
  c.set({ controls: [] });
  assert(host.textContent === snap, "same picture");
  c.destroy();
}

function test_values_and_keys() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.template_controls(host);
  c.set({
    playhead: 12,
    selectedId: "size",
    controls: [
      { id: "title", type: "text", label: "Title", value: "Harbour" },
      { id: "size", type: "slider", label: "Size", value: 40, min: 8, max: 200 },
      { id: "fill", type: "colour", label: "Fill", value: "#112233" },
      { id: "on", type: "checkbox", label: "On", value: false },
      { id: "logo", type: "media", label: "Logo", value: "logo.png" },
      { id: "lay", type: "dropdown", label: "Layout", value: "left", options: [{ id: "left", label: "Left" }, { id: "c", label: "Center" }] }
    ]
  });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setValue", { id: "title", value: "नमस्ते 😀" });
  assert(ev.after.controls[0].value === "नमस्ते 😀", "text set");
  c.set(ev.after);
  c.command("previewValue", { id: "size", value: 80 });
  assert(ev.after.controls[1].value === 40, "preview does not commit");
  host.querySelector(".dc-tpl").dispatchEvent({ type: "keydown", key: "Escape" });
  c.command("setValue", { id: "size", value: 80 });
  assert(ev.after.controls[1].value === 80, "slider commit");
  c.set(ev.after);
  c.command("toggleKey", { id: "size" });
  assert(ev.after.keys.size.indexOf(12) >= 0, "key at playhead");
  c.set(ev.after);
  c.command("toggleKey", { id: "size" });
  assert(ev.after.keys.size.indexOf(12) < 0, "key removed");
  c.set({ selectedId: "size", playhead: 12, controls: ev.after.controls, keys: {} });
  host.querySelector(".dc-tpl").dispatchEvent({ type: "keydown", key: "ArrowRight" });
  assert(ev.after.controls[1].value === 81, "arrow nudge");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroy twice");
}

function test_editor() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.template_controls(host);
  c.set({
    mode: "edit",
    controls: [
      { id: "a", type: "text", label: "A", value: "" },
      { id: "b", type: "number", label: "B", value: 1, min: 0, max: 9 },
      { id: "g", type: "group", label: "G", children: [{ id: "c", type: "checkbox", label: "C", value: true }] }
    ]
  });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("move", { id: "b", dir: -1 });
  assert(ev.after.controls[0].id === "b", "move up");
  c.set(ev.after);
  c.command("rename", { id: "a", label: "Title" });
  assert(ev.after.controls[1].label === "Title", "rename");
  c.set(ev.after);
  c.command("setType", { id: "a", type: "slider" });
  assert(ev.after.controls[1].type === "slider", "type");
  c.set(ev.after);
  c.command("add", { type: "colour", label: "Fill" });
  assert(ev.after.controls[ev.after.controls.length - 1].type === "colour", "add");
  c.set(ev.after);
  c.command("add", { type: "text", label: "Inner", parentId: "g" });
  assert(env.DCUI._tpl.findControl(ev.after.controls, "g").children.length === 2, "add into group");
  var added = ev.after.controls[ev.after.controls.length - 1].id;
  c.set(ev.after);
  c.command("remove", { id: added });
  assert(!env.DCUI._tpl.findControl(ev.after.controls, added), "remove");
  c.set(ev.after);
  c.command("move", { id: "c", dir: -1 });
  assert(ev.after.controls[2].children[0].id === "c", "nested stays");
  c.command("setMode", { mode: "user" });
  assert(ev.after.mode === "user", "done");
  c.destroy();
}

function test_input_not_mutated() {
  var X = load().DCUI._tpl;
  var s = { controls: [{ id: "t", type: "text", value: "A" }], keys: { t: [1] } };
  var snap = JSON.stringify(s);
  X.correctState(s);
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_colour_picker() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.template_controls(host);
  c.set({ controls: [{ id: "fill", type: "colour", label: "Fill", value: "#112233" }] });
  var pick = host.querySelector("input");
  assert(pick && pick.getAttribute("type") === "color", "colour picker");
  c.destroy();
}

function test_commands() {
  var env = load();
  var c = env.DCUI.template_controls(hostOf(env.document));
  var names = c.commands().map(function (x) { return x.name; });
  assert(names.indexOf("setValue") >= 0 && names.indexOf("toggleKey") >= 0, "commands");
  c.destroy();
}

function test_select_waits_for_set() {
  var env = load();
  var c = env.DCUI.template_controls(hostOf(env.document));
  c.set({ selectedId: "size", controls: [{ id: "size", type: "slider", label: "Size", value: 40, min: 8, max: 200 }, { id: "title", type: "text", label: "Title", value: "A" }] });
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("select", { id: "title" });
  assert(c.get().selectedId === "size", "select waits for set");
  assert(ev && ev.after.selectedId === "title", "select emits");
  c.destroy();
}

function test_measure() {
  var env = load();
  var controls = [];
  for (var i = 0; i < 40; i++) controls.push({ id: "c" + i, type: "slider", label: "C" + i, value: i, min: 0, max: 100 });
  var c = env.DCUI.template_controls(hostOf(env.document));
  var t0 = Date.now();
  for (var n = 0; n < 40; n++) c.set({ controls: controls, playhead: n });
  var ms = Date.now() - t0;
  console.log("MEASURE 40 redraws: " + ms + " ms");
  assert(ms < 1000, "speed");
  c.destroy();
}

var tests = [test_correct, test_empty_and_same, test_values_and_keys, test_editor, test_input_not_mutated, test_colour_picker, test_select_waits_for_set, test_commands, test_measure];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
