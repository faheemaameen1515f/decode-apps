"use strict";

var fs = require("fs");
var path = require("path");
var vm = require("vm");

var failed = 0, passed = 0;
function assert(cond, msg) {
  if (cond) passed++;
  else { failed++; console.log("FAIL: " + msg); }
}

function MiniNode(tag) {
  this.tagName = String(tag || "div").toUpperCase();
  this.children = [];
  this.parentNode = null;
  this.attrs = {};
  this.style = {};
  this.className = "";
  this._listeners = {};
  this._text = "";
  this.value = "";
  this.tabIndex = 0;
  this.scrollTop = 0;
  this._w = 0;
  this._h = 0;
}
MiniNode.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); if (k === "class") this.className = String(v); };
MiniNode.prototype.getAttribute = function (k) {
  if (k === "class") return this.className;
  return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null;
};
MiniNode.prototype.appendChild = function (c) {
  if (c.parentNode) c.parentNode.removeChild(c);
  c.parentNode = this;
  this.children.push(c);
  return c;
};
MiniNode.prototype.removeChild = function (c) {
  var i = this.children.indexOf(c);
  if (i >= 0) this.children.splice(i, 1);
  c.parentNode = null;
};
Object.defineProperty(MiniNode.prototype, "innerHTML", {
  get: function () { return ""; },
  set: function (v) {
    if (v === "") {
      this.children.forEach(function (c) { c.parentNode = null; });
      this.children = [];
    }
  }
});
Object.defineProperty(MiniNode.prototype, "textContent", {
  get: function () { return this._text; },
  set: function (v) { this._text = String(v); }
});
MiniNode.prototype.addEventListener = function (type, fn) {
  if (!this._listeners[type]) this._listeners[type] = [];
  this._listeners[type].push(fn);
};
MiniNode.prototype.removeEventListener = function (type, fn) {
  this._listeners[type] = (this._listeners[type] || []).filter(function (f) { return f !== fn; });
};
MiniNode.prototype.dispatchEvent = function (ev) {
  ev.target = ev.target || this;
  (this._listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
  if (this.parentNode && ev.bubbles !== false) this.parentNode.dispatchEvent(ev);
};
MiniNode.prototype.getBoundingClientRect = function () {
  return { left: 0, top: 0, width: this._w || 640, height: this._h || 480 };
};
MiniNode.prototype.focus = function () { document.activeElement = this; };

function walk(node, fn) {
  fn(node);
  (node.children || []).forEach(function (c) { walk(c, fn); });
}
function findAttr(root, key, val) {
  var hit = null;
  walk(root, function (n) {
    if (!hit && n.getAttribute && n.getAttribute(key) === val) hit = n;
  });
  return hit;
}
function countClass(root, cls) {
  var n = 0;
  walk(root, function (node) {
    if (node.className && String(node.className).indexOf(cls) >= 0) n++;
  });
  return n;
}

var document = {
  activeElement: null,
  createElement: function (tag) { return new MiniNode(tag); },
  createTextNode: function (t) {
    var n = new MiniNode("#text");
    n.textContent = t;
    return n;
  }
};
global.document = document;
global.devicePixelRatio = 1;
global.performance = { now: function () { return Date.now(); } };

vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));

function panel(state) {
  var host = new MiniNode("div");
  var c = DCUI.project_browser(host, {});
  if (state) c.set(state);
  return { host: host, c: c };
}
function fire(node, type, extra) {
  node.dispatchEvent({
    type: type, target: node, clientX: extra && extra.x || 10, clientY: extra && extra.y || 10,
    key: extra && extra.key, shiftKey: extra && extra.shiftKey, ctrlKey: extra && extra.ctrlKey,
    metaKey: extra && extra.metaKey, bubbles: true, preventDefault: function () {}
  });
}

function makeItems(n, bin) {
  var items = [];
  var i;
  for (i = 0; i < n; i++) {
    items.push({
      id: "i" + i, name: "Clip " + i, bin: bin || "root", type: i % 5 === 0 ? "audio" : "video",
      duration: i, fps: 24, size: 1000 * i, codec: "h264", label: i % 2 ? "blue" : "none",
      usage: i % 7, missing: i % 11 === 0, in: 0.1, out: 0.8, thumb: "", frames: ["f0", "f1", "f2"]
    });
  }
  return items;
}

