(function (root) {
  "use strict";

  var TEXT = {
    title: "Start",
    newProject: "New Project",
    open: "Open",
    recover: "Recover",
    templates: "Templates",
    recent: "Recent",
    palette: "Search commands",
    noRecent: "No recent projects.",
    noMatch: "No commands match.",
    leave: "Leave tour",
    next: "Next",
    back: "Back",
    crash: "A project can be recovered after a crash."
  };

  function clone(v) { return JSON.parse(JSON.stringify(v)); }

  function defaultCommands() {
    return [
      { id: "file.new", label: "New Project", keys: "Ctrl+N" },
      { id: "file.open", label: "Open Project", keys: "Ctrl+O" },
      { id: "file.save", label: "Save", keys: "Ctrl+S" },
      { id: "file.export", label: "Export", keys: "Ctrl+M" },
      { id: "edit.undo", label: "Undo", keys: "Ctrl+Z" },
      { id: "view.zoom", label: "Zoom to Fit", keys: "\\" }
    ];
  }

  function defaultState() {
    return {
      recents: [],
      templates: [],
      crash: null,
      commands: defaultCommands(),
      recentCommands: [],
      paletteOpen: false,
      query: "",
      paletteIndex: 0,
      tour: { active: false, index: 0, steps: [] },
      tooltip: { text: "", x: 0, y: 0, visible: false }
    };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "tour") s.tour = Object.assign({}, s.tour, incoming.tour || {});
      else if (k === "tooltip") s.tooltip = Object.assign({}, s.tooltip, incoming.tooltip || {});
      else if ((k === "recents" || k === "templates" || k === "commands" || k === "recentCommands") && Array.isArray(incoming[k])) s[k] = clone(incoming[k]);
      else if (k === "crash") s.crash = incoming.crash == null ? null : clone(incoming.crash);
      else s[k] = incoming[k];
    });
    return s;
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    s.recents = (s.recents || []).map(function (r, i) {
      return { id: String(r.id || ("r" + i)), name: String(r.name || "Project"), path: String(r.path || ""), thumb: r.thumb || "", modified: String(r.modified || "") };
    });
    s.templates = (s.templates || []).map(function (t, i) {
      return { id: String(t.id || ("t" + i)), name: String(t.name || "Template"), thumb: t.thumb || "" };
    });
    if (!s.commands.length) s.commands = defaultCommands();
    s.query = String(s.query || "");
    s.paletteOpen = !!s.paletteOpen;
    s.paletteIndex = Math.max(0, Math.floor(Number(s.paletteIndex) || 0));
    s.tour.steps = Array.isArray(s.tour.steps) ? s.tour.steps : [];
    s.tour.index = Math.max(0, Math.min(s.tour.steps.length ? s.tour.steps.length - 1 : 0, Math.floor(Number(s.tour.index) || 0)));
    s.tour.active = !!s.tour.active && s.tour.steps.length > 0;
    s.tooltip.visible = !!s.tooltip.visible;
    return s;
  }

  function editDistance(a, b) {
    a = String(a); b = String(b);
    var prev = [];
    for (var j = 0; j <= b.length; j++) prev[j] = j;
    for (var i = 1; i <= a.length; i++) {
      var cur = [i];
      for (j = 1; j <= b.length; j++) {
        var cost = a.charAt(i - 1) === b.charAt(j - 1) ? 0 : 1;
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
      }
      prev = cur;
    }
    return prev[b.length];
  }

  function scoreCommand(cmd, query, recent) {
    var label = String(cmd.label || "").toLowerCase();
    var q = String(query || "").toLowerCase().trim();
    var recentBoost = recent.indexOf(cmd.id) >= 0 ? 8 - Math.min(7, recent.indexOf(cmd.id)) : 0;
    if (!q) return 10 + recentBoost;
    if (label === q) return 100 + recentBoost;
    if (label.indexOf(q) === 0) return 80 + recentBoost;
    if (label.indexOf(q) >= 0) return 60 + recentBoost;
    var compact = label.replace(/\s+/g, "");
    var d = editDistance(compact, q.replace(/\s+/g, ""));
    if (d <= 2) return 40 - d + recentBoost;
    var qi = 0;
    for (var i = 0; i < label.length && qi < q.length; i++) if (label.charAt(i) === q.charAt(qi)) qi += 1;
    if (qi === q.length) return 25 + recentBoost;
    return 0;
  }

  function rankCommands(state) {
    var s = correctState(state);
    var ranked = s.commands.map(function (c) {
      return { cmd: c, score: scoreCommand(c, s.query, s.recentCommands) };
    }).filter(function (x) { return x.score > 0; });
    ranked.sort(function (a, b) { return b.score - a.score || a.cmd.label.localeCompare(b.cmd.label); });
    return ranked.map(function (x) { return x.cmd; });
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

  var lastStart = null;

  function startAndPalette(host) {
    if (!host) throw new Error("start_and_palette needs a host element");
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [], run: [] };
    var destroyed = false;
    var tipTimer = null;
    var rootEl = el(doc, "div", { className: "dc-start", tabindex: "0", role: "application" });
    host.appendChild(rootEl);

    function emit(name, p) { (listeners[name] || []).forEach(function (fn) { fn(p); }); }
    function commit(type, args, next) { emit("change", { type: type, args: args || {}, before: clone(state), after: correctState(next) }); }
    function view() { return correctState(state); }

    function sameStart(a, b) {
      return JSON.stringify(a.recents) === JSON.stringify(b.recents)
        && JSON.stringify(a.templates) === JSON.stringify(b.templates)
        && JSON.stringify(a.crash) === JSON.stringify(b.crash)
        && JSON.stringify(a.tour) === JSON.stringify(b.tour);
    }

    function drawPaletteOnly(v) {
      var old = rootEl.querySelector(".dc-palette");
      if (old && old.parentNode) old.parentNode.removeChild(old);
      var box = el(doc, "div", { className: "dc-palette" });
      var inp = el(doc, "input", { type: "text", id: "pal-q", value: state.query });
      inp.setAttribute("placeholder", TEXT.palette);
      inp.addEventListener("input", function () { api.command("setQuery", { query: inp.value }); });
      inp.addEventListener("change", function () { api.command("setQuery", { query: inp.value }); });
      box.appendChild(inp);
      var ranked = rankCommands(v);
      if (!ranked.length) box.appendChild(el(doc, "div", { className: "dc-palette-row", text: TEXT.noMatch }));
      ranked.forEach(function (c, i) {
        var row = el(doc, "div", { className: "dc-palette-row" + (i === v.paletteIndex ? " on" : "") });
        row.appendChild(el(doc, "span", { text: c.label }));
        row.appendChild(el(doc, "span", { text: c.keys || "" }));
        row.addEventListener("click", function () { api.command("runCommand", { id: c.id }); });
        box.appendChild(row);
      });
      rootEl.appendChild(box);
    }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      clear(rootEl);
      var neu = el(doc, "button", { className: "dc-cta", text: TEXT.newProject, title: TEXT.newProject });
      neu.addEventListener("click", function () { emit("run", { id: "file.new" }); });
      var open = el(doc, "button", { text: TEXT.open, title: TEXT.open });
      open.addEventListener("click", function () { emit("run", { id: "file.open" }); });
      var pal = el(doc, "button", { text: "Ctrl+K", title: TEXT.palette });
      pal.addEventListener("click", function () { api.command("openPalette"); });
      rootEl.appendChild(el(doc, "div", { className: "dc-start-head" }, [el(doc, "strong", { text: TEXT.title }), neu, open, pal]));

      var side = el(doc, "div", { className: "dc-start-side" });
      side.appendChild(el(doc, "div", { text: TEXT.templates }));
      v.templates.forEach(function (t) {
        var b = el(doc, "button", { text: t.name, title: t.name });
        b.addEventListener("click", function () { emit("run", { id: "template", templateId: t.id }); });
        side.appendChild(b);
      });
      var tourBtn = el(doc, "button", { text: "Start tour", title: "Start tour" });
      tourBtn.addEventListener("click", function () { api.command("startTour"); });
      side.appendChild(tourBtn);

      var main = el(doc, "div", { className: "dc-start-main" });
      if (v.crash) {
        var crash = el(doc, "div", { className: "dc-crash" }, [TEXT.crash + " " + (v.crash.name || "")]);
        var rec = el(doc, "button", { text: TEXT.recover, title: TEXT.recover });
        rec.addEventListener("click", function () { emit("run", { id: "recover", crash: v.crash }); });
        crash.appendChild(rec);
        main.appendChild(crash);
      }
      main.appendChild(el(doc, "div", { text: TEXT.recent }));
      if (!v.recents.length) main.appendChild(el(doc, "div", { text: TEXT.noRecent }));
      var grid = el(doc, "div", { className: "dc-start-grid" });
      v.recents.forEach(function (r) {
        var card = el(doc, "div", { className: "dc-card" });
        var thumb = el(doc, "div", { className: "dc-thumb" });
        if (r.thumb) thumb.style.background = r.thumb;
        card.appendChild(thumb);
        card.appendChild(el(doc, "div", { className: "name", text: r.name }));
        card.appendChild(el(doc, "div", { className: "meta", text: r.modified || r.path }));
        card.addEventListener("click", function () { emit("run", { id: "openRecent", projectId: r.id }); });
        card.addEventListener("mouseenter", function () { api.command("showTip", { text: r.path || r.name, x: 20, y: 20, delay: 400 }); });
        card.addEventListener("mouseleave", function () { api.command("hideTip"); });
        grid.appendChild(card);
      });
      main.appendChild(grid);
      rootEl.appendChild(el(doc, "div", { className: "dc-start-body" }, [side, main]));

      if (v.paletteOpen) {
        var box = el(doc, "div", { className: "dc-palette" });
        var inp = el(doc, "input", { type: "text", id: "pal-q", value: state.query });
        inp.setAttribute("placeholder", TEXT.palette);
        inp.addEventListener("input", function () { api.command("setQuery", { query: inp.value }); });
        inp.addEventListener("change", function () { api.command("setQuery", { query: inp.value }); });
        box.appendChild(inp);
        var ranked = rankCommands(v);
        if (!ranked.length) box.appendChild(el(doc, "div", { className: "dc-palette-row", text: TEXT.noMatch }));
        ranked.forEach(function (c, i) {
          var row = el(doc, "div", { className: "dc-palette-row" + (i === v.paletteIndex ? " on" : "") });
          row.appendChild(el(doc, "span", { text: c.label }));
          row.appendChild(el(doc, "span", { text: c.keys || "" }));
          row.addEventListener("click", function () { api.command("runCommand", { id: c.id }); });
          box.appendChild(row);
        });
        rootEl.appendChild(box);
      }

      if (v.tour.active) {
        var step = v.tour.steps[v.tour.index] || {};
        var rect = step.rect || { x: 40, y: 80, w: 120, h: 32 };
        rootEl.appendChild(el(doc, "div", { className: "dc-tour-mask" }));
        var hole = el(doc, "div", { className: "dc-tour-hole" });
        hole.style.left = rect.x + "px"; hole.style.top = rect.y + "px";
        hole.style.width = rect.w + "px"; hole.style.height = rect.h + "px";
        rootEl.appendChild(hole);
        var card = el(doc, "div", { className: "dc-tour-card" });
        card.style.left = (rect.x + rect.w + 8) + "px";
        card.style.top = rect.y + "px";
        card.appendChild(el(doc, "div", { text: step.title || "" }));
        card.appendChild(el(doc, "div", { text: step.text || "" }));
        var back = el(doc, "button", { text: TEXT.back });
        back.addEventListener("click", function () { api.command("tourStep", { dir: -1 }); });
        var next = el(doc, "button", { text: TEXT.next });
        next.addEventListener("click", function () { api.command("tourStep", { dir: 1 }); });
        var leave = el(doc, "button", { text: TEXT.leave });
        leave.addEventListener("click", function () { api.command("leaveTour"); });
        card.appendChild(back); card.appendChild(next); card.appendChild(leave);
        rootEl.appendChild(card);
      }

      var tip = el(doc, "div", { className: "dc-tip" + (v.tooltip.visible ? " on" : ""), text: v.tooltip.text || "" });
      tip.style.left = (v.tooltip.x || 0) + "px";
      tip.style.top = (v.tooltip.y || 0) + "px";
      rootEl.appendChild(tip);
    }

    function onKey(ev) {
      if ((ev.ctrlKey || ev.metaKey) && (ev.key === "k" || ev.key === "K")) {
        api.command("openPalette");
        ev.preventDefault();
        return;
      }
      var v = view();
      if (ev.key === "Escape") {
        if (v.tour.active) api.command("leaveTour");
        else if (v.paletteOpen) api.command("closePalette");
        ev.preventDefault();
        return;
      }
      if (!v.paletteOpen) return;
      var ranked = rankCommands(v);
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        var ix = v.paletteIndex + (ev.key === "ArrowDown" ? 1 : -1);
        if (ix < 0) ix = 0;
        if (ix >= ranked.length) ix = Math.max(0, ranked.length - 1);
        api.command("setPaletteIndex", { index: ix });
        ev.preventDefault();
      } else if (ev.key === "Enter" && ranked[v.paletteIndex]) {
        api.command("runCommand", { id: ranked[v.paletteIndex].id });
        ev.preventDefault();
      }
    }
    rootEl.addEventListener("keydown", onKey);
    function onDocKey(ev) {
      if (destroyed) return;
      if (lastStart !== rootEl) return;
      var t = ev.target;
      while (t) {
        if (t === rootEl) return;
        t = t.parentNode;
      }
      onKey(ev);
    }
    if (doc.addEventListener) doc.addEventListener("keydown", onDocKey);
    rootEl.addEventListener("focus", function () { lastStart = rootEl; });
    lastStart = rootEl;

    var api = {
      set: function (next) {
        var prev = correctState(state);
        state = mergeState(defaultState(), next || {});
        var now = correctState(state);
        if (rootEl.querySelector(".dc-start-head") && prev.paletteOpen && now.paletteOpen && sameStart(prev, now)) {
          drawPaletteOnly(now);
        } else {
          drawAll();
        }
        return api;
      },
      get: function () { return correctState(state); },
      on: function (name, fn) { if (!listeners[name]) listeners[name] = []; listeners[name].push(fn); return api; },
      command: function (name, args) {
        args = args || {};
        var next = clone(state);
        var v = view();
        if (name === "openPalette") { next.paletteOpen = true; next.query = ""; next.paletteIndex = 0; commit("openPalette", args, next); }
        else if (name === "closePalette") { next.paletteOpen = false; commit("closePalette", args, next); }
        else if (name === "setQuery") { next.query = String(args.query || ""); next.paletteIndex = 0; next.paletteOpen = true; commit("setQuery", args, next); }
        else if (name === "setPaletteIndex") { next.paletteIndex = args.index || 0; commit("setPaletteIndex", args, next); }
        else if (name === "runCommand") {
          next.paletteOpen = false;
          next.recentCommands = [args.id].concat((v.recentCommands || []).filter(function (id) { return id !== args.id; })).slice(0, 8);
          emit("run", { id: args.id });
          commit("runCommand", args, next);
        } else if (name === "startTour") {
          next.tour = Object.assign({}, v.tour, { active: v.tour.steps.length > 0, index: 0 });
          commit("startTour", args, next);
        } else if (name === "leaveTour") {
          next.tour = Object.assign({}, v.tour, { active: false });
          commit("leaveTour", args, next);
        } else if (name === "tourStep") {
          var ix = v.tour.index + (args.dir || 1);
          if (ix >= v.tour.steps.length) next.tour = Object.assign({}, v.tour, { active: false });
          else next.tour = Object.assign({}, v.tour, { index: Math.max(0, ix) });
          commit("tourStep", args, next);
        } else if (name === "showTip") {
          if (tipTimer && root.clearTimeout) root.clearTimeout(tipTimer);
          var delay = args.delay == null ? 400 : args.delay;
          var apply = function () {
            if (destroyed) return;
            var n = clone(state);
            n.tooltip = { text: String(args.text || ""), x: args.x || 0, y: args.y || 0, visible: true };
            commit("showTip", args, n);
          };
          if (delay <= 0) apply();
          else if (root.setTimeout) tipTimer = root.setTimeout(apply, delay);
        } else if (name === "hideTip") {
          if (tipTimer && root.clearTimeout) root.clearTimeout(tipTimer);
          next.tooltip = Object.assign({}, v.tooltip, { visible: false });
          commit("hideTip", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "openPalette", label: TEXT.palette, keys: ["Ctrl+K"], args: {} },
          { name: "runCommand", label: "Run command", keys: ["Enter"], args: { id: "string" } },
          { name: "startTour", label: "Start tour", keys: [], args: {} },
          { name: "leaveTour", label: TEXT.leave, keys: ["Escape"], args: {} }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        if (tipTimer && root.clearTimeout) root.clearTimeout(tipTimer);
        tipTimer = null;
        rootEl.removeEventListener("keydown", onKey);
        if (doc.removeEventListener) doc.removeEventListener("keydown", onDocKey);
        if (lastStart === rootEl) lastStart = null;
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      ranked: function () { return rankCommands(state); }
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
  DCUI.start_and_palette = wrapShared(startAndPalette);
  DCUI._start = { TEXT: TEXT, correctState: correctState, rankCommands: rankCommands, scoreCommand: scoreCommand };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
