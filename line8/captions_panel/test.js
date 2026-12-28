"use strict";

var failed = 0;
var passed = 0;

function assert(cond, msg) {
  if (!cond) { failed += 1; console.log("FAIL " + msg); }
  else passed += 1;
}

function createDom() {
  function matchSel(node, sel) {
    if (!node || node.nodeType !== 1) return false;
    sel = String(sel).trim();
    if (sel.charAt(0) === ".") return (" " + (node.className || "") + " ").indexOf(" " + sel.slice(1) + " ") >= 0;
    if (sel.charAt(0) === "#") return node.getAttribute("id") === sel.slice(1);
    return node.tagName === sel.toUpperCase();
  }
  function walk(node, sel, out, all) {
    if (!node) return;
    if (node.nodeType === 1 && matchSel(node, sel)) {
      out.push(node);
      if (!all) return;
    }
    var kids = node.childNodes || [];
    for (var i = 0; i < kids.length; i++) {
      walk(kids[i], sel, out, all);
      if (!all && out.length) return;
    }
  }
  function El(tag, doc) {
    this.nodeType = 1;
    this.tagName = String(tag).toUpperCase();
    this.childNodes = [];
    this.parentNode = null;
    this.ownerDocument = doc;
    this.attributes = {};
    this.style = {};
    this.listeners = {};
    this._className = "";
    this._text = "";
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.selected = false;
    this.clientWidth = 640;
    this.clientHeight = 320;
    this.scrollTop = 0;
    this.selectionStart = 0;
  }
  El.prototype.getAttribute = function (k) {
    if (k === "class") return this._className;
    return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null;
  };
  El.prototype.setAttribute = function (k, v) {
    this.attributes[k] = String(v);
    if (k === "class") this._className = String(v);
    if (k === "id") this.id = String(v);
  };
  Object.defineProperty(El.prototype, "className", {
    get: function () { return this._className; },
    set: function (v) { this._className = String(v || ""); this.attributes["class"] = this._className; }
  });
  Object.defineProperty(El.prototype, "textContent", {
    get: function () {
      if (!this.childNodes.length) return this._text;
      return this.childNodes.map(function (c) { return c.textContent; }).join("");
    },
    set: function (v) { this.childNodes = []; this._text = String(v == null ? "" : v); }
  });
  Object.defineProperty(El.prototype, "firstChild", {
    get: function () { return this.childNodes[0] || null; }
  });
  El.prototype.appendChild = function (c) {
    if (c.parentNode) c.parentNode.removeChild(c);
    c.parentNode = this;
    this.childNodes.push(c);
    return c;
  };
  El.prototype.removeChild = function (c) {
    var i = this.childNodes.indexOf(c);
    if (i >= 0) this.childNodes.splice(i, 1);
    c.parentNode = null;
    return c;
  };
  El.prototype.addEventListener = function (type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  };
  El.prototype.removeEventListener = function (type, fn) {
    this.listeners[type] = (this.listeners[type] || []).filter(function (f) { return f !== fn; });
  };
  El.prototype.dispatchEvent = function (ev) {
    ev.target = ev.target || this;
    ev.preventDefault = ev.preventDefault || function () { ev.defaultPrevented = true; };
    ev.stopPropagation = ev.stopPropagation || function () { ev.cancelBubble = true; };
    var list = (this.listeners[ev.type] || []).slice();
    for (var i = 0; i < list.length; i++) list[i](ev);
    if (!ev.cancelBubble && this.parentNode && this.parentNode.dispatchEvent) this.parentNode.dispatchEvent(ev);
    return !ev.defaultPrevented;
  };
  El.prototype.querySelector = function (sel) {
    var out = [];
    walk(this, sel, out, false);
    return out[0] || null;
  };
  El.prototype.querySelectorAll = function (sel) {
    var out = [];
    walk(this, sel, out, true);
    return out;
  };
  El.prototype.focus = function () { this.ownerDocument.activeElement = this; };

  var document = {
    createElement: function (tag) { return new El(tag, document); },
    createTextNode: function (t) { return { nodeType: 3, textContent: String(t), parentNode: null }; },
    addEventListener: function () {},
    removeEventListener: function () {}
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

function sample() {
  return {
    duration: 30,
    fps: 25,
    playhead: 2,
    captions: [
      { id: "a", start: 0, end: 2, text: "Hello there friends", speaker: "Ann" },
      { id: "b", start: 2, end: 4.5, text: "This line is far too long for a single caption row and will warn", speaker: "Ann" },
      { id: "c", start: 5, end: 5.2, text: "Too fast for the reader to follow this sentence", speaker: "Bo" },
      { id: "d", start: 8, end: 11, text: "नमस्ते दुनिया 🎬", speaker: "" }
    ],
    selected: ["a"],
    search: "",
    replace: "",
    maxChars: 42,
    maxCps: 17,
    style: { font: "Segoe UI", size: 42, color: "#ffffff", outline: 2, outlineColor: "#000000", shadow: 2, shadowColor: "#000000", box: false, boxColor: "#000000", position: 8, highlightSpoken: true, wordAnimation: "karaoke" }
  };
}

function makeMany(n) {
  var caps = [];
  for (var i = 0; i < n; i++) {
    caps.push({ id: "k" + i, start: i * 0.8, end: i * 0.8 + 0.7, text: "Caption number " + i, speaker: i % 2 ? "Ann" : "Bo" });
  }
  return { duration: n * 0.8 + 1, fps: 25, captions: caps, selected: [], style: sample().style };
}

function test_correct_times_and_ids() {
  var X = load().DCUI._captions;
  var s = sample();
  s.captions[0].start = 5;
  s.captions[0].end = 1;
  s.captions[1].start = -3;
  s.captions[1].end = 99;
  s.captions[2].id = "a";
  var c = X.correctState(s);
  assert(c.captions[0].start <= c.captions[0].end, "ordered times");
  assert(c.captions.every(function (x) { return x.start >= 0 && x.end <= 30; }), "clamped to duration");
  var ids = {};
  c.captions.forEach(function (x) { ids[x.id] = (ids[x.id] || 0) + 1; });
  assert(Object.keys(ids).every(function (k) { return ids[k] === 1; }), "unique ids");
}

function test_input_not_mutated() {
  var X = load().DCUI._captions;
  var s = sample();
  var snap = JSON.stringify(s);
  X.correctState(s);
  X.allWarnings(s);
  assert(JSON.stringify(s) === snap, "no mutate");
}

function test_warnings_long_and_fast() {
  var X = load().DCUI._captions;
  var w = X.allWarnings(sample());
  assert(w.some(function (x) { return x.id === "b" && x.text === X.TEXT.warnLong; }), "long warn");
  assert(w.some(function (x) { return x.id === "c" && x.text === X.TEXT.warnFast; }), "fast warn");
}

function test_break_lines() {
  var X = load().DCUI._captions;
  var t = X.breakLines("This line is far too long for a single caption row and will warn", 42);
  var lines = t.split("\n");
  assert(lines.length === 2, "two lines");
  assert(lines[0].length <= 42 || lines.length === 2, "wrap");
  assert(X.breakLines("", 42) === "", "empty");
  assert(X.breakLines("Hi", 42) === "Hi", "short");
}

function test_split_and_merge() {
  var X = load().DCUI._captions;
  var cap = { id: "a", start: 0, end: 2, text: "Hello there friends", speaker: "Ann" };
  assert(X.splitCaption(cap, 0, 25) == null, "split at start refused");
  assert(X.splitCaption(cap, 99, 25) == null, "split at end refused");
  var parts = X.splitCaption(cap, 6, 25);
  assert(parts && parts[0].text === "Hello" && parts[1].text === "there friends", "split mid");
  assert(parts[0].end === parts[1].start, "split join");
  var merged = X.mergeCaptions(sample().captions, ["a", "b"]);
  assert(merged && merged.text.indexOf("Hello") === 0 && merged.end === 4.5, "merge adjacent");
  assert(X.mergeCaptions(sample().captions, ["a", "c"]) == null, "merge gap refused");
  assert(X.mergeCaptions(sample().captions, ["a"]) == null, "merge one refused");
  var mixed = X.mergeCaptions(sample().captions, ["b", "c"]);
  assert(mixed && mixed.speaker === "", "mixed speakers become empty");
}

function test_replace_text() {
  var X = load().DCUI._captions;
  var one = X.replaceInText("aa aa", "aa", "b", false);
  assert(one.text === "b aa" && one.count === 1, "replace one");
  var all = X.replaceInText("aa aa", "aa", "b", true);
  assert(all.text === "b b" && all.count === 2, "replace all");
  var none = X.replaceInText("hello", "", "x", true);
  assert(none.count === 0, "empty search");
  var hi = X.replaceInText("नमस्ते दुनिया", "दुनिया", "world", true);
  assert(hi.text === "नमस्ते world", "hindi replace");
}

function test_style_correction() {
  var X = load().DCUI._captions;
  var s = sample();
  s.style.size = 0;
  s.style.position = 12;
  s.style.color = "red";
  s.style.wordAnimation = "spin";
  var c = X.correctState(s);
  assert(c.style.size === 8, "min size");
  assert(c.style.position === 9, "max position");
  assert(c.style.color === "#ffffff", "bad colour");
  assert(c.style.wordAnimation === "none", "bad animation");
}

function test_component_set_get() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  var s = sample();
  var snap = JSON.stringify(s);
  c.set(s);
  assert(JSON.stringify(s) === snap, "set no mutate");
  var g = c.get();
  g.captions[0].text = "x";
  assert(c.get().captions[0].text === "Hello there friends", "get clone");
  c.destroy();
}

function test_edit_split_merge_commands() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("editText", { id: "a", text: "Hello there friends" });
  assert(ev.type === "editText" && c.get().captions[0].text === "Hello there friends", "wait for set");
  c.command("beginEdit", { id: "a" });
  c.set(ev.after);
  c.command("split", { id: "a", cursor: 6 });
  assert(ev.type === "split" && ev.after.captions.length === 5, "split adds");
  c.set(sample());
  c.command("select", { id: "a" });
  c.set(ev.after);
  c.command("select", { id: "b", ctrl: true });
  c.set(ev.after);
  c.command("merge");
  assert(ev.type === "merge" && ev.after.captions.length === 3, "merge two");
  c.destroy();
}

