(function (root) {
  "use strict";

  var TEXT = {
    search: "Search",
    list: "List",
    icon: "Icon",
    name: "Name",
    label: "Label",
    duration: "Duration",
    fps: "fps",
    size: "Size",
    codec: "Codec",
    usage: "Usage",
    status: "Status",
    missing: "Missing",
    ok: "OK",
    all: "All media",
    empty: "No items",
    panel: "Project",
    typeAll: "All types",
    labelAll: "All labels",
    missingOnly: "Missing only",
    children: "Children"
  };

  var COLS = [
    { id: "name", w: 180 },
    { id: "label", w: 70 },
    { id: "duration", w: 80 },
    { id: "fps", w: 50 },
    { id: "size", w: 80 },
    { id: "codec", w: 70 },
    { id: "usage", w: 56 },
    { id: "status", w: 70 }
  ];
  var ROW_H = 32;
  var ICON_W = 120;
  var ICON_H = 92;
  var LABEL_COLORS = {
    violet: "#751187", blue: "#4096f3", green: "#5cbf74", yellow: "#e0a03a",
    red: "#ff6b6b", orange: "#e0a03a", none: "#4b4b4b"
  };

  function num(v, d) {
    var n = typeof v === "number" ? v : parseFloat(v);
    return isFinite(n) ? n : d;
  }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function el(tag, cls, attrs) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (attrs) Object.keys(attrs).forEach(function (k) {
      if (k === "text") n.textContent = attrs[k];
      else n.setAttribute(k, attrs[k]);
    });
    return n;
  }

  function cleanItem(raw, i) {
    var s = raw && typeof raw === "object" ? raw : {};
    var frames = Array.isArray(s.frames) ? s.frames.map(String) : [];
    return {
      id: s.id == null ? "item-" + i : String(s.id),
      name: s.name == null ? "Item " + (i + 1) : String(s.name),
      bin: s.bin == null ? "root" : String(s.bin),
      type: s.type == null ? "video" : String(s.type),
      duration: Math.max(0, num(s.duration, 0)),
      fps: Math.max(0, num(s.fps, 0)),
      size: Math.max(0, num(s.size, 0)),
      codec: s.codec == null ? "" : String(s.codec),
      label: s.label == null ? "none" : String(s.label),
      usage: Math.max(0, num(s.usage, 0) | 0),
      missing: !!s.missing,
      inn: clamp(num(s.in, num(s.inn, 0)), 0, 1),
      out: clamp(num(s.out, 1), 0, 1),
      thumb: s.thumb == null ? "" : String(s.thumb),
      frames: frames
    };
  }

  function cleanBin(raw, i) {
    var s = raw && typeof raw === "object" ? raw : {};
    return {
      id: s.id == null ? "bin-" + i : String(s.id),
      name: s.name == null ? "Bin " + (i + 1) : String(s.name),
      parent: s.parent == null ? "root" : String(s.parent)
    };
  }

  function defaultState() {
    return {
      view: "list",
      bins: [],
      currentBin: "root",
      items: [],
      sort: { column: "name", dir: "asc" },
      search: "",
      filters: { type: "", label: "", missing: false, children: false },
      selected: [],
      scroll: 0
    };
  }

  function normalize(input) {
    var d = defaultState();
    var s = input && typeof input === "object" ? input : {};
    d.view = s.view === "icon" ? "icon" : "list";
    d.bins = Array.isArray(s.bins) ? s.bins.map(cleanBin) : [];
    d.currentBin = s.currentBin == null ? "root" : String(s.currentBin);
    d.items = Array.isArray(s.items) ? s.items.map(cleanItem) : [];
    var col = s.sort && s.sort.column;
    d.sort.column = COLS.some(function (c) { return c.id === col; }) ? col : "name";
    d.sort.dir = s.sort && s.sort.dir === "desc" ? "desc" : "asc";
    d.search = s.search == null ? "" : String(s.search);
    var f = s.filters && typeof s.filters === "object" ? s.filters : {};
    d.filters.type = f.type == null ? "" : String(f.type);
    d.filters.label = f.label == null ? "" : String(f.label);
    d.filters.missing = !!f.missing;
    d.filters.children = !!f.children;
    d.selected = Array.isArray(s.selected) ? s.selected.map(String) : [];
    d.scroll = Math.max(0, num(s.scroll, 0));
    return d;
  }

  function formatDur(sec) {
    sec = Math.max(0, num(sec, 0));
    var h = Math.floor(sec / 3600);
    var m = Math.floor((sec % 3600) / 60);
    var s = Math.floor(sec % 60);
    function z(n) { return (n < 10 ? "0" : "") + n; }
    return (h ? h + ":" : "") + z(m) + ":" + z(s);
  }
  function formatSize(n) {
    if (n >= 1e9) return (n / 1e9).toFixed(1) + " GB";
    if (n >= 1e6) return (n / 1e6).toFixed(1) + " MB";
    if (n >= 1e3) return (n / 1e3).toFixed(1) + " KB";
    return String(n | 0) + " B";
  }

  function binScope(state) {
    var want = {};
    want[state.currentBin] = true;
    if (!state.filters.children) return want;
    var changed = true, guard = 0, i, b;
    while (changed && guard < state.bins.length + 2) {
      changed = false;
      guard++;
      for (i = 0; i < state.bins.length; i++) {
        b = state.bins[i];
        if (want[b.parent] && !want[b.id]) {
          want[b.id] = true;
          changed = true;
        }
      }
    }
    return want;
  }

  function visibleItems(state) {
    var q = state.search.toLowerCase();
    var want = binScope(state);
    var list = [];
    var i, it;
    for (i = 0; i < state.items.length; i++) {
      it = state.items[i];
      if (!want[it.bin]) continue;
      if (state.filters.type && it.type !== state.filters.type) continue;
      if (state.filters.label && it.label !== state.filters.label) continue;
      if (state.filters.missing && !it.missing) continue;
      if (q) {
        var hay = (it.name + " " + it.codec + " " + it.label + " " + it.type).toLowerCase();
        var tokens = q.split(/\s+/);
        var miss = false, ti;
        for (ti = 0; ti < tokens.length; ti++) {
          if (tokens[ti] && hay.indexOf(tokens[ti]) < 0) miss = true;
        }
        if (miss) continue;
      }
      list.push(it);
    }
    var col = state.sort.column;
    var dir = state.sort.dir === "desc" ? -1 : 1;
    list.sort(function (a, b) {
      var va = a[col === "status" ? "missing" : col];
      var vb = b[col === "status" ? "missing" : col];
      if (col === "name" || col === "label" || col === "codec") {
        va = String(va).toLowerCase();
        vb = String(vb).toLowerCase();
      }
      if (va < vb) return -1 * dir;
      if (va > vb) return 1 * dir;
      return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
    });
    return list;
  }

  function Browser(host) {
    this.host = host;
    this.state = defaultState();
    this.pending = null;
    this.listeners = { change: [] };
    this.renameId = null;
    this.anchor = null;
    this.viewScroll = 0;
    this.alive = true;
    this._bound = {};
    this.rowPool = [];
    this.colW = {};
    this.colHide = {};
    COLS.forEach(function (c) { this.colW[c.id] = c.w; }.bind(this));
    this._build();
    this._bind();
    this.draw();
  }

  Browser.prototype.view = function () { return this.pending || this.state; };

  Browser.prototype._build = function () {
    this.host.innerHTML = "";
    var rootEl = el("div", "dc-pb");
    rootEl.tabIndex = 0;
    rootEl.setAttribute("aria-label", TEXT.panel);
    this.rootEl = rootEl;
    var top = el("div", "dc-pb-top");
    this.search = el("input", "dc-pb-search");
    this.search.setAttribute("placeholder", TEXT.search);
    this.search.setAttribute("aria-label", TEXT.search);
    this.btnList = el("button", "dc-pb-btn", { type: "button", text: TEXT.list, title: TEXT.list + " (1)" });
    this.btnIcon = el("button", "dc-pb-btn", { type: "button", text: TEXT.icon, title: TEXT.icon + " (2)" });
    this.btnMissing = el("button", "dc-pb-btn", { type: "button", text: TEXT.missingOnly, title: TEXT.missingOnly });
    this.btnChildren = el("button", "dc-pb-btn", { type: "button", text: TEXT.children, title: TEXT.children });
    this.typeSel = el("select", "dc-pb-btn");
    ["", "video", "audio", "image", "sequence"].forEach(function (t) {
      var o = document.createElement("option");
      o.setAttribute("value", t);
      o.textContent = t || TEXT.typeAll;
      this.typeSel.appendChild(o);
    }.bind(this));
    this.labelSel = el("select", "dc-pb-btn");
    ["", "none", "blue", "green", "yellow", "red"].forEach(function (t) {
      var o = document.createElement("option");
      o.setAttribute("value", t);
      o.textContent = t || TEXT.labelAll;
      this.labelSel.appendChild(o);
    }.bind(this));
    top.appendChild(this.search);
    top.appendChild(this.typeSel);
    top.appendChild(this.labelSel);
    top.appendChild(this.btnMissing);
    top.appendChild(this.btnChildren);
    top.appendChild(this.btnList);
    top.appendChild(this.btnIcon);
    rootEl.appendChild(top);
    var main = el("div", "dc-pb-main");
    this.binsEl = el("div", "dc-pb-bins");
    var view = el("div", "dc-pb-view");
    this.head = el("div", "dc-pb-head");
    COLS.forEach(function (c) {
      var h = el("div", "dc-pb-col", { text: TEXT[c.id] });
      h.style.width = this._colW(c.id) + "px";
      h.setAttribute("data-col", c.id);
      this.head.appendChild(h);
    }.bind(this));
    this.scroll = el("div", "dc-pb-scroll");
    this.spacer = el("div", "dc-pb-spacer");
    this.rows = el("div", "dc-pb-rows");
    this.icons = el("div", "dc-pb-icons");
    this.scroll.appendChild(this.spacer);
    this.scroll.appendChild(this.rows);
    this.scroll.appendChild(this.icons);
    view.appendChild(this.head);
    view.appendChild(this.scroll);
    main.appendChild(this.binsEl);
    main.appendChild(view);
    rootEl.appendChild(main);
    this.foot = el("div", "dc-pb-foot");
    rootEl.appendChild(this.foot);
    this.host.appendChild(rootEl);
  };

  Browser.prototype._colW = function (id) {
    if (this.colHide && this.colHide[id]) return 0;
    return this.colW && this.colW[id] ? this.colW[id] : 70;
  };

  Browser.prototype._bind = function () {
    var self = this;
    this._bound.down = function (e) { self._onDown(e); };
    this._bound.key = function (e) { self._onKey(e); };
    this._bound.scroll = function () { self._onScroll(); };
    this._bound.input = function () { self._onSearch(); };
    this._bound.change = function () { self._onFilter(); };
    this._bound.move = function (e) { self._onMove(e); };
    this._bound.dbl = function (e) { self._onDbl(e); };
    this._bound.drag = function (e) { self._onDragStart(e); };
    this.rootEl.addEventListener("pointerdown", this._bound.down);
    this.rootEl.addEventListener("mousedown", this._bound.down);
    this.rootEl.addEventListener("keydown", this._bound.key);
    this.rootEl.addEventListener("dblclick", this._bound.dbl);
    this.scroll.addEventListener("scroll", this._bound.scroll);
    this.search.addEventListener("input", this._bound.input);
    this.typeSel.addEventListener("change", this._bound.change);
    this.labelSel.addEventListener("change", this._bound.change);
    this.rootEl.addEventListener("pointermove", this._bound.move);
    this.rootEl.addEventListener("dragstart", this._bound.drag);
    this._bound.up = function () { self._dragIds = null; self._dragStart = null; self._resize = null; self._fromPointer = false; };
    if (root.addEventListener) root.addEventListener("pointerup", this._bound.up);
  };

  Browser.prototype._unbind = function () {
    this.rootEl.removeEventListener("pointerdown", this._bound.down);
    this.rootEl.removeEventListener("mousedown", this._bound.down);
    this.rootEl.removeEventListener("keydown", this._bound.key);
    this.rootEl.removeEventListener("dblclick", this._bound.dbl);
    this.scroll.removeEventListener("scroll", this._bound.scroll);
    this.search.removeEventListener("input", this._bound.input);
    this.typeSel.removeEventListener("change", this._bound.change);
    this.labelSel.removeEventListener("change", this._bound.change);
    this.rootEl.removeEventListener("pointermove", this._bound.move);
    this.rootEl.removeEventListener("dragstart", this._bound.drag);
    if (root.removeEventListener) root.removeEventListener("pointerup", this._bound.up);
  };

  Browser.prototype.set = function (state) {
    if (!this.alive) return;
    this.state = normalize(state);
    this.pending = null;
    this.renameId = null;
    this.viewScroll = this.state.scroll;
    this.draw();
  };
  Browser.prototype.get = function () {
    var s = clone(this.state);
    if (this._scrub) s.scrub = { id: this._scrub.id, frame: this._scrub.frame };
    return s;
  };
  Browser.prototype.on = function (name, fn) {
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  };
  Browser.prototype._emit = function (p) {
    (this.listeners.change || []).forEach(function (fn) { fn(p); });
  };
  Browser.prototype._commit = function (type, args, after) {
    var before = clone(this.state);
    after = normalize(after);
    this.pending = after;
    this.draw();
    this._emit({ type: type, args: args, before: before, after: after });
  };

  Browser.prototype.commands = function () {
    return [
      { name: "setView", label: "List or icon view", keys: "1 / 2", args: { view: "list" } },
      { name: "setBin", label: "Open bin", keys: "Click", args: { id: "root" } },
      { name: "setSearch", label: "Search", keys: "Ctrl+F", args: { text: "" } },
      { name: "setFilter", label: "Set filter", keys: "", args: { type: "", label: "", missing: false, children: false } },
      { name: "setSort", label: "Sort column", keys: "Click header", args: { column: "name" } },
      { name: "select", label: "Select items", keys: "Click", args: { ids: [] } },
      { name: "rename", label: "Rename item", keys: "F2", args: { id: "", name: "" } },
      { name: "dragOut", label: "Drag items out", keys: "Drag", args: { ids: [] } },
      { name: "setScroll", label: "Scroll", keys: "", args: { scroll: 0 } }
    ];
  };

  Browser.prototype.command = function (name, args) {
    if (!this.alive) return this.get();
    args = args || {};
    var s = clone(this.state);
    if (name === "setView") s.view = args.view === "icon" ? "icon" : "list";
    else if (name === "setBin") s.currentBin = args.id == null ? "root" : String(args.id);
    else if (name === "setSearch") s.search = args.text == null ? "" : String(args.text);
    else if (name === "setFilter") {
      if (args.type != null) s.filters.type = String(args.type);
      if (args.label != null) s.filters.label = String(args.label);
      if (args.missing != null) s.filters.missing = !!args.missing;
      if (args.children != null) s.filters.children = !!args.children;
    } else if (name === "setSort") {
      var col = args.column;
      if (COLS.some(function (c) { return c.id === col; })) {
        if (s.sort.column === col) s.sort.dir = s.sort.dir === "asc" ? "desc" : "asc";
        else { s.sort.column = col; s.sort.dir = "asc"; }
      }
    } else if (name === "select") s.selected = Array.isArray(args.ids) ? args.ids.map(String) : [];
    else if (name === "rename") {
      var nm = args.name == null ? "" : String(args.name).trim();
      if (!nm) return this.get();
      s.items.forEach(function (it) { if (it.id === String(args.id)) it.name = nm; });
    } else if (name === "dragOut") {
      this._emit({ type: "dragOut", args: { ids: Array.isArray(args.ids) ? args.ids.map(String) : s.selected.slice() }, before: clone(this.state), after: clone(this.state) });
      return this.get();
    } else if (name === "setScroll") s.scroll = Math.max(0, num(args.scroll, 0));
    else return this.get();
    this._commit(name, clone(args), s);
    return clone(normalize(s));
  };

  Browser.prototype.destroy = function () {
    if (!this.alive) return;
    this._unbind();
    this.alive = false;
    this.state = defaultState();
    this.host.innerHTML = "";
    this.listeners = { change: [] };
  };

  Browser.prototype.visible = function () { return visibleItems(this.view()); };

  Browser.prototype.draw = function () {
    if (!this.alive) return;
    var v = this.view();
    var visKey = v.currentBin + "|" + v.search + "|" + v.filters.type + "|" + v.filters.label + "|" + v.filters.missing + "|" + v.filters.children + "|" + v.sort.column + "|" + v.sort.dir + "|" + v.items.length;
    var vis;
    if (this._visState === v && this._visKey === visKey && this._vis) vis = this._vis;
    else {
      vis = visibleItems(v);
      this._visState = v;
      this._visKey = visKey;
    }
    this._vis = vis;
    if (document.activeElement !== this.search) this.search.value = v.search;
    this.typeSel.value = v.filters.type;
    this.labelSel.value = v.filters.label;
    this.btnList.setAttribute("aria-pressed", v.view === "list" ? "true" : "false");
    this.btnIcon.setAttribute("aria-pressed", v.view === "icon" ? "true" : "false");
    this.btnMissing.setAttribute("aria-pressed", v.filters.missing ? "true" : "false");
    this.btnChildren.setAttribute("aria-pressed", v.filters.children ? "true" : "false");
    this._drawBins(v);
    this.head.style.display = v.view === "list" ? "flex" : "none";
    COLS.forEach(function (c, i) {
      var h = this.head.children[i];
      if (!h) return;
      h.style.width = this._colW(c.id) + "px";
      h.style.display = this._colW(c.id) ? "" : "none";
      h.setAttribute("aria-sort", v.sort.column === c.id ? (v.sort.dir === "asc" ? "ascending" : "descending") : "none");
    }.bind(this));
    if (v.view === "list") this._drawList(v, vis);
    else this._drawIcons(v, vis);
    this.foot.textContent = vis.length + " items" + (v.selected.length ? " · " + v.selected.length + " selected" : "");
  };

  Browser.prototype._drawBins = function (v) {
    var binKey = v.currentBin + "|" + v.bins.map(function (b) { return b.id + ":" + b.name + ":" + b.parent; }).join(",");
    if (this._binKey === binKey) return;
    this._binKey = binKey;
    this.binsEl.innerHTML = "";
    var self = this;
    function add(id, name, depth) {
      var row = el("div", "dc-pb-bin", { text: name });
      row.style.paddingLeft = (8 + depth * 12) + "px";
      row.setAttribute("data-bin", id);
      row.setAttribute("aria-selected", v.currentBin === id ? "true" : "false");
      self.binsEl.appendChild(row);
    }
    add("root", TEXT.all, 0);
    var seen = { root: 1 };
    function walk(parent, depth) {
      v.bins.forEach(function (b) {
        if (b.parent === parent && !seen[b.id]) {
          seen[b.id] = 1;
          add(b.id, b.name, depth);
          walk(b.id, depth + 1);
        }
      });
    }
    walk("root", 1);
  };

  Browser.prototype._viewH = function () {
    if (this._scrollH) return this._scrollH;
    var r = this.scroll.getBoundingClientRect ? this.scroll.getBoundingClientRect() : null;
    this._scrollH = r && r.height ? r.height : 480;
    return this._scrollH;
  };

  Browser.prototype._drawList = function (v, vis) {
    this.icons.style.display = "none";
    this.rows.style.display = "block";
    this.spacer.style.height = (vis.length * ROW_H) + "px";
    var top = this.scroll.scrollTop || this.viewScroll || v.scroll || 0;
    var h = this._viewH();
    var start = Math.max(0, Math.floor(top / ROW_H) - 2);
    var count = Math.ceil(h / ROW_H) + 6;
    var end = Math.min(vis.length, start + count);
    this.rows.style.transform = "translateY(" + (start * ROW_H) + "px)";
    var need = end - start;
    while (this.rows.children.length > need) {
      var extra = this.rows.children[this.rows.children.length - 1];
      var beforeLen = this.rows.children.length;
      this.rows.removeChild(extra);
      if (this.rows.children.length === beforeLen) this.rows.children.pop();
    }
    var i, it, row, c, cell;
    for (i = start; i < end; i++) {
      it = vis[i];
      row = this.rows.children[i - start];
      if (!row) {
        row = el("div", "dc-pb-row");
        for (c = 0; c < COLS.length; c++) {
          cell = el("div", "dc-pb-cell" + (COLS[c].id === "name" ? " name" : ""));
          row.appendChild(cell);
        }
        this.rows.appendChild(row);
      }
      row.className = "dc-pb-row" + (v.selected.indexOf(it.id) >= 0 ? " sel" : "") + (it.missing ? " missing" : "");
      row.setAttribute("data-item", it.id);
      row.setAttribute("draggable", "true");
      for (c = 0; c < COLS.length; c++) {
        cell = row.children[c];
        cell.style.width = this._colW(COLS[c].id) + "px";
        cell.style.display = this._colW(COLS[c].id) ? "" : "none";
        cell.innerHTML = "";
        if (COLS[c].id === "name") {
          if (this.renameId === it.id) {
            var inp = el("input", "dc-pb-rename");
            inp.value = it.name;
            inp.setAttribute("data-rename", it.id);
            cell.appendChild(inp);
            if (this._renameFocus !== it.id && inp.focus) {
              this._renameFocus = it.id;
              inp.focus();
            }
          } else cell.textContent = it.name;
        } else if (COLS[c].id === "label") {
          var chip = el("span", "dc-pb-label");
          chip.style.background = LABEL_COLORS[it.label] || LABEL_COLORS.none;
          cell.appendChild(chip);
          cell.appendChild(document.createTextNode ? document.createTextNode(it.label) : el("span", "", { text: it.label }));
        } else if (COLS[c].id === "duration") cell.textContent = formatDur(it.duration);
        else if (COLS[c].id === "fps") cell.textContent = it.fps ? String(it.fps) : "";
        else if (COLS[c].id === "size") cell.textContent = formatSize(it.size);
        else if (COLS[c].id === "codec") cell.textContent = it.codec;
        else if (COLS[c].id === "usage") cell.textContent = String(it.usage);
        else cell.textContent = it.missing ? TEXT.missing : TEXT.ok;
      }
    }
    this._drawnRows = end - start;
  };

  Browser.prototype._drawIcons = function (v, vis) {
    this.rows.style.display = "none";
    this.icons.style.display = "flex";
    this.spacer.style.height = "0px";
    var top = this.scroll.scrollTop || this.viewScroll || v.scroll || 0;
    var h = this._viewH();
    var width = 640;
    var r = this.scroll.getBoundingClientRect ? this.scroll.getBoundingClientRect() : null;
    if (r && r.width) width = r.width;
    var cols = Math.max(1, Math.floor(width / ICON_W));
    var startRow = Math.max(0, Math.floor(top / ICON_H) - 1);
    var visRows = Math.ceil(h / ICON_H) + 3;
    var start = startRow * cols;
    var end = Math.min(vis.length, (startRow + visRows) * cols);
    this.icons.innerHTML = "";
    this.icons.style.paddingTop = (startRow * ICON_H) + "px";
    var totalRows = Math.ceil(vis.length / cols);
    this.icons.style.minHeight = (totalRows * ICON_H) + "px";
    var i, it, card, thumb, img, io, mark;
    for (i = start; i < end; i++) {
      it = vis[i];
      card = el("div", "dc-pb-icon" + (v.selected.indexOf(it.id) >= 0 ? " sel" : "") + (it.missing ? " missing" : ""));
      card.setAttribute("data-item", it.id);
      card.setAttribute("draggable", "true");
      thumb = el("div", "dc-pb-thumb");
      var src = it.thumb;
      if (this._scrub && this._scrub.id === it.id && it.frames[this._scrub.frame]) src = it.frames[this._scrub.frame];
      if (src) {
        img = el("img");
        img.src = src;
        img.setAttribute("alt", it.name);
        thumb.appendChild(img);
      }
      io = el("div", "dc-pb-io");
      mark = el("span");
      var a = Math.min(it.inn, it.out);
      var b = Math.max(it.inn, it.out);
      mark.style.left = (a * 100) + "%";
      mark.style.width = ((b - a) * 100) + "%";
      io.appendChild(mark);
      thumb.appendChild(io);
      card.appendChild(thumb);
      card.appendChild(el("div", "dc-pb-iname", { text: it.name }));
      this.icons.appendChild(card);
    }
    this._drawnRows = end - start;
  };

  Browser.prototype._hit = function (e) {
    var t = e.target;
    while (t && t !== this.rootEl) {
      if (t === this.btnList) return { kind: "view", id: "list" };
      if (t === this.btnIcon) return { kind: "view", id: "icon" };
      if (t === this.btnMissing) return { kind: "missing" };
      if (t === this.btnChildren) return { kind: "children" };
      if (t.getAttribute) {
        if (t.getAttribute("data-bin")) return { kind: "bin", id: t.getAttribute("data-bin") };
        if (t.getAttribute("data-col")) return { kind: "col", id: t.getAttribute("data-col") };
        if (t.getAttribute("data-item")) return { kind: "item", id: t.getAttribute("data-item"), node: t };
        if (t.getAttribute("data-rename")) return { kind: "rename", id: t.getAttribute("data-rename") };
      }
      t = t.parentNode;
    }
    return null;
  };

  Browser.prototype._onDown = function (e) {
    if (!this.alive) return;
    if (e.type === "mousedown" && this._fromPointer) return;
    if (e.type === "pointerdown") this._fromPointer = true;
    var hit = this._hit(e);
    if (!hit) return;
    if (hit.kind === "view") { this.command("setView", { view: hit.id }); return; }
    if (hit.kind === "missing") { this.command("setFilter", { missing: !this.state.filters.missing }); return; }
    if (hit.kind === "children") { this.command("setFilter", { children: !this.state.filters.children }); return; }
    if (hit.kind === "bin") { this.command("setBin", { id: hit.id }); return; }
    if (hit.kind === "col") {
      var head = null, hi;
      for (hi = 0; hi < this.head.children.length; hi++) {
        if (this.head.children[hi].getAttribute("data-col") === hit.id) head = this.head.children[hi];
      }
      if (e.shiftKey) {
        var shown = 0, cid;
        for (cid in this.colW) if (!this.colHide[cid]) shown++;
        if (this.colHide[hit.id] || shown > 1) this.colHide[hit.id] = !this.colHide[hit.id];
        this.draw();
        return;
      }
      var hr = head && head.getBoundingClientRect ? head.getBoundingClientRect() : null;
      if (hr && e.clientX >= hr.left + hr.width - 6) {
        this._resize = { id: hit.id, startX: e.clientX, startW: this._colW(hit.id) };
        return;
      }
      this.command("setSort", { column: hit.id });
      return;
    }
    if (hit.kind === "item") {
      var vis = this._vis || [];
      var ids = vis.map(function (it) { return it.id; });
      var sel = this.state.selected.slice();
      if (e.shiftKey && this.anchor) {
        var a = ids.indexOf(this.anchor);
        var b = ids.indexOf(hit.id);
        if (a < 0) a = b;
        var lo = Math.min(a, b), hi = Math.max(a, b);
        sel = ids.slice(lo, hi + 1);
      } else if (e.ctrlKey || e.metaKey) {
        var ix = sel.indexOf(hit.id);
        if (ix >= 0) sel.splice(ix, 1);
        else sel.push(hit.id);
        this.anchor = hit.id;
      } else {
        sel = [hit.id];
        this.anchor = hit.id;
      }
      this.command("select", { ids: sel });
      this._dragIds = sel;
      this._dragStart = { x: e.clientX, y: e.clientY };
    }
  };

  Browser.prototype._onDragStart = function (e) {
    var hit = this._hit(e);
    if (!hit || hit.kind !== "item") return;
    var ids = this.state.selected.indexOf(hit.id) >= 0 ? this.state.selected.slice() : [hit.id];
    this._dragIds = null;
    this._dragStart = null;
    if (e.dataTransfer && e.dataTransfer.setData) e.dataTransfer.setData("text/plain", ids.join(","));
    if (e.preventDefault && !e.dataTransfer) e.preventDefault();
    this.command("dragOut", { ids: ids });
  };

  Browser.prototype._onMove = function (e) {
    if (this._resize) {
      var nw = Math.max(36, this._resize.startW + (e.clientX - this._resize.startX));
      this.colW[this._resize.id] = nw;
      this.draw();
      return;
    }
    if (this._dragIds && this._dragStart) {
      var dx = e.clientX - this._dragStart.x;
      var dy = e.clientY - this._dragStart.y;
      if (dx * dx + dy * dy > 36) {
        var ids = this._dragIds.slice();
        this._dragIds = null;
        this._dragStart = null;
        this.command("dragOut", { ids: ids });
      }
    }
    var hit = this._hit(e);
    if (!hit || hit.kind !== "item") return;
    var v = this.view();
    if (v.view !== "icon") return;
    var item = null, i;
    for (i = 0; i < v.items.length; i++) if (v.items[i].id === hit.id) item = v.items[i];
    if (!item || !item.frames.length) return;
    var node = hit.node;
    var thumb = node.children && node.children[0];
    if (!thumb || !thumb.getBoundingClientRect) return;
    var r = thumb.getBoundingClientRect();
    var t = clamp((e.clientX - r.left) / (r.width || 1), 0, 0.999);
    var fi = Math.floor(t * item.frames.length);
    var img = thumb.children && thumb.children[0];
    if (!img || img.tagName !== "IMG") {
      img = el("img");
      img.setAttribute("alt", item.name);
      if (thumb.children && thumb.children.length) thumb.children.unshift(img);
      else thumb.appendChild(img);
      img.parentNode = thumb;
    }
    img.src = item.frames[fi];
    this._scrub = { id: item.id, frame: fi };
  };

  Browser.prototype._onDbl = function (e) {
    var hit = this._hit(e);
    if (hit && hit.kind === "item") {
      this.renameId = hit.id;
      this.draw();
    }
  };

  Browser.prototype._onScroll = function () {
    this.viewScroll = this.scroll.scrollTop || 0;
    this.draw();
  };

  Browser.prototype._onSearch = function () {
    this.command("setSearch", { text: this.search.value });
  };

  Browser.prototype._onFilter = function () {
    this.command("setFilter", { type: this.typeSel.value, label: this.labelSel.value });
  };

  Browser.prototype._onKey = function (e) {
    var k = e.key;
    if (k === "Escape") {
      this.renameId = null;
      this._renameFocus = null;
      if (this._resize) {
        this.colW[this._resize.id] = this._resize.startW;
        this._resize = null;
      }
      this.draw();
      return;
    }
    if (this.renameId && (k === "Enter")) {
      var inp = null;
      var walk = function (n) {
        if (n.getAttribute && n.getAttribute("data-rename")) inp = n;
        (n.children || []).forEach(walk);
      };
      walk(this.rootEl);
      if (inp) this.command("rename", { id: this.renameId, name: inp.value });
      this.renameId = null;
      return;
    }
    if (k === "1") { this.command("setView", { view: "list" }); return; }
    if (k === "2") { this.command("setView", { view: "icon" }); return; }
    if (k === "F2" && this.state.selected[0]) {
      this.renameId = this.state.selected[0];
      this.draw();
      return;
    }
    if ((k === "f" || k === "F") && (e.ctrlKey || e.metaKey)) {
      if (this.search.focus) this.search.focus();
      if (e.preventDefault) e.preventDefault();
      return;
    }
    var vis = this.visible();
    if (!vis.length) return;
    var cur = this.state.selected[0];
    var ix = 0, i;
    for (i = 0; i < vis.length; i++) if (vis[i].id === cur) ix = i;
    if (k === "ArrowDown") ix = Math.min(vis.length - 1, ix + 1);
    else if (k === "ArrowUp") ix = Math.max(0, ix - 1);
    else if (k === "a" && (e.ctrlKey || e.metaKey)) {
      this.command("select", { ids: vis.map(function (it) { return it.id; }) });
      if (e.preventDefault) e.preventDefault();
      return;
    } else return;
    this.command("select", { ids: [vis[ix].id] });
    if (e.preventDefault) e.preventDefault();
  };

  Browser.prototype.measureDraw = function () {
    var t0 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    this.draw();
    var t1 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    return t1 - t0;
  };

  function factory(host) { return new Browser(host); }
  factory.TEXT = TEXT;
  factory.normalize = normalize;
  factory.visibleItems = visibleItems;
  factory.defaultState = defaultState;
  root.DCUI = root.DCUI || {};
  root.DCUI.project_browser = factory;
})(typeof globalThis !== "undefined" ? globalThis : this);