function test_empty() {
  var p = panel();
  p.c.set(null);
  assert(p.c.get().items.length === 0, "null state empty");
  assert(p.c.visible().length === 0, "no visible items");
  p.c.destroy();
}

function test_nan_and_mutate() {
  var input = { items: [{ id: "a", name: "A", duration: NaN, usage: -3, in: 4, out: -1 }] };
  var frozen = JSON.stringify(input);
  var p = panel();
  p.c.set(input);
  var g = p.c.get();
  assert(JSON.stringify(input) === frozen, "input not mutated");
  assert(g.items[0].duration === 0, "NaN duration 0");
  assert(g.items[0].usage === 0, "negative usage 0");
  assert(g.items[0].inn === 1, "in clamped");
  assert(g.items[0].out === 0, "out clamped");
  p.c.destroy();
}

function test_bin_and_search() {
  var p = panel();
  p.c.set({
    bins: [{ id: "b1", name: "Day 1", parent: "root" }],
    currentBin: "b1",
    items: [
      { id: "1", name: "Alpha", bin: "b1" },
      { id: "2", name: "Beta", bin: "root" },
      { id: "3", name: "संवाद", bin: "b1" }
    ]
  });
  assert(p.c.visible().length === 2, "bin filter");
  p.c.command("setSearch", { text: "सं" });
  p.c.set({ bins: [{ id: "b1", name: "Day 1", parent: "root" }], currentBin: "b1", search: "सं",
    items: [{ id: "1", name: "Alpha", bin: "b1" }, { id: "3", name: "संवाद", bin: "b1" }] });
  assert(p.c.visible().length === 1 && p.c.visible()[0].id === "3", "Hindi search");
  p.c.set({ items: [{ id: "1", name: "Alpha" }], search: "zzz" });
  assert(p.c.visible().length === 0, "no hits");
  p.c.set({ items: [{ id: "1", name: "Alpha", codec: "prores", label: "blue", type: "video" }], search: "prores" });
  assert(p.c.visible().length === 1, "search matches codec");
  p.c.set({ items: [
    { id: "1", name: "Alpha take", codec: "prores", label: "blue", type: "video" },
    { id: "2", name: "Beta take", codec: "h264", label: "blue", type: "video" }
  ], search: "alpha prores" });
  assert(p.c.visible().length === 1 && p.c.visible()[0].id === "1", "search needs every word");
  p.c.destroy();
}

function test_sort_filter() {
  var p = panel();
  p.c.set({ items: makeItems(6), sort: { column: "duration", dir: "desc" } });
  var vis = p.c.visible();
  assert(vis[0].duration >= vis[vis.length - 1].duration, "duration desc");
  p.c.set({ items: makeItems(20), filters: { type: "audio", missing: false, label: "" } });
  p.c.visible().forEach(function (it) { assert(it.type === "audio", "type filter"); });
  p.c.set({ items: makeItems(20), filters: { missing: true, type: "", label: "" } });
  p.c.visible().forEach(function (it) { assert(it.missing, "missing filter"); });
  p.c.set({ items: makeItems(20), filters: { missing: false, type: "", label: "blue" } });
  p.c.visible().forEach(function (it) { assert(it.label === "blue", "label filter"); });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.labelSel.value = "green";
  p.c.labelSel.dispatchEvent({ type: "change", target: p.c.labelSel, bubbles: true });
  assert(ev && ev.after.filters.label === "green", "label select sets filter");
  p.c.destroy();
}

function test_rename() {
  var p = panel();
  p.c.set({ items: [{ id: "1", name: "Old" }] });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("rename", { id: "1", name: "New name" });
  assert(ev.after.items[0].name === "New name", "rename");
  assert(p.c.get().items[0].name === "Old", "waits for set");
  var before = ev;
  p.c.command("rename", { id: "1", name: "   " });
  assert(ev === before, "empty rename rejected");
  p.c.set({ items: [{ id: "1", name: "Old" }], selected: ["1"] });
  p.c.rootEl.dispatchEvent({ type: "keydown", target: p.c.rootEl, key: "F2", bubbles: true, preventDefault: function () {} });
  assert(document.activeElement && document.activeElement.getAttribute("data-rename") === "1", "rename field takes focus");
  p.c.destroy();
}

