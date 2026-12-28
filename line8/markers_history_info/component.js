(function (root) {
  "use strict";

  var TEXT = {
    markers: "Markers",
    history: "History",
    info: "Info",
    progress: "Progress",
    filter: "Filter",
    add: "Add Marker",
    chapter: "Chapter",
    comment: "Comment",
    duration: "Duration",
    colour: "Colour",
    jump: "Jump",
    cancel: "Cancel",
    emptyMarkers: "No markers.",
    emptyHistory: "No history.",
    emptyJobs: "No running jobs.",
    noSel: "Nothing is selected.",
    branch: "Jumping back will drop later history if you edit.",
    mixed: "Mixed"
  };

  var COLOURS = ["#5cbf74", "#4096f3", "#e0a03a", "#ff6b6b", "#751187", "#5fc2fe", "#d0d0d0"];
  var ROW = 32;

  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function isNum(n) { return typeof n === "number" && isFinite(n); }
  function num(n, fb) { return isNum(n) ? n : fb; }
  function clamp(n, a, b) { return n < a ? a : (n > b ? b : n); }

  function defaultState() {
    return {
      tab: "markers",
      duration: 120,
      fps: 25,
      playhead: 0,
      markers: [],
      markerFilter: { colour: "", chapter: false, text: "" },
      selectedMarker: null,
      history: [],
      historyIndex: -1,
      pendingJump: null,
      info: null,
      jobs: [],
      message: { text: "", kind: "info" }
    };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "markerFilter") s.markerFilter = Object.assign({}, s.markerFilter, incoming.markerFilter || {});
      else if (k === "message") s.message = Object.assign({}, s.message, incoming.message || {});
      else if (k === "markers" && Array.isArray(incoming.markers)) s.markers = clone(incoming.markers);
      else if (k === "history" && Array.isArray(incoming.history)) s.history = clone(incoming.history);
      else if (k === "jobs" && Array.isArray(incoming.jobs)) s.jobs = clone(incoming.jobs);
      else if (k === "info") s.info = incoming.info == null ? null : clone(incoming.info);
      else s[k] = incoming[k];
    });
    return s;
  }

  function cleanColour(c) {
    var s = String(c || "");
    return COLOURS.indexOf(s) >= 0 ? s : COLOURS[0];
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    if (["markers", "history", "info", "progress"].indexOf(s.tab) < 0) s.tab = "markers";
    s.duration = Math.max(0, num(s.duration, 0));
    s.fps = num(s.fps, 25) > 0 ? num(s.fps, 25) : 25;
    s.playhead = clamp(num(s.playhead, 0), 0, s.duration);
    var seen = {};
    s.markers = (s.markers || []).map(function (m, i) {
      var id = String(m.id || ("m" + (i + 1)));
      if (seen[id]) id = id + "-" + i;
      seen[id] = true;
      var t = clamp(num(m.time, 0), 0, s.duration);
      var d = Math.max(0, num(m.duration, 0));
      if (t + d > s.duration) d = Math.max(0, s.duration - t);
      return {
        id: id,
        time: t,
        duration: d,
        colour: cleanColour(m.colour),
        comment: String(m.comment == null ? "" : m.comment),
        chapter: !!m.chapter,
        name: String(m.name == null ? "" : m.name)
      };
    });
    s.markers.sort(function (a, b) { return a.time - b.time || (a.id < b.id ? -1 : 1); });
    s.history = (s.history || []).map(function (h, i) {
      return { id: String(h.id || ("h" + i)), label: String(h.label || "Step") };
    });
    if (!s.history.length) s.historyIndex = -1;
    else s.historyIndex = clamp(Math.round(num(s.historyIndex, s.history.length - 1)), 0, s.history.length - 1);
    s.jobs = (s.jobs || []).map(function (j, i) {
      var p = j.progress;
      if (p == null || !isNum(p)) p = null;
      else p = clamp(p, 0, 1);
      return { id: String(j.id || ("j" + i)), label: String(j.label || "Job"), progress: p, done: !!j.done, cancelled: !!j.cancelled };
    });
    s.markerFilter.colour = s.markerFilter.colour ? cleanColour(s.markerFilter.colour) : "";
    s.markerFilter.text = String(s.markerFilter.text || "");
    s.markerFilter.chapter = !!s.markerFilter.chapter;
    s.message.text = String(s.message.text || "");
    s.message.kind = s.message.kind === "warn" || s.message.kind === "bad" ? s.message.kind : "info";
    return s;
  }

  function filterMarkers(state) {
    var s = correctState(state);
    var q = s.markerFilter.text.toLowerCase();
    return s.markers.filter(function (m) {
      if (s.markerFilter.colour && m.colour !== s.markerFilter.colour) return false;
      if (s.markerFilter.chapter && !m.chapter) return false;
      if (q && (m.comment + " " + m.name).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
  }

  function pad(n, w) { var s = String(Math.floor(Math.abs(n))); while (s.length < w) s = "0" + s; return s; }
  function timecode(seconds, fps) {
    fps = fps > 0 ? fps : 25;
    var t = Math.abs(num(seconds, 0));
    var ff = Math.round((t - Math.floor(t)) * fps);
    var whole = Math.floor(t);
    if (ff >= Math.round(fps)) { ff = 0; whole += 1; }
    return pad(Math.floor(whole / 3600), 2) + ":" + pad(Math.floor(whole / 60) % 60, 2) + ":" + pad(whole % 60, 2) + ":" + pad(ff, 2);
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

  function markersHistoryInfo(host) {
    if (!host) throw new Error("markers_history_info needs a host element");
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [] };
    var destroyed = false;
    var markerScroll = 0;
    var historyScroll = 0;
    var rootEl = el(doc, "div", { className: "dc-mhi", tabindex: "0", role: "application" });
    host.appendChild(rootEl);

    function emit(p) { (listeners.change || []).forEach(function (fn) { fn(p); }); }
    function commit(type, args, next) { emit({ type: type, args: args || {}, before: clone(state), after: correctState(next) }); }
    function view() { return correctState(state); }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      clear(rootEl);
      var tabs = el(doc, "div", { className: "dc-mhi-tabs" });
      ["markers", "history", "info", "progress"].forEach(function (id) {
        var b = el(doc, "button", { className: v.tab === id ? "on" : "", text: TEXT[id], title: TEXT[id] });
        b.addEventListener("click", function () { api.command("setTab", { tab: id }); });
        tabs.appendChild(b);
      });
      rootEl.appendChild(tabs);
      var body = el(doc, "div", { className: "dc-mhi-body" });
      if (v.tab === "markers") drawMarkers(body, v);
      else if (v.tab === "history") drawHistory(body, v);
      else if (v.tab === "info") drawInfo(body, v);
      else drawProgress(body, v);
      rootEl.appendChild(body);
      var msg = el(doc, "div", { className: "dc-msg" + (v.message.kind !== "info" ? " " + v.message.kind : ""), text: v.message.text });
      rootEl.appendChild(msg);
    }

    function drawMarkers(body, v) {
      var text = el(doc, "input", { type: "text", value: v.markerFilter.text });
      text.setAttribute("placeholder", TEXT.filter);
      text.addEventListener("change", function () { api.command("setFilter", { text: text.value }); });
      var col = el(doc, "select");
      col.appendChild(el(doc, "option", { value: "", text: "All colours" }));
      COLOURS.forEach(function (c) {
        var o = el(doc, "option", { value: c, text: c });
        if (v.markerFilter.colour === c) o.selected = true;
        col.appendChild(o);
      });
      col.value = v.markerFilter.colour;
      col.addEventListener("change", function () { api.command("setFilter", { colour: col.value }); });
      var ch = el(doc, "input", { type: "checkbox" });
      ch.checked = v.markerFilter.chapter;
      ch.addEventListener("change", function () { api.command("setFilter", { chapter: !!ch.checked }); });
      var add = el(doc, "button", { text: TEXT.add, title: TEXT.add + " (M)" });
      add.addEventListener("click", function () { api.command("addMarker"); });
      body.appendChild(el(doc, "div", { className: "dc-mhi-tools" }, [text, col, ch, add]));
      var list = filterMarkers(v);
      var box = el(doc, "div", { className: "dc-mhi-list" });
      box.addEventListener("scroll", function () { markerScroll = box.scrollTop || 0; drawAll(); });
      if (!list.length) box.appendChild(el(doc, "div", { className: "dc-mhi-row", text: TEXT.emptyMarkers }));
      else {
        var viewH = box.clientHeight || 320;
        var start = Math.max(0, Math.floor(markerScroll / ROW) - 4);
        var end = Math.min(list.length, Math.ceil((markerScroll + viewH) / ROW) + 4);
        var spacer = el(doc, "div", { className: "dc-mhi-spacer" });
        spacer.style.height = (list.length * ROW) + "px";
        box.appendChild(spacer);
        for (var i = start; i < end; i++) {
          (function (m, index) {
            var row = el(doc, "div", { className: "dc-mhi-row" + (m.id === v.selectedMarker ? " on" : "") });
            row.style.top = (index * ROW) + "px";
            var dot = el(doc, "span", { className: "dc-dot" });
            dot.style.background = m.colour;
            row.appendChild(dot);
            row.appendChild(el(doc, "span", { text: timecode(m.time, v.fps) }));
            row.appendChild(el(doc, "span", { text: m.duration ? timecode(m.duration, v.fps) : "" }));
            row.appendChild(el(doc, "span", { text: (m.chapter ? "▸ " : "") + (m.name || m.comment || "Marker") }));
            row.addEventListener("click", function () { api.command("selectMarker", { id: m.id }); });
            box.appendChild(row);
          })(list[i], i);
        }
        box.scrollTop = markerScroll;
      }
      body.appendChild(box);
      var sel = null;
      v.markers.forEach(function (m) { if (m.id === v.selectedMarker) sel = m; });
      if (sel) {
        var comment = el(doc, "input", { type: "text", value: sel.comment });
        comment.addEventListener("change", function () { api.command("editMarker", { id: sel.id, comment: comment.value }); });
        var name = el(doc, "input", { type: "text", value: sel.name });
        name.addEventListener("change", function () { api.command("editMarker", { id: sel.id, name: name.value }); });
        var dur = el(doc, "input", { type: "number", value: String(sel.duration) });
        dur.addEventListener("change", function () { api.command("editMarker", { id: sel.id, duration: Number(dur.value) }); });
        var chap = el(doc, "input", { type: "checkbox" });
        chap.checked = sel.chapter;
        chap.addEventListener("change", function () { api.command("editMarker", { id: sel.id, chapter: !!chap.checked }); });
        body.appendChild(el(doc, "div", { className: "dc-mhi-tools" }, [name, comment, dur, chap]));
      }
    }

    function drawHistory(body, v) {
      if (v.pendingJump != null && v.pendingJump < v.history.length - 1) {
        body.appendChild(el(doc, "div", { className: "dc-warn", text: TEXT.branch }));
      }
      if (!v.history.length) body.appendChild(el(doc, "div", { className: "dc-mhi-row", text: TEXT.emptyHistory }));
      else {
        var hbox = el(doc, "div", { className: "dc-mhi-list" });
        hbox.addEventListener("scroll", function () { historyScroll = hbox.scrollTop || 0; drawAll(); });
        var hH = hbox.clientHeight || 320;
        var hStart = Math.max(0, Math.floor(historyScroll / ROW) - 4);
        var hEnd = Math.min(v.history.length, Math.ceil((historyScroll + hH) / ROW) + 4);
        var hSpacer = el(doc, "div", { className: "dc-mhi-spacer" });
        hSpacer.style.height = (v.history.length * ROW) + "px";
        hbox.appendChild(hSpacer);
        for (var hi = hStart; hi < hEnd; hi++) {
          (function (h, i) {
            var row = el(doc, "div", { className: "dc-mhi-row" + (i === v.historyIndex ? " on" : "") + (i > v.historyIndex ? " future" : ""), text: h.label });
            row.style.top = (i * ROW) + "px";
            row.addEventListener("click", function () { api.command("jumpHistory", { index: i }); });
            hbox.appendChild(row);
          })(v.history[hi], hi);
        }
        hbox.scrollTop = historyScroll;
        body.appendChild(hbox);
      }
    }

    function drawInfo(body, v) {
      var box = el(doc, "div", { className: "dc-info" });
      if (!v.info) box.appendChild(el(doc, "div", { text: TEXT.noSel }));
      else {
        Object.keys(v.info).forEach(function (k) {
          var val = v.info[k];
          if (Array.isArray(val)) val = val.length > 1 ? TEXT.mixed : String(val[0]);
          box.appendChild(el(doc, "div", { text: k + ": " + String(val) }));
        });
      }
      body.appendChild(box);
    }

    function drawProgress(body, v) {
      if (!v.jobs.length) body.appendChild(el(doc, "div", { className: "dc-mhi-row", text: TEXT.emptyJobs }));
      v.jobs.forEach(function (j) {
        var row = el(doc, "div", { className: "dc-mhi-row" });
        row.appendChild(el(doc, "span", { text: j.label + (j.cancelled ? " (cancelled)" : "") }));
        var bar = el(doc, "div", { className: "dc-bar" });
        var fill = el(doc, "span");
        fill.style.width = (j.progress == null ? 30 : Math.round(j.progress * 100)) + "%";
        if (j.progress == null) fill.style.background = "var(--warn)";
        bar.appendChild(fill);
        row.appendChild(bar);
        row.appendChild(el(doc, "span", { text: j.progress == null ? "…" : Math.round(j.progress * 100) + "%" }));
        if (!j.done && !j.cancelled) {
          var b = el(doc, "button", { text: TEXT.cancel, title: TEXT.cancel });
          b.addEventListener("click", function () { api.command("cancelJob", { id: j.id }); });
          row.appendChild(b);
        }
        body.appendChild(row);
      });
    }

    function onKey(ev) {
      var tag = ev.target && ev.target.tagName;
      if (tag === "INPUT" || tag === "SELECT") return;
      if (ev.key === "m" || ev.key === "M") { api.command("addMarker"); ev.preventDefault(); }
      else if (ev.key === "Delete") { api.command("deleteMarker"); ev.preventDefault(); }
      else if (ev.key === "Enter" && view().tab === "history") { api.command("jumpHistory", { index: view().historyIndex }); ev.preventDefault(); }
      else if ((ev.key === "ArrowDown" || ev.key === "ArrowUp") && view().tab === "markers") {
        var vis = filterMarkers(view());
        var cur = -1;
        vis.forEach(function (m, i) { if (m.id === view().selectedMarker) cur = i; });
        var next = cur + (ev.key === "ArrowDown" ? 1 : -1);
        if (next < 0) next = 0;
        if (next >= vis.length) next = vis.length - 1;
        if (vis[next]) api.command("selectMarker", { id: vis[next].id });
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
        if (name === "setTab") { next.tab = args.tab; commit("setTab", args, next); }
        else if (name === "setFilter") { next.markerFilter = Object.assign({}, v.markerFilter, args); commit("setFilter", args, next); }
        else if (name === "selectMarker") { next.selectedMarker = args.id; commit("selectMarker", args, next); }
        else if (name === "addMarker") {
          var used = {};
          v.markers.forEach(function (m) { used[m.id] = true; });
          var n = v.markers.length + 1;
          var id = "m" + n;
          while (used[id]) { n += 1; id = "m" + n; }
          next.markers = v.markers.concat([{ id: id, time: v.playhead, duration: 0, colour: COLOURS[0], comment: "", chapter: false, name: "Marker" }]);
          next.selectedMarker = id;
          commit("addMarker", args, next);
        } else if (name === "editMarker") {
          next.markers = v.markers.map(function (m) {
            if (m.id !== args.id) return m;
            return {
              id: m.id,
              time: args.time != null ? args.time : m.time,
              duration: args.duration != null ? args.duration : m.duration,
              colour: args.colour != null ? args.colour : m.colour,
              comment: args.comment != null ? args.comment : m.comment,
              chapter: args.chapter != null ? !!args.chapter : m.chapter,
              name: args.name != null ? args.name : m.name
            };
          });
          commit("editMarker", args, next);
        } else if (name === "deleteMarker") {
          next.markers = v.markers.filter(function (m) { return m.id !== v.selectedMarker; });
          next.selectedMarker = null;
          commit("deleteMarker", args, next);
        } else if (name === "jumpHistory") {
          var ix = clamp(Math.round(num(args.index, v.historyIndex)), 0, Math.max(0, v.history.length - 1));
          next.historyIndex = ix;
          next.pendingJump = ix;
          if (ix < v.history.length - 1) next.message = { text: TEXT.branch, kind: "warn" };
          commit("jumpHistory", args, next);
        } else if (name === "cancelJob") {
          next.jobs = v.jobs.map(function (j) {
            if (j.id !== args.id || j.done) return j;
            return Object.assign({}, j, { cancelled: true });
          });
          commit("cancelJob", args, next);
        } else if (name === "setMessage") {
          next.message = { text: String(args.text || ""), kind: args.kind || "info" };
          commit("setMessage", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "addMarker", label: TEXT.add, keys: ["M"], args: {} },
          { name: "deleteMarker", label: "Delete marker", keys: ["Delete"], args: {} },
          { name: "jumpHistory", label: TEXT.jump, keys: ["Enter"], args: { index: "number" } },
          { name: "cancelJob", label: TEXT.cancel, keys: [], args: { id: "string" } },
          { name: "setTab", label: "Show panel", keys: [], args: { tab: "string" } }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        rootEl.removeEventListener("keydown", onKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      visibleMarkers: function () { return filterMarkers(state); },
      visibleCount: function () {
        var list = rootEl.querySelector(".dc-mhi-list");
        return list ? list.querySelectorAll(".dc-mhi-row").length : 0;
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
  DCUI.markers_history_info = wrapShared(markersHistoryInfo);
  DCUI._mhi = { TEXT: TEXT, correctState: correctState, filterMarkers: filterMarkers, timecode: timecode };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
