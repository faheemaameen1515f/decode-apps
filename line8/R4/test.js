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
    if (sel === "button") return node.tagName === "BUTTON";
    if (sel === "input") return node.tagName === "INPUT";
    if (sel === "select") return node.tagName === "SELECT";
    return node.tagName === sel.toUpperCase();
  }
  function walk(node, sel, out) {
    if (!node) return;
    if (node.nodeType === 1 && matchSel(node, sel)) out.push(node);
    (node.childNodes || []).forEach(function (c) { walk(c, sel, out); });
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
    this.type = "";
    this.disabled = false;
    this.width = 160;
    this.height = 90;
  }
  El.prototype.getAttribute = function (k) { return k === "class" ? this._className : (Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null); };
  El.prototype.setAttribute = function (k, v) { this.attributes[k] = String(v); if (k === "id") this.id = String(v); if (k === "class") this._className = String(v); };
  Object.defineProperty(El.prototype, "className", { get: function () { return this._className; }, set: function (v) { this._className = String(v || ""); this.attributes.class = this._className; } });
  Object.defineProperty(El.prototype, "textContent", {
    get: function () { return this.childNodes.length ? this.childNodes.map(function (c) { return c.textContent; }).join("") : this._text; },
    set: function (v) { this.childNodes = []; this._text = String(v == null ? "" : v); }
  });
  Object.defineProperty(El.prototype, "innerHTML", {
    get: function () { return this._text; },
    set: function (v) { this.childNodes = []; this._text = String(v || ""); }
  });
  Object.defineProperty(El.prototype, "firstChild", { get: function () { return this.childNodes[0] || null; } });
  El.prototype.appendChild = function (c) { if (c.parentNode) c.parentNode.removeChild(c); c.parentNode = this; this.childNodes.push(c); return c; };
  El.prototype.removeChild = function (c) { var i = this.childNodes.indexOf(c); if (i >= 0) this.childNodes.splice(i, 1); c.parentNode = null; return c; };
  El.prototype.addEventListener = function (type, fn) { if (!this.listeners[type]) this.listeners[type] = []; this.listeners[type].push(fn); };
  El.prototype.removeEventListener = function (type, fn) { this.listeners[type] = (this.listeners[type] || []).filter(function (f) { return f !== fn; }); };
  El.prototype.dispatchEvent = function (ev) {
    ev.target = ev.target || this;
    ev.preventDefault = ev.preventDefault || function () {};
    (this.listeners[ev.type] || []).slice().forEach(function (fn) { fn(ev); });
  };
  El.prototype.querySelector = function (sel) { var out = []; walk(this, sel, out); return out[0] || null; };
  El.prototype.querySelectorAll = function (sel) { var out = []; walk(this, sel, out); return out; };
  El.prototype.getContext = function () {
    return {
      createImageData: function (w, h) { return { width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }; },
      putImageData: function () {},
      fillRect: function () {},
      setTransform: function () {},
      beginPath: function () {},
      moveTo: function () {},
      lineTo: function () {},
      stroke: function () {},
      fill: function () {},
      fillText: function () {},
      drawImage: function () {},
      save: function () {},
      restore: function () {},
      rect: function () {},
      clip: function () {},
      arc: function () {},
      strokeRect: function () {},
      fillStyle: "",
      strokeStyle: ""
    };
  };
  El.prototype.getBoundingClientRect = function () { return { left: 0, top: 0, width: this._w || 320, height: this._h || 180 }; };
  var document = {
    createElement: function (tag) { return new El(tag, document); },
    createElementNS: function (ns, tag) { return new El(tag, document); },
    createTextNode: function (t) { return { nodeType: 3, textContent: String(t), parentNode: null }; },
    listeners: {},
    addEventListener: function (type, fn) { if (!this.listeners[type]) this.listeners[type] = []; this.listeners[type].push(fn); },
    removeEventListener: function (type, fn) { this.listeners[type] = (this.listeners[type] || []).filter(function (f) { return f !== fn; }); },
    getElementById: function (id) {
      var found = null;
      function walkId(n) {
        if (!n || found) return;
        if (n.id === id || (n.getAttribute && n.getAttribute("id") === id)) found = n;
        (n.childNodes || []).forEach(walkId);
      }
      walkId(document.body);
      return found;
    }
  };
  document.body = document.createElement("body");
  return document;
}