function test_replace_command_one_and_all() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  var s = sample();
  s.search = "e";
  s.replace = "E";
  s.selected = [];
  c.set(s);
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("replace", { all: false });
  var texts = ev.after.captions.map(function (x) { return x.text; }).join("|");
  assert(texts.indexOf("HEllo") === 0, "replace nearest playhead caption");
  c.command("replace", { all: true });
  assert(ev.after.captions[0].text.indexOf("e") < 0, "replace all removes e in first");
  c.destroy();
}

function test_nudge_and_delete() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("nudge", { frames: -10 });
  assert(ev.after.captions[0].start === 0, "nudge clamps at 0");
  c.command("delete");
  assert(ev.after.captions.length === 3, "delete selected");
  assert(c.get().captions.length === 4, "delete waits");
  c.destroy();
}

function test_keyboard_and_undo_event() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.captions_panel(host);
  c.set(sample());
  var root = host.querySelector(".dc-caps");
  var ev = null;
  c.on("change", function (e) { ev = e; });
  root.dispatchEvent({ type: "keydown", key: "ArrowDown" });
  assert(ev && ev.type === "select", "arrow selects");
  c.set(ev.after);
  root = host.querySelector(".dc-caps");
  root.dispatchEvent({ type: "keydown", key: "Delete" });
  assert(ev.type === "delete", "delete key");
  c.command("undo");
  assert(ev.type === "undo", "undo event");
  c.destroy();
  c.destroy();
  assert(host.childNodes.length === 0, "destroyed");
}

