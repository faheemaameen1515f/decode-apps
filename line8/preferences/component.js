(function (root) {
  "use strict";

  var TEXT = {
    title: "Preferences",
    search: "Search settings",
    restore: "Restore Defaults",
    browse: "Browse",
    restart: "Restart needed",
    empty: "No settings match.",
    unknown: "Unknown control type was skipped.",
    listen: "Press a key"
  };

  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function isNum(n) { return typeof n === "number" && isFinite(n); }
  function num(n, fb) { return isNum(n) ? n : fb; }
  function clamp(n, a, b) { return n < a ? a : (n > b ? b : n); }

  function defaultSchema() {
    return {
      pages: [
        { id: "general", label: "General", fields: [
          { id: "openLast", label: "Open last project", type: "checkbox", default: true },
          { id: "autosave", label: "Autosave every (min)", type: "number", default: 5, min: 1, max: 60 },
          { id: "uiScale", label: "Interface scale", type: "number", default: 100, min: 100, max: 200, restart: true }
        ]},
        { id: "media", label: "Media", fields: [
          { id: "cacheFolder", label: "Cache folder", type: "folder", default: "D:/Cache" },
          { id: "labelColour", label: "Default label", type: "colour", default: "#4096f3" }
        ]},
        { id: "keys", label: "Keyboard", fields: [
          { id: "playKey", label: "Play / Stop", type: "key", default: "Space" }
        ]}
      ]
    };
  }

  function defaultValues(schema) {
    var values = {};
    (schema.pages || []).forEach(function (p) {
      (p.fields || []).forEach(function (f) { values[f.id] = f.default; });
    });
    return values;
  }

  function defaultState() {
    var schema = defaultSchema();
    return { schema: schema, values: defaultValues(schema), pageId: "general", query: "", listeningId: null, notes: [] };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "schema" && incoming.schema) s.schema = clone(incoming.schema);
      else if (k === "values") s.values = Object.assign({}, s.values, incoming.values || {});
      else s[k] = incoming[k];
    });
    return s;
  }

  function cleanColour(c, fb) {
    var s = String(c == null ? "" : c);
    return /^#[0-9a-fA-F]{6}$/.test(s) ? s.toLowerCase() : fb;
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    if (!s.schema || !Array.isArray(s.schema.pages)) s.schema = defaultSchema();
    var notes = [];
    var known = {};
    s.schema.pages = s.schema.pages.map(function (p, i) {
      return {
        id: String(p.id || ("p" + i)),
        label: String(p.label || p.id || "Page"),
        fields: (p.fields || []).map(function (f, j) {
          var type = f.type;
          if (["checkbox", "number", "folder", "colour", "key"].indexOf(type) < 0) {
            notes.push(TEXT.unknown);
            type = "skip";
          }
          var field = {
            id: String(f.id || ("f" + j)),
            label: String(f.label || f.id || "Field"),
            type: type,
            default: f.default,
            min: f.min,
            max: f.max,
            restart: !!f.restart
          };
          known[field.id] = field;
          return field;
        }).filter(function (f) { return f.type !== "skip"; })
      };
    });
    var values = {};
    Object.keys(known).forEach(function (id) {
      var f = known[id];
      var v = s.values.hasOwnProperty(id) ? s.values[id] : f.default;
      if (f.type === "checkbox") v = !!v;
      else if (f.type === "number") {
        v = num(v, num(f.default, 0));
        if (isNum(f.min)) v = Math.max(f.min, v);
        if (isNum(f.max)) v = Math.min(f.max, v);
      } else if (f.type === "colour") v = cleanColour(v, cleanColour(f.default, "#4096f3"));
      else v = String(v == null ? "" : v);
      values[id] = v;
    });
    s.values = values;
    var pageOk = false;
    s.schema.pages.forEach(function (p) { if (p.id === s.pageId) pageOk = true; });
    if (!pageOk) s.pageId = s.schema.pages[0] ? s.schema.pages[0].id : null;
    s.query = String(s.query || "");
    s.notes = notes.filter(function (n, i, a) { return a.indexOf(n) === i; });
    return s;
  }

  function fieldChanged(state, field) {
    var s = correctState(state);
    return JSON.stringify(s.values[field.id]) !== JSON.stringify(correctState({ schema: s.schema, values: defaultValues(s.schema) }).values[field.id]);
  }

  function searchHits(state) {
    var s = correctState(state);
    var q = s.query.toLowerCase();
    var hits = [];
    s.schema.pages.forEach(function (p) {
      p.fields.forEach(function (f) {
        if (!q || f.label.toLowerCase().indexOf(q) >= 0 || p.label.toLowerCase().indexOf(q) >= 0) {
          hits.push({ pageId: p.id, field: f });
        }
      });
    });
    return hits;
  }

  function el(doc, tag, attrs, children) {
    var node = doc.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (k === "className") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "value") { node.value = v; node.setAttribute("value", v == null ? "" : String(v)); }
      else if (k === "checked") { node.checked = !!v; if (v) node.setAttribute("checked", ""); }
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

  function preferences(host) {
    if (!host) throw new Error("preferences needs a host element");
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [] };
    var destroyed = false;
    var rootEl = el(doc, "div", { className: "dc-pref", tabindex: "0", role: "application", "aria-label": TEXT.title });
    host.appendChild(rootEl);

    function emit(p) { (listeners.change || []).forEach(function (fn) { fn(p); }); }
    function commit(type, args, next) { emit({ type: type, args: args || {}, before: clone(state), after: correctState(next) }); }
    function view() { return correctState(state); }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      clear(rootEl);
      var search = el(doc, "input", { type: "text", id: "pref-search", value: state.query });
      search.setAttribute("placeholder", TEXT.search);
      search.addEventListener("input", function () { api.command("setQuery", { query: search.value }); });
      search.addEventListener("change", function () { api.command("setQuery", { query: search.value }); });
      rootEl.appendChild(el(doc, "div", { className: "dc-pref-head" }, [el(doc, "strong", { text: TEXT.title }), search]));
      var pages = el(doc, "div", { className: "dc-pref-pages" });
      v.schema.pages.forEach(function (p) {
        var row = el(doc, "div", { className: "dc-pref-page" + (p.id === v.pageId ? " on" : ""), text: p.label });
        row.addEventListener("click", function () { api.command("setPage", { pageId: p.id }); });
        pages.appendChild(row);
      });
      var fields = el(doc, "div", { className: "dc-pref-fields" });
      var hits = searchHits(v);
      var page = null;
      v.schema.pages.forEach(function (p) { if (p.id === v.pageId) page = p; });
      var show = v.query ? hits.map(function (h) { return h.field; }) : (page ? page.fields : []);
      if (!show.length) fields.appendChild(el(doc, "div", { text: TEXT.empty }));
      show.forEach(function (f) {
        var changed = fieldChanged(v, f);
        var hit = v.query && f.label.toLowerCase().indexOf(v.query.toLowerCase()) >= 0;
        var row = el(doc, "div", { className: "dc-pref-row" + (changed ? " changed" : "") + (hit ? " hit" : "") });
        row.appendChild(el(doc, "label", { text: f.label }));
        row.appendChild(control(f, v));
        if (f.restart && changed) row.appendChild(el(doc, "span", { className: "dc-pref-restart", text: TEXT.restart }));
        fields.appendChild(row);
      });
      if (v.notes.length) fields.appendChild(el(doc, "div", { className: "dc-pref-note", text: v.notes.join(" ") }));
      rootEl.appendChild(el(doc, "div", { className: "dc-pref-body" }, [pages, fields]));
      var restore = el(doc, "button", { text: TEXT.restore, title: TEXT.restore });
      restore.addEventListener("click", function () { api.command("restorePage"); });
      rootEl.appendChild(el(doc, "div", { className: "dc-pref-foot" }, [restore]));
    }

    function control(f, v) {
      var val = v.values[f.id];
      if (f.type === "checkbox") {
        var c = el(doc, "input", { type: "checkbox" });
        c.checked = !!val;
        if (val) c.setAttribute("checked", "");
        c.addEventListener("change", function () { api.command("setValue", { id: f.id, value: !!c.checked }); });
        return c;
      }
      if (f.type === "number") {
        var n = el(doc, "input", { type: "number", value: String(val) });
        n.addEventListener("change", function () { api.command("setValue", { id: f.id, value: Number(n.value) }); });
        return n;
      }
      if (f.type === "folder") {
        var wrap = el(doc, "div");
        var inp = el(doc, "input", { type: "text", value: String(val) });
        inp.addEventListener("change", function () { api.command("setValue", { id: f.id, value: inp.value }); });
        var b = el(doc, "button", { text: TEXT.browse, title: TEXT.browse });
        b.addEventListener("click", function () { emit({ type: "browseFolder", args: { id: f.id }, before: clone(state), after: clone(v) }); });
        wrap.appendChild(inp); wrap.appendChild(b);
        return wrap;
      }
      if (f.type === "colour") {
        var col = el(doc, "input", { type: "text", value: String(val) });
        col.addEventListener("change", function () { api.command("setValue", { id: f.id, value: col.value }); });
        return col;
      }
      var key = el(doc, "button", { className: v.listeningId === f.id ? "on" : "", text: v.listeningId === f.id ? TEXT.listen : String(val), title: f.label });
      key.addEventListener("click", function () { api.command("listenKey", { id: f.id }); });
      return key;
    }

    function onKey(ev) {
      var v = view();
      if (v.listeningId) {
        if (ev.key === "Escape") api.command("listenKey", { id: null });
        else if (ev.key && ev.key !== "Control" && ev.key !== "Shift" && ev.key !== "Alt" && ev.key !== "Meta") {
          var parts = [];
          if (ev.ctrlKey) parts.push("Ctrl");
          if (ev.altKey) parts.push("Alt");
          if (ev.shiftKey) parts.push("Shift");
          var raw = ev.key === " " ? "Space" : ev.key;
          if (raw.length === 1) raw = raw.toUpperCase();
          parts.push(raw);
          api.command("setValue", { id: v.listeningId, value: parts.join("+") });
        }
        ev.preventDefault();
        return;
      }
      if ((ev.ctrlKey || ev.metaKey) && (ev.key === "f" || ev.key === "F")) {
        var box = rootEl.querySelector("#pref-search");
        if (box && box.focus) box.focus();
        ev.preventDefault();
        return;
      }
      var tag = ev.target && ev.target.tagName;
      if (tag === "INPUT") return;
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        var ids = v.schema.pages.map(function (p) { return p.id; });
        var ix = ids.indexOf(v.pageId);
        ix = clamp(ix + (ev.key === "ArrowDown" ? 1 : -1), 0, ids.length - 1);
        api.command("setPage", { pageId: ids[ix] });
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
        if (name === "setQuery") { next.query = String(args.query || ""); commit("setQuery", args, next); }
        else if (name === "setPage") { next.pageId = args.pageId; commit("setPage", args, next); }
        else if (name === "setValue") {
          next.values = Object.assign({}, v.values);
          next.values[args.id] = args.value;
          next.listeningId = null;
          commit("setValue", args, next);
        } else if (name === "restorePage") {
          next.values = Object.assign({}, v.values);
          v.schema.pages.forEach(function (p) {
            if (p.id !== v.pageId) return;
            p.fields.forEach(function (f) { next.values[f.id] = f.default; });
          });
          commit("restorePage", args, next);
        } else if (name === "listenKey") {
          next.listeningId = args.id;
          commit("listenKey", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "setQuery", label: TEXT.search, keys: ["Ctrl+F"], args: { query: "string" } },
          { name: "setPage", label: "Show page", keys: ["ArrowUp", "ArrowDown"], args: { pageId: "string" } },
          { name: "setValue", label: "Change setting", keys: [], args: { id: "string", value: "any" } },
          { name: "restorePage", label: TEXT.restore, keys: [], args: {} }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        rootEl.removeEventListener("keydown", onKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      hits: function () { return searchHits(state); }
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
  DCUI.preferences = wrapShared(preferences);
  DCUI._pref = { TEXT: TEXT, correctState: correctState, defaultSchema: defaultSchema, defaultValues: defaultValues, searchHits: searchHits, fieldChanged: fieldChanged };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