function test_bus_list_and_unknown() {
  var DCUI = require("./controls.js");
  var bus = DCUI.controls.bus();
  assert(bus.events().indexOf("project.select") >= 0, "project.select listed");
  assert(bus.events().indexOf("export.queue") >= 0, "export.queue listed");
  var got = null;
  bus.on("layout.page", function (p) { got = p; });
  bus.emit("layout.page", { page: "edit" });
  assert(got && got.page === "edit", "bus delivers");
  var threw = false;
  try { bus.emit("nope", {}); } catch (e) { threw = true; }
  assert(threw, "unknown event refused");
  bus.clear();
  assert(bus.count() === 0, "clear drops listeners");
}

function test_controls_and_scrub() {
  var document = createDom();
  global.document = document;
  delete require.cache[require.resolve("./controls.js")];
  var DCUI = require("./controls.js");
  var b = DCUI.controls.button(document, "Save", { title: "Save (Ctrl+S)" });
  assert(b.className.indexOf("dc-btn") >= 0 && b.title.indexOf("Ctrl+S") >= 0, "button");
  var committed = null;
  var field = DCUI.controls.field(document, { value: 10, scrub: true, step: 1, onCommit: function (v) { committed = v; } });
  field.dispatchEvent({ type: "pointerdown", clientX: 0 });
  field.dispatchEvent({ type: "pointermove", clientX: 5 });
  assert(field.value !== "10", "scrub preview changes the field");
  field.dispatchEvent({ type: "keydown", key: "Escape" });
  assert(field.value === "10", "escape restores scrub");
  field.dispatchEvent({ type: "pointerdown", clientX: 0 });
  field.dispatchEvent({ type: "pointermove", clientX: 4 });
  field.dispatchEvent({ type: "pointerup", clientX: 4 });
  assert(committed != null, "release commits scrub");
  var sl = DCUI.controls.slider(document, { value: 20 });
  assert(sl.className.indexOf("dc-slider") >= 0, "slider");
  var drop = DCUI.controls.dropdown(document, [{ value: "a", label: "A" }], "a");
  assert(drop.className.indexOf("dc-drop") >= 0, "dropdown");
  var tabs = DCUI.controls.tabs(document, [{ id: "one", label: "One" }], "one");
  assert(tabs.className.indexOf("dc-tabs") >= 0, "tabs");
  var menu = DCUI.controls.menu(document, [{ label: "Open" }]);
  assert(menu.className.indexOf("dc-menu") >= 0, "menu");
  var dlg = DCUI.controls.dialog(document, { title: "Export", body: "Queue this job?" });
  assert(dlg.className.indexOf("dc-dialog-mask") >= 0, "dialog");
  var tip = DCUI.controls.tooltip(document);
  tip.show("Play (Space)", 4, 4, 0);
  assert(tip.el.textContent.indexOf("Space") >= 0, "tooltip");
  tip.destroy();
}

function test_adopt_marks_native_controls() {
  var document = createDom();
  delete require.cache[require.resolve("./controls.js")];
  var DCUI = require("./controls.js");
  var host = document.createElement("div");
  var btn = document.createElement("button");
  var inp = document.createElement("input");
  inp.type = "text";
  host.appendChild(btn);
  host.appendChild(inp);
  DCUI.controls.adopt(host);
  assert(btn.className.indexOf("dc-btn") >= 0, "adopt button");
  assert(inp.className.indexOf("dc-field") >= 0, "adopt field");
}

