(function (root) {
  "use strict";

  var TEXT = {
    title: "Effects",
    search: "Search effects",
    empty: "No effects match.",
    favourite: "Favourite",
    newFolder: "New Folder",
    apply: "Apply",
    gpu: "GPU",
    missing: "Missing",
    neu: "New"
  };

  function clone(v) { return JSON.parse(JSON.stringify(v)); }

  function defaultTree() {
    return [
      { id: "fav", name: "Favourites", kind: "folder", builtin: true, open: true, children: [] },
      { id: "blur", name: "Blur & Sharpen", kind: "folder", builtin: true, open: true, children: [
        { id: "fx.gaussian", name: "Gaussian Blur", kind: "effect", badges: ["gpu"], frames: ["#195d76", "#004b67", "#195d76"], favourite: true },
        { id: "fx.dirblur", name: "Directional Blur", kind: "effect", badges: [], frames: ["#303030", "#4b4b4b"], favourite: false },
        { id: "fx.unsharp", name: "Unsharp Mask", kind: "effect", badges: ["new"], frames: ["#5cbf74"], favourite: false }
      ]},
      { id: "color", name: "Colour Correction", kind: "folder", builtin: true, open: true, children: [
        { id: "fx.lumetri", name: "Colour Wheels", kind: "effect", badges: ["gpu"], frames: ["#751187", "#4096f3"], favourite: false },
        { id: "fx.curves", name: "Curves", kind: "effect", badges: [], frames: ["#e0a03a"], favourite: false }
      ]},
      { id: "key", name: "Keying", kind: "folder", builtin: true, open: false, children: [
        { id: "fx.ultra", name: "Ultra Key", kind: "effect", badges: ["gpu"], frames: ["#5cbf74", "#1473e6"], favourite: false },
        { id: "fx.missing", name: "Old Keyer", kind: "effect", badges: ["missing"], frames: [], favourite: false }
      ]},
      { id: "own", name: "My Effects", kind: "folder", builtin: false, open: true, children: [] }
    ];
  }

  function defaultState() {
    return { tree: defaultTree(), query: "", selectedId: "fx.gaussian", frameIndex: 0, dragId: null };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "tree" && Array.isArray(incoming.tree)) s.tree = clone(incoming.tree);
      else s[k] = incoming[k];
    });
    return s;
  }

  function walk(nodes, fn, folder) {
    (nodes || []).forEach(function (n) {
      fn(n, folder);
      if (n.kind === "folder") walk(n.children, fn, n);
    });
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    if (!s.tree.length) s.tree = defaultTree();
    var ids = {};
    function clean(nodes) {
      return (nodes || []).map(function (n, i) {
        var id = String(n.id || ("n" + i));
        if (ids[id]) id = id + "-" + i;
        ids[id] = true;
        if (n.kind === "folder") {
          return { id: id, name: String(n.name || "Folder"), kind: "folder", builtin: !!n.builtin, open: n.open !== false, children: clean(n.children) };
        }
        return {
          id: id,
          name: String(n.name || "Effect"),
          kind: "effect",
          badges: Array.isArray(n.badges) ? n.badges.slice() : [],
          frames: Array.isArray(n.frames) ? n.frames.slice() : [],
          favourite: !!n.favourite
        };
      });
    }
    s.tree = clean(s.tree);
    s.query = String(s.query || "");
    s.frameIndex = Math.max(0, Math.floor(Number(s.frameIndex) || 0));
    var found = false;
    walk(s.tree, function (n) { if (n.id === s.selectedId) found = true; });
    if (!found) s.selectedId = null;
    return s;
  }

  function editDistance(a, b) {
    a = String(a); b = String(b);
    var m = a.length, n = b.length;
    if (!m) return n;
    if (!n) return m;
    var prev = [];
    for (var j = 0; j <= n; j++) prev[j] = j;
    for (var i = 1; i <= m; i++) {
      var cur = [i];
      for (j = 1; j <= n; j++) {
        var cost = a.charAt(i - 1) === b.charAt(j - 1) ? 0 : 1;
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
      }
      prev = cur;
    }
    return prev[n];
  }

  function fuzzyMatch(name, query) {
    var n = String(name || "").toLowerCase();
    var q = String(query || "").toLowerCase().trim();
    if (!q) return true;
    if (n.indexOf(q) >= 0) return true;
    var words = n.split(/[^a-z0-9\u0900-\u097f]+/);
    for (var i = 0; i < words.length; i++) {
      if (!words[i]) continue;
      var d = editDistance(words[i], q);
      if (d <= (q.length <= 4 ? 1 : 2)) return true;
    }
    if (editDistance(n.replace(/\s+/g, ""), q.replace(/\s+/g, "")) <= 2) return true;
    var qi = 0;
    for (var k = 0; k < n.length && qi < q.length; k++) {
      if (n.charAt(k) === q.charAt(qi)) qi += 1;
    }
    return qi === q.length;
  }

  function flattenVisible(state) {
    var s = correctState(state);
    var rows = [];
    function add(nodes, depth, force) {
      (nodes || []).forEach(function (n) {
        if (n.kind === "folder") {
          var kids = [];
          walk(n.children, function (c) { if (c.kind === "effect" && fuzzyMatch(c.name, s.query)) kids.push(c); });
          if (s.query && !kids.length && !fuzzyMatch(n.name, s.query)) return;
          rows.push({ node: n, depth: depth });
          if (n.open || s.query) add(n.children, depth + 1, !!s.query);
        } else if (!s.query || fuzzyMatch(n.name, s.query)) {
          rows.push({ node: n, depth: depth });
        }
      });
    }
    var favs = [];
    walk(s.tree, function (n, folder) {
      if (n.kind === "effect" && n.favourite && (!folder || folder.id !== "fav")) favs.push(n);
    });
    s.tree = s.tree.map(function (n) {
      if (n.id !== "fav") return n;
      var c = clone(n);
      c.children = favs.map(clone);
      return c;
    });
    add(s.tree, 0, false);
    return rows;
  }

  function findNode(tree, id) {
    var found = null;
    walk(tree, function (n) { if (n.id === id) found = n; });
    return found;
  }

  function mapTree(nodes, fn) {
    return (nodes || []).map(function (n) {
      var c = fn(clone(n));
      if (c.kind === "folder") c.children = mapTree(n.children, fn);
      return c;
    });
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

  function effectsBrowser(host) {
    if (!host) throw new Error("effects_browser needs a host element");
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [], apply: [], drag: [] };
    var destroyed = false;
    var dragId = null;
    var dragX = 0;
    var dragMoved = false;
    var docBound = false;
    var rootEl = el(doc, "div", { className: "dc-fx", tabindex: "0", role: "application", "aria-label": TEXT.title });
    host.appendChild(rootEl);

    function emit(name, p) { (listeners[name] || []).forEach(function (fn) { fn(p); }); }
    function commit(type, args, next) { emit("change", { type: type, args: args || {}, before: clone(state), after: correctState(next) }); }
    function view() { return correctState(state); }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      clear(rootEl);
      var search = el(doc, "input", { type: "text", id: "fx-search", value: state.query });
      search.setAttribute("placeholder", TEXT.search);
      search.addEventListener("change", function () { api.command("setQuery", { query: search.value }); });
      var add = el(doc, "button", { text: TEXT.newFolder, title: TEXT.newFolder });
      add.addEventListener("click", function () { api.command("addFolder", { name: "New Folder" }); });
      rootEl.appendChild(el(doc, "div", { className: "dc-fx-head" }, [search, add]));
      var tree = el(doc, "div", { className: "dc-fx-tree" });
      var rows = flattenVisible(v);
      if (!rows.length) tree.appendChild(el(doc, "div", { className: "dc-fx-empty", text: TEXT.empty }));
      rows.forEach(function (row) {
        var n = row.node;
        var div = el(doc, "div", { className: "dc-fx-row" + (n.id === v.selectedId ? " on" : "") + (n.kind === "folder" ? " dc-fx-folder" : "") });
        div.style.paddingLeft = (8 + row.depth * 14) + "px";
        if (n.kind === "folder") {
          div.appendChild(el(doc, "span", { text: (n.open || v.query ? "▾ " : "▸ ") + n.name }));
          div.addEventListener("click", function () { api.command("toggleFolder", { id: n.id }); });
        } else {
          var star = el(doc, "span", { className: "dc-fx-star", text: n.favourite ? "★" : "☆", title: TEXT.favourite });
          star.addEventListener("click", function (ev) { ev.stopPropagation(); api.command("toggleFav", { id: n.id }); });
          var thumb = el(doc, "div", { className: "dc-fx-thumb" });
          if (n.frames.length) thumb.style.background = n.frames[v.frameIndex % n.frames.length];
          div.appendChild(star);
          div.appendChild(thumb);
          div.appendChild(el(doc, "span", { text: n.name }));
          (n.badges || []).forEach(function (b) {
            var label = b === "gpu" ? TEXT.gpu : (b === "missing" ? TEXT.missing : (b === "new" ? TEXT.neu : b));
            div.appendChild(el(doc, "span", { className: "dc-fx-badge " + b, text: label }));
          });
          div.addEventListener("click", function () { api.command("select", { id: n.id }); });
          div.addEventListener("dblclick", function () { api.command("apply", { id: n.id }); });
          div.addEventListener("mousedown", function (ev) {
            dragId = n.id;
            dragX = ev.clientX;
            dragMoved = false;
            bindDoc();
          });
        }
        tree.appendChild(div);
      });
      rootEl.appendChild(tree);
    }

    function onMove(ev) {
      if (!dragId) return;
      if (Math.abs((ev.clientX || 0) - (dragX || 0)) > 4) dragMoved = true;
    }
    function onUp(ev) {
      if (!dragId) return;
      var id = dragId;
      if (ev && Math.abs((ev.clientX || 0) - (dragX || 0)) > 4) dragMoved = true;
      var moved = dragMoved;
      dragId = null;
      dragMoved = false;
      unbindDoc();
      var node = findNode(view().tree, id);
      if (moved && node && node.kind === "effect") emit("drag", { id: id, name: node.name });
    }
    function bindDoc() {
      if (docBound) return;
      docBound = true;
      doc.addEventListener("mousemove", onMove);
      doc.addEventListener("mouseup", onUp);
      doc.addEventListener("keydown", onDocKey);
    }
    function unbindDoc() {
      if (!docBound) return;
      docBound = false;
      doc.removeEventListener("mousemove", onMove);
      doc.removeEventListener("mouseup", onUp);
      doc.removeEventListener("keydown", onDocKey);
    }
    function onDocKey(ev) {
      if (ev.key === "Escape" && dragId) {
        dragId = null;
        dragMoved = false;
        unbindDoc();
        if (ev.preventDefault) ev.preventDefault();
      }
    }

    function onKey(ev) {
      var tag = ev.target && ev.target.tagName;
      if ((ev.ctrlKey || ev.metaKey) && (ev.key === "f" || ev.key === "F")) {
        var box = rootEl.querySelector("#fx-search");
        if (box && box.focus) box.focus();
        ev.preventDefault();
        return;
      }
      if (ev.key === "Escape" && dragId) {
        dragId = null;
        dragMoved = false;
        unbindDoc();
        if (ev.preventDefault) ev.preventDefault();
        return;
      }
      if (tag === "INPUT") return;
      var rows = flattenVisible(view());
      var ix = 0;
      rows.forEach(function (r, i) { if (r.node.id === view().selectedId) ix = i; });
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ix = Math.max(0, Math.min(rows.length - 1, ix + (ev.key === "ArrowDown" ? 1 : -1)));
        if (rows[ix]) api.command("select", { id: rows[ix].node.id });
        ev.preventDefault();
      } else if (ev.key === "Enter") {
        var cur = rows[ix] && rows[ix].node;
        if (cur && cur.kind === "effect") api.command("apply", { id: cur.id });
        else if (cur) api.command("toggleFolder", { id: cur.id });
        ev.preventDefault();
      } else if (ev.key === "f" || ev.key === "F") {
        if (view().selectedId) api.command("toggleFav", { id: view().selectedId });
        ev.preventDefault();
      } else if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
        var node = findNode(view().tree, view().selectedId);
        if (node && node.kind === "folder") api.command("toggleFolder", { id: node.id });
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
        else if (name === "select") { next.selectedId = args.id; commit("select", args, next); }
        else if (name === "toggleFolder") {
          next.tree = mapTree(v.tree, function (n) { if (n.id === args.id && n.kind === "folder") n.open = !n.open; return n; });
          commit("toggleFolder", args, next);
        } else if (name === "toggleFav") {
          next.tree = mapTree(v.tree, function (n) { if (n.id === args.id && n.kind === "effect") n.favourite = !n.favourite; return n; });
          commit("toggleFav", args, next);
        } else if (name === "apply") {
          var node = findNode(v.tree, args.id || v.selectedId);
          if (node && node.kind === "effect") emit("apply", { id: node.id, name: node.name });
        } else if (name === "addFolder") {
          next.tree = v.tree.concat([{ id: "folder-" + (v.tree.length + 1), name: String(args.name || "New Folder"), kind: "folder", builtin: false, open: true, children: [] }]);
          commit("addFolder", args, next);
        } else if (name === "deleteFolder") {
          var folder = findNode(v.tree, args.id);
          if (folder && folder.kind === "folder" && !folder.builtin) {
            next.tree = v.tree.filter(function (n) { return n.id !== args.id; }).map(function (n) {
              if (n.kind !== "folder") return n;
              var c = clone(n);
              c.children = (c.children || []).filter(function (ch) { return ch.id !== args.id; });
              return c;
            });
            commit("deleteFolder", args, next);
          }
        } else if (name === "renameFolder") {
          next.tree = mapTree(v.tree, function (n) {
            if (n.id === args.id && n.kind === "folder" && !n.builtin) n.name = String(args.name || n.name);
            return n;
          });
          commit("renameFolder", args, next);
        } else if (name === "setFrame") {
          next.frameIndex = Math.max(0, Math.floor(Number(args.index) || 0));
          commit("setFrame", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "setQuery", label: TEXT.search, keys: ["Ctrl+F"], args: { query: "string" } },
          { name: "apply", label: TEXT.apply, keys: ["Enter"], args: { id: "string" } },
          { name: "toggleFav", label: TEXT.favourite, keys: ["F"], args: { id: "string" } },
          { name: "addFolder", label: TEXT.newFolder, keys: [], args: { name: "string" } },
          { name: "toggleFolder", label: "Open folder", keys: ["ArrowLeft", "ArrowRight"], args: { id: "string" } }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        unbindDoc();
        rootEl.removeEventListener("keydown", onKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      rows: function () { return flattenVisible(state); }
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
  DCUI.effects_browser = wrapShared(effectsBrowser);
  DCUI._effects = {
    TEXT: TEXT,
    correctState: correctState,
    fuzzyMatch: fuzzyMatch,
    flattenVisible: flattenVisible,
    editDistance: editDistance,
    findNode: findNode
  };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