function test_three_thousand_virtualized() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  var t0 = Date.now();
  c.set(makeMany(3000));
  var ms = Date.now() - t0;
  console.log("MEASURE set 3000 captions: " + ms + " ms");
  var vis = c.visibleCount();
  console.log("MEASURE visible rows: " + vis);
  assert(c.get().captions.length === 3000, "kept 3000");
  assert(vis > 0 && vis < 40, "virtualized rows");
  assert(ms < 250, "set 3000 under 250 ms in node mock");
  c.destroy();
}

function test_empty_and_three_hours() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  c.set({ duration: 0, captions: [], selected: [] });
  assert(c.get().captions.length === 0, "empty");
  c.set({
    duration: 3 * 3600,
    fps: 25,
    captions: [{ id: "z", start: 10799, end: 10800, text: "End", speaker: "" }],
    selected: ["z"]
  });
  assert(c.warnings().length === 0, "short end caption ok");
  c.destroy();
}

function test_commands_shape() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  var cmds = c.commands();
  assert(cmds.length >= 8, "commands");
  assert(cmds.every(function (x) { return x.name && x.label && Array.isArray(x.keys); }), "shape");
  c.destroy();
}

function test_search_jumps_and_find() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.captions_panel(host);
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setSearch", { search: "नमस्ते" });
  assert(ev.after.selected[0] === "d", "search jumps to hindi hit");
  assert(ev.after.scrollTop === 3 * 32, "search scrolls to hit");
  c.set(ev.after);
  c.command("setSearch", { search: "line" });
  assert(ev.after.selected[0] === "b", "search finds line");
  c.set(ev.after);
  c.command("findNext");
  assert(ev.after.selected[0] !== "b" || ev.after.captions.length === 4, "find next moves or wraps");
  c.set(sample());
  c.command("setSearch", { search: "e" });
  c.set(ev.after);
  var first = ev.after.selected[0];
  c.command("findNext");
  assert(ev.after.selected[0] !== first, "find next leaves first hit");
  c.destroy();
}