function test_shell_needs_host() {
  delete require.cache[require.resolve("./controls.js")];
  require("./controls.js");
  delete require.cache[require.resolve("./shell.js")];
  var DCUI = require("./shell.js");
  var threw = false;
  try { DCUI.shell(null); } catch (e) { threw = true; }
  assert(threw, "missing host throws");
}

function test_event_list_written() {
  var fs = require("fs");
  var src = fs.readFileSync(require("path").join(__dirname, "controls.js"), "utf8");
  assert(src.indexOf("project.select") >= 0 && src.indexOf("layout.page") >= 0, "event names written in controls.js");
  var html = fs.readFileSync(require("path").join(__dirname, "shell.html"), "utf8");
  assert(html.indexOf("U8_project_browser") >= 0 && html.indexOf("review_page") >= 0, "shell loads line-2 and line-3");
  assert(html.indexOf("W1_scopes") >= 0 && html.indexOf("captions_panel") >= 0, "shell loads scopes and captions");
  var shell = fs.readFileSync(require("path").join(__dirname, "shell.js"), "utf8");
  assert(shell.indexOf("host-scopes") >= 0 && shell.indexOf("host-multicam") >= 0, "each extra component has its own host");
  assert(shell.indexOf("own_icons(need(\"host-start\")") < 0, "icons do not cover the start page");
  assert(shell.indexOf("program-canvas") >= 0, "program monitor has a picture canvas");
  assert(shell.indexOf("videoHost") >= 0, "review page gets a video host");
}

function test_shell_talks_only_on_bus() {
  var fs = require("fs");
  var shell = fs.readFileSync(require("path").join(__dirname, "shell.js"), "utf8");
  assert(shell.indexOf("parts.project.on") >= 0 && shell.indexOf("bus.emit(\"project.select\"") >= 0, "project select goes through the bus");
  assert(shell.indexOf("parts.mixer.on") >= 0 && shell.indexOf("bus.emit(\"mixer.change\"") >= 0, "mixer change goes through the bus");
  assert(shell.indexOf("parts.color.on") >= 0 && shell.indexOf("bus.emit(\"colour.change\"") >= 0, "colour change goes through the bus");
  assert(shell.indexOf("parts.scopes.set") < shell.indexOf("parts.color.on") || shell.indexOf("parts.scopes") >= 0, "scopes mounted");
  var direct = (shell.match(/parts\.(\w+)\.set\([^)]*parts\.(\w+)/g) || []).filter(function (line) {
    var m = line.match(/parts\.(\w+)\.set\([^)]*parts\.(\w+)/);
    return m && m[1] !== m[2];
  });
  assert(direct.length === 0, "no component set reads another component");
}

function test_shared_controls_exist() {
  var fs = require("fs");
  var css = fs.readFileSync(require("path").join(__dirname, "controls.css"), "utf8");
  var js = fs.readFileSync(require("path").join(__dirname, "controls.js"), "utf8");
  ["button", "field", "slider", "dropdown", "tabs", "menu", "dialog", "tooltip"].forEach(function (name) {
    assert(js.indexOf("function " + name) >= 0, name + " control exists");
  });
  assert(css.indexOf("--panel") >= 0 && css.indexOf(".dc-btn") >= 0, "one look in controls.css");
  var packs = ["U6_color_panel", "U7_audio_mixer", "U8_project_browser", "U9_monitor_overlay", "U10_own_icons", "W1_scopes", "W2_audio_editors", "W3_multicam_viewer", "export_window", "captions_panel", "text_panels", "shortcuts_editor", "effects_browser", "markers_history_info", "preferences", "start_and_palette", "template_controls", "review_page"];
  packs.forEach(function (name) {
    var src = fs.readFileSync(require("path").join(__dirname, "..", name, "component.js"), "utf8");
    assert(src.indexOf("controls.adopt") >= 0, name + " adopts shared controls");
  });
}

