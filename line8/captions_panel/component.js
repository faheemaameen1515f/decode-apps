(function (root) {
  "use strict";

  var TEXT = {
    title: "Captions",
    search: "Search",
    replace: "Replace",
    replaceOne: "Replace",
    replaceAll: "Replace All",
    split: "Split",
    merge: "Merge",
    breakLines: "Break Lines",
    nudgeLeft: "Nudge −",
    nudgeRight: "Nudge +",
    deleteCap: "Delete",
    styles: "Styles",
    font: "Font",
    size: "Size",
    colour: "Colour",
    outline: "Outline",
    shadow: "Shadow",
    box: "Box",
    position: "Position",
    highlight: "Highlight spoken word",
    animation: "Word animation",
    speaker: "Speaker",
    maxChars: "Max chars",
    maxCps: "Max speed",
    empty: "No captions.",
    warnLong: "Caption is longer than the line limit.",
    warnFast: "Caption is faster than the reading speed.",
    warnTime: "Caption times were corrected.",
    none: "None",
    fade: "Fade",
    pop: "Pop",
    karaoke: "Karaoke",
    findNext: "Find Next",
    findPrev: "Find Previous",
    moreWarn: "more warnings"
  };

  var ROW = 32;

  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function isNum(n) { return typeof n === "number" && isFinite(n); }
  function num(n, fb) { return isNum(n) ? n : fb; }
  function clamp(n, a, b) { return n < a ? a : (n > b ? b : n); }

  function defaultStyle() {
    return {
      font: "Segoe UI",
      size: 42,
      color: "#ffffff",
      outline: 2,
      outlineColor: "#000000",
      shadow: 2,
      shadowColor: "#000000",
      box: false,
      boxColor: "#000000",
      position: 8,
      highlightSpoken: true,
      wordAnimation: "karaoke"
    };
  }

  function defaultState() {
    return {
      duration: 60,
      fps: 25,
      playhead: 0,
      captions: [],
      selected: [],
      search: "",
      replace: "",
      maxChars: 42,
      maxCps: 17,
      style: defaultStyle(),
      editingId: null,
      scrollTop: 0
    };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "style") s.style = Object.assign({}, s.style, incoming.style || {});
      else if (k === "captions" && Array.isArray(incoming.captions)) s.captions = clone(incoming.captions);
      else if (k === "selected" && Array.isArray(incoming.selected)) s.selected = incoming.selected.slice();
      else s[k] = incoming[k];
    });
    if (!Array.isArray(s.captions)) s.captions = [];
    if (!Array.isArray(s.selected)) s.selected = [];
    if (!s.style) s.style = defaultStyle();
    return s;
  }

  function cleanCaption(c, duration, fps) {
    var start = num(c.start, 0);
    var end = num(c.end, start + 1 / Math.max(fps, 1));
    if (start < 0) start = 0;
    if (end < 0) end = 0;
    if (duration > 0) {
      if (start > duration) start = duration;
      if (end > duration) end = duration;
    }
    if (end < start) { var t = start; start = end; end = t; }
    if (end === start) end = start + 1 / Math.max(fps, 1);
    if (duration > 0 && end > duration) {
      end = duration;
      if (start >= end) start = Math.max(0, end - 1 / Math.max(fps, 1));
    }
    return {
      id: String(c.id == null ? "" : c.id),
      start: start,
      end: end,
      text: String(c.text == null ? "" : c.text),
      speaker: String(c.speaker == null ? "" : c.speaker)
    };
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    var fps = num(s.fps, 25);
    if (fps <= 0) fps = 25;
    s.fps = fps;
    var duration = num(s.duration, 0);
    if (duration < 0) duration = 0;
    s.duration = duration;
    s.playhead = clamp(num(s.playhead, 0), 0, duration || 0);
    s.maxChars = clamp(Math.round(num(s.maxChars, 42)) || 42, 8, 80);
    s.maxCps = clamp(num(s.maxCps, 17) || 17, 4, 40);
    var seen = {};
    s.captions = s.captions.map(function (c, i) {
      var cap = cleanCaption(c || {}, duration, fps);
      if (!cap.id || seen[cap.id]) cap.id = "c" + (i + 1);
      seen[cap.id] = true;
      return cap;
    });
    s.captions.sort(function (a, b) {
      if (a.start !== b.start) return a.start - b.start;
      return a.id < b.id ? -1 : 1;
    });
    var ids = {};
    s.captions.forEach(function (c) { ids[c.id] = true; });
    s.selected = s.selected.filter(function (id) { return ids[id]; });
    var st = Object.assign(defaultStyle(), s.style);
    st.size = clamp(Math.round(num(st.size, 42)), 8, 200);
    st.outline = clamp(num(st.outline, 2), 0, 20);
    st.shadow = clamp(num(st.shadow, 2), 0, 20);
    st.position = clamp(Math.round(num(st.position, 8)), 1, 9);
    st.color = cleanColor(st.color, "#ffffff");
    st.outlineColor = cleanColor(st.outlineColor, "#000000");
    st.shadowColor = cleanColor(st.shadowColor, "#000000");
    st.boxColor = cleanColor(st.boxColor, "#000000");
    st.box = !!st.box;
    st.highlightSpoken = !!st.highlightSpoken;
    if (st.wordAnimation !== "none" && st.wordAnimation !== "fade" && st.wordAnimation !== "pop" && st.wordAnimation !== "karaoke") {
      st.wordAnimation = "none";
    }
    if (!st.font) st.font = "Segoe UI";
    s.style = st;
    s.search = String(s.search == null ? "" : s.search);
    s.replace = String(s.replace == null ? "" : s.replace);
    s.scrollTop = Math.max(0, num(s.scrollTop, 0));
    return s;
  }

  function cleanColor(c, fb) {
    var s = String(c == null ? "" : c);
    if (/^#[0-9a-fA-F]{6}$/.test(s)) return s.toLowerCase();
    return fb;
  }

  function captionWarnings(cap, maxChars, maxCps) {
    var warns = [];
    var text = cap.text.replace(/\s+/g, " ").trim();
    var lines = cap.text.split(/\n/);
    var longest = 0;
    for (var i = 0; i < lines.length; i++) if (lines[i].length > longest) longest = lines[i].length;
    if (longest > maxChars || text.length > maxChars * 2) warns.push(TEXT.warnLong);
    var dur = Math.max(0.001, cap.end - cap.start);
    var cps = text.length / dur;
    if (cps > maxCps) warns.push(TEXT.warnFast);
    return warns;
  }

  function allWarnings(state) {
    var s = correctState(state);
    var out = [];
    s.captions.forEach(function (c) {
      captionWarnings(c, s.maxChars, s.maxCps).forEach(function (w) {
        out.push({ id: c.id, text: w });
      });
    });
    return out;
  }

  function breakLines(text, maxChars) {
    var words = String(text || "").replace(/\s+/g, " ").trim().split(" ");
    if (!words[0]) return "";
    var lines = [];
    var cur = "";
    for (var i = 0; i < words.length; i++) {
      var next = cur ? cur + " " + words[i] : words[i];
      if (next.length > maxChars && cur) {
        lines.push(cur);
        cur = words[i];
      } else {
        cur = next;
      }
    }
    if (cur) lines.push(cur);
    if (lines.length > 2) {
      var joined = lines.join(" ");
      var mid = Math.ceil(joined.length / 2);
      var cut = joined.lastIndexOf(" ", mid);
      if (cut < 1) cut = mid;
      return joined.slice(0, cut).trim() + "\n" + joined.slice(cut).trim();
    }
    return lines.join("\n");
  }

  function splitCaption(cap, cursor, fps) {
    var text = String(cap.text || "");
    var at = clamp(Math.round(num(cursor, 0)), 0, text.length);
    if (at <= 0 || at >= text.length) return null;
    var left = text.slice(0, at).replace(/\s+$/g, "");
    var right = text.slice(at).replace(/^\s+/g, "");
    if (!left || !right) return null;
    var dur = cap.end - cap.start;
    var ratio = at / Math.max(1, text.length);
    var mid = cap.start + dur * ratio;
    var min = 1 / Math.max(fps, 1);
    if (mid - cap.start < min) mid = cap.start + min;
    if (cap.end - mid < min) mid = cap.end - min;
    if (mid <= cap.start || mid >= cap.end) return null;
    return [
      { id: cap.id, start: cap.start, end: mid, text: left, speaker: cap.speaker },
      { id: cap.id + "-b", start: mid, end: cap.end, text: right, speaker: cap.speaker }
    ];
  }

  function mergeCaptions(list, ids) {
    if (!ids || ids.length < 2) return null;
    var chosen = list.filter(function (c) { return ids.indexOf(c.id) >= 0; });
    if (chosen.length < 2) return null;
    chosen.sort(function (a, b) { return a.start - b.start; });
    var first = chosen[0];
    var last = chosen[chosen.length - 1];
    var idx = [];
    list.forEach(function (c, i) { if (ids.indexOf(c.id) >= 0) idx.push(i); });
    idx.sort(function (a, b) { return a - b; });
    for (var i = 1; i < idx.length; i++) {
      if (idx[i] !== idx[i - 1] + 1) return null;
    }
    var text = chosen.map(function (c) { return c.text.replace(/\n/g, " "); }).join(" ").replace(/\s+/g, " ").trim();
    var speaker = chosen.every(function (c) { return c.speaker === first.speaker; }) ? first.speaker : "";
    return {
      id: first.id,
      start: first.start,
      end: last.end,
      text: text,
      speaker: speaker
    };
  }

  function replaceInText(text, search, repl, all) {
    if (!search) return { text: text, count: 0 };
    var src = String(text);
    var q = String(search);
    var srcLow = src.toLowerCase();
    var qLow = q.toLowerCase();
    var count = 0;
    var out = "";
    var i = 0;
    while (i < src.length) {
      var hit = srcLow.indexOf(qLow, i);
      if (hit < 0) { out += src.slice(i); break; }
      out += src.slice(i, hit) + repl;
      count += 1;
      i = hit + q.length;
      if (!all) { out += src.slice(i); break; }
    }
    return { text: out, count: count };
  }

  function findHit(captions, search, fromId, dir, includeCurrent) {
    var q = String(search == null ? "" : search).toLowerCase();
    if (!q || !captions.length) return null;
    var start = 0;
    for (var i = 0; i < captions.length; i++) if (captions[i].id === fromId) start = i;
    var n = captions.length;
    var step = dir < 0 ? -1 : 1;
    var first = includeCurrent ? start : start + step;
    for (var k = 0; k < n; k++) {
      var ix = (first + k * step) % n;
      if (ix < 0) ix += n;
      if (String(captions[ix].text).toLowerCase().indexOf(q) >= 0) return { id: captions[ix].id, index: ix };
    }
    return null;
  }

  function pad(n, w) {
    var s = String(Math.floor(Math.abs(n)));
    while (s.length < w) s = "0" + s;
    return s;
  }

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
      else if (k === "value") {
        node.value = v;
        node.setAttribute("value", v == null ? "" : String(v));
      } else if (k === "checked") node.checked = !!v;
      else if (k === "disabled") node.disabled = !!v;
      else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : String(v));
    });
    (children || []).forEach(function (c) {
      if (c == null) return;
      if (typeof c === "string") node.appendChild(doc.createTextNode(c));
      else node.appendChild(c);
    });
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function captionsPanel(host, options) {
    if (!host) throw new Error("captions_panel needs a host element");
    options = options || {};
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [] };
    var destroyed = false;
    var pendingScroll = null;
    var editCursor = 0;
    var lastAnchor = null;
    var lastWindow = "";
    var rootEl = el(doc, "div", { className: "dc-caps", tabindex: "0", role: "application", "aria-label": TEXT.title });
    host.appendChild(rootEl);

    function emit(payload) {
      (listeners.change || []).forEach(function (fn) { fn(payload); });
    }

    function commit(type, args, next) {
      emit({ type: type, args: args || {}, before: clone(state), after: correctState(next) });
    }

    var cachedView = null;
    var cachedKey = null;
    function view() {
      if (cachedView && cachedKey === state) return cachedView;
      cachedView = correctState(state);
      cachedKey = state;
      return cachedView;
    }

    function selectedCaps(v) {
      return v.captions.filter(function (c) { return v.selected.indexOf(c.id) >= 0; });
    }

    function drawList(v) {
      var list = rootEl.querySelector(".dc-caps-list");
      if (!list) return;
      var scrollTop = list.scrollTop || v.scrollTop || 0;
      var viewH = list.clientHeight || 320;
      var start = Math.max(0, Math.floor(scrollTop / ROW) - 4);
      var end = Math.min(v.captions.length, Math.ceil((scrollTop + viewH) / ROW) + 4);
      var win = start + ":" + end + ":" + v.selected.join(",") + ":" + (v.editingId || "") + ":" + v.captions.length;
      if (win === lastWindow && list.querySelector(".dc-caps-row")) {
        return;
      }
      lastWindow = win;
      clear(list);
      var spacer = el(doc, "div", { className: "dc-caps-spacer" });
      spacer.style.height = (v.captions.length * ROW) + "px";
      list.appendChild(spacer);
      if (!v.captions.length) {
        list.appendChild(el(doc, "div", { className: "dc-caps-row", text: TEXT.empty }));
        return;
      }
      for (var i = start; i < end; i++) {
        (function (cap, index) {
          var warns = captionWarnings(cap, v.maxChars, v.maxCps);
          var cls = "dc-caps-row";
          if (v.selected.indexOf(cap.id) >= 0) cls += " on";
          if (warns.indexOf(TEXT.warnFast) >= 0) cls += " bad";
          else if (warns.length) cls += " warn";
          var row = el(doc, "div", { className: cls, "data-id": cap.id });
          row.style.top = (index * ROW) + "px";
          row.appendChild(el(doc, "div", { className: "dc-caps-tc", text: timecode(cap.start, v.fps) + "  " + timecode(cap.end, v.fps) }));
          row.appendChild(el(doc, "div", { className: "dc-caps-speaker", text: cap.speaker }));
          if (v.editingId === cap.id) {
            var ta = el(doc, "textarea", { value: cap.text });
            ta.value = cap.text;
            ta.addEventListener("keydown", function (ev) {
              if (ev.key === "Enter" && !ev.shiftKey) {
                commit("editText", { id: cap.id, text: ta.value }, patchCaption(state, cap.id, { text: ta.value, editingId: null }));
                ev.preventDefault();
              } else if (ev.key === "Escape") {
                commit("cancelEdit", { id: cap.id }, Object.assign(clone(state), { editingId: null }));
                ev.preventDefault();
              }
              editCursor = ta.selectionStart || 0;
            });
            ta.addEventListener("keyup", function () { editCursor = ta.selectionStart || 0; });
            ta.addEventListener("click", function () { editCursor = ta.selectionStart || 0; });
            row.appendChild(ta);
          } else {
            row.appendChild(el(doc, "div", { className: "dc-caps-text", text: cap.text.replace(/\n/g, " / ") }));
          }
          row.addEventListener("mousedown", function (ev) {
            api.command("select", { id: cap.id, ctrl: !!ev.ctrlKey, shift: !!ev.shiftKey });
          });
          row.addEventListener("dblclick", function () {
            api.command("beginEdit", { id: cap.id });
          });
          list.appendChild(row);
        })(v.captions[i], i);
      }
      list.scrollTop = scrollTop;
    }

    function patchCaption(src, id, patch) {
      var next = clone(src);
      next.captions = next.captions.map(function (c) {
        if (c.id !== id) return c;
        return Object.assign({}, c, patch);
      });
      if (patch.editingId !== undefined) next.editingId = patch.editingId;
      return next;
    }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      var keepScroll = 0;
      var oldList = rootEl.querySelector(".dc-caps-list");
      if (oldList) keepScroll = oldList.scrollTop || 0;
      if (pendingScroll != null) { keepScroll = pendingScroll; pendingScroll = null; }
      lastWindow = "";
      clear(rootEl);

      var search = el(doc, "input", { type: "text", id: "cap-search", value: state.search });
      search.setAttribute("placeholder", TEXT.search);
      var repl = el(doc, "input", { type: "text", id: "cap-replace", value: state.replace });
      repl.setAttribute("placeholder", TEXT.replace);
      search.addEventListener("change", function () { api.command("setSearch", { search: search.value }); });
      repl.addEventListener("change", function () { api.command("setReplace", { replace: repl.value }); });

      var tools = el(doc, "div", { className: "dc-caps-tools" }, [
        search, repl,
        btn(TEXT.findPrev, function () { api.command("findPrev"); }),
        btn(TEXT.findNext, function () { api.command("findNext"); }),
        btn(TEXT.replaceOne, function () { api.command("replace", { all: false }); }),
        btn(TEXT.replaceAll, function () { api.command("replace", { all: true }); }),
        btn(TEXT.split, function () { api.command("split", { cursor: editCursor }); }),
        btn(TEXT.merge, function () { api.command("merge"); }),
        btn(TEXT.breakLines, function () { api.command("breakLines"); }),
        btn(TEXT.nudgeLeft, function () { api.command("nudge", { frames: -1 }); }),
        btn(TEXT.nudgeRight, function () { api.command("nudge", { frames: 1 }); }),
        btn(TEXT.deleteCap, function () { api.command("delete"); })
      ]);

      var list = el(doc, "div", { className: "dc-caps-list" });
      list.addEventListener("scroll", function () {
        drawList(view());
      });

      var styles = el(doc, "div", { className: "dc-caps-styles" }, [
        el(doc, "h2", { text: TEXT.styles }),
        styleRow(TEXT.font, textField(v.style.font, function (val) { api.command("setStyle", { font: val }); })),
        styleRow(TEXT.size, numField(v.style.size, function (n) { api.command("setStyle", { size: n }); })),
        styleRow(TEXT.colour, textField(v.style.color, function (val) { api.command("setStyle", { color: val }); })),
        styleRow(TEXT.outline, numField(v.style.outline, function (n) { api.command("setStyle", { outline: n }); })),
        styleRow(TEXT.shadow, numField(v.style.shadow, function (n) { api.command("setStyle", { shadow: n }); })),
        styleRow(TEXT.box, checkField(v.style.box, function (on) { api.command("setStyle", { box: on }); })),
        styleRow(TEXT.speaker, textField(selectedSpeaker(v), function (val) { api.command("setSpeaker", { speaker: val }); })),
        styleRow(TEXT.maxChars, numField(v.maxChars, function (n) { api.command("setLimits", { maxChars: n }); })),
        styleRow(TEXT.maxCps, numField(v.maxCps, function (n) { api.command("setLimits", { maxCps: n }); })),
        styleRow(TEXT.highlight, checkField(v.style.highlightSpoken, function (on) { api.command("setStyle", { highlightSpoken: on }); })),
        styleRow(TEXT.animation, animField(v.style.wordAnimation)),
        el(doc, "div", { className: "dc-caps-rowline" }, [el(doc, "label", { text: TEXT.position }), posGrid(v.style.position)])
      ]);

      var warns = allWarnings(v);
      var warnBox = el(doc, "div", { className: "dc-caps-warns" });
      warns.slice(0, 40).forEach(function (w) {
        warnBox.appendChild(el(doc, "div", { text: w.id + ": " + w.text }));
      });
      if (warns.length > 40) warnBox.appendChild(el(doc, "div", { text: (warns.length - 40) + " " + TEXT.moreWarn }));

      rootEl.appendChild(el(doc, "div", { className: "dc-caps-head" }, [
        el(doc, "strong", { text: TEXT.title }),
        el(doc, "span", { text: String(v.captions.length) })
      ]));
      rootEl.appendChild(tools);
      rootEl.appendChild(el(doc, "div", { className: "dc-caps-body" }, [list, styles]));
      rootEl.appendChild(warnBox);
      list.scrollTop = keepScroll;
      drawList(v);
    }

    function btn(label, fn) {
      var b = el(doc, "button", { text: label, title: label });
      b.addEventListener("click", fn);
      return b;
    }
    function styleRow(label, control) {
      return el(doc, "div", { className: "dc-caps-rowline" }, [el(doc, "label", { text: label }), control]);
    }
    function textField(value, onCommit) {
      var inp = el(doc, "input", { type: "text", value: value });
      inp.addEventListener("change", function () { onCommit(inp.value); });
      return inp;
    }
    function numField(value, onCommit) {
      var inp = el(doc, "input", { type: "number", value: String(value) });
      inp.addEventListener("change", function () { onCommit(Number(inp.value)); });
      return inp;
    }
    function checkField(on, onCommit) {
      var inp = el(doc, "input", { type: "checkbox" });
      inp.checked = !!on;
      if (on) inp.setAttribute("checked", "");
      inp.addEventListener("change", function () { onCommit(!!inp.checked); });
      return inp;
    }
    function animField(value) {
      var sel = el(doc, "select");
      [["none", TEXT.none], ["fade", TEXT.fade], ["pop", TEXT.pop], ["karaoke", TEXT.karaoke]].forEach(function (it) {
        var opt = el(doc, "option", { value: it[0], text: it[1] });
        if (it[0] === value) opt.selected = true;
        sel.appendChild(opt);
      });
      sel.value = value;
      sel.addEventListener("change", function () { api.command("setStyle", { wordAnimation: sel.value }); });
      return sel;
    }
    function posGrid(pos) {
      var g = el(doc, "div", { className: "dc-caps-grid" });
      for (var i = 1; i <= 9; i++) {
        (function (n) {
          var b = el(doc, "button", { className: n === pos ? "on" : "", text: String(n), title: TEXT.position + " " + n });
          b.addEventListener("click", function () { api.command("setStyle", { position: n }); });
          g.appendChild(b);
        })(i);
      }
      return g;
    }
    function selectedSpeaker(v) {
      var caps = selectedCaps(v);
      if (!caps.length) return "";
      var sp = caps[0].speaker;
      for (var i = 1; i < caps.length; i++) if (caps[i].speaker !== sp) return "";
      return sp;
    }

    function onKey(ev) {
      var tag = ev.target && ev.target.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
        if ((ev.ctrlKey || ev.metaKey) && (ev.key === "f" || ev.key === "F")) {
          var s = rootEl.querySelector("#cap-search");
          if (s && s.focus) s.focus();
          ev.preventDefault();
        }
        return;
      }
      var v = view();
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        api.command("moveSelection", { dir: ev.key === "ArrowDown" ? 1 : -1, shift: !!ev.shiftKey });
        ev.preventDefault();
      } else if (ev.key === "Delete" || ev.key === "Backspace") {
        api.command("delete");
        ev.preventDefault();
      } else if (ev.key === "Enter" && v.selected[0]) {
        api.command("beginEdit", { id: v.selected[0] });
        ev.preventDefault();
      } else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "h" || ev.key === "H")) {
        api.command("replace", { all: false });
        ev.preventDefault();
      } else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "f" || ev.key === "F")) {
        var box = rootEl.querySelector("#cap-search");
        if (box && box.focus) box.focus();
        ev.preventDefault();
      } else if (ev.key === "F3") {
        api.command(ev.shiftKey ? "findPrev" : "findNext");
        ev.preventDefault();
      } else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "a" || ev.key === "A")) {
        api.command("selectAll");
        ev.preventDefault();
      } else if (ev.key === "Escape") {
        if (v.editingId) api.command("cancelEdit");
        else api.command("select", { id: null });
        ev.preventDefault();
      } else if (ev.altKey && ev.key === "ArrowLeft") {
        api.command("nudge", { frames: -1 });
        ev.preventDefault();
      } else if (ev.altKey && ev.key === "ArrowRight") {
        api.command("nudge", { frames: 1 });
        ev.preventDefault();
      }
    }

    rootEl.addEventListener("keydown", onKey);

    var api = {
      set: function (next) {
        state = mergeState(defaultState(), next || {});
        cachedKey = null;
        drawAll();
        return api;
      },
      get: function () { return clone(state); },
      on: function (name, fn) {
        if (!listeners[name]) listeners[name] = [];
        listeners[name].push(fn);
        return api;
      },
      command: function (name, args) {
        args = args || {};
        var next = clone(state);
        var v = view();
        if (name === "select") {
          if (!args.id) next.selected = [];
          else if (args.shift && lastAnchor) {
            var ids = v.captions.map(function (c) { return c.id; });
            var a = ids.indexOf(lastAnchor);
            var b = ids.indexOf(args.id);
            if (a < 0) a = b;
            var lo = Math.min(a, b), hi = Math.max(a, b);
            next.selected = ids.slice(lo, hi + 1);
          } else if (args.ctrl) {
            var ix = next.selected.indexOf(args.id);
            if (ix >= 0) next.selected.splice(ix, 1);
            else next.selected.push(args.id);
            lastAnchor = args.id;
          } else {
            next.selected = [args.id];
            lastAnchor = args.id;
          }
          commit("select", args, next);
        } else if (name === "selectAll") {
          next.selected = v.captions.map(function (c) { return c.id; });
          commit("selectAll", args, next);
        } else if (name === "moveSelection") {
          if (!v.captions.length) return api;
          var cur = v.selected.length ? v.captions.map(function (c) { return c.id; }).indexOf(v.selected[v.selected.length - 1]) : 0;
          var ni = clamp(cur + (args.dir || 1), 0, v.captions.length - 1);
          if (args.shift && lastAnchor) {
            api.command("select", { id: v.captions[ni].id, shift: true });
          } else {
            api.command("select", { id: v.captions[ni].id });
          }
        } else if (name === "beginEdit") {
          next.editingId = args.id;
          next.selected = [args.id];
          commit("beginEdit", args, next);
        } else if (name === "cancelEdit") {
          next.editingId = null;
          commit("cancelEdit", args, next);
        } else if (name === "editText") {
          commit("editText", args, patchCaption(next, args.id, { text: String(args.text == null ? "" : args.text), editingId: null }));
        } else if (name === "split") {
          var cap = null;
          v.captions.forEach(function (c) { if (c.id === (args.id || v.selected[0] || v.editingId)) cap = c; });
          if (!cap) return api;
          var parts = splitCaption(cap, args.cursor == null ? editCursor : args.cursor, v.fps);
          if (!parts) return api;
          var used = {};
          v.captions.forEach(function (c) { used[c.id] = true; });
          if (used[parts[1].id]) parts[1].id = parts[1].id + "-" + v.captions.length;
          next.captions = [];
          v.captions.forEach(function (c) {
            if (c.id === cap.id) { next.captions.push(parts[0]); next.captions.push(parts[1]); }
            else next.captions.push(c);
          });
          next.selected = [parts[1].id];
          next.editingId = null;
          commit("split", args, next);
        } else if (name === "merge") {
          var merged = mergeCaptions(v.captions, v.selected);
          if (!merged) return api;
          var first = true;
          next.captions = [];
          v.captions.forEach(function (c) {
            if (v.selected.indexOf(c.id) < 0) next.captions.push(c);
            else if (first) { next.captions.push(merged); first = false; }
          });
          next.selected = [merged.id];
          commit("merge", args, next);
        } else if (name === "breakLines") {
          var ids = v.selected.length ? v.selected : v.captions.map(function (c) { return c.id; });
          next.captions = v.captions.map(function (c) {
            if (ids.indexOf(c.id) < 0) return c;
            return Object.assign({}, c, { text: breakLines(c.text, v.maxChars) });
          });
          commit("breakLines", args, next);
        } else if (name === "replace") {
          var q = args.search != null ? String(args.search) : v.search;
          var r = args.replace != null ? String(args.replace) : v.replace;
          var all = !!args.all;
          var changed = 0;
          var targetId = null;
          if (!all) {
            var pool = v.selected.length ? v.captions.filter(function (c) { return v.selected.indexOf(c.id) >= 0; }) : v.captions;
            var best = null;
            var bestDist = Infinity;
            pool.forEach(function (c) {
              if (String(c.text).toLowerCase().indexOf(String(q).toLowerCase()) < 0) return;
              var dist = 0;
              if (v.playhead < c.start) dist = c.start - v.playhead;
              else if (v.playhead > c.end) dist = v.playhead - c.end;
              if (dist < bestDist) { bestDist = dist; best = c; }
            });
            if (best) targetId = best.id;
          }
          next.captions = v.captions.map(function (c) {
            if (!all && targetId && c.id !== targetId) return c;
            if (!all && !targetId) return c;
            if (!all && changed) return c;
            var res = replaceInText(c.text, q, r, all);
            if (res.count) {
              changed += res.count;
              return Object.assign({}, c, { text: res.text });
            }
            return c;
          });
          next.search = q;
          next.replace = r;
          commit("replace", args, next);
        } else if (name === "setSearch") {
          next.search = String(args.search == null ? "" : args.search);
          var hit = findHit(v.captions, next.search, v.selected[0], 1, true);
          if (hit) {
            next.selected = [hit.id];
            next.scrollTop = hit.index * ROW;
            pendingScroll = next.scrollTop;
          }
          commit("setSearch", args, next);
        } else if (name === "findNext" || name === "findPrev") {
          var dir = name === "findNext" ? 1 : -1;
          var found = findHit(v.captions, v.search, v.selected[0], dir, false);
          if (!found) return api;
          next.selected = [found.id];
          next.scrollTop = found.index * ROW;
          pendingScroll = next.scrollTop;
          commit(name, args, next);
        } else if (name === "setReplace") {
          next.replace = String(args.replace == null ? "" : args.replace);
          commit("setReplace", args, next);
        } else if (name === "setSpeaker") {
          var sp = String(args.speaker == null ? "" : args.speaker);
          next.captions = v.captions.map(function (c) {
            if (v.selected.indexOf(c.id) < 0) return c;
            return Object.assign({}, c, { speaker: sp });
          });
          commit("setSpeaker", args, next);
        } else if (name === "nudge") {
          var dt = (num(args.frames, 0) / v.fps) * (args.seconds != null ? 0 : 1);
          if (args.seconds != null) dt = num(args.seconds, 0);
          next.captions = v.captions.map(function (c) {
            if (v.selected.indexOf(c.id) < 0) return c;
            var start = c.start + dt;
            var end = c.end + dt;
            if (start < 0) { end -= start; start = 0; }
            if (v.duration > 0 && end > v.duration) { start -= (end - v.duration); end = v.duration; }
            if (start < 0) start = 0;
            return Object.assign({}, c, { start: start, end: end });
          });
          commit("nudge", args, next);
        } else if (name === "delete") {
          next.captions = v.captions.filter(function (c) { return v.selected.indexOf(c.id) < 0; });
          next.selected = [];
          next.editingId = null;
          commit("delete", args, next);
        } else if (name === "setStyle") {
          next.style = Object.assign({}, v.style, args);
          commit("setStyle", args, next);
        } else if (name === "setLimits") {
          if (args.maxChars != null) next.maxChars = args.maxChars;
          if (args.maxCps != null) next.maxCps = args.maxCps;
          commit("setLimits", args, next);
        } else if (name === "setTimes") {
          next.captions = v.captions.map(function (c) {
            if (c.id !== args.id) return c;
            return Object.assign({}, c, {
              start: args.start != null ? args.start : c.start,
              end: args.end != null ? args.end : c.end
            });
          });
          commit("setTimes", args, next);
        } else if (name === "undo") {
          emit({ type: "undo", args: {}, before: clone(state), after: clone(state) });
        }
        return api;
      },
      commands: function () {
        return [
          { name: "select", label: "Select caption", keys: [], args: { id: "string" } },
          { name: "selectAll", label: "Select all", keys: ["Ctrl+A"], args: {} },
          { name: "beginEdit", label: "Edit text", keys: ["Enter"], args: { id: "string" } },
          { name: "editText", label: "Commit text", keys: ["Enter"], args: { id: "string", text: "string" } },
          { name: "split", label: TEXT.split, keys: [], args: { cursor: "number" } },
          { name: "merge", label: TEXT.merge, keys: [], args: {} },
          { name: "breakLines", label: TEXT.breakLines, keys: [], args: {} },
          { name: "replace", label: TEXT.replaceAll, keys: ["Ctrl+H"], args: { all: "boolean" } },
          { name: "findNext", label: TEXT.findNext, keys: ["F3"], args: {} },
          { name: "findPrev", label: TEXT.findPrev, keys: ["Shift+F3"], args: {} },
          { name: "setSearch", label: TEXT.search, keys: ["Ctrl+F"], args: { search: "string" } },
          { name: "nudge", label: "Nudge", keys: ["Alt+Left", "Alt+Right"], args: { frames: "number" } },
          { name: "delete", label: TEXT.deleteCap, keys: ["Delete"], args: {} },
          { name: "setStyle", label: TEXT.styles, keys: [], args: {} },
          { name: "setSpeaker", label: TEXT.speaker, keys: [], args: { speaker: "string" } },
          { name: "undo", label: "Undo", keys: ["Ctrl+Z"], args: {} }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        rootEl.removeEventListener("keydown", onKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      warnings: function () { return allWarnings(state); },
      visibleCount: function () {
        var list = rootEl.querySelector(".dc-caps-list");
        if (!list) return 0;
        return list.querySelectorAll(".dc-caps-row").length;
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
  DCUI.captions_panel = wrapShared(captionsPanel);
  DCUI._captions = {
    TEXT: TEXT,
    defaultState: defaultState,
    correctState: correctState,
    captionWarnings: captionWarnings,
    allWarnings: allWarnings,
    breakLines: breakLines,
    splitCaption: splitCaption,
    mergeCaptions: mergeCaptions,
    replaceInText: replaceInText,
    timecode: timecode
  };

  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
