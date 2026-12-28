(function (root) {
  "use strict";

  var TEXT = {
    title: "Keyboard Shortcuts",
    search: "Search commands",
    set: "Set",
    panel: "Panel",
    allPanels: "All Panels",
    listen: "Press a key",
    addKey: "Add Key",
    clearKeys: "Clear Keys",
    solveMove: "Give key to this command",
    solveClear: "Clear the other command",
    importJson: "Import JSON",
    exportJson: "Export JSON",
    print: "Print Sheet",
    saveOwn: "Save Own Set",
    conflict: "Conflict",
    shared: "Shared key",
    empty: "No commands match.",
    likePremiere: "Like Premiere",
    likeAe: "Like After Effects",
    own: "Own",
    sheetTitle: "Shortcut sheet"
  };

  var GROUP_COLOR = {
    File: "#1473e6",
    Edit: "#4096f3",
    Clip: "#5cbf74",
    Sequence: "#e0a03a",
    Timeline: "#5fc2fe",
    Tools: "#066ce7",
    Layer: "#751187",
    View: "#b0b0b0",
    Playback: "#5cbf74",
    Window: "#6a6a6a"
  };

  var KEY_ROWS = [
    ["Esc", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"],
    ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace"],
    ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "\\"],
    ["Caps", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "Enter"],
    ["Shift", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "Shift"],
    ["Ctrl", "Alt", "Space", "Alt", "Ctrl"]
  ];

  function clone(v) { return JSON.parse(JSON.stringify(v)); }

  function defaultCommands() {
    return [
      { id: "file.save", label: "Save", group: "File", panel: "global" },
      { id: "file.export", label: "Export", group: "File", panel: "global" },
      { id: "edit.undo", label: "Undo", group: "Edit", panel: "global" },
      { id: "edit.redo", label: "Redo", group: "Edit", panel: "global" },
      { id: "edit.cut", label: "Cut", group: "Edit", panel: "global" },
      { id: "edit.copy", label: "Copy", group: "Edit", panel: "global" },
      { id: "edit.paste", label: "Paste", group: "Edit", panel: "global" },
      { id: "clip.speed", label: "Speed / Duration", group: "Clip", panel: "timeline" },
      { id: "seq.razor", label: "Razor", group: "Sequence", panel: "timeline" },
      { id: "play.toggle", label: "Play / Stop", group: "Playback", panel: "global" },
      { id: "play.shuttleBack", label: "Shuttle Left", group: "Playback", panel: "global" },
      { id: "play.shuttleStop", label: "Shuttle Stop", group: "Playback", panel: "global" },
      { id: "play.shuttleFwd", label: "Shuttle Right", group: "Playback", panel: "global" },
      { id: "tool.select", label: "Selection Tool", group: "Tools", panel: "timeline" },
      { id: "tool.razor", label: "Razor Tool", group: "Tools", panel: "timeline" },
      { id: "layer.new", label: "New Layer", group: "Layer", panel: "composition" },
      { id: "view.zoomIn", label: "Zoom In", group: "View", panel: "global" },
      { id: "view.zoomOut", label: "Zoom Out", group: "View", panel: "global" },
      { id: "win.export", label: "Export Window", group: "Window", panel: "global" }
    ];
  }

  function premiereBindings() {
    return {
      "file.save": ["Ctrl+S"],
      "file.export": ["Ctrl+M"],
      "edit.undo": ["Ctrl+Z"],
      "edit.redo": ["Ctrl+Shift+Z"],
      "edit.cut": ["Ctrl+X"],
      "edit.copy": ["Ctrl+C"],
      "edit.paste": ["Ctrl+V"],
      "clip.speed": ["Ctrl+R"],
      "seq.razor": ["Ctrl+K"],
      "play.toggle": ["Space"],
      "play.shuttleBack": ["J"],
      "play.shuttleStop": ["K"],
      "play.shuttleFwd": ["L"],
      "tool.select": ["V"],
      "tool.razor": ["C"],
      "layer.new": ["Ctrl+Alt+Y"],
      "view.zoomIn": ["="],
      "view.zoomOut": ["-"],
      "win.export": ["Ctrl+M"]
    };
  }

  function aeBindings() {
    return {
      "file.save": ["Ctrl+S"],
      "file.export": ["Ctrl+M"],
      "edit.undo": ["Ctrl+Z"],
      "edit.redo": ["Ctrl+Shift+Z"],
      "edit.cut": ["Ctrl+X"],
      "edit.copy": ["Ctrl+C"],
      "edit.paste": ["Ctrl+V"],
      "clip.speed": ["Ctrl+Alt+R"],
      "seq.razor": ["Ctrl+Shift+D"],
      "play.toggle": ["Space"],
      "play.shuttleBack": ["J"],
      "play.shuttleStop": ["K"],
      "play.shuttleFwd": ["L"],
      "tool.select": ["V"],
      "tool.razor": ["C"],
      "layer.new": ["Ctrl+Y"],
      "view.zoomIn": [".", "Ctrl+="],
      "view.zoomOut": [",", "Ctrl+-"],
      "win.export": ["Ctrl+M"]
    };
  }

  function defaultSets() {
    return [
      { id: "premiere", name: TEXT.likePremiere, builtin: true, bindings: premiereBindings() },
      { id: "aftereffects", name: TEXT.likeAe, builtin: true, bindings: aeBindings() },
      { id: "own", name: TEXT.own, builtin: false, bindings: premiereBindings() }
    ];
  }

  function defaultState() {
    return {
      commands: defaultCommands(),
      sets: defaultSets(),
      setId: "premiere",
      panel: "all",
      query: "",
      selectedId: "file.save",
      listening: false,
      importText: ""
    };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "commands" && Array.isArray(incoming.commands)) s.commands = clone(incoming.commands);
      else if (k === "sets" && Array.isArray(incoming.sets)) s.sets = clone(incoming.sets);
      else s[k] = incoming[k];
    });
    return s;
  }

  function normKey(k) {
    var parts = String(k || "").split("+").map(function (p) { return p.trim(); }).filter(Boolean);
    if (!parts.length) return "";
    var mods = [];
    var main = "";
    parts.forEach(function (p) {
      var u = p.toLowerCase();
      if (u === "ctrl" || u === "control" || u === "cmd" || u === "meta") { if (mods.indexOf("Ctrl") < 0) mods.push("Ctrl"); }
      else if (u === "alt" || u === "option") { if (mods.indexOf("Alt") < 0) mods.push("Alt"); }
      else if (u === "shift") { if (mods.indexOf("Shift") < 0) mods.push("Shift"); }
      else main = p.length === 1 ? p.toUpperCase() : p;
    });
    if (!main) return "";
    var order = ["Ctrl", "Alt", "Shift"];
    mods.sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); });
    return mods.concat([main === " " || main === "Spacebar" ? "Space" : main]).join("+");
  }

  function currentSet(s) {
    for (var i = 0; i < s.sets.length; i++) if (s.sets[i].id === s.setId) return s.sets[i];
    return s.sets[0];
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    if (!s.commands.length) s.commands = defaultCommands();
    if (!s.sets.length) s.sets = defaultSets();
    var ids = {};
    s.commands = s.commands.map(function (c, i) {
      var id = String(c.id || ("cmd" + i));
      ids[id] = true;
      return { id: id, label: String(c.label || id), group: String(c.group || "Edit"), panel: String(c.panel || "global") };
    });
    s.sets = s.sets.map(function (st) {
      var bindings = {};
      var src = st.bindings || {};
      Object.keys(src).forEach(function (id) {
        if (!ids[id]) return;
        var keys = [];
        (src[id] || []).forEach(function (k) {
          var n = normKey(k);
          if (n && keys.indexOf(n) < 0) keys.push(n);
        });
        bindings[id] = keys;
      });
      return { id: String(st.id), name: String(st.name || st.id), builtin: !!st.builtin, bindings: bindings };
    });
    if (!currentSet(s)) s.setId = s.sets[0].id;
    if (s.panel !== "all" && s.panel !== "global" && s.panel !== "timeline" && s.panel !== "composition") s.panel = "all";
    s.query = String(s.query || "");
    s.listening = !!s.listening;
    var found = false;
    s.commands.forEach(function (c) { if (c.id === s.selectedId) found = true; });
    if (!found) s.selectedId = s.commands[0] ? s.commands[0].id : null;
    return s;
  }

  function commandById(s, id) {
    for (var i = 0; i < s.commands.length; i++) if (s.commands[i].id === id) return s.commands[i];
    return null;
  }

  function findConflicts(state) {
    var s = correctState(state);
    var set = currentSet(s);
    var map = {};
    var conflicts = [];
    s.commands.forEach(function (c) {
      (set.bindings[c.id] || []).forEach(function (key) {
        var slot = c.panel + "||" + key;
        if (!map[slot]) map[slot] = [];
        map[slot].push(c.id);
      });
    });
    Object.keys(map).forEach(function (slot) {
      if (map[slot].length > 1) {
        var parts = slot.split("||");
        conflicts.push({ panel: parts[0], key: parts[1], commands: map[slot].slice() });
      }
    });
    return conflicts;
  }

  function filterCommands(state) {
    var s = correctState(state);
    var q = s.query.toLowerCase();
    return s.commands.filter(function (c) {
      if (s.panel !== "all" && c.panel !== s.panel && c.panel !== "global") return false;
      if (!q) return true;
      return c.label.toLowerCase().indexOf(q) >= 0 || c.id.toLowerCase().indexOf(q) >= 0 || c.group.toLowerCase().indexOf(q) >= 0;
    });
  }

  function exportJson(state) {
    var s = correctState(state);
    var set = currentSet(s);
    return JSON.stringify({ name: set.name, id: set.id, bindings: set.bindings }, null, 2);
  }

  function importJson(state, text) {
    var s = correctState(state);
    var data;
    try { data = JSON.parse(String(text || "")); } catch (e) { return { ok: false, state: s, error: "JSON is not valid." }; }
    if (!data || typeof data !== "object" || !data.bindings || typeof data.bindings !== "object") {
      return { ok: false, state: s, error: "JSON has no bindings." };
    }
    var id = "own";
    var found = false;
    s.sets = s.sets.map(function (st) {
      if (st.id !== id) return st;
      found = true;
      return { id: id, name: String(data.name || TEXT.own), builtin: false, bindings: data.bindings };
    });
    if (!found) s.sets.push({ id: id, name: String(data.name || TEXT.own), builtin: false, bindings: data.bindings });
    s.setId = id;
    return { ok: true, state: correctState(s), error: null };
  }

  function keyFromEvent(ev) {
    var key = ev.key;
    if (!key || key === "Control" || key === "Shift" || key === "Alt" || key === "Meta") return "";
    if (key === "Escape") return "Escape";
    var parts = [];
    if (ev.ctrlKey || ev.metaKey) parts.push("Ctrl");
    if (ev.altKey) parts.push("Alt");
    if (ev.shiftKey) parts.push("Shift");
    parts.push(key === " " ? "Space" : key);
    return normKey(parts.join("+"));
  }

  function sheetText(state) {
    var s = correctState(state);
    var set = currentSet(s);
    var lines = [TEXT.sheetTitle + " — " + set.name];
    s.commands.forEach(function (c) {
      lines.push(c.group + " / " + c.label + "  " + ((set.bindings[c.id] || []).join(", ") || "—"));
    });
    return lines.join("\n");
  }

  function el(doc, tag, attrs, children) {
    var node = doc.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (k === "className") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "value") { node.value = v; node.setAttribute("value", v == null ? "" : String(v)); }
      else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : String(v));
    });
    (children || []).forEach(function (c) {
      if (c == null) return;
      if (typeof c === "string") node.appendChild(doc.createTextNode(c));
      else node.appendChild(c);
    });
    return node;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  function shortcutsEditor(host) {
    if (!host) throw new Error("shortcuts_editor needs a host element");
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [] };
    var destroyed = false;
    var rootEl = el(doc, "div", { className: "dc-keys", tabindex: "0", role: "application", "aria-label": TEXT.title });
    host.appendChild(rootEl);

    function emit(p) { (listeners.change || []).forEach(function (fn) { fn(p); }); }
    function commit(type, args, next) { emit({ type: type, args: args || {}, before: clone(state), after: correctState(next) }); }
    function view() { return correctState(state); }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      var set = currentSet(v);
      var conflicts = findConflicts(v);
      var conflictKeys = {};
      conflicts.forEach(function (c) { conflictKeys[c.key] = true; });
      clear(rootEl);

      var setSel = el(doc, "select");
      v.sets.forEach(function (st) {
        var o = el(doc, "option", { value: st.id, text: st.name });
        if (st.id === v.setId) o.selected = true;
        setSel.appendChild(o);
      });
      setSel.value = v.setId;
      setSel.addEventListener("change", function () { api.command("setSet", { setId: setSel.value }); });

      var panelSel = el(doc, "select");
      [["all", TEXT.allPanels], ["global", "Global"], ["timeline", "Timeline"], ["composition", "Composition"]].forEach(function (it) {
        var o = el(doc, "option", { value: it[0], text: it[1] });
        if (v.panel === it[0]) o.selected = true;
        panelSel.appendChild(o);
      });
      panelSel.value = v.panel;
      panelSel.addEventListener("change", function () { api.command("setPanel", { panel: panelSel.value }); });

      var search = el(doc, "input", { type: "text", value: state.query });
      search.setAttribute("placeholder", TEXT.search);
      search.addEventListener("change", function () { api.command("setQuery", { query: search.value }); });

      rootEl.appendChild(el(doc, "div", { className: "dc-keys-head" }, [
        el(doc, "strong", { text: TEXT.title }), setSel, panelSel, search
      ]));

      var kb = el(doc, "div", { className: "dc-kb" });
      var keyOwners = {};
      v.commands.forEach(function (c) {
        (set.bindings[c.id] || []).forEach(function (k) {
          var main = k.split("+").pop();
          if (!keyOwners[main]) keyOwners[main] = [];
          if (keyOwners[main].indexOf(c) < 0) keyOwners[main].push(c);
        });
      });
      KEY_ROWS.forEach(function (row) {
        var r = el(doc, "div", { className: "dc-kb-row" });
        row.forEach(function (lab) {
          var cls = "dc-kb-key";
          if (lab === "Space") cls += " space";
          else if (lab.length > 1) cls += " wide";
          var conflictHit = conflictKeys[lab] || conflictKeys[normKey(lab)];
          if (!conflictHit) {
            Object.keys(conflictKeys).forEach(function (ck) {
              if (ck.split("+").pop() === lab || ck.split("+").pop() === lab.toUpperCase()) conflictHit = true;
            });
          }
          if (conflictHit) cls += " conflict";
          var owners = keyOwners[lab] || keyOwners[lab.toUpperCase()] || [];
          var owner = null;
          owners.forEach(function (c) { if (c.id === v.selectedId) owner = c; });
          if (!owner && owners.length) owner = owners[0];
          if (owners.length > 1) cls += " shared";
          var title = lab;
          if (owners.length) title = lab + ": " + owners.map(function (c) { return c.label; }).join(", ");
          if (owners.length > 1) title = TEXT.shared + " — " + title;
          var keyEl = el(doc, "div", { className: cls, text: lab, title: title });
          if (owner) keyEl.style.background = GROUP_COLOR[owner.group] || "#4b4b4b";
          r.appendChild(keyEl);
        });
        kb.appendChild(r);
      });
      rootEl.appendChild(kb);

      var list = el(doc, "div", { className: "dc-keys-list" });
      var shown = filterCommands(v);
      if (!shown.length) list.appendChild(el(doc, "div", { className: "dc-keys-row", text: TEXT.empty }));
      var lastGroup = "";
      shown.forEach(function (c) {
        if (c.group !== lastGroup) {
          list.appendChild(el(doc, "div", { className: "dc-keys-group", text: c.group }));
          lastGroup = c.group;
        }
        var keys = set.bindings[c.id] || [];
        var hasConflict = conflicts.some(function (cf) { return cf.commands.indexOf(c.id) >= 0; });
        var row = el(doc, "div", { className: "dc-keys-row" + (c.id === v.selectedId ? " on" : "") + (hasConflict ? " conflict" : "") });
        row.appendChild(el(doc, "span", { text: c.label }));
        row.appendChild(el(doc, "span", { className: "dc-chip", text: keys.join("  ") || "—" }));
        row.addEventListener("click", function () { api.command("select", { id: c.id }); });
        list.appendChild(row);
      });

      var side = el(doc, "div", { className: "dc-keys-side" });
      var selCmd = commandById(v, v.selectedId);
      side.appendChild(el(doc, "h2", { text: selCmd ? selCmd.label : TEXT.title }));
      (set.bindings[v.selectedId] || []).forEach(function (k) {
        side.appendChild(el(doc, "span", { className: "dc-chip", text: k }));
      });
      var add = el(doc, "button", { className: v.listening ? "on" : "", text: v.listening ? TEXT.listen : TEXT.addKey, title: TEXT.addKey });
      add.addEventListener("click", function () { api.command("listen", { on: !v.listening }); });
      var clr = el(doc, "button", { text: TEXT.clearKeys, title: TEXT.clearKeys });
      clr.addEventListener("click", function () { api.command("clearKeys", { id: v.selectedId }); });
      side.appendChild(add);
      side.appendChild(clr);
      conflicts.filter(function (cf) { return cf.commands.indexOf(v.selectedId) >= 0; }).forEach(function (cf) {
        side.appendChild(el(doc, "div", { className: "dc-conflict", text: TEXT.conflict + ": " + cf.key + " → " + cf.commands.join(", ") }));
        var mv = el(doc, "button", { text: TEXT.solveMove, title: TEXT.solveMove });
        mv.addEventListener("click", function () { api.command("solve", { key: cf.key, keep: v.selectedId }); });
        var cl = el(doc, "button", { text: TEXT.solveClear, title: TEXT.solveClear });
        cl.addEventListener("click", function () { api.command("solve", { key: cf.key, clearOthers: true, keep: v.selectedId }); });
        side.appendChild(mv);
        side.appendChild(cl);
      });

      var tools = el(doc, "div", { className: "dc-keys-tools" });
      var exp = el(doc, "button", { text: TEXT.exportJson, title: TEXT.exportJson });
      exp.addEventListener("click", function () { api.command("exportJson"); });
      var imp = el(doc, "button", { text: TEXT.importJson, title: TEXT.importJson });
      imp.addEventListener("click", function () { api.command("importJson", { text: state.importText }); });
      var pr = el(doc, "button", { text: TEXT.print, title: TEXT.print });
      pr.addEventListener("click", function () { api.command("printSheet"); });
      var save = el(doc, "button", { text: TEXT.saveOwn, title: TEXT.saveOwn });
      save.addEventListener("click", function () { api.command("saveOwn"); });
      tools.appendChild(exp); tools.appendChild(imp); tools.appendChild(pr); tools.appendChild(save);

      var sheet = el(doc, "pre", { className: "dc-sheet", text: sheetText(v) });
      rootEl.appendChild(tools);
      rootEl.appendChild(el(doc, "div", { className: "dc-keys-body" }, [list, side]));
      rootEl.appendChild(sheet);
    }

    function onKey(ev) {
      var v = view();
      if (v.listening) {
        var k = keyFromEvent(ev);
        if (k === "Escape") api.command("listen", { on: false });
        else if (k) api.command("assign", { id: v.selectedId, key: k });
        ev.preventDefault();
        return;
      }
      var tag = ev.target && ev.target.tagName;
      if (tag === "INPUT" || tag === "SELECT") return;
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        api.command("move", { dir: ev.key === "ArrowDown" ? 1 : -1 });
        ev.preventDefault();
      }
    }
    rootEl.addEventListener("keydown", onKey);

    var api = {
      set: function (next) { state = mergeState(defaultState(), next || {}); drawAll(); return api; },
      get: function () { return clone(state); },
      on: function (name, fn) { if (!listeners[name]) listeners[name] = []; listeners[name].push(fn); return api; },
      command: function (name, args) {
        args = args || {};
        var next = clone(state);
        var v = view();
        var set = currentSet(v);
        if (name === "setSet") { next.setId = args.setId; commit("setSet", args, next); }
        else if (name === "setPanel") { next.panel = args.panel; commit("setPanel", args, next); }
        else if (name === "setQuery") { next.query = String(args.query || ""); commit("setQuery", args, next); }
        else if (name === "select") { next.selectedId = args.id; commit("select", args, next); }
        else if (name === "listen") { next.listening = !!args.on; commit("listen", args, next); }
        else if (name === "assign") {
          var key = normKey(args.key);
          next.sets = v.sets.map(function (st) {
            if (st.id !== v.setId) return st;
            var b = clone(st.bindings);
            var list = (b[args.id] || []).slice();
            if (key && list.indexOf(key) < 0) list.push(key);
            b[args.id] = list;
            return { id: st.id, name: st.name, builtin: st.builtin, bindings: b };
          });
          next.listening = false;
          commit("assign", args, next);
        } else if (name === "clearKeys") {
          next.sets = v.sets.map(function (st) {
            if (st.id !== v.setId) return st;
            var b = clone(st.bindings);
            b[args.id] = [];
            return { id: st.id, name: st.name, builtin: st.builtin, bindings: b };
          });
          commit("clearKeys", args, next);
        } else if (name === "solve") {
          next.sets = v.sets.map(function (st) {
            if (st.id !== v.setId) return st;
            var b = clone(st.bindings);
            Object.keys(b).forEach(function (id) {
              if (id === args.keep) return;
              b[id] = (b[id] || []).filter(function (k) { return k !== args.key; });
            });
            if (!args.clearOthers && !(b[args.keep] || []).length) b[args.keep] = [args.key];
            return { id: st.id, name: st.name, builtin: st.builtin, bindings: b };
          });
          commit("solve", args, next);
        } else if (name === "saveOwn") {
          next.sets = v.sets.map(function (st) {
            if (st.id !== "own") return st;
            return { id: "own", name: TEXT.own, builtin: false, bindings: clone(set.bindings) };
          });
          next.setId = "own";
          commit("saveOwn", args, next);
        } else if (name === "exportJson") {
          emit({ type: "exportJson", args: { json: exportJson(v) }, before: clone(state), after: clone(v) });
        } else if (name === "importJson") {
          var res = importJson(v, args.text);
          if (!res.ok) emit({ type: "importError", args: { error: res.error }, before: clone(state), after: clone(state) });
          else commit("importJson", args, res.state);
        } else if (name === "printSheet") {
          emit({ type: "printSheet", args: { text: sheetText(v) }, before: clone(state), after: clone(v) });
        } else if (name === "move") {
          var shown = filterCommands(v);
          var ix = 0;
          shown.forEach(function (c, i) { if (c.id === v.selectedId) ix = i; });
          ix = Math.max(0, Math.min(shown.length - 1, ix + (args.dir || 1)));
          if (shown[ix]) { next.selectedId = shown[ix].id; commit("select", args, next); }
        }
        return api;
      },
      commands: function () {
        return [
          { name: "setSet", label: TEXT.set, keys: [], args: { setId: "string" } },
          { name: "assign", label: TEXT.addKey, keys: [], args: { id: "string", key: "string" } },
          { name: "solve", label: TEXT.solveMove, keys: [], args: { key: "string", keep: "string" } },
          { name: "exportJson", label: TEXT.exportJson, keys: [], args: {} },
          { name: "importJson", label: TEXT.importJson, keys: [], args: { text: "string" } },
          { name: "printSheet", label: TEXT.print, keys: [], args: {} },
          { name: "saveOwn", label: TEXT.saveOwn, keys: [], args: {} }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        rootEl.removeEventListener("keydown", onKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      conflicts: function () { return findConflicts(state); },
      sheet: function () { return sheetText(state); }
    };
    drawAll();
    return api;
  }

  var DCUI = root.DCUI || (root.DCUI = {});
  function wrapShared(make) {
    return function (host, options) {
      var c = make(host, options);
      function paint() { if (root.DCUI && root.DCUI.controls) root.DCUI.controls.adopt(host); }
      var rawSet = c.set;
      c.set = function (s) { var r = rawSet.call(c, s); paint(); return r; };
      paint();
      return c;
    };
  }
  DCUI.shortcuts_editor = wrapShared(shortcutsEditor);
  DCUI._shortcuts = {
    TEXT: TEXT,
    correctState: correctState,
    findConflicts: findConflicts,
    filterCommands: filterCommands,
    exportJson: exportJson,
    importJson: importJson,
    normKey: normKey,
    sheetText: sheetText,
    keyFromEvent: keyFromEvent
  };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