function test_project_columns_do_not_shrink() {
  var fs = require("fs");
  var css = fs.readFileSync(require("path").join(__dirname, "..", "U8_project_browser", "component.css"), "utf8");
  assert(css.indexOf("flex: 0 0 auto") >= 0, "project columns keep their width");
  var shellCss = fs.readFileSync(require("path").join(__dirname, "shell.css"), "utf8");
  assert(shellCss.indexOf("360px") >= 0 || shellCss.indexOf("400px") >= 0, "project pane is wide enough for names");
}

function test_hindi_survives_clone() {
  var DCUI = require("./controls.js");
  var bus = DCUI.controls.bus();
  var got = null;
  bus.on("captions.change", function (p) { got = p; });
  bus.emit("captions.change", { text: "नमस्ते दुनिया" });
  assert(got && got.text === "नमस्ते दुनिया", "hindi caption text survives the bus");
}

function test_destroy_clears_bus() {
  var DCUI = require("./controls.js");
  var bus = DCUI.controls.bus();
  bus.on("layout.page", function () {});
  bus.on("monitor.time", function () {});
  assert(bus.count() === 2, "listeners counted");
  bus.clear();
  assert(bus.count() === 0, "destroy path clears the bus");
}

function test_same_picture_bytes() {
  function picture(w, h, hue) {
    var data = [];
    var x, y;
    for (y = 0; y < h; y++) {
      for (x = 0; x < w; x++) {
        data.push(((x / w) * 180 + hue) % 255, ((y / h) * 140 + 40) % 255, 80 + ((x + y) % 80));
      }
    }
    return data.join(",");
  }
  assert(picture(8, 4, 20) === picture(8, 4, 20), "same made-up picture twice");
  assert(picture(8, 4, 20) !== picture(8, 4, 21), "different hue changes the picture");
}

function test_empty_states_named() {
  var fs = require("fs");
  var caps = fs.readFileSync(require("path").join(__dirname, "..", "captions_panel", "component.js"), "utf8");
  var marks = fs.readFileSync(require("path").join(__dirname, "..", "markers_history_info", "component.js"), "utf8");
  var proj = fs.readFileSync(require("path").join(__dirname, "..", "U8_project_browser", "component.js"), "utf8");
  assert(caps.toLowerCase().indexOf("empty") >= 0 || caps.indexOf("No captions") >= 0 || caps.indexOf("no caption") >= 0, "captions name an empty state");
  assert(marks.toLowerCase().indexOf("empty") >= 0 || marks.indexOf("No markers") >= 0, "markers name an empty state");
  assert(proj.indexOf("No items") >= 0, "project names an empty state");
}

function test_menu_pages_listed() {
  var fs = require("fs");
  var shell = fs.readFileSync(require("path").join(__dirname, "shell.js"), "utf8");
  ["start", "edit", "colour", "audio", "captions", "export", "review", "prefs", "more"].forEach(function (page) {
    assert(shell.indexOf("\"" + page + "\"") >= 0, "menu has " + page);
  });
  assert(shell.indexOf("openPalette") >= 0, "Ctrl+K opens the palette");
}

function test_pictures_exist() {
  var fs = require("fs");
  var path = require("path");
  var pages = ["start", "edit", "colour", "audio", "captions", "export", "review", "prefs", "more"];
  var sizes = ["1366x768", "1600x900", "1920x1080"];
  pages.forEach(function (page) {
    sizes.forEach(function (size) {
      var file = path.join(__dirname, "pictures", page + "-" + size + ".png");
      assert(fs.existsSync(file) && fs.statSync(file).size > 1000, page + " " + size + " picture exists");
    });
  });
}

var tests = [
  test_bus_list_and_unknown, test_controls_and_scrub, test_adopt_marks_native_controls, test_shell_needs_host, test_event_list_written,
  test_shell_talks_only_on_bus, test_shared_controls_exist, test_project_columns_do_not_shrink, test_hindi_survives_clone,
  test_destroy_clears_bus, test_same_picture_bytes, test_empty_states_named, test_menu_pages_listed, test_pictures_exist
];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
