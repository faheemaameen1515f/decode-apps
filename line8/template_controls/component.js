(function (root) {
  "use strict";

  var TEXT = {
    title: "Template Controls",
    edit: "Edit Controls",
    done: "Done",
    add: "Add Control",
    up: "Up",
    down: "Down",
    remove: "Remove",
    key: "Keyframe",
    keyTip: "Keyframe (K)",
    empty: "No controls.",
    mediaEmpty: "Drop media",
    group: "Group",
    cancel: "Cancel preview (Escape)"
  };

  var TYPES = ["text", "number", "slider", "colour", "checkbox", "media", "dropdown", "group"];

  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function isNum(n) { return typeof n === "number" && isFinite(n); }
  function num(n, fb) { return isNum(n) ? n : fb; }
  function clamp(n, a, b) { return n < a ? a : (n > b ? b : n); }
  function cleanColour(c, fb) {
    var s = String(c == null ? "" : c);
    return /^#[0-9a-fA-F]{6}$/.test(s) ? s.toLowerCase() : fb;
  }

  function defaultControls() {
    return [
      { id: "g1", type: "group", label: "Title", children: [
        { id: "title", type: "text", label: "Title", value: "Harbour" },
        { id: "size", type: "slider", label: "Size", value: 72, min: 8, max: 200 },
        { id: "fill", type: "colour", label: "Fill", value: "#ffffff" }
      ]},
      { id: "showSub", type: "checkbox", label: "Show subtitle", value: true },
      { id: "layout", type: "dropdown", label: "Layout", value: "left", options: [{ id: "left", label: "Left" }, { id: "center", label: "Center" }] },
      { id: "logo", type: "media", label: "Logo", value: "" },
      { id: "count", type: "number", label: "Count", value: 3, min: 0, max: 20 }
    ];
  }

  function defaultState() {
    return { mode: "user", controls: defaultControls(), keys: {}, playhead: 0, selectedId: "title" };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "controls" && Array.isArray(incoming.controls)) s.controls = clone(incoming.controls);
      else if (k === "keys") s.keys = Object.assign({}, incoming.keys || {});
      else s[k] = incoming[k];
    });
    return s;
  }

  function cleanControl(c, i) {
    c = c && typeof c === "object" ? c : {};
    var type = TYPES.indexOf(c.type) >= 0 ? c.type : "text";
    var out = { id: String(c.id || ("c" + i)), type: type, label: String(c.label || c.id || "Control") };
    if (type === "group") {
      out.children = (Array.isArray(c.children) ? c.children : []).map(cleanControl);
      return out;
    }
    if (type === "text") out.value = String(c.value == null ? "" : c.value);
    else if (type === "checkbox") out.value = !!c.value;
    else if (type === "colour") out.value = cleanColour(c.value, "#ffffff");
    else if (type === "media") out.value = String(c.value == null ? "" : c.value);
    else if (type === "dropdown") {
      out.options = Array.isArray(c.options) ? c.options.map(function (o, j) {
        o = o && typeof o === "object" ? o : { id: o, label: o };
        return { id: String(o.id != null ? o.id : j), label: String(o.label != null ? o.label : (o.id != null ? o.id : j)) };
      }) : [];
      var ids = out.options.map(function (o) { return o.id; });
      out.value = ids.indexOf(String(c.value)) >= 0 ? String(c.value) : (ids[0] || "");
    } else {
      out.min = num(c.min, 0);
      out.max = num(c.max, 100);
      if (out.max < out.min) { var t = out.min; out.min = out.max; out.max = t; }
      out.value = clamp(num(c.value, out.min), out.min, out.max);
    }
    return out;
  }

  function walk(list, fn) {
    (list || []).forEach(function (c) {
      fn(c);
      if (c.type === "group") walk(c.children, fn);
    });
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    s.mode = s.mode === "edit" ? "edit" : "user";
    s.controls = (Array.isArray(s.controls) ? s.controls : []).map(cleanControl);
    s.playhead = num(s.playhead, 0);
    s.keys = s.keys && typeof s.keys === "object" ? s.keys : {};
    Object.keys(s.keys).forEach(function (id) {
      var list = Array.isArray(s.keys[id]) ? s.keys[id] : [];
      s.keys[id] = list.filter(function (t) { return isNum(t); }).slice().sort(function (a, b) { return a - b; });
    });
    s.selectedId = s.selectedId == null ? "" : String(s.selectedId);
    return s;
  }

  function findControl(list, id) {
    var found = null;
    walk(list, function (c) { if (c.id === id) found = c; });
    return found;
  }

  function mapControls(list, fn) {
    return (list || []).map(function (c) {
      var n = fn(clone(c));
      if (n.type === "group") n.children = mapControls(n.children || c.children, fn);
      return n;
    });
  }

  function nextId(list) {
    var used = {};
    walk(list, function (c) { used[c.id] = true; });
    var n = 1;
    while (used["c" + n]) n += 1;
    return "c" + n;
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

  function templateControls(host) {
    if (!host) throw new Error("template_controls needs a host element");
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var preview = null;
    var listeners = { change: [] };
    var destroyed = false;
    var rootEl = el(doc, "div", { className: "dc-tpl", tabindex: "0", role: "application" });
    host.appendChild(rootEl);

    function emit(p) { (listeners.change || []).forEach(function (fn) { fn(p); }); }
    function commit(type, args, next) {
      preview = null;
      emit({ type: type, args: args || {}, before: clone(state), after: correctState(next) });
    }
    function view() { return correctState(preview || state); }

    function keyOn(v, id) {
      var list = v.keys[id] || [];
      return list.indexOf(v.playhead) >= 0;
    }

    function drawControl(parent, c, v) {
      if (c.type === "group") {
        var box = el(doc, "div", { className: "dc-tpl-group" });
        box.appendChild(el(doc, "h2", { text: c.label }));
        (c.children || []).forEach(function (ch) { drawControl(box, ch, v); });
        parent.appendChild(box);
        return;
      }
      var row = el(doc, "div", { className: "dc-tpl-row" + (v.selectedId === c.id ? " sel" : "") });
      var kf = el(doc, "button", {
        className: "dc-kf" + (keyOn(v, c.id) ? " on" : ""),
        title: TEXT.keyTip,
        "aria-label": TEXT.key,
        text: ""
      });
      kf.addEventListener("click", function () { api.command("toggleKey", { id: c.id }); });
      row.appendChild(kf);
      row.appendChild(el(doc, "label", { text: c.label }));
      row.appendChild(userControl(c));
      parent.appendChild(row);
    }

    function userControl(c) {
      if (c.type === "text") {
        var t = el(doc, "input", { type: "text", value: c.value, className: "grow" });
        t.addEventListener("focus", function () { api.command("select", { id: c.id }); });
        t.addEventListener("change", function () { api.command("setValue", { id: c.id, value: t.value }); });
        return t;
      }
      if (c.type === "checkbox") {
        var ch = el(doc, "input", { type: "checkbox" });
        ch.checked = !!c.value;
        if (c.value) ch.setAttribute("checked", "");
        ch.addEventListener("change", function () { api.command("setValue", { id: c.id, value: !!ch.checked }); });
        return ch;
      }
      if (c.type === "colour") {
        var wrap = el(doc, "div", { className: "dc-colour" });
        var pick = el(doc, "input", { type: "color", value: c.value, title: c.label });
        var col = el(doc, "input", { type: "text", value: c.value });
        pick.addEventListener("input", function () { api.command("previewValue", { id: c.id, value: pick.value }); });
        pick.addEventListener("change", function () { api.command("setValue", { id: c.id, value: pick.value }); });
        col.addEventListener("change", function () { api.command("setValue", { id: c.id, value: col.value }); });
        wrap.appendChild(pick);
        wrap.appendChild(col);
        return wrap;
      }
      if (c.type === "dropdown") {
        var sel = el(doc, "select");
        c.options.forEach(function (o) {
          var opt = el(doc, "option", { value: o.id, text: o.label });
          if (o.id === c.value) opt.selected = true;
          sel.appendChild(opt);
        });
        sel.value = c.value;
        sel.addEventListener("change", function () { api.command("setValue", { id: c.id, value: sel.value }); });
        return sel;
      }
      if (c.type === "media") {
        var m = el(doc, "div", { className: "dc-media", tabindex: "0", text: c.value || TEXT.mediaEmpty });
        m.addEventListener("click", function () { emit({ type: "pickMedia", args: { id: c.id }, before: clone(state), after: view() }); });
        m.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            emit({ type: "pickMedia", args: { id: c.id }, before: clone(state), after: view() });
            if (ev.preventDefault) ev.preventDefault();
          }
        });
        return m;
      }
      var n = el(doc, "input", { type: c.type === "slider" ? "range" : "number", value: String(c.value) });
      n.setAttribute("min", String(c.min));
      n.setAttribute("max", String(c.max));
      n.addEventListener("focus", function () { api.command("select", { id: c.id }); });
      n.addEventListener("input", function () { api.command("previewValue", { id: c.id, value: Number(n.value) }); });
      n.addEventListener("change", function () { api.command("setValue", { id: c.id, value: Number(n.value) }); });
      return n;
    }

    function drawEdit(body, v) {
      function rows(list, depth) {
        list.forEach(function (c) {
          var row = el(doc, "div", { className: "dc-edit-row depth-" + (depth > 3 ? 3 : depth) });
          var lab = el(doc, "input", { type: "text", value: c.label });
          lab.addEventListener("change", function () { api.command("rename", { id: c.id, label: lab.value }); });
          var typ = el(doc, "select");
          TYPES.forEach(function (tp) {
            var o = el(doc, "option", { value: tp, text: tp });
            if (tp === c.type) o.selected = true;
            typ.appendChild(o);
          });
          typ.value = c.type;
          typ.addEventListener("change", function () { api.command("setType", { id: c.id, type: typ.value }); });
          var up = el(doc, "button", { text: TEXT.up, title: TEXT.up });
          up.addEventListener("click", function () { api.command("move", { id: c.id, dir: -1 }); });
          var dn = el(doc, "button", { text: TEXT.down, title: TEXT.down });
          dn.addEventListener("click", function () { api.command("move", { id: c.id, dir: 1 }); });
          var rm = el(doc, "button", { text: TEXT.remove, title: TEXT.remove });
          rm.addEventListener("click", function () { api.command("remove", { id: c.id }); });
          row.appendChild(lab); row.appendChild(typ); row.appendChild(up); row.appendChild(dn); row.appendChild(rm);
          body.appendChild(row);
          if (c.type === "group") rows(c.children || [], depth + 1);
        });
      }
      rows(v.controls, 0);
      var add = el(doc, "button", { text: TEXT.add, title: TEXT.add });
      add.addEventListener("click", function () { api.command("add", { type: "text", label: "New Control" }); });
      body.appendChild(add);
    }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      clear(rootEl);
      var toggle = el(doc, "button", { className: v.mode === "edit" ? "on" : "", text: v.mode === "edit" ? TEXT.done : TEXT.edit, title: v.mode === "edit" ? TEXT.done : TEXT.edit });
      toggle.addEventListener("click", function () { api.command("setMode", { mode: v.mode === "edit" ? "user" : "edit" }); });
      rootEl.appendChild(el(doc, "div", { className: "dc-tpl-head" }, [el(doc, "strong", { text: TEXT.title }), toggle]));
      var body = el(doc, "div", { className: "dc-tpl-body" });
      if (!v.controls.length) body.appendChild(el(doc, "div", { text: TEXT.empty }));
      else if (v.mode === "edit") drawEdit(body, v);
      else v.controls.forEach(function (c) { drawControl(body, c, v); });
      rootEl.appendChild(body);
    }

    function onKey(ev) {
      if (ev.key === "Escape" && preview) {
        preview = null;
        drawAll();
        if (ev.preventDefault) ev.preventDefault();
        return;
      }
      var v = view();
      if (ev.key === "k" || ev.key === "K") {
        if (v.selectedId) api.command("toggleKey", { id: v.selectedId });
        if (ev.preventDefault) ev.preventDefault();
        return;
      }
      if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") {
        var c = findControl(v.controls, v.selectedId);
        if (c && (c.type === "slider" || c.type === "number")) {
          var step = ev.shiftKey ? 10 : 1;
          api.command("setValue", { id: c.id, value: c.value + (ev.key === "ArrowRight" ? step : -step) });
          if (ev.preventDefault) ev.preventDefault();
        }
      }
    }
    rootEl.addEventListener("keydown", onKey);

    function moveIn(list, id, dir) {
      for (var i = 0; i < list.length; i++) {
        if (list[i].id === id) {
          var j = i + dir;
          if (j < 0 || j >= list.length) return list;
          var copy = list.slice();
          var tmp = copy[i]; copy[i] = copy[j]; copy[j] = tmp;
          return copy;
        }
        if (list[i].type === "group") {
          var kids = moveIn(list[i].children || [], id, dir);
          if (kids !== list[i].children) {
            var next = list.slice();
            next[i] = Object.assign({}, list[i], { children: kids });
            return next;
          }
        }
      }
      return list;
    }

    function removeIn(list, id) {
      return list.filter(function (c) { return c.id !== id; }).map(function (c) {
        if (c.type !== "group") return c;
        return Object.assign({}, c, { children: removeIn(c.children || [], id) });
      });
    }

    var api = {
      set: function (next) {
        state = mergeState(defaultState(), next || {});
        preview = null;
        drawAll();
        return api;
      },
      get: function () { return clone(state); },
      on: function (name, fn) { if (!listeners[name]) listeners[name] = []; listeners[name].push(fn); return api; },
      command: function (name, args) {
        args = args || {};
        var next = clone(state);
        var v = view();
        if (name === "setMode") { next.mode = args.mode; commit("setMode", args, next); }
        else if (name === "select") {
          next.selectedId = args.id;
          commit("select", args, next);
        } else if (name === "previewValue") {
          preview = clone(state);
          preview.controls = mapControls(correctState(state).controls, function (c) { if (c.id === args.id) c.value = args.value; return c; });
          preview.selectedId = args.id;
          drawAll();
        } else if (name === "setValue") {
          next.controls = mapControls(correctState(state).controls, function (c) { if (c.id === args.id) c.value = args.value; return c; });
          next.selectedId = args.id;
          commit("setValue", args, next);
        } else if (name === "toggleKey") {
          next.keys = clone(correctState(state).keys);
          var list = (next.keys[args.id] || []).slice();
          var ph = correctState(state).playhead;
          var ix = list.indexOf(ph);
          if (ix >= 0) list.splice(ix, 1);
          else list.push(ph);
          list.sort(function (a, b) { return a - b; });
          next.keys[args.id] = list;
          next.selectedId = args.id;
          commit("toggleKey", args, next);
        } else if (name === "add") {
          var cleaned = correctState(state);
          var id = nextId(cleaned.controls);
          var item = { id: id, type: args.type || "text", label: args.label || "New Control", value: "" };
          if (item.type === "group") item.children = [];
          if (args.parentId) {
            next.controls = mapControls(cleaned.controls, function (c) {
              if (c.id === args.parentId && c.type === "group") {
                c.children = (c.children || []).concat([item]);
              }
              return c;
            });
          } else {
            next.controls = cleaned.controls.concat([item]);
          }
          commit("add", args, next);
        } else if (name === "remove") {
          next.controls = removeIn(correctState(state).controls, args.id);
          commit("remove", args, next);
        } else if (name === "move") {
          next.controls = moveIn(correctState(state).controls, args.id, args.dir || 1);
          commit("move", args, next);
        } else if (name === "rename") {
          next.controls = mapControls(correctState(state).controls, function (c) { if (c.id === args.id) c.label = String(args.label || c.label); return c; });
          commit("rename", args, next);
        } else if (name === "setType") {
          next.controls = mapControls(correctState(state).controls, function (c) {
            if (c.id !== args.id) return c;
            c.type = args.type;
            if (c.type === "group" && !c.children) c.children = [];
            return c;
          });
          commit("setType", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "setValue", label: "Change value", keys: [], args: { id: "string", value: "any" } },
          { name: "toggleKey", label: TEXT.key, keys: ["K"], args: { id: "string" } },
          { name: "setMode", label: TEXT.edit, keys: [], args: { mode: "string" } },
          { name: "add", label: TEXT.add, keys: [], args: { type: "string" } },
          { name: "move", label: "Reorder", keys: [], args: { id: "string", dir: "number" } },
          { name: "remove", label: TEXT.remove, keys: [], args: { id: "string" } },
          { name: "select", label: "Select control", keys: [], args: { id: "string" } },
          { name: "rename", label: "Rename", keys: [], args: { id: "string", label: "string" } },
          { name: "setType", label: "Change type", keys: [], args: { id: "string", type: "string" } }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        rootEl.removeEventListener("keydown", onKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      }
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
  DCUI.template_controls = wrapShared(templateControls);
  DCUI._tpl = { TEXT: TEXT, correctState: correctState, findControl: findControl, nextId: nextId };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