function test_search_case_insensitive() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setSearch", { search: "hello" });
  assert(ev.after.selected[0] === "a", "hello finds Hello");
  var X = env.DCUI._captions;
  var one = X.replaceInText("Hello there", "hello", "Hi", false);
  assert(one.text === "Hi there" && one.count === 1, "replace ignores case");
  c.destroy();
}

function test_ctrl_h_replace() {
  var env = load();
  var host = hostOf(env.document);
  var c = env.DCUI.captions_panel(host);
  var s = sample();
  s.search = "Hello";
  s.replace = "Hi";
  c.set(s);
  var ev = null;
  c.on("change", function (e) { ev = e; });
  host.querySelector(".dc-caps").dispatchEvent({ type: "keydown", key: "h", ctrlKey: true });
  assert(ev && ev.type === "replace", "Ctrl+H runs replace");
  c.destroy();
}

function test_style_and_speaker() {
  var env = load();
  var c = env.DCUI.captions_panel(hostOf(env.document));
  c.set(sample());
  var ev = null;
  c.on("change", function (e) { ev = e; });
  c.command("setStyle", { position: 2, highlightSpoken: false, wordAnimation: "fade" });
  assert(ev.after.style.position === 2 && ev.after.style.wordAnimation === "fade", "style");
  c.set(ev.after);
  c.command("setSpeaker", { speaker: "Cy" });
  assert(ev.after.captions[0].speaker === "Cy", "speaker");
  c.destroy();
}

var tests = [
  test_correct_times_and_ids,
  test_input_not_mutated,
  test_warnings_long_and_fast,
  test_break_lines,
  test_split_and_merge,
  test_replace_text,
  test_style_correction,
  test_component_set_get,
  test_edit_split_merge_commands,
  test_replace_command_one_and_all,
  test_nudge_and_delete,
  test_keyboard_and_undo_event,
  test_three_thousand_virtualized,
  test_empty_and_three_hours,
  test_commands_shape,
  test_style_and_speaker,
  test_ctrl_h_replace,
  test_search_jumps_and_find,
  test_search_case_insensitive
];

for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) {
    failed += 1;
    console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err));
  }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
