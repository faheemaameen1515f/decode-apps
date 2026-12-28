(function (root) {
  "use strict";

  var lastReview = null;

  var TEXT = {
    title: "Review Edit",
    empty: "No doubtful places.",
    video: "Video",
    takes: "Takes",
    none: "No takes for this place.",
    play: "Play (Space)",
    pause: "Pause (Space)",
    accept: "Accept (Enter)",
    undo: "Undo (Z)",
    help: "1-9 choose a take. [ and ] move through takes. Enter accepts. Space plays. Z undoes. Up and Down move.",
    decided: "decided",
    of: "of",
    place: "Place"
  };

  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function isNum(n) { return typeof n === "number" && isFinite(n); }
  function num(n, fb) { return isNum(n) ? n : fb; }
  function clamp(n, a, b) { return n < a ? a : (n > b ? b : n); }

  function defaultState() {
    return {
      places: [],
      index: 0,
      playing: false,
      playhead: 0,
      history: []
    };
  }

  function cleanTake(t, i) {
    t = t && typeof t === "object" ? t : {};
    return {
      id: String(t.id || ("t" + (i + 1))),
      label: String(t.label || ("Take " + (i + 1))),
      thumb: String(t.thumb || ""),
      note: String(t.note || "")
    };
  }

  function cleanPlace(p, i) {
    p = p && typeof p === "object" ? p : {};
    var takes = Array.isArray(p.takes) ? p.takes.map(cleanTake) : [];
    var chosen = p.chosen == null || p.chosen === "" ? "" : String(p.chosen);
    if (chosen && !takes.some(function (t) { return t.id === chosen; })) chosen = "";
    return {
      id: String(p.id || ("p" + (i + 1))),
      time: num(p.time, 0),
      reason: String(p.reason == null ? "" : p.reason),
      takes: takes,
      chosen: chosen
    };
  }

  function correctState(input) {
    var s = defaultState();
    if (input && typeof input === "object") {
      if (Array.isArray(input.places)) s.places = input.places.map(cleanPlace);
      s.index = num(input.index, 0);
      s.playing = !!input.playing;
      s.playhead = num(input.playhead, 0);
      if (Array.isArray(input.history)) s.history = clone(input.history);
    }
    if (!s.places.length) s.index = 0;
    else s.index = clamp(Math.floor(s.index), 0, s.places.length - 1);
    return s;
  }

  function progressOf(s) {
    var total = s.places.length;
    var done = 0;
    s.places.forEach(function (p) { if (p.chosen) done += 1; });
    return { done: done, total: total };
  }

  function el(doc, tag, attrs, children) {
    var node = doc.createElement(tag);
    attrs = attrs || {};
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (k === "className") node.className = v;
      else if (k === "text") node.textContent = v;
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

  function reviewPage(host, options) {
    if (!host) throw new Error("review_page needs a host element");
    var doc = host.ownerDocument || root.document;
    options = options || {};
    var state = defaultState();
    var listeners = { change: [], play: [] };
    var destroyed = false;
    var rootEl = el(doc, "div", { className: "dc-rev", tabindex: "0", role: "application" });
    lastReview = rootEl;
    var videoEl = el(doc, "div", { className: "dc-rev-video" });
    host.appendChild(rootEl);

    function emit(name, p) { (listeners[name] || []).forEach(function (fn) { fn(p); }); }
    function view() { return correctState(state); }
    function commit(type, args, next) {
      emit("change", { type: type, args: args || {}, before: clone(state), after: correctState(next) });
    }

    function current(v) { return v.places[v.index] || null; }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      var prog = progressOf(v);
      clear(rootEl);
      rootEl.appendChild(el(doc, "div", { className: "dc-rev-head" }, [
        el(doc, "strong", { text: TEXT.title }),
        el(doc, "span", { className: "dc-rev-prog", text: prog.done + " " + TEXT.of + " " + prog.total + " " + TEXT.decided }),
        el(doc, "span", { text: v.playing ? TEXT.pause : TEXT.play })
      ]));
      var main = el(doc, "div", { className: "dc-rev-main" });
      var list = el(doc, "div", { className: "dc-rev-list" });
      if (!v.places.length) list.appendChild(el(doc, "div", { className: "dc-rev-item", text: TEXT.empty }));
      v.places.forEach(function (p, i) {
        var item = el(doc, "div", {
          className: "dc-rev-item" + (i === v.index ? " on" : "") + (p.chosen ? " done" : ""),
          text: TEXT.place + " " + (i + 1) + "  " + p.time.toFixed(2)
        });
        item.appendChild(el(doc, "div", { className: "why", text: p.reason || "" }));
        item.addEventListener("click", function () { api.command("goto", { index: i }); });
        list.appendChild(item);
      });
      main.appendChild(list);
      var work = el(doc, "div", { className: "dc-rev-work" });
      clear(videoEl);
      videoEl.appendChild(el(doc, "div", { className: "ph", text: TEXT.video + "  " + v.playhead.toFixed(2) }));
      if (options.videoHost && options.videoHost !== videoEl) {
        if (options.videoHost.parentNode !== videoEl) videoEl.appendChild(options.videoHost);
      }
      work.appendChild(videoEl);
      var takes = el(doc, "div", { className: "dc-rev-takes" });
      var place = current(v);
      if (!place || !place.takes.length) takes.appendChild(el(doc, "div", { text: TEXT.none }));
      else place.takes.forEach(function (t, i) {
        var card = el(doc, "div", { className: "dc-rev-take" + (place.chosen === t.id ? " on" : "") });
        var thumb = el(doc, "div", { className: "thumb" });
        if (t.thumb) {
          thumb.setAttribute("data-thumb", t.thumb);
          if (/^#[0-9a-fA-F]{6}$/.test(t.thumb)) thumb.style.background = t.thumb;
        }
        card.appendChild(thumb);
        card.appendChild(el(doc, "div", { className: "k", text: i < 9 ? String(i + 1) : "[" + (i + 1) + "]" }));
        card.appendChild(el(doc, "div", { text: t.label }));
        if (t.note) card.appendChild(el(doc, "div", { className: "why", text: t.note }));
        card.addEventListener("click", function () { api.command("choose", { take: i + 1 }); });
        takes.appendChild(card);
      });
      work.appendChild(takes);
      main.appendChild(work);
      rootEl.appendChild(main);
      rootEl.appendChild(el(doc, "div", { className: "dc-rev-foot", text: TEXT.help }));
    }

    function onKey(ev) {
      var key = ev.key;
      if (key >= "1" && key <= "9") {
        api.command("choose", { take: Number(key) });
        if (ev.preventDefault) ev.preventDefault();
      } else if (key === "Enter") {
        api.command("accept");
        if (ev.preventDefault) ev.preventDefault();
      } else if (key === " " || key === "Spacebar") {
        api.command("togglePlay");
        if (ev.preventDefault) ev.preventDefault();
      } else if (key === "z" || key === "Z") {
        api.command("undo");
        if (ev.preventDefault) ev.preventDefault();
      } else if (key === "ArrowDown") {
        api.command("goto", { index: view().index + 1 });
        if (ev.preventDefault) ev.preventDefault();
      } else if (key === "ArrowUp") {
        api.command("goto", { index: view().index - 1 });
        if (ev.preventDefault) ev.preventDefault();
      } else if (key === "]" || key === "ArrowRight") {
        api.command("stepTake", { dir: 1 });
        if (ev.preventDefault) ev.preventDefault();
      } else if (key === "[" || key === "ArrowLeft") {
        api.command("stepTake", { dir: -1 });
        if (ev.preventDefault) ev.preventDefault();
      }
    }
    function insideRoot(node) {
      while (node) {
        if (node === rootEl) return true;
        node = node.parentNode;
      }
      return false;
    }
    function onDocKey(ev) {
      if (destroyed) return;
      if (insideRoot(ev.target)) return;
      if (lastReview && lastReview !== rootEl) return;
      var tag = ev.target && ev.target.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      onKey(ev);
    }
    rootEl.addEventListener("keydown", onKey);
    rootEl.addEventListener("focus", function () { lastReview = rootEl; });
    if (doc.addEventListener) doc.addEventListener("keydown", onDocKey);

    var api = {
      set: function (next) {
        if (!next || typeof next !== "object") state = correctState(null);
        else {
          var merged = clone(state);
          Object.keys(next).forEach(function (k) { merged[k] = next[k]; });
          state = correctState(merged);
        }
        drawAll();
        return api;
      },
      get: function () { return clone(state); },
      on: function (name, fn) { if (!listeners[name]) listeners[name] = []; listeners[name].push(fn); return api; },
      videoSlot: function () { return videoEl; },
      command: function (name, args) {
        args = args || {};
        var v = view();
        var next = clone(v);
        var place = current(v);
        if (name === "goto") {
          next.index = args.index;
          if (next.places[next.index]) next.playhead = next.places[next.index].time;
          commit("goto", args, next);
        } else if (name === "choose") {
          if (!place) return api;
          var take = place.takes[(args.take || 1) - 1];
          if (!take) return api;
          next.history = (v.history || []).concat([{ index: v.index, chosen: place.chosen, playhead: v.playhead }]);
          next.places[v.index].chosen = take.id;
          commit("choose", { take: args.take, id: take.id }, next);
        } else if (name === "accept") {
          if (!place) return api;
          if (!place.chosen && place.takes[0]) {
            next.history = (v.history || []).concat([{ index: v.index, chosen: place.chosen, playhead: v.playhead }]);
            next.places[v.index].chosen = place.takes[0].id;
          }
          if (v.index < v.places.length - 1) {
            next.index = v.index + 1;
            next.playhead = v.places[next.index].time;
          }
          commit("accept", args, next);
        } else if (name === "togglePlay") {
          next.playing = !v.playing;
          commit("togglePlay", args, next);
          emit("play", { playing: next.playing, playhead: next.playhead });
        } else if (name === "stepTake") {
          if (!place || !place.takes.length) return api;
          var cur = 0;
          place.takes.forEach(function (t, i) { if (t.id === place.chosen) cur = i; });
          if (!place.chosen) cur = args.dir < 0 ? 0 : -1;
          var ni = cur + (args.dir || 1);
          if (ni < 0) ni = place.takes.length - 1;
          if (ni >= place.takes.length) ni = 0;
          api.command("choose", { take: ni + 1 });
          return api;
        } else if (name === "undo") {
          var hist = (v.history || []).slice();
          var last = hist.pop();
          if (!last) return api;
          next.history = hist;
          next.index = last.index;
          next.playhead = last.playhead;
          if (next.places[last.index]) next.places[last.index].chosen = last.chosen || "";
          commit("undo", args, next);
        } else if (name === "setPlayhead") {
          next.playhead = num(args.time, v.playhead);
          commit("setPlayhead", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "choose", label: "Choose take", keys: ["1", "2", "3", "4", "5", "6", "7", "8", "9"], args: { take: "number" } },
          { name: "accept", label: TEXT.accept, keys: ["Enter"], args: {} },
          { name: "togglePlay", label: TEXT.play, keys: ["Space"], args: {} },
          { name: "undo", label: TEXT.undo, keys: ["Z"], args: {} },
          { name: "goto", label: "Go to place", keys: ["ArrowUp", "ArrowDown"], args: { index: "number" } },
          { name: "stepTake", label: "Next take", keys: ["[", "]", "ArrowLeft", "ArrowRight"], args: { dir: "number" } }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        rootEl.removeEventListener("keydown", onKey);
        if (doc.removeEventListener) doc.removeEventListener("keydown", onDocKey);
        if (lastReview === rootEl) lastReview = null;
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      }
    };
    drawAll();
    if (rootEl.focus) rootEl.focus();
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
  DCUI.review_page = wrapShared(reviewPage);
  DCUI._rev = { TEXT: TEXT, correctState: correctState, progressOf: progressOf };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