function test_select_and_drag() {
  var p = panel();
  p.c.set({ items: makeItems(5) });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("select", { ids: ["i1", "i2"] });
  assert(ev.after.selected.length === 2, "select two");
  p.c.set(ev.after);
  p.c.command("dragOut", { ids: ["i1", "i2"] });
  assert(ev.type === "dragOut", "drag out event");
  assert(p.c.get().items.length === 5, "drag does not remove");
  var row = p.c.rows.children[1];
  var payload = "";
  row.dispatchEvent({
    type: "dragstart", target: row, bubbles: true,
    dataTransfer: { setData: function (k, v) { payload = v; } },
    preventDefault: function () {}
  });
  assert(ev.type === "dragOut" && ev.args.ids.indexOf("i1") >= 0, "html drag emits dragOut");
  assert(payload.indexOf("i1") >= 0, "html drag carries the ids");
  p.c.destroy();
}

function test_virtual_5000() {
  var p = panel();
  var t0 = Date.now();
  p.c.set({ items: makeItems(5000) });
  var t1 = Date.now();
  assert(p.c.get().items.length === 5000, "5000 items stored");
  assert(p.c.visible().length === 5000, "5000 visible in root");
  assert(p.c._drawnRows < 80, "draws a window, not 5000 rows, got " + p.c._drawnRows);
  assert(t1 - t0 < 400, "5000 set+draw under 400 ms, got " + (t1 - t0));
  p.c.scroll.scrollTop = 3200;
  p.c._onScroll();
  assert(p.c._drawnRows < 80, "scrolled window still small");
  p.c.destroy();
}

function test_icon_view() {
  var p = panel();
  p.c.set({ view: "icon", items: makeItems(30) });
  assert(p.c.get().view === "icon", "icon view");
  assert(p.c._drawnRows > 0 && p.c._drawnRows <= 30, "icon window drawn");
  var card = p.c.icons.children[0];
  p.c._onMove({ clientX: 500, clientY: 20, target: card });
  p.c.draw();
  var img = p.c.icons.children[0].children[0].children[0];
  assert(img && img.src === "f2", "hover scrub stays after draw, got " + (img && img.src));
  assert(p.c.get().scrub && p.c.get().scrub.id === card.getAttribute("data-item") && p.c.get().scrub.frame === 2, "get reports hover scrub");
  p.c.destroy();
}

function test_keys_and_commands() {
  var p = panel();
  p.c.set({ items: makeItems(4), selected: ["i0"] });
  var list = p.c.commands();
  assert(list.length >= 8, "commands");
  list.forEach(function (c) { assert(c.name && c.label && c.keys != null && c.args, "command fields"); });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  fire(p.c.rootEl, "keydown", { key: "2" });
  assert(ev.after.view === "icon", "key 2 icon");
  p.c.set({ items: makeItems(4), selected: ["i0"] });
  fire(p.c.rootEl, "keydown", { key: "ArrowDown" });
  assert(ev.after.selected[0] === "i1", "arrow down");
  p.c.destroy();
}

function test_unicode_emoji() {
  var p = panel();
  p.c.set({ items: [{ id: "e", name: "Take 🎬", bin: "root" }], search: "🎬" });
  assert(p.c.visible().length === 1, "emoji search");
  p.c.destroy();
}

function test_destroy_copy() {
  var p = panel();
  p.c.set({ items: [{ id: "1", name: "A" }] });
  var g = p.c.get();
  g.items[0].name = "B";
  assert(p.c.get().items[0].name === "A", "get copy");
  p.c.destroy();
  p.c.set({ items: [{ id: "1", name: "A" }] });
  assert(p.c.get().items.length === 0, "destroy ignores set");
}

function test_wrong_types() {
  var p = panel();
  p.c.set({ items: "no", bins: 3, view: 9, selected: "x", sort: "name" });
  var g = p.c.get();
  assert(g.items.length === 0 && g.bins.length === 0, "bad arrays");
  assert(g.view === "list", "bad view");
  p.c.destroy();
}

function test_click_bin_and_item() {
  var p = panel();
  p.c.set({
    bins: [{ id: "b1", name: "Bin", parent: "root" }],
    items: [{ id: "1", name: "A", bin: "root" }, { id: "2", name: "B", bin: "b1" }]
  });
  var ev;
  p.c.on("change", function (e) { ev = e; });
  var bin = findAttr(p.host, "data-bin", "b1");
  assert(!!bin, "bin row");
  fire(bin, "pointerdown");
  assert(ev.after.currentBin === "b1", "click bin");
  p.c.set(ev.after);
  var item = findAttr(p.host, "data-item", "2");
  assert(!!item, "item in bin");
  fire(item, "pointerdown");
  assert(ev.after.selected[0] === "2", "click item");
  p.c.destroy();
}

