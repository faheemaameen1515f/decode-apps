(function (root) {
  "use strict";

  var TEXT = {
    character: "Character",
    paragraph: "Paragraph",
    align: "Align",
    glyphs: "Glyphs",
    font: "Font",
    searchFonts: "Search fonts",
    size: "Size",
    leading: "Leading",
    tracking: "Tracking",
    kerning: "Kerning",
    baseline: "Baseline",
    fill: "Fill",
    stroke: "Stroke",
    strokeWidth: "Stroke Width",
    fauxBold: "Faux Bold",
    fauxItalic: "Faux Italic",
    allCaps: "All Caps",
    smallCaps: "Small Caps",
    auto: "Auto",
    alignLeft: "Left",
    alignCenter: "Center",
    alignRight: "Right",
    justify: "Justify",
    indentLeft: "Indent Left",
    indentRight: "Indent Right",
    firstLine: "First Line",
    spaceBefore: "Space Before",
    spaceAfter: "Space After",
    relative: "Align To",
    selection: "Selection",
    composition: "Composition",
    distH: "Distribute Horizontally",
    distV: "Distribute Vertically",
    spacing: "Spacing",
    searchGlyphs: "Search glyphs",
    mixed: "—",
    preview: "Preview",
    favourite: "Favourite",
    emptyFonts: "No fonts match.",
    emptySel: "No text layer is selected."
  };

  var FONT_ROW = 24;
  var GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,;:!?@#$%&*+-=/\\'\"()[]{}<>¡¿€£¥©®™°•–—…“”‘’ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÑÒÓÔÕÖØÙÚÛÜÝàáâãäåæçèéêëìíîïñòóôõöøùúûüýÿĀāČčŠšŽžΑΒΓΔΘΛΞΠΣΦΨΩαβγδλπσω←↑→↓↔★☆✓✕";

  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function isNum(n) { return typeof n === "number" && isFinite(n); }
  function num(n, fb) { return isNum(n) ? n : fb; }
  function clamp(n, a, b) { return n < a ? a : (n > b ? b : n); }
  function cleanColor(c, fb) {
    var s = String(c == null ? "" : c);
    return /^#[0-9a-fA-F]{6}$/.test(s) ? s.toLowerCase() : fb;
  }

  function defaultChar() {
    return {
      font: "Segoe UI", size: 48, leading: 58, leadingAuto: true, tracking: 0, kerning: 0,
      baseline: 0, fill: "#ffffff", stroke: "#000000", strokeWidth: 0,
      fauxBold: false, fauxItalic: false, allCaps: false, smallCaps: false
    };
  }

  function defaultPara() {
    return { align: "left", indentLeft: 0, indentRight: 0, firstLine: 0, spaceBefore: 0, spaceAfter: 0 };
  }

  function defaultState() {
    return {
      tab: "character",
      layers: [],
      fonts: [],
      fontQuery: "",
      glyphQuery: "",
      recentGlyphs: [],
      paragraph: defaultPara(),
      alignRelative: "selection",
      spacing: 0,
      composition: { width: 1920, height: 1080 }
    };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    Object.keys(incoming).forEach(function (k) {
      if (k === "paragraph") s.paragraph = Object.assign({}, s.paragraph, incoming.paragraph || {});
      else if (k === "composition") s.composition = Object.assign({}, s.composition, incoming.composition || {});
      else if (k === "layers" && Array.isArray(incoming.layers)) s.layers = clone(incoming.layers);
      else if (k === "fonts" && Array.isArray(incoming.fonts)) s.fonts = clone(incoming.fonts);
      else if (k === "recentGlyphs" && Array.isArray(incoming.recentGlyphs)) s.recentGlyphs = incoming.recentGlyphs.slice();
      else s[k] = incoming[k];
    });
    return s;
  }

  function cleanLayer(L, i) {
    var c = Object.assign(defaultChar(), L || {});
    c.id = String(c.id == null ? "L" + (i + 1) : c.id);
    c.selected = !!c.selected;
    c.x = num(c.x, 0); c.y = num(c.y, 0);
    c.w = Math.max(1, num(c.w, 100)); c.h = Math.max(1, num(c.h, 40));
    c.size = clamp(num(c.size, 48), 1, 2000);
    c.leading = clamp(num(c.leading, c.size * 1.2), 1, 4000);
    c.leadingAuto = !!c.leadingAuto;
    c.tracking = clamp(num(c.tracking, 0), -1000, 1000);
    c.kerning = clamp(num(c.kerning, 0), -1000, 1000);
    c.baseline = clamp(num(c.baseline, 0), -1000, 1000);
    c.fill = cleanColor(c.fill, "#ffffff");
    c.stroke = cleanColor(c.stroke, "#000000");
    c.strokeWidth = clamp(num(c.strokeWidth, 0), 0, 200);
    c.font = String(c.font || "Segoe UI");
    c.fauxBold = !!c.fauxBold; c.fauxItalic = !!c.fauxItalic;
    c.allCaps = !!c.allCaps; c.smallCaps = !!c.smallCaps;
    c.text = String(c.text == null ? "Text" : c.text);
    return c;
  }

  function correctState(input) {
    var s = mergeState(defaultState(), input);
    if (s.tab !== "character" && s.tab !== "paragraph" && s.tab !== "align" && s.tab !== "glyphs") s.tab = "character";
    s.layers = (s.layers || []).map(cleanLayer);
    s.fonts = (s.fonts || []).map(function (f, i) {
      if (typeof f === "string") return { family: f, favourite: false };
      return { family: String(f.family || ("Font " + (i + 1))), favourite: !!f.favourite };
    });
    var p = Object.assign(defaultPara(), s.paragraph);
    if (["left", "center", "right", "justify"].indexOf(p.align) < 0) p.align = "left";
    p.indentLeft = num(p.indentLeft, 0);
    p.indentRight = num(p.indentRight, 0);
    p.firstLine = num(p.firstLine, 0);
    p.spaceBefore = Math.max(0, num(p.spaceBefore, 0));
    p.spaceAfter = Math.max(0, num(p.spaceAfter, 0));
    s.paragraph = p;
    s.alignRelative = s.alignRelative === "composition" ? "composition" : "selection";
    s.spacing = num(s.spacing, 0);
    s.composition.width = Math.max(1, num(s.composition.width, 1920));
    s.composition.height = Math.max(1, num(s.composition.height, 1080));
    s.fontQuery = String(s.fontQuery || "");
    s.glyphQuery = String(s.glyphQuery || "");
    s.recentGlyphs = (s.recentGlyphs || []).filter(function (g, i, a) { return g && a.indexOf(g) === i; }).slice(0, 24);
    return s;
  }

  function selectedLayers(s) {
    return s.layers.filter(function (L) { return L.selected; });
  }

  function mixedValue(layers, key) {
    if (!layers.length) return { mixed: false, value: null, empty: true };
    var v = layers[0][key];
    for (var i = 1; i < layers.length; i++) {
      if (layers[i][key] !== v) return { mixed: true, value: null, empty: false };
    }
    return { mixed: false, value: v, empty: false };
  }

  function filterFonts(fonts, query) {
    var q = String(query || "").toLowerCase();
    var list = fonts.filter(function (f) { return !q || f.family.toLowerCase().indexOf(q) >= 0; });
    list.sort(function (a, b) {
      if (!!b.favourite - !!a.favourite) return !!b.favourite - !!a.favourite;
      return a.family.localeCompare(b.family);
    });
    return list;
  }

  function filterGlyphs(query) {
    var q = String(query || "");
    var out = [];
    for (var i = 0; i < GLYPHS.length; i++) {
      var g = GLYPHS.charAt(i);
      if (!q || g === q || g.toLowerCase() === q.toLowerCase()) out.push(g);
    }
    return out;
  }

  function boundsOf(layers) {
    var x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    layers.forEach(function (L) {
      if (L.x < x1) x1 = L.x;
      if (L.y < y1) y1 = L.y;
      if (L.x + L.w > x2) x2 = L.x + L.w;
      if (L.y + L.h > y2) y2 = L.y + L.h;
    });
    return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
  }

  function alignLayers(state, edge) {
    var s = correctState(state);
    var sel = selectedLayers(s);
    if (!sel.length) return s.layers;
    var box = s.alignRelative === "composition"
      ? { x: 0, y: 0, w: s.composition.width, h: s.composition.height }
      : boundsOf(sel);
    return s.layers.map(function (L) {
      if (!L.selected) return L;
      var n = clone(L);
      if (edge === "left") n.x = box.x;
      if (edge === "center") n.x = box.x + (box.w - L.w) / 2;
      if (edge === "right") n.x = box.x + box.w - L.w;
      if (edge === "top") n.y = box.y;
      if (edge === "middle") n.y = box.y + (box.h - L.h) / 2;
      if (edge === "bottom") n.y = box.y + box.h - L.h;
      return n;
    });
  }

  function distributeLayers(state, axis, spacing) {
    var s = correctState(state);
    var sel = selectedLayers(s).slice();
    if (sel.length < 3 && spacing == null) return s.layers;
    if (sel.length < 2) return s.layers;
    var horiz = axis !== "v";
    sel.sort(function (a, b) { return horiz ? a.x - b.x : a.y - b.y; });
    var first = sel[0];
    var last = sel[sel.length - 1];
    var positions = {};
    if (spacing != null && isNum(spacing)) {
      var cursor = horiz ? first.x : first.y;
      sel.forEach(function (L) {
        positions[L.id] = cursor;
        cursor += (horiz ? L.w : L.h) + spacing;
      });
    } else {
      var start = horiz ? first.x : first.y;
      var end = horiz ? last.x + last.w : last.y + last.h;
      var total = 0;
      sel.forEach(function (L) { total += horiz ? L.w : L.h; });
      var gap = (end - start - total) / (sel.length - 1);
      var cur = start;
      sel.forEach(function (L) {
        positions[L.id] = cur;
        cur += (horiz ? L.w : L.h) + gap;
      });
    }
    return s.layers.map(function (L) {
      if (positions[L.id] == null) return L;
      var n = clone(L);
      if (horiz) n.x = positions[L.id];
      else n.y = positions[L.id];
      return n;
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

  function textPanels(host) {
    if (!host) throw new Error("text_panels needs a host element");
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [] };
    var destroyed = false;
    var drag = null;
    var previewLayers = null;
    var lastFontWindow = "";
    var cachedView = null;
    var cachedKey = null;
    var cachedFonts = null;
    var cachedFontQuery = null;
    var rootEl = el(doc, "div", { className: "dc-text", tabindex: "0", role: "application" });
    host.appendChild(rootEl);

    function emit(p) { (listeners.change || []).forEach(function (fn) { fn(p); }); }
    function commit(type, args, next) {
      emit({ type: type, args: args || {}, before: clone(state), after: correctState(next) });
    }
    function view() {
      if (cachedView && cachedKey === state) return cachedView;
      cachedView = correctState(state);
      cachedKey = state;
      return cachedView;
    }

    function onMove(ev) {
      if (!drag) return;
      var dx = ev.clientX - drag.x;
      var nextVal = drag.start + dx * drag.step;
      drag.value = nextVal;
      var label = rootEl.querySelector("[data-scrub='" + drag.key + "']");
      if (label) label.textContent = formatNum(nextVal);
    }
    function onUp() {
      if (!drag) return;
      var key = drag.key, value = drag.value;
      drag = null;
      unbindDoc();
      api.command("setChar", { key: key, value: value });
    }
    function onKeyDoc(ev) {
      if (ev.key === "Escape" && drag) {
        drag = null;
        unbindDoc();
        drawAll();
        ev.preventDefault();
      }
    }
    var docBound = false;
    function bindDoc() {
      if (docBound) return;
      docBound = true;
      doc.addEventListener("mousemove", onMove);
      doc.addEventListener("mouseup", onUp);
      doc.addEventListener("keydown", onKeyDoc);
    }
    function unbindDoc() {
      if (!docBound) return;
      docBound = false;
      doc.removeEventListener("mousemove", onMove);
      doc.removeEventListener("mouseup", onUp);
      doc.removeEventListener("keydown", onKeyDoc);
    }

    function formatNum(n) {
      if (!isNum(n)) return TEXT.mixed;
      return String(Math.round(n * 100) / 100);
    }

    function scrubRow(label, key, mixed) {
      var shown = mixed.mixed || mixed.empty ? TEXT.mixed : formatNum(mixed.value);
      var val = el(doc, "span", { className: "dc-scrub" + (mixed.mixed || mixed.empty ? " dc-mixed" : ""), text: shown, title: label });
      val.setAttribute("data-scrub", key);
      val.addEventListener("mousedown", function (ev) {
        var start = mixed.mixed || mixed.empty ? 0 : num(mixed.value, 0);
        var step = key === "size" || key === "leading" ? 1 : 0.5;
        drag = { key: key, x: ev.clientX, start: start, step: step, value: start };
        bindDoc();
        ev.preventDefault();
      });
      var inp = el(doc, "input", { type: "number", value: mixed.mixed || mixed.empty ? "" : String(mixed.value) });
      inp.addEventListener("change", function () { api.command("setChar", { key: key, value: Number(inp.value) }); });
      return el(doc, "div", { className: "dc-text-row" }, [el(doc, "label", { text: label }), val, inp]);
    }

    function drawFonts(v) {
      var box = rootEl.querySelector(".dc-fonts");
      if (!box) return;
      var scrollTop = box.scrollTop || 0;
      var viewH = box.clientHeight || 180;
      var fonts;
      if (cachedFonts && cachedFontQuery === v.fontQuery && cachedKey === state) fonts = cachedFonts;
      else {
        fonts = filterFonts(v.fonts, v.fontQuery);
        cachedFonts = fonts;
        cachedFontQuery = v.fontQuery;
      }
      var start0 = Math.max(0, Math.floor(scrollTop / FONT_ROW) - 3);
      var end0 = Math.min(fonts.length, Math.ceil((scrollTop + viewH) / FONT_ROW) + 3);
      var win = start0 + ":" + end0 + ":" + fonts.length + ":" + v.fontQuery;
      if (win === lastFontWindow && box.querySelector(".dc-font-row")) return;
      lastFontWindow = win;
      clear(box);
      var spacer = el(doc, "div", { className: "dc-font-spacer" });
      spacer.style.height = (fonts.length * FONT_ROW) + "px";
      box.appendChild(spacer);
      if (!fonts.length) {
        box.appendChild(el(doc, "div", { className: "dc-font-row", text: TEXT.emptyFonts }));
        return;
      }
      var start = Math.max(0, Math.floor(scrollTop / FONT_ROW) - 3);
      var end = Math.min(fonts.length, Math.ceil((scrollTop + viewH) / FONT_ROW) + 3);
      var current = mixedValue(selectedLayers(v), "font");
      for (var i = start; i < end; i++) {
        (function (f, index) {
          var row = el(doc, "div", { className: "dc-font-row" + (!current.mixed && current.value === f.family ? " on" : "") });
          row.style.top = (index * FONT_ROW) + "px";
          var star = el(doc, "button", { text: f.favourite ? "★" : "☆", title: TEXT.favourite });
          star.addEventListener("click", function (ev) {
            ev.stopPropagation();
            api.command("toggleFontFav", { family: f.family });
          });
          row.appendChild(star);
          row.appendChild(el(doc, "span", { text: f.family }));
          row.addEventListener("click", function () { api.command("setChar", { key: "font", value: f.family }); });
          box.appendChild(row);
        })(fonts[i], i);
      }
      box.scrollTop = scrollTop;
    }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      var sel = selectedLayers(v);
      lastFontWindow = "";
      clear(rootEl);
      var tabs = el(doc, "div", { className: "dc-text-tabs" });
      ["character", "paragraph", "align", "glyphs"].forEach(function (id) {
        var b = el(doc, "button", { className: v.tab === id ? "on" : "", text: TEXT[id], title: TEXT[id] });
        b.addEventListener("click", function () { api.command("setTab", { tab: id }); });
        tabs.appendChild(b);
      });
      var panel = el(doc, "div", { className: "dc-text-panel" });
      if (v.tab === "character") {
        var search = el(doc, "input", { type: "text", value: state.fontQuery });
        search.setAttribute("placeholder", TEXT.searchFonts);
        search.addEventListener("change", function () { api.command("setFontQuery", { query: search.value }); });
        var fontMixed = mixedValue(sel, "font");
        var preview = el(doc, "div", { className: "dc-preview", text: (fontMixed.mixed ? TEXT.mixed : (fontMixed.value || TEXT.preview)) + "  Aa Bb 123" });
        if (!fontMixed.mixed && fontMixed.value) preview.style.fontFamily = fontMixed.value + ", Segoe UI, sans-serif";
        var fonts = el(doc, "div", { className: "dc-fonts" });
        fonts.addEventListener("scroll", function () { drawFonts(view()); });
        panel.appendChild(search);
        panel.appendChild(preview);
        panel.appendChild(fonts);
        if (!sel.length) panel.appendChild(el(doc, "div", { className: "dc-mixed", text: TEXT.emptySel }));
        panel.appendChild(scrubRow(TEXT.size, "size", mixedValue(sel, "size")));
        panel.appendChild(scrubRow(TEXT.leading, "leading", mixedValue(sel, "leading")));
        panel.appendChild(scrubRow(TEXT.tracking, "tracking", mixedValue(sel, "tracking")));
        panel.appendChild(scrubRow(TEXT.kerning, "kerning", mixedValue(sel, "kerning")));
        panel.appendChild(scrubRow(TEXT.baseline, "baseline", mixedValue(sel, "baseline")));
        panel.appendChild(scrubRow(TEXT.strokeWidth, "strokeWidth", mixedValue(sel, "strokeWidth")));
        panel.appendChild(colorRow(TEXT.fill, "fill", mixedValue(sel, "fill")));
        panel.appendChild(colorRow(TEXT.stroke, "stroke", mixedValue(sel, "stroke")));
        panel.appendChild(flagRow(TEXT.fauxBold, "fauxBold", mixedValue(sel, "fauxBold")));
        panel.appendChild(flagRow(TEXT.fauxItalic, "fauxItalic", mixedValue(sel, "fauxItalic")));
        panel.appendChild(flagRow(TEXT.allCaps, "allCaps", mixedValue(sel, "allCaps")));
        panel.appendChild(flagRow(TEXT.smallCaps, "smallCaps", mixedValue(sel, "smallCaps")));
      } else if (v.tab === "paragraph") {
        var aligns = el(doc, "div", { className: "dc-align-grid" });
        [["left", TEXT.alignLeft], ["center", TEXT.alignCenter], ["right", TEXT.alignRight], ["justify", TEXT.justify]].forEach(function (it) {
          var b = el(doc, "button", { className: v.paragraph.align === it[0] ? "on" : "", text: it[1], title: it[1] });
          b.addEventListener("click", function () { api.command("setParagraph", { align: it[0] }); });
          aligns.appendChild(b);
        });
        panel.appendChild(aligns);
        panel.appendChild(numPara(TEXT.indentLeft, "indentLeft", v.paragraph.indentLeft));
        panel.appendChild(numPara(TEXT.indentRight, "indentRight", v.paragraph.indentRight));
        panel.appendChild(numPara(TEXT.firstLine, "firstLine", v.paragraph.firstLine));
        panel.appendChild(numPara(TEXT.spaceBefore, "spaceBefore", v.paragraph.spaceBefore));
        panel.appendChild(numPara(TEXT.spaceAfter, "spaceAfter", v.paragraph.spaceAfter));
      } else if (v.tab === "align") {
        var rel = el(doc, "select");
        [["selection", TEXT.selection], ["composition", TEXT.composition]].forEach(function (it) {
          var o = el(doc, "option", { value: it[0], text: it[1] });
          if (v.alignRelative === it[0]) o.selected = true;
          rel.appendChild(o);
        });
        rel.value = v.alignRelative;
        rel.addEventListener("change", function () { api.command("setAlignRelative", { alignRelative: rel.value }); });
        panel.appendChild(el(doc, "div", { className: "dc-text-row" }, [el(doc, "label", { text: TEXT.relative }), rel]));
        var grid = el(doc, "div", { className: "dc-align-grid" });
        [["left", TEXT.alignLeft], ["center", TEXT.alignCenter], ["right", TEXT.alignRight], ["top", "Top"], ["middle", "Middle"], ["bottom", "Bottom"]].forEach(function (it) {
          var b = el(doc, "button", { text: it[1], title: it[1] });
          b.addEventListener("click", function () { api.command("align", { edge: it[0] }); });
          grid.appendChild(b);
        });
        panel.appendChild(grid);
        var sp = el(doc, "input", { type: "number", value: String(v.spacing) });
        sp.addEventListener("change", function () { api.command("setSpacing", { spacing: Number(sp.value) }); });
        panel.appendChild(el(doc, "div", { className: "dc-text-row" }, [el(doc, "label", { text: TEXT.spacing }), sp]));
        var dh = el(doc, "button", { text: TEXT.distH, title: TEXT.distH });
        dh.addEventListener("click", function () { api.command("distribute", { axis: "h" }); });
        var dv = el(doc, "button", { text: TEXT.distV, title: TEXT.distV });
        dv.addEventListener("click", function () { api.command("distribute", { axis: "v" }); });
        panel.appendChild(dh);
        panel.appendChild(dv);
      } else {
        var gs = el(doc, "input", { type: "text", value: state.glyphQuery });
        gs.setAttribute("placeholder", TEXT.searchGlyphs);
        gs.addEventListener("change", function () { api.command("setGlyphQuery", { query: gs.value }); });
        panel.appendChild(gs);
        if (v.recentGlyphs.length) {
          var rec = el(doc, "div", { className: "dc-glyph-grid" });
          v.recentGlyphs.forEach(function (g) { rec.appendChild(glyphBtn(g)); });
          panel.appendChild(rec);
        }
        var gridg = el(doc, "div", { className: "dc-glyph-grid" });
        filterGlyphs(v.glyphQuery).forEach(function (g) { gridg.appendChild(glyphBtn(g)); });
        panel.appendChild(gridg);
      }
      rootEl.appendChild(tabs);
      rootEl.appendChild(panel);
      if (v.tab === "character") drawFonts(v);
    }

    function glyphBtn(g) {
      var b = el(doc, "div", { className: "dc-glyph", text: g, title: g });
      b.addEventListener("click", function () { api.command("insertGlyph", { glyph: g }); });
      return b;
    }
    function colorRow(label, key, mixed) {
      var inp = el(doc, "input", { type: "text", value: mixed.mixed || mixed.empty ? "" : String(mixed.value) });
      inp.addEventListener("change", function () { api.command("setChar", { key: key, value: inp.value }); });
      return el(doc, "div", { className: "dc-text-row" }, [el(doc, "label", { text: label }), inp]);
    }
    function flagRow(label, key, mixed) {
      var inp = el(doc, "input", { type: "checkbox" });
      inp.checked = !mixed.mixed && !!mixed.value;
      inp.addEventListener("change", function () { api.command("setChar", { key: key, value: !!inp.checked }); });
      return el(doc, "div", { className: "dc-text-row" }, [el(doc, "label", { text: label }), inp]);
    }
    function numPara(label, key, value) {
      var inp = el(doc, "input", { type: "number", value: String(value) });
      inp.addEventListener("change", function () {
        var patch = {}; patch[key] = Number(inp.value);
        api.command("setParagraph", patch);
      });
      return el(doc, "div", { className: "dc-text-row" }, [el(doc, "label", { text: label }), inp]);
    }

    function onRootKey(ev) {
      var tag = ev.target && ev.target.tagName;
      if (tag === "INPUT" || tag === "SELECT") return;
      if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
        var sel = selectedLayers(view());
        var m = mixedValue(sel, "size");
        if (!m.mixed && !m.empty) {
          var step = ev.shiftKey ? 10 : 1;
          api.command("setChar", { key: "size", value: m.value + (ev.key === "ArrowRight" ? step : -step) });
        }
        ev.preventDefault();
      }
    }
    rootEl.addEventListener("keydown", onRootKey);

    var api = {
      set: function (next) { state = mergeState(defaultState(), next || {}); cachedKey = null; cachedFonts = null; previewLayers = null; drawAll(); return api; },
      get: function () { return clone(state); },
      on: function (name, fn) { if (!listeners[name]) listeners[name] = []; listeners[name].push(fn); return api; },
      command: function (name, args) {
        args = args || {};
        var next = clone(state);
        var v = view();
        if (name === "setTab") { next.tab = args.tab; commit("setTab", args, next); }
        else if (name === "setFontQuery") { next.fontQuery = String(args.query || ""); commit("setFontQuery", args, next); }
        else if (name === "setGlyphQuery") { next.glyphQuery = String(args.query || ""); commit("setGlyphQuery", args, next); }
        else if (name === "toggleFontFav") {
          next.fonts = v.fonts.map(function (f) {
            if (f.family !== args.family) return f;
            return { family: f.family, favourite: !f.favourite };
          });
          commit("toggleFontFav", args, next);
        } else if (name === "setChar") {
          next.layers = v.layers.map(function (L) {
            if (!L.selected) return L;
            var n = clone(L);
            n[args.key] = args.value;
            if (args.key === "size" && n.leadingAuto) n.leading = Math.round(n.size * 1.2 * 100) / 100;
            return n;
          });
          commit("setChar", args, next);
        } else if (name === "setParagraph") {
          next.paragraph = Object.assign({}, v.paragraph, args);
          commit("setParagraph", args, next);
        } else if (name === "setAlignRelative") {
          next.alignRelative = args.alignRelative;
          commit("setAlignRelative", args, next);
        } else if (name === "setSpacing") {
          next.spacing = num(args.spacing, 0);
          commit("setSpacing", args, next);
        } else if (name === "align") {
          next.layers = alignLayers(v, args.edge);
          commit("align", args, next);
        } else if (name === "distribute") {
          var gap = args.spacing != null ? args.spacing : (args.useSpacing ? v.spacing : null);
          if (args.useSpacing) gap = v.spacing;
          next.layers = distributeLayers(v, args.axis, gap);
          commit("distribute", args, next);
        } else if (name === "insertGlyph") {
          var g = String(args.glyph || "");
          next.recentGlyphs = [g].concat(v.recentGlyphs.filter(function (x) { return x !== g; })).slice(0, 24);
          next.layers = v.layers.map(function (L) {
            if (!L.selected) return L;
            return Object.assign({}, L, { text: String(L.text || "") + g });
          });
          commit("insertGlyph", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "setTab", label: "Show panel", keys: [], args: { tab: "string" } },
          { name: "setChar", label: TEXT.character, keys: ["ArrowLeft", "ArrowRight"], args: { key: "string", value: "any" } },
          { name: "setParagraph", label: TEXT.paragraph, keys: [], args: {} },
          { name: "align", label: TEXT.align, keys: [], args: { edge: "string" } },
          { name: "distribute", label: TEXT.distH, keys: [], args: { axis: "string" } },
          { name: "insertGlyph", label: TEXT.glyphs, keys: [], args: { glyph: "string" } },
          { name: "toggleFontFav", label: TEXT.favourite, keys: [], args: { family: "string" } }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        unbindDoc();
        rootEl.removeEventListener("keydown", onRootKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      mixed: function (key) { return mixedValue(selectedLayers(view()), key); },
      visibleFonts: function () {
        var box = rootEl.querySelector(".dc-fonts");
        return box ? box.querySelectorAll(".dc-font-row").length : 0;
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
  DCUI.text_panels = wrapShared(textPanels);
  DCUI._text = {
    TEXT: TEXT,
    correctState: correctState,
    mixedValue: mixedValue,
    filterFonts: filterFonts,
    filterGlyphs: filterGlyphs,
    alignLayers: alignLayers,
    distributeLayers: distributeLayers,
    selectedLayers: selectedLayers
  };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