function test_root_hides_bin_items() {
  var p = panel();
  p.c.set({
    currentBin: "root",
    bins: [{ id: "b1", name: "Day 1", parent: "root" }],
    items: [{ id: "1", name: "Root clip", bin: "root" }, { id: "2", name: "Bin clip", bin: "b1" }]
  });
  var ids = p.c.visible().map(function (it) { return it.id; }).join(",");
  assert(ids === "1", "root shows only root items, got " + ids);
  p.c.destroy();
}

function test_bin_children() {
  var p = panel();
  p.c.set({
    currentBin: "root",
    bins: [{ id: "b1", name: "Day 1", parent: "root" }, { id: "b2", name: "Cam A", parent: "b1" }],
    items: [
      { id: "1", name: "Root clip", bin: "root" },
      { id: "2", name: "Bin clip", bin: "b1" },
      { id: "3", name: "Child clip", bin: "b2" }
    ]
  });
  assert(p.c.visible().length === 1, "children off keeps the current bin");
  var ev;
  p.c.on("change", function (e) { ev = e; });
  p.c.command("setFilter", { children: true });
  p.c.set(ev.after);
  var ids = p.c.visible().map(function (it) { return it.id; }).sort().join(",");
  assert(ids === "1,2,3", "children shows nested bins, got " + ids);
  p.c.destroy();
}

function test_column_resize() {
  var p = panel();
  p.c.set({ items: makeItems(4) });
  var head = null, i;
  for (i = 0; i < p.c.head.children.length; i++) {
    if (p.c.head.children[i].getAttribute("data-col") === "name") head = p.c.head.children[i];
  }
  assert(!!head, "name header");
  var before = p.c._colW("name");
  head._w = before;
  fire(head, "pointerdown", { x: before - 1, y: 8 });
  p.c.rootEl.dispatchEvent({ type: "pointermove", target: p.c.rootEl, clientX: before + 40, clientY: 8, bubbles: true });
  assert(p.c._colW("name") > before, "drag header edge widens the column");
  assert(head.style.width === p.c._colW("name") + "px", "header width follows the drag");
  p.c.rootEl.dispatchEvent({ type: "keydown", target: p.c.rootEl, key: "Escape", bubbles: true, preventDefault: function () {} });
  assert(p.c._colW("name") === before, "escape restores the column width");
  fire(head, "pointerdown", { x: before - 1, y: 8 });
  p.c.rootEl.dispatchEvent({ type: "pointermove", target: p.c.rootEl, clientX: before + 40, clientY: 8, bubbles: true });
  p.c._bound.up();
  var wide = p.c._colW("name");
  p.c.rootEl.dispatchEvent({ type: "pointermove", target: p.c.rootEl, clientX: before + 80, clientY: 8, bubbles: true });
  assert(p.c._colW("name") === wide, "release ends the resize");
  fire(head, "pointerdown", { x: 20, y: 8, shiftKey: true });
  assert(p.c._colW("name") === 0, "shift click hides the column");
  fire(head, "pointerdown", { x: 20, y: 8, shiftKey: true });
  assert(p.c._colW("name") > 0, "shift click shows the column again");
  p.c.destroy();
}

function test_same_state() {
  var p = panel();
  var s = { items: makeItems(8), search: "Clip 1" };
  p.c.set(s);
  var a = p.c.visible().map(function (it) { return it.id; }).join(",");
  p.c.set(s);
  var b = p.c.visible().map(function (it) { return it.id; }).join(",");
  assert(a === b, "same visible ids");
  p.c.destroy();
}

[
  test_empty, test_nan_and_mutate, test_bin_and_search, test_sort_filter, test_rename,
  test_select_and_drag, test_virtual_5000, test_icon_view, test_keys_and_commands,
  test_unicode_emoji, test_destroy_copy, test_wrong_types, test_click_bin_and_item,
  test_root_hides_bin_items, test_bin_children, test_column_resize, test_same_state
].forEach(function (fn) {
  try { fn(); }
  catch (err) { failed++; console.log("FAIL: " + fn.name + " threw " + err.stack); }
});

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
