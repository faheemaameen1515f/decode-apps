(function (root) {
  "use strict";

  var TEXT = {
    basic: "Basic",
    wheels: "Wheels",
    curves: "Curves",
    hsl: "HSL Secondary",
    looks: "Looks",
    temperature: "Temperature",
    tint: "Tint",
    exposure: "Exposure",
    contrast: "Contrast",
    highlights: "Highlights",
    shadows: "Shadows",
    whites: "Whites",
    blacks: "Blacks",
    saturation: "Saturation",
    midtones: "Midtones",
    luma: "Luma",
    rgb: "RGB",
    r: "Red",
    g: "Green",
    b: "Blue",
    hueHue: "Hue vs Hue",
    hueSat: "Hue vs Sat",
    hueLuma: "Hue vs Luma",
    lumaSat: "Luma vs Sat",
    satSat: "Sat vs Sat",
    eyedropper: "Eyedropper",
    invert: "Invert",
    showMask: "Show mask",
    hue: "Hue",
    sat: "Saturation",
    wipe: "Wipe",
    before: "Before",
    after: "After",
    split: "Split",
    intensity: "Intensity",
    reset: "Reset",
    emptyLooks: "No looks",
    panel: "Color panel"
  };

  var SECTIONS = ["basic", "wheels", "curves", "hsl", "looks"];
  var CURVE_IDS = ["rgb", "r", "g", "b", "hueHue", "hueSat", "hueLuma", "lumaSat", "satSat"];
  var TONE = { rgb: 1, r: 1, g: 1, b: 1 };
  var BASIC_KEYS = [
    ["temperature", -100, 100, 0],
    ["tint", -100, 100, 0],
    ["exposure", -5, 5, 0],
    ["contrast", -100, 100, 0],
    ["highlights", -100, 100, 0],
    ["shadows", -100, 100, 0],
    ["whites", -100, 100, 0],
    ["blacks", -100, 100, 0],
    ["saturation", 0, 200, 100]
  ];
  var WHEEL_NAMES = ["shadows", "midtones", "highlights"];

  function isFiniteNum(v) {
    return typeof v === "number" && isFinite(v);
  }
  function num(v, d) {
    var n = typeof v === "number" ? v : parseFloat(v);
    return isFinite(n) ? n : d;
  }
  function clamp(v, a, b) {
    if (v < a) return a;
    if (v > b) return b;
    return v;
  }
  function clone(o) {
    return JSON.parse(JSON.stringify(o));
  }
  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function defaultCurve(id) {
    if (TONE[id]) return [{ x: 0, y: 0 }, { x: 1, y: 1 }];
    return [{ x: 0, y: 0.5 }, { x: 1, y: 0.5 }];
  }

  function defaultRange(lo, hi, loSoft, hiSoft) {
    return { lo: lo, hi: hi, loSoft: loSoft, hiSoft: hiSoft };
  }

  function defaultState() {
    var curves = { active: "rgb" };
    var i;
    for (i = 0; i < CURVE_IDS.length; i++) curves[CURVE_IDS[i]] = defaultCurve(CURVE_IDS[i]);
    return {
      section: "wheels",
      basic: {
        temperature: 0, tint: 0, exposure: 0, contrast: 0,
        highlights: 0, shadows: 0, whites: 0, blacks: 0, saturation: 100
      },
      wheels: {
        shadows: { x: 0, y: 0, luma: 0 },
        midtones: { x: 0, y: 0, luma: 0 },
        highlights: { x: 0, y: 0, luma: 0 }
      },
      curves: curves,
      hsl: {
        hue: defaultRange(0, 1, 0, 1),
        sat: defaultRange(0, 1, 0, 1),
        luma: defaultRange(0, 1, 0, 1),
        invert: false,
        showMask: false,
        correction: { temperature: 0, tint: 0, exposure: 0, saturation: 100 }
      },
      wipe: { enabled: false, position: 0.5, mode: "wipe" },
      looks: [],
      lookId: null,
      lookIntensity: 1,
      sample: null,
      picture: null
    };
  }

  function cleanPicture(raw) {
    if (!raw || typeof raw !== "object" || !raw.data) return null;
    var sw = raw.width | 0, sh = raw.height | 0;
    if (sw < 1 || sh < 1) return null;
    var bytes = !!raw.bytes;
    var ch = raw.channels === 4 ? 4 : 3;
    var w = Math.min(sw, 160), h = Math.min(sh, 90);
    var data = [];
    var x, y, sx, sy, i, r, g, b, scale = bytes ? 1 / 255 : 1;
    for (y = 0; y < h; y++) {
      sy = Math.min(sh - 1, Math.floor(y * sh / h));
      for (x = 0; x < w; x++) {
        sx = Math.min(sw - 1, Math.floor(x * sw / w));
        i = (sy * sw + sx) * ch;
        r = num(raw.data[i], 0) * scale;
        g = num(raw.data[i + 1], 0) * scale;
        b = num(raw.data[i + 2], 0) * scale;
        data.push(clamp(r, 0, 1), clamp(g, 0, 1), clamp(b, 0, 1));
      }
    }
    return { width: w, height: h, data: data };
  }

  function inHslRange(u, r) {
    if (r.lo > r.hi) return u >= r.loSoft || u <= r.hiSoft;
    return u >= r.loSoft && u <= r.hiSoft;
  }

  function cleanPoints(raw, id) {
    var src = Array.isArray(raw) ? raw : [];
    var out = [];
    var i, p, x, y;
    for (i = 0; i < src.length; i++) {
      p = src[i] || {};
      x = clamp(num(p.x, NaN), 0, 1);
      y = clamp(num(p.y, NaN), 0, 1);
      if (!isFinite(x) || !isFinite(y)) continue;
      out.push({ x: x, y: y });
    }
    out.sort(function (a, b) { return a.x - b.x || a.y - b.y; });
    var uniq = [];
    for (i = 0; i < out.length; i++) {
      if (uniq.length && Math.abs(uniq[uniq.length - 1].x - out[i].x) < 1e-6) {
        uniq[uniq.length - 1] = out[i];
      } else uniq.push(out[i]);
    }
    if (uniq.length === 0) return defaultCurve(id);
    if (TONE[id]) {
      if (uniq[0].x > 0) uniq.unshift({ x: 0, y: uniq[0].y });
      if (uniq[uniq.length - 1].x < 1) uniq.push({ x: 1, y: uniq[uniq.length - 1].y });
      uniq[0].x = 0;
      uniq[uniq.length - 1].x = 1;
    } else {
      if (uniq.length === 1) {
        uniq = [{ x: 0, y: uniq[0].y }, { x: 1, y: uniq[0].y }];
      }
    }
    return uniq;
  }

  function cleanRange(raw, wrap) {
    var r = raw && typeof raw === "object" ? raw : {};
    var lo = clamp(num(r.lo, 0), 0, 1);
    var hi = clamp(num(r.hi, 1), 0, 1);
    var loSoft = clamp(num(r.loSoft, 0), 0, 1);
    var hiSoft = clamp(num(r.hiSoft, 1), 0, 1);
    if (!wrap && lo > hi) { var t = lo; lo = hi; hi = t; }
    if (!wrap) {
      if (loSoft > lo) loSoft = lo;
      if (hiSoft < hi) hiSoft = hi;
    }
    return { lo: lo, hi: hi, loSoft: loSoft, hiSoft: hiSoft };
  }

  function cleanWheel(raw) {
    var w = raw && typeof raw === "object" ? raw : {};
    var x = num(w.x, 0);
    var y = num(w.y, 0);
    var r = Math.sqrt(x * x + y * y);
    if (r > 1) { x /= r; y /= r; }
    return { x: x, y: y, luma: clamp(num(w.luma, 0), -1, 1) };
  }

  function normalize(input) {
    var d = defaultState();
    var s = input && typeof input === "object" ? input : {};
    var i, k, looks, look, basic, wheels, curves, hsl, wipe, corr;
    d.section = SECTIONS.indexOf(s.section) >= 0 ? s.section : d.section;
    basic = s.basic && typeof s.basic === "object" ? s.basic : {};
    for (i = 0; i < BASIC_KEYS.length; i++) {
      k = BASIC_KEYS[i];
      d.basic[k[0]] = clamp(num(basic[k[0]], k[3]), k[1], k[2]);
    }
    wheels = s.wheels && typeof s.wheels === "object" ? s.wheels : {};
    for (i = 0; i < WHEEL_NAMES.length; i++) {
      d.wheels[WHEEL_NAMES[i]] = cleanWheel(wheels[WHEEL_NAMES[i]]);
    }
    curves = s.curves && typeof s.curves === "object" ? s.curves : {};
    d.curves.active = CURVE_IDS.indexOf(curves.active) >= 0 ? curves.active : "rgb";
    for (i = 0; i < CURVE_IDS.length; i++) {
      d.curves[CURVE_IDS[i]] = cleanPoints(curves[CURVE_IDS[i]], CURVE_IDS[i]);
    }
    hsl = s.hsl && typeof s.hsl === "object" ? s.hsl : {};
    d.hsl.hue = cleanRange(hsl.hue, true);
    d.hsl.sat = cleanRange(hsl.sat, false);
    d.hsl.luma = cleanRange(hsl.luma, false);
    d.hsl.invert = !!hsl.invert;
    d.hsl.showMask = !!hsl.showMask;
    corr = hsl.correction && typeof hsl.correction === "object" ? hsl.correction : {};
    d.hsl.correction.temperature = clamp(num(corr.temperature, 0), -100, 100);
    d.hsl.correction.tint = clamp(num(corr.tint, 0), -100, 100);
    d.hsl.correction.exposure = clamp(num(corr.exposure, 0), -5, 5);
    d.hsl.correction.saturation = clamp(num(corr.saturation, 100), 0, 200);
    wipe = s.wipe && typeof s.wipe === "object" ? s.wipe : {};
    d.wipe.enabled = !!wipe.enabled;
    d.wipe.position = clamp(num(wipe.position, 0.5), 0, 1);
    d.wipe.mode = wipe.mode === "before" || wipe.mode === "after" || wipe.mode === "split" || wipe.mode === "wipe" ? wipe.mode : "wipe";
    looks = Array.isArray(s.looks) ? s.looks : [];
    d.looks = [];
    for (i = 0; i < looks.length; i++) {
      look = looks[i] && typeof looks[i] === "object" ? looks[i] : {};
      d.looks.push({
        id: look.id == null ? "look-" + i : String(look.id),
        name: look.name == null ? "Look " + (i + 1) : String(look.name),
        thumb: look.thumb == null ? "" : String(look.thumb)
      });
    }
    d.lookId = s.lookId == null ? null : String(s.lookId);
    d.lookIntensity = clamp(num(s.lookIntensity, 1), 0, 1);
    if (s.sample && typeof s.sample === "object") {
      d.sample = {
        r: clamp(num(s.sample.r, 0), 0, 1),
        g: clamp(num(s.sample.g, 0), 0, 1),
        b: clamp(num(s.sample.b, 0), 0, 1)
      };
    }
    d.picture = cleanPicture(s.picture);
    return d;
  }

  function curveTangents(pts, wrap) {
    var n = pts.length;
    var dx = [];
    var dy = [];
    var m = [];
    var i, h, s, sPrev, sNext;
    if (n < 2) return [0];
    for (i = 0; i < n - 1; i++) {
      h = pts[i + 1].x - pts[i].x;
      dx.push(h);
      dy.push(h === 0 ? 0 : (pts[i + 1].y - pts[i].y) / h);
    }
    m[0] = dy[0];
    m[n - 1] = dy[n - 2];
    for (i = 1; i < n - 1; i++) {
      if (dy[i - 1] * dy[i] <= 0) m[i] = 0;
      else {
        sPrev = dy[i - 1];
        sNext = dy[i];
        m[i] = (sPrev + sNext) / 2;
        if (Math.abs(m[i]) > 3 * Math.abs(sPrev)) m[i] = 3 * sPrev;
        if (Math.abs(m[i]) > 3 * Math.abs(sNext)) m[i] = 3 * sNext;
      }
    }
    if (wrap && n >= 2) {
      s = (pts[0].y - pts[n - 1].y);
      m[0] = m[n - 1] = (dy[0] + dy[n - 2]) / 2;
    }
    return m;
  }

  function evalCurve(pts, x, wrap) {
    var n = pts.length;
    var i, t, t2, t3, h, m, y;
    if (!n) return 0;
    if (n === 1) return pts[0].y;
    x = wrap ? ((x % 1) + 1) % 1 : clamp(x, 0, 1);
    if (!wrap) {
      if (x <= pts[0].x) return pts[0].y;
      if (x >= pts[n - 1].x) return pts[n - 1].y;
    }
    if (wrap && (x < pts[0].x || x > pts[n - 1].x)) {
      var a = pts[n - 1];
      var b = { x: pts[0].x + 1, y: pts[0].y };
      var xx = x < pts[0].x ? x + 1 : x;
      m = curveTangents(pts, wrap);
      h = b.x - a.x;
      if (h <= 1e-12) return a.y;
      t = (xx - a.x) / h;
      t2 = t * t;
      t3 = t2 * t;
      y = (2 * t3 - 3 * t2 + 1) * a.y +
        (t3 - 2 * t2 + t) * h * m[n - 1] +
        (-2 * t3 + 3 * t2) * b.y +
        (t3 - t2) * h * m[0];
      return clamp(y, Math.min(a.y, b.y), Math.max(a.y, b.y));
    }
    for (i = 0; i < n - 1; i++) {
      if (x >= pts[i].x && x <= pts[i + 1].x) break;
    }
    if (i >= n - 1) i = n - 2;
    m = curveTangents(pts, wrap);
    h = pts[i + 1].x - pts[i].x;
    if (h <= 1e-12) return pts[i].y;
    t = (x - pts[i].x) / h;
    t2 = t * t;
    t3 = t2 * t;
    y = (2 * t3 - 3 * t2 + 1) * pts[i].y +
      (t3 - 2 * t2 + t) * h * m[i] +
      (-2 * t3 + 3 * t2) * pts[i + 1].y +
      (t3 - t2) * h * m[i + 1];
    var ymin = Math.min(pts[i].y, pts[i + 1].y);
    var ymax = Math.max(pts[i].y, pts[i + 1].y);
    return clamp(y, ymin, ymax);
  }

  function rgbToHsl(r, g, b) {
    var max = Math.max(r, g, b);
    var min = Math.min(r, g, b);
    var l = (max + min) / 2;
    var h = 0;
    var s = 0;
    var d = max - min;
    if (d > 1e-9) {
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) / 6;
      else if (max === g) h = ((b - r) / d + 2) / 6;
      else h = ((r - g) / d + 4) / 6;
    }
    return { h: h, s: s, l: l };
  }

  function hueSatToXY(h, sat) {
    var a = h * Math.PI * 2 - Math.PI / 2;
    return { x: Math.cos(a) * sat, y: Math.sin(a) * sat };
  }

  function el(tag, cls, attrs) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "text") n.textContent = attrs[k];
        else n.setAttribute(k, attrs[k]);
      });
    }
    return n;
  }

  function dpr() {
    var d = root.devicePixelRatio;
    return isFiniteNum(d) && d > 0 ? d : 1;
  }

  function sizeCanvas(cv, cssW, cssH) {
    var p = dpr();
    var w = Math.max(1, Math.round(cssW * p));
    var h = Math.max(1, Math.round(cssH * p));
    if (cv.width !== w) cv.width = w;
    if (cv.height !== h) cv.height = h;
    var ctx = cv.getContext("2d");
    if (ctx && ctx.setTransform) ctx.setTransform(p, 0, 0, p, 0, 0);
    return ctx;
  }

  function rectOf(node) {
    if (node && node.getBoundingClientRect) {
      var r = node.getBoundingClientRect();
      if (r && (r.width || r.height)) return r;
    }
    return { left: 0, top: 0, width: node && node._w ? node._w : 200, height: node && node._h ? node._h : 24 };
  }

  function ColorPanel(host, options) {
    this.host = host;
    this.options = options || {};
    this.state = defaultState();
    this.preview = null;
    this.pending = null;
    this._fromPointer = false;
    this.listeners = { change: [] };
    this.drag = null;
    this.eye = false;
    this.focusKey = "section";
    this.focusWheel = "midtones";
    this.focusBasic = "exposure";
    this.focusHsl = "hue";
    this.focusHslEdge = "hi";
    this.alive = true;
    this._bound = {};
    this._build();
    this._bind();
    this.draw();
  }

  ColorPanel.prototype.view = function () {
    return this.preview || this.pending || this.state;
  };

  ColorPanel.prototype._build = function () {
    var self = this;
    var host = this.host;
    host.innerHTML = "";
    var rootEl = el("div", "dc-cp");
    rootEl.tabIndex = 0;
    rootEl.setAttribute("role", "region");
    rootEl.setAttribute("aria-label", TEXT.panel);
    this.rootEl = rootEl;

    var tabs = el("div", "dc-cp-tabs");
    this.tabBtns = {};
    SECTIONS.forEach(function (id, idx) {
      var b = el("button", "dc-cp-tab", { type: "button", text: TEXT[id], title: TEXT[id] + " (" + (idx + 1) + ")" });
      b.setAttribute("data-section", id);
      tabs.appendChild(b);
      self.tabBtns[id] = b;
    });
    rootEl.appendChild(tabs);

    var body = el("div", "dc-cp-body");
    this.body = body;
    this.pages = {};
    this.pages.basic = this._buildBasic();
    this.pages.wheels = this._buildWheels();
    this.pages.curves = this._buildCurves();
    this.pages.hsl = this._buildHsl();
    this.pages.looks = this._buildLooks();
    SECTIONS.forEach(function (id) { body.appendChild(self.pages[id]); });
    rootEl.appendChild(body);

    var wipe = el("div", "dc-cp-wipe");
    this.btnBefore = el("button", "dc-cp-btn", { type: "button", text: TEXT.before, title: TEXT.before + " (B)" });
    this.btnAfter = el("button", "dc-cp-btn", { type: "button", text: TEXT.after, title: TEXT.after + " (A)" });
    this.btnWipe = el("button", "dc-cp-btn", { type: "button", text: TEXT.wipe, title: TEXT.wipe + " (W)" });
    this.btnSplit = el("button", "dc-cp-btn", { type: "button", text: TEXT.split, title: TEXT.split });
    this.wipeTrack = el("div", "dc-cp-wipe-track");
    this.wipeTrack.setAttribute("data-role", "wipe");
    this.wipeThumb = el("div", "dc-cp-thumb");
    this.wipeTrack.appendChild(this.wipeThumb);
    wipe.appendChild(this.btnBefore);
    wipe.appendChild(this.btnWipe);
    wipe.appendChild(this.btnSplit);
    wipe.appendChild(this.btnAfter);
    wipe.appendChild(this.wipeTrack);
    rootEl.appendChild(wipe);

    host.appendChild(rootEl);
  };

  ColorPanel.prototype._buildBasic = function () {
    var page = el("div", "dc-cp-page");
    page.setAttribute("data-page", "basic");
    this.basicRows = {};
    var self = this;
    BASIC_KEYS.forEach(function (k) {
      var row = el("div", "dc-cp-row");
      var lab = el("div", "dc-cp-lab", { text: TEXT[k[0]] });
      var track = el("div", "dc-cp-track");
      track.setAttribute("data-basic", k[0]);
      var fill = el("div", "dc-cp-track-fill");
      var thumb = el("div", "dc-cp-thumb");
      track.appendChild(fill);
      track.appendChild(thumb);
      var inp = el("input", "dc-cp-num");
      inp.setAttribute("data-basic-num", k[0]);
      inp.setAttribute("aria-label", TEXT[k[0]]);
      row.appendChild(lab);
      row.appendChild(track);
      row.appendChild(inp);
      page.appendChild(row);
      self.basicRows[k[0]] = { track: track, fill: fill, thumb: thumb, input: inp, min: k[1], max: k[2] };
    });
    return page;
  };

  ColorPanel.prototype._buildWheels = function () {
    var page = el("div", "dc-cp-page");
    page.setAttribute("data-page", "wheels");
    var wrap = el("div", "dc-cp-wheels");
    this.wheelUi = {};
    var self = this;
    WHEEL_NAMES.forEach(function (name) {
      var box = el("div", "dc-cp-wheel");
      var title = el("div", "dc-cp-wheel-name", { text: TEXT[name] });
      var cv = el("canvas");
      cv.setAttribute("data-wheel", name);
      cv._w = 140;
      cv._h = 140;
      var luma = el("div", "dc-cp-luma");
      luma.setAttribute("data-luma", name);
      var thumb = el("div", "dc-cp-thumb");
      luma.appendChild(thumb);
      var val = el("div", "dc-cp-foot");
      box.appendChild(title);
      box.appendChild(cv);
      box.appendChild(luma);
      box.appendChild(val);
      wrap.appendChild(box);
      self.wheelUi[name] = { canvas: cv, luma: luma, thumb: thumb, val: val };
    });
    page.appendChild(wrap);
    return page;
  };

  ColorPanel.prototype._buildCurves = function () {
    var page = el("div", "dc-cp-page");
    page.setAttribute("data-page", "curves");
    var bar = el("div", "dc-cp-curve-bar");
    this.curveBtns = {};
    var self = this;
    CURVE_IDS.forEach(function (id) {
      var b = el("button", "dc-cp-btn", { type: "button", text: TEXT[id], title: TEXT[id] });
      b.setAttribute("data-curve", id);
      bar.appendChild(b);
      self.curveBtns[id] = b;
    });
    this.eyeBtn = el("button", "dc-cp-btn", { type: "button", text: TEXT.eyedropper, title: TEXT.eyedropper + " (I)" });
    bar.appendChild(this.eyeBtn);
    page.appendChild(bar);
    this.curveCanvas = el("canvas", "dc-cp-curve");
    this.curveCanvas.setAttribute("data-role", "curve");
    this.curveCanvas._w = 360;
    this.curveCanvas._h = 220;
    page.appendChild(this.curveCanvas);
    return page;
  };

  ColorPanel.prototype._buildHsl = function () {
    var page = el("div", "dc-cp-page dc-cp-hsl");
    page.setAttribute("data-page", "hsl");
    this.hslUi = {};
    var self = this;
    ["hue", "sat", "luma"].forEach(function (id) {
      var lab = el("div", "dc-cp-lab", { text: TEXT[id] });
      var cv = el("canvas");
      cv.setAttribute("data-hsl", id);
      cv._w = 360;
      cv._h = 28;
      page.appendChild(lab);
      page.appendChild(cv);
      self.hslUi[id] = cv;
    });
    var bar = el("div", "dc-cp-hsl-bar");
    this.invBtn = el("button", "dc-cp-btn", { type: "button", text: TEXT.invert, title: TEXT.invert });
    this.maskBtn = el("button", "dc-cp-btn", { type: "button", text: TEXT.showMask, title: TEXT.showMask });
    bar.appendChild(this.invBtn);
    bar.appendChild(this.maskBtn);
    page.appendChild(bar);
    this.maskView = el("canvas", "dc-cp-mask");
    this.maskView._w = 160;
    this.maskView._h = 90;
    page.appendChild(this.maskView);
    this.hslCorr = {};
    [["temperature", -100, 100], ["tint", -100, 100], ["exposure", -5, 5], ["saturation", 0, 200]].forEach(function (k) {
      var row = el("div", "dc-cp-row");
      row.appendChild(el("div", "dc-cp-lab", { text: TEXT[k[0]] }));
      var track = el("div", "dc-cp-track");
      track.setAttribute("data-hslcorr", k[0]);
      var fill = el("div", "dc-cp-track-fill");
      var thumb = el("div", "dc-cp-thumb");
      track.appendChild(fill);
      track.appendChild(thumb);
      var inp = el("input", "dc-cp-num");
      row.appendChild(track);
      row.appendChild(inp);
      page.appendChild(row);
      self.hslCorr[k[0]] = { track: track, fill: fill, thumb: thumb, input: inp, min: k[1], max: k[2] };
    });
    return page;
  };

  ColorPanel.prototype._buildLooks = function () {
    var page = el("div", "dc-cp-page");
    page.setAttribute("data-page", "looks");
    var bar = el("div", "dc-cp-look-bar");
    bar.appendChild(el("div", "dc-cp-lab", { text: TEXT.intensity }));
    this.lookIntTrack = el("div", "dc-cp-track");
    this.lookIntTrack.setAttribute("data-role", "lookIntensity");
    this.lookIntFill = el("div", "dc-cp-track-fill");
    this.lookIntThumb = el("div", "dc-cp-thumb");
    this.lookIntTrack.appendChild(this.lookIntFill);
    this.lookIntTrack.appendChild(this.lookIntThumb);
    this.lookIntNum = el("input", "dc-cp-num");
    bar.appendChild(this.lookIntTrack);
    bar.appendChild(this.lookIntNum);
    page.appendChild(bar);
    this.lookGrid = el("div", "dc-cp-looks");
    page.appendChild(this.lookGrid);
    this.lookEmpty = el("div", "dc-cp-foot", { text: TEXT.emptyLooks });
    page.appendChild(this.lookEmpty);
    return page;
  };

  ColorPanel.prototype._bind = function () {
    var self = this;
    this._bound.down = function (e) { self._onDown(e); };
    this._bound.move = function (e) { self._onMove(e); };
    this._bound.up = function (e) { self._onUp(e); };
    this._bound.key = function (e) { self._onKey(e); };
    this._bound.dbl = function (e) { self._onDbl(e); };
    this._bound.input = function (e) { self._onInput(e); };
    this.rootEl.addEventListener("pointerdown", this._bound.down);
    this.rootEl.addEventListener("mousedown", this._bound.down);
    if (root.addEventListener) {
      root.addEventListener("pointermove", this._bound.move);
      root.addEventListener("mousemove", this._bound.move);
      root.addEventListener("pointerup", this._bound.up);
      root.addEventListener("mouseup", this._bound.up);
    }
    this.rootEl.addEventListener("keydown", this._bound.key);
    this.rootEl.addEventListener("dblclick", this._bound.dbl);
    this.rootEl.addEventListener("change", this._bound.input);
    this._bound.lookScroll = function () { self._lookKey = null; self.draw(); };
    this.lookGrid.addEventListener("scroll", this._bound.lookScroll);
  };

  ColorPanel.prototype._unbind = function () {
    this.rootEl.removeEventListener("pointerdown", this._bound.down);
    this.rootEl.removeEventListener("mousedown", this._bound.down);
    if (root.removeEventListener) {
      root.removeEventListener("pointermove", this._bound.move);
      root.removeEventListener("pointerup", this._bound.up);
      root.removeEventListener("mousemove", this._bound.move);
      root.removeEventListener("mouseup", this._bound.up);
    }
    this.rootEl.removeEventListener("keydown", this._bound.key);
    this.rootEl.removeEventListener("dblclick", this._bound.dbl);
    this.rootEl.removeEventListener("change", this._bound.input);
    this.lookGrid.removeEventListener("scroll", this._bound.lookScroll);
  };

  ColorPanel.prototype.set = function (state) {
    if (!this.alive) return;
    this.state = normalize(state);
    this.preview = null;
    this.pending = null;
    this.drag = null;
    this.draw();
  };

  ColorPanel.prototype.get = function () {
    return clone(this.state);
  };

  ColorPanel.prototype.on = function (name, fn) {
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  };

  ColorPanel.prototype._emit = function (payload) {
    var list = this.listeners.change || [];
    var i;
    for (i = 0; i < list.length; i++) list[i](payload);
  };

  ColorPanel.prototype._commit = function (type, args, before, afterState) {
    var after = afterState;
    this.preview = null;
    this.pending = after;
    this.drag = null;
    this.draw();
    this._emit({ type: type, args: args, before: before, after: after });
  };

  ColorPanel.prototype.commands = function () {
    return [
      { name: "setSection", label: "Set section", keys: "1-5", args: { section: "wheels" } },
      { name: "setBasic", label: "Set basic value", keys: "Arrows", args: { key: "exposure", value: 0 } },
      { name: "setWheel", label: "Set wheel", keys: "Arrows", args: { wheel: "midtones", x: 0, y: 0, luma: 0 } },
      { name: "resetWheel", label: "Reset wheel", keys: "Double-click", args: { wheel: "midtones" } },
      { name: "setCurve", label: "Set active curve", keys: "", args: { curve: "rgb" } },
      { name: "setCurvePoints", label: "Set curve points", keys: "", args: { curve: "rgb", points: [] } },
      { name: "addCurvePoint", label: "Add curve point", keys: "Click", args: { curve: "rgb", x: 0.5, y: 0.5 } },
      { name: "deleteCurvePoint", label: "Delete curve point", keys: "Delete", args: { curve: "rgb", index: 1 } },
      { name: "eyedrop", label: "Eyedropper point", keys: "I", args: { r: 0.5, g: 0.5, b: 0.5 } },
      { name: "setHsl", label: "Set HSL range", keys: "", args: { range: "hue", lo: 0, hi: 1 } },
      { name: "setHslInvert", label: "Invert HSL", keys: "", args: { invert: true } },
      { name: "setHslMask", label: "Show HSL mask", keys: "", args: { show: true } },
      { name: "setHslCorrection", label: "Set HSL correction", keys: "", args: { key: "exposure", value: 0 } },
      { name: "setWipe", label: "Set wipe", keys: "W", args: { enabled: true, position: 0.5, mode: "wipe" } },
      { name: "applyLook", label: "Apply look", keys: "Enter", args: { id: "" } },
      { name: "setLookIntensity", label: "Look intensity", keys: "", args: { value: 1 } },
      { name: "resetSection", label: "Reset section", keys: "R", args: {} },
      { name: "resetAll", label: "Reset all", keys: "", args: {} }
    ];
  };

  ColorPanel.prototype.command = function (name, args) {
    if (!this.alive) return this.get();
    args = args || {};
    var s = clone(this.state);
    var before = clone(this.state);
    var type = name;
    if (name === "setSection") {
      if (SECTIONS.indexOf(args.section) >= 0) s.section = args.section;
    } else if (name === "setBasic") {
      var spec = BASIC_KEYS.filter(function (k) { return k[0] === args.key; })[0];
      if (spec) s.basic[args.key] = clamp(num(args.value, s.basic[args.key]), spec[1], spec[2]);
    } else if (name === "setWheel") {
      if (WHEEL_NAMES.indexOf(args.wheel) >= 0) {
        var w = s.wheels[args.wheel];
        s.wheels[args.wheel] = cleanWheel({
          x: args.x == null ? w.x : args.x,
          y: args.y == null ? w.y : args.y,
          luma: args.luma == null ? w.luma : args.luma
        });
      }
    } else if (name === "resetWheel") {
      if (WHEEL_NAMES.indexOf(args.wheel) >= 0) s.wheels[args.wheel] = { x: 0, y: 0, luma: 0 };
    } else if (name === "setCurve") {
      if (CURVE_IDS.indexOf(args.curve) >= 0) s.curves.active = args.curve;
    } else if (name === "setCurvePoints") {
      if (CURVE_IDS.indexOf(args.curve) >= 0) s.curves[args.curve] = cleanPoints(args.points, args.curve);
    } else if (name === "addCurvePoint") {
      var cid = CURVE_IDS.indexOf(args.curve) >= 0 ? args.curve : s.curves.active;
      var pts = s.curves[cid].slice();
      pts.push({ x: clamp(num(args.x, 0.5), 0, 1), y: clamp(num(args.y, 0.5), 0, 1) });
      s.curves[cid] = cleanPoints(pts, cid);
      s.curves.active = cid;
    } else if (name === "deleteCurvePoint") {
      var cdel = CURVE_IDS.indexOf(args.curve) >= 0 ? args.curve : s.curves.active;
      var pd = s.curves[cdel].slice();
      var ix = args.index | 0;
      if (TONE[cdel]) {
        if (ix > 0 && ix < pd.length - 1) pd.splice(ix, 1);
      } else if (ix >= 0 && ix < pd.length && pd.length > 2) pd.splice(ix, 1);
      s.curves[cdel] = cleanPoints(pd, cdel);
    } else if (name === "eyedrop") {
      var sample = {
        r: clamp(num(args.r, this.state.sample ? this.state.sample.r : NaN), 0, 1),
        g: clamp(num(args.g, this.state.sample ? this.state.sample.g : NaN), 0, 1),
        b: clamp(num(args.b, this.state.sample ? this.state.sample.b : NaN), 0, 1)
      };
      if (isFinite(sample.r) && isFinite(sample.g) && isFinite(sample.b)) {
        s.sample = sample;
        var hsl = rgbToHsl(sample.r, sample.g, sample.b);
        var act = s.curves.active;
        var px = 0.5, py = 0.5;
        if (TONE[act]) {
          px = act === "r" ? sample.r : act === "g" ? sample.g : act === "b" ? sample.b : (0.2126 * sample.r + 0.7152 * sample.g + 0.0722 * sample.b);
          py = evalCurve(s.curves[act], px, false);
        } else if (act === "hueHue" || act === "hueSat" || act === "hueLuma") {
          px = hsl.h; py = evalCurve(s.curves[act], px, true);
        } else if (act === "lumaSat") {
          px = hsl.l; py = evalCurve(s.curves[act], px, false);
        } else {
          px = hsl.s; py = evalCurve(s.curves[act], px, false);
        }
        var added = s.curves[act].slice();
        added.push({ x: px, y: py });
        s.curves[act] = cleanPoints(added, act);
      }
    } else if (name === "setHsl") {
      var rid = args.range === "sat" || args.range === "luma" ? args.range : "hue";
      s.hsl[rid] = cleanRange({
        lo: args.lo == null ? s.hsl[rid].lo : args.lo,
        hi: args.hi == null ? s.hsl[rid].hi : args.hi,
        loSoft: args.loSoft == null ? s.hsl[rid].loSoft : args.loSoft,
        hiSoft: args.hiSoft == null ? s.hsl[rid].hiSoft : args.hiSoft
      }, rid === "hue");
    } else if (name === "setHslInvert") {
      s.hsl.invert = !!args.invert;
    } else if (name === "setHslMask") {
      s.hsl.showMask = !!args.show;
    } else if (name === "setHslCorrection") {
      if (args.key === "temperature" || args.key === "tint") s.hsl.correction[args.key] = clamp(num(args.value, 0), -100, 100);
      if (args.key === "exposure") s.hsl.correction.exposure = clamp(num(args.value, 0), -5, 5);
      if (args.key === "saturation") s.hsl.correction.saturation = clamp(num(args.value, 100), 0, 200);
    } else if (name === "setWipe") {
      if (args.enabled != null) s.wipe.enabled = !!args.enabled;
      if (args.position != null) s.wipe.position = clamp(num(args.position, s.wipe.position), 0, 1);
      if (args.mode === "wipe" || args.mode === "before" || args.mode === "after" || args.mode === "split") s.wipe.mode = args.mode;
      if (s.wipe.mode === "before" || s.wipe.mode === "after") s.wipe.enabled = true;
    } else if (name === "applyLook") {
      s.lookId = args.id == null ? null : String(args.id);
    } else if (name === "setLookIntensity") {
      s.lookIntensity = clamp(num(args.value, 1), 0, 1);
    } else if (name === "resetSection") {
      var def = defaultState();
      if (s.section === "basic") s.basic = def.basic;
      else if (s.section === "wheels") s.wheels = def.wheels;
      else if (s.section === "curves") {
        var actKeep = s.curves.active;
        s.curves = def.curves;
        s.curves.active = actKeep;
      } else if (s.section === "hsl") s.hsl = def.hsl;
      else if (s.section === "looks") { s.lookId = null; s.lookIntensity = 1; }
    } else if (name === "resetAll") {
      var keepLooks = s.looks;
      s = defaultState();
      s.looks = keepLooks;
    } else {
      return this.get();
    }
    s = normalize(s);
    this._commit(type, clone(args), before, s);
    return clone(s);
  };

  ColorPanel.prototype.destroy = function () {
    if (!this.alive) return;
    this._unbind();
    this.alive = false;
    this.host.innerHTML = "";
    this.listeners = { change: [] };
  };

  ColorPanel.prototype.draw = function () {
    if (!this.alive) return;
    var v = this.view();
    var i, id;
    for (i = 0; i < SECTIONS.length; i++) {
      id = SECTIONS[i];
      this.tabBtns[id].setAttribute("aria-selected", v.section === id ? "true" : "false");
      this.pages[id].style.display = v.section === id ? "block" : "none";
    }
    this._drawBasic(v);
    this._drawWheels(v);
    this._drawCurves(v);
    this._drawHsl(v);
    this._drawLooks(v);
    this._drawWipe(v);
  };

  ColorPanel.prototype._paintTrack = function (ui, value) {
    var t = (value - ui.min) / (ui.max - ui.min);
    t = clamp(t, 0, 1);
    ui.thumb.style.left = (t * 100) + "%";
    ui.fill.style.width = (t * 100) + "%";
    if (ui.input && document.activeElement !== ui.input) {
      ui.input.value = (Math.round(value * 100) / 100).toString();
    }
  };

  ColorPanel.prototype._drawBasic = function (v) {
    var self = this;
    BASIC_KEYS.forEach(function (k) {
      var ui = self.basicRows[k[0]];
      self._paintTrack(ui, v.basic[k[0]]);
      if (k[0] === "temperature") ui.fill.style.background = "linear-gradient(90deg,#3a6ea5,#c9a227)";
      else if (k[0] === "tint") ui.fill.style.background = "linear-gradient(90deg,#3a8a4a,#a53a8a)";
      else if (k[0] === "saturation") ui.fill.style.background = "linear-gradient(90deg,#555,#c44)";
      else ui.fill.style.background = "var(--blue)";
    });
  };

  ColorPanel.prototype._drawWheels = function (v) {
    var self = this;
    WHEEL_NAMES.forEach(function (name) {
      var ui = self.wheelUi[name];
      var box = rectOf(ui.canvas);
      var css = Math.max(80, Math.round(box.width || 140));
      var ctx = sizeCanvas(ui.canvas, css, css);
      if (!ctx) return;
      var cx = css / 2, cy = css / 2, rad = css / 2 - 4;
      ctx.clearRect(0, 0, css, css);
      var i, a, x, y;
      for (i = 0; i < 72; i++) {
        a = (i / 72) * Math.PI * 2;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.arc(cx, cy, rad, a, a + Math.PI * 2 / 72 + 0.02);
        ctx.closePath();
        ctx.fillStyle = "hsl(" + Math.round(i * 5) + ",70%,45%)";
        ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(cx, cy, rad * 0.18, 0, Math.PI * 2);
      ctx.fillStyle = "#2a2a2a";
      ctx.fill();
      var w = v.wheels[name];
      x = cx + w.x * rad;
      y = cy + w.y * rad;
      ctx.beginPath();
      ctx.arc(x, y, 5, 0, Math.PI * 2);
      ctx.fillStyle = "#f0f0f0";
      ctx.fill();
      ctx.strokeStyle = "#111";
      ctx.stroke();
      var t = (w.luma + 1) / 2;
      ui.thumb.style.left = (t * 100) + "%";
      ui.val.textContent = TEXT.luma + " " + (Math.round(w.luma * 100) / 100);
    });
  };

  ColorPanel.prototype._drawCurves = function (v) {
    var self = this;
    CURVE_IDS.forEach(function (id) {
      self.curveBtns[id].setAttribute("aria-pressed", v.curves.active === id ? "true" : "false");
    });
    this.eyeBtn.setAttribute("aria-pressed", this.eye ? "true" : "false");
    var cv = this.curveCanvas;
    var box = rectOf(cv);
    var w = Math.max(80, Math.round(box.width || 360));
    var h = Math.max(80, Math.round(box.height || 220));
    var ctx = sizeCanvas(cv, w, h);
    if (!ctx) return;
    ctx.clearRect(0, 0, w, h);
    ctx.strokeStyle = "#303030";
    ctx.lineWidth = 1;
    var i;
    for (i = 0; i <= 4; i++) {
      ctx.beginPath();
      ctx.moveTo((i / 4) * w, 0);
      ctx.lineTo((i / 4) * w, h);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, (i / 4) * h);
      ctx.lineTo(w, (i / 4) * h);
      ctx.stroke();
    }
    var id = v.curves.active;
    var pts = v.curves[id];
    var wrap = !TONE[id] && (id === "hueHue" || id === "hueSat" || id === "hueLuma");
    ctx.beginPath();
    for (i = 0; i <= 128; i++) {
      var x = i / 128;
      var y = evalCurve(pts, x, wrap);
      var px = x * w;
      var py = (1 - y) * h;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    }
    ctx.strokeStyle = id === "r" ? "#ff6b6b" : id === "g" ? "#5cbf74" : id === "b" ? "#4096f3" : "#d0d0d0";
    ctx.lineWidth = 1.5;
    ctx.stroke();
    for (i = 0; i < pts.length; i++) {
      ctx.beginPath();
      ctx.arc(pts[i].x * w, (1 - pts[i].y) * h, 4, 0, Math.PI * 2);
      ctx.fillStyle = "#4096f3";
      ctx.fill();
    }
  };

  ColorPanel.prototype._drawHsl = function (v) {
    var self = this;
    ["hue", "sat", "luma"].forEach(function (id) {
      var cv = self.hslUi[id];
      var box = rectOf(cv);
      var w = Math.max(40, Math.round(box.width || 360));
      var h = Math.max(16, Math.round(box.height || 28));
      var ctx = sizeCanvas(cv, w, h);
      if (!ctx) return;
      var x;
      for (x = 0; x < w; x++) {
        var t = x / (w - 1);
        if (id === "hue") ctx.fillStyle = "hsl(" + Math.round(t * 360) + ",70%,45%)";
        else if (id === "sat") ctx.fillStyle = "hsl(20," + Math.round(t * 100) + "%,45%)";
        else ctx.fillStyle = "rgb(" + Math.round(t * 255) + "," + Math.round(t * 255) + "," + Math.round(t * 255) + ")";
        ctx.fillRect(x, 0, 1, h);
      }
      var r = v.hsl[id];
      function mark(p, col) {
        ctx.fillStyle = col;
        ctx.fillRect(clamp(p, 0, 1) * w - 1, 0, 3, h);
      }
      if (v.hsl.showMask) {
        ctx.fillStyle = "rgba(0,0,0,0.55)";
        for (x = 0; x < w; x++) {
          var u = x / (w - 1);
          var inside = r.lo <= r.hi ? (u >= r.loSoft && u <= r.hiSoft) : (u >= r.loSoft || u <= r.hiSoft);
          if (v.hsl.invert) inside = !inside;
          if (!inside) ctx.fillRect(x, 0, 1, h);
        }
      }
      mark(r.loSoft, "#6a6a6a");
      mark(r.lo, "#d0d0d0");
      mark(r.hi, "#d0d0d0");
      mark(r.hiSoft, "#6a6a6a");
    });
    this._drawMaskView(v);
    this.invBtn.setAttribute("aria-pressed", v.hsl.invert ? "true" : "false");
    this.maskBtn.setAttribute("aria-pressed", v.hsl.showMask ? "true" : "false");
    var self2 = this;
    Object.keys(this.hslCorr).forEach(function (k) {
      self2._paintTrack(self2.hslCorr[k], v.hsl.correction[k]);
    });
  };

  ColorPanel.prototype._drawMaskView = function (v) {
    this._maskOn = 0;
    if (!this.maskView) return;
    var pic = v.picture;
    var w = pic ? pic.width : 160;
    var h = pic ? pic.height : 90;
    var ctx = sizeCanvas(this.maskView, w, h);
    if (!ctx) return;
    ctx.fillStyle = "#0e0e0e";
    ctx.fillRect(0, 0, w, h);
    if (!v.hsl.showMask || !pic) return;
    var x, y, i, hsl, on;
    for (y = 0; y < h; y++) {
      for (x = 0; x < w; x++) {
        i = (y * w + x) * 3;
        hsl = rgbToHsl(pic.data[i], pic.data[i + 1], pic.data[i + 2]);
        on = inHslRange(hsl.h, v.hsl.hue) && inHslRange(hsl.s, v.hsl.sat) && inHslRange(hsl.l, v.hsl.luma);
        if (v.hsl.invert) on = !on;
        if (on) this._maskOn++;
        ctx.fillStyle = on ? "#d0d0d0" : "#000000";
        ctx.fillRect(x, y, 1, 1);
      }
    }
  };

  ColorPanel.prototype._drawLooks = function (v) {
    var self = this;
    this._paintTrack({ min: 0, max: 1, thumb: this.lookIntThumb, fill: this.lookIntFill, input: this.lookIntNum }, v.lookIntensity);
    this.lookIntFill.style.background = "var(--blue)";
    this.lookEmpty.style.display = v.looks.length ? "none" : "block";
    var start = 0;
    var limit = v.looks.length;
    if (v.looks.length > 48) {
      var top = this.lookGrid.scrollTop || 0;
      var cardH = 72;
      var cols = 4;
      if (this.lookGrid.children.length && this.lookGrid.children[0].getBoundingClientRect) {
        var cardBox = this.lookGrid.children[0].getBoundingClientRect();
        if (cardBox && cardBox.height > 8) cardH = cardBox.height + 8;
      }
      if (this.lookGrid.getBoundingClientRect) {
        var gridBox = this.lookGrid.getBoundingClientRect();
        if (gridBox && gridBox.width > 40) cols = Math.max(1, Math.floor(gridBox.width / 96));
      }
      start = Math.max(0, Math.floor(top / cardH) * cols - cols);
      limit = Math.min(v.looks.length, start + 48);
    }
    var shown = v.looks.slice(start, limit);
    var key = start + "|" + shown.map(function (look) { return look.id + "\t" + look.name + "\t" + look.thumb; }).join("\n");
    if (this._lookKey !== key) {
      this._lookKey = key;
      this.lookGrid.innerHTML = "";
      shown.forEach(function (look) {
        var card = el("div", "dc-cp-look");
        card.setAttribute("data-look", look.id);
        card.setAttribute("title", look.name);
        if (look.thumb) {
          var img = el("img");
          img.setAttribute("alt", look.name);
          img.src = look.thumb;
          card.appendChild(img);
        } else {
          var cv = el("canvas");
          cv._w = 80; cv._h = 52;
          var ctx = sizeCanvas(cv, 80, 52);
          if (ctx) {
            var hash = 0, i;
            for (i = 0; i < look.id.length; i++) hash = (hash * 33 + look.id.charCodeAt(i)) >>> 0;
            ctx.fillStyle = "hsl(" + (hash % 360) + ",40%,35%)";
            ctx.fillRect(0, 0, 80, 52);
          }
          card.appendChild(cv);
        }
        card.appendChild(el("div", "dc-cp-look-name", { text: look.name }));
        self.lookGrid.appendChild(card);
      });
    }
    var ci;
    for (ci = 0; ci < this.lookGrid.children.length; ci++) {
      var cardSel = this.lookGrid.children[ci];
      cardSel.setAttribute("aria-selected", v.lookId === cardSel.getAttribute("data-look") ? "true" : "false");
    }
  };

  ColorPanel.prototype._drawWipe = function (v) {
    this.btnWipe.setAttribute("aria-pressed", v.wipe.mode === "wipe" && v.wipe.enabled ? "true" : "false");
    this.btnBefore.setAttribute("aria-pressed", v.wipe.mode === "before" ? "true" : "false");
    this.btnAfter.setAttribute("aria-pressed", v.wipe.mode === "after" ? "true" : "false");
    this.btnSplit.setAttribute("aria-pressed", v.wipe.mode === "split" ? "true" : "false");
    this.wipeThumb.style.left = (v.wipe.position * 100) + "%";
  };

  ColorPanel.prototype._hit = function (e) {
    var t = e.target;
    while (t && t !== this.rootEl) {
      if (t.getAttribute) {
        if (t.getAttribute("data-section")) return { kind: "section", id: t.getAttribute("data-section"), node: t };
        if (t.getAttribute("data-basic")) return { kind: "basic", id: t.getAttribute("data-basic"), node: t };
        if (t.getAttribute("data-wheel")) return { kind: "wheel", id: t.getAttribute("data-wheel"), node: t };
        if (t.getAttribute("data-luma")) return { kind: "luma", id: t.getAttribute("data-luma"), node: t };
        if (t.getAttribute("data-curve")) return { kind: "curvePick", id: t.getAttribute("data-curve"), node: t };
        if (t.getAttribute("data-role") === "curve") return { kind: "curve", node: t };
        if (t.getAttribute("data-hsl")) return { kind: "hsl", id: t.getAttribute("data-hsl"), node: t };
        if (t.getAttribute("data-hslcorr")) return { kind: "hslcorr", id: t.getAttribute("data-hslcorr"), node: t };
        if (t.getAttribute("data-role") === "wipe") return { kind: "wipe", node: t };
        if (t.getAttribute("data-role") === "lookIntensity") return { kind: "lookIntensity", node: t };
        if (t.getAttribute("data-look")) return { kind: "look", id: t.getAttribute("data-look"), node: t };
      }
      if (t === this.eyeBtn) return { kind: "eye", node: t };
      if (t === this.invBtn) return { kind: "invert", node: t };
      if (t === this.maskBtn) return { kind: "mask", node: t };
      if (t === this.btnBefore) return { kind: "wipeMode", id: "before", node: t };
      if (t === this.btnAfter) return { kind: "wipeMode", id: "after", node: t };
      if (t === this.btnWipe) return { kind: "wipeMode", id: "wipe", node: t };
      if (t === this.btnSplit) return { kind: "wipeMode", id: "split", node: t };
      t = t.parentNode;
    }
    return null;
  };

  ColorPanel.prototype._onDown = function (e) {
    if (!this.alive) return;
    if (e.type === "mousedown" && this._fromPointer) return;
    if (e.type === "pointerdown") this._fromPointer = true;
    var hit = this._hit(e);
    if (!hit) return;
    var v = this.view();
    if (hit.kind === "wheel" || hit.kind === "luma") this.focusWheel = hit.id;
    if (hit.kind === "basic") this.focusBasic = hit.id;
    if (hit.kind === "hsl") this.focusHsl = hit.id;
    if (hit.kind === "section") { this.command("setSection", { section: hit.id }); return; }
    if (hit.kind === "curvePick") { this.command("setCurve", { curve: hit.id }); return; }
    if (hit.kind === "eye") { this.eye = !this.eye; this.draw(); return; }
    if (hit.kind === "invert") { this.command("setHslInvert", { invert: !v.hsl.invert }); return; }
    if (hit.kind === "mask") {
      this.command("setHslMask", { show: !v.hsl.showMask });
      return;
    }
    if (hit.kind === "wipeMode") {
      this.command("setWipe", { mode: hit.id, enabled: true });
      return;
    }
    if (hit.kind === "look") { this.command("applyLook", { id: hit.id }); return; }
    this.preview = clone(this.state);
    this.drag = { hit: hit, before: clone(this.state), moved: false };
    this._applyDrag(e);
  };

  ColorPanel.prototype._local = function (node, e) {
    var r = rectOf(node);
    var x = (e.clientX - r.left) / (r.width || 1);
    var y = (e.clientY - r.top) / (r.height || 1);
    return { x: x, y: y, r: r };
  };

  ColorPanel.prototype._applyDrag = function (e) {
    if (!this.drag || !this.preview) return;
    var hit = this.drag.hit;
    var loc = this._local(hit.node, e);
    var p = this.preview;
    this.drag.moved = true;
    if (hit.kind === "basic") {
      var ui = this.basicRows[hit.id];
      p.basic[hit.id] = clamp(ui.min + loc.x * (ui.max - ui.min), ui.min, ui.max);
    } else if (hit.kind === "wheel") {
      var x = loc.x * 2 - 1;
      var y = loc.y * 2 - 1;
      p.wheels[hit.id] = cleanWheel({ x: x, y: y, luma: p.wheels[hit.id].luma });
    } else if (hit.kind === "luma") {
      p.wheels[hit.id].luma = clamp(loc.x * 2 - 1, -1, 1);
    } else if (hit.kind === "curve") {
      var id = p.curves.active;
      var pts = p.curves[id];
      var cx = clamp(loc.x, 0, 1);
      var cy = clamp(1 - loc.y, 0, 1);
      if (this.eye) {
        this.eye = false;
        this.command("eyedrop", p.sample || {});
        this.drag = null;
        this.preview = null;
        return;
      }
      var best = -1, bestD = 0.04, i, dx, dy, d;
      for (i = 0; i < pts.length; i++) {
        dx = pts[i].x - cx; dy = pts[i].y - cy; d = Math.sqrt(dx * dx + dy * dy);
        if (d < bestD) { bestD = d; best = i; }
      }
      if (this.drag.pointX == null) {
        if (best >= 0) this.drag.pointX = pts[best].x;
        else {
          pts.push({ x: cx, y: cy });
          p.curves[id] = cleanPoints(pts, id);
          this.drag.pointX = cx;
        }
      }
      pts = p.curves[id].slice();
      var near = 0, nd = 9;
      for (i = 0; i < pts.length; i++) {
        d = Math.abs(pts[i].x - this.drag.pointX);
        if (d < nd) { nd = d; near = i; }
      }
      var lockX = TONE[id] && (near === 0 || near === pts.length - 1);
      pts[near] = { x: lockX ? pts[near].x : cx, y: cy };
      this.drag.pointX = pts[near].x;
      p.curves[id] = pts;
    } else if (hit.kind === "hsl") {
      var rng = p.hsl[hit.id];
      var pos = clamp(loc.x, 0, 1);
      var keys = ["loSoft", "lo", "hi", "hiSoft"];
      if (this.drag.handle == null) {
        var bi = 0, bd = 9, k;
        for (k = 0; k < 4; k++) {
          d = Math.abs(rng[keys[k]] - pos);
          if (d < bd) { bd = d; bi = k; }
        }
        this.drag.handle = keys[bi];
        this.focusHslEdge = keys[bi];
      }
      rng[this.drag.handle] = pos;
      p.hsl[hit.id] = cleanRange(rng, hit.id === "hue");
    } else if (hit.kind === "hslcorr") {
      var cu = this.hslCorr[hit.id];
      p.hsl.correction[hit.id] = clamp(cu.min + loc.x * (cu.max - cu.min), cu.min, cu.max);
    } else if (hit.kind === "wipe") {
      p.wipe.position = clamp(loc.x, 0, 1);
      p.wipe.enabled = true;
      p.wipe.mode = "wipe";
    } else if (hit.kind === "lookIntensity") {
      p.lookIntensity = clamp(loc.x, 0, 1);
    }
    this.preview = normalize(p);
    this.draw();
  };

  ColorPanel.prototype._onMove = function (e) {
    if (!this.drag) return;
    if (e.type === "mousemove" && this._fromPointer) return;
    this._applyDrag(e);
  };

  ColorPanel.prototype._onUp = function (e) {
    if (e && e.type === "mouseup" && this._fromPointer) { this._fromPointer = false; return; }
    if (e && e.type === "pointerup") this._fromPointer = false;
    if (!this.drag) return;
    var drag = this.drag;
    var after = normalize(this.preview || this.state);
    this.preview = null;
    this.drag = null;
    if (!drag.moved) { this.draw(); return; }
    var type = drag.hit.kind;
    this.pending = after;
    this.draw();
    this._emit({ type: type, args: { hit: type, id: drag.hit.id || null }, before: drag.before, after: after });
  };

  ColorPanel.prototype._onDbl = function (e) {
    var hit = this._hit(e);
    if (!hit) return;
    if (hit.kind === "wheel" || hit.kind === "luma") this.command("resetWheel", { wheel: hit.id });
    if (hit.kind === "basic") this.command("setBasic", { key: hit.id, value: BASIC_KEYS.filter(function (k) { return k[0] === hit.id; })[0][3] });
  };

  ColorPanel.prototype._onInput = function (e) {
    var t = e.target;
    if (!t || !t.getAttribute) return;
    var key = t.getAttribute("data-basic-num");
    if (key) this.command("setBasic", { key: key, value: t.value });
  };

  ColorPanel.prototype._onKey = function (e) {
    var k = e.key;
    var v = this.state;
    if (k === "Escape") {
      if (this.drag) {
        this.drag = null;
        this.preview = null;
        this.pending = null;
        this.draw();
        if (e.preventDefault) e.preventDefault();
      }
      this.eye = false;
      return;
    }
    if (k === "1" || k === "2" || k === "3" || k === "4" || k === "5") {
      this.command("setSection", { section: SECTIONS[(k | 0) - 1] });
      return;
    }
    if (k === "r" || k === "R") { this.command("resetSection", {}); return; }
    if (k === "i" || k === "I") { this.eye = !this.eye; this.draw(); return; }
    if (k === "b" || k === "B") { this.command("setWipe", { mode: "before", enabled: true }); return; }
    if (k === "a" || k === "A") { this.command("setWipe", { mode: "after", enabled: true }); return; }
    if (k === "w" || k === "W") { this.command("setWipe", { mode: "wipe", enabled: !v.wipe.enabled }); return; }
    if (k === "Tab" && v.section === "hsl") {
      var edges = ["loSoft", "lo", "hi", "hiSoft"];
      var ei = edges.indexOf(this.focusHslEdge);
      if (ei < 0) ei = 2;
      this.focusHslEdge = edges[(ei + (e.shiftKey ? edges.length - 1 : 1)) % edges.length];
      if (e.preventDefault) e.preventDefault();
      return;
    }
    if (k === "Delete" || k === "Backspace") {
      if (v.section === "curves") {
        var pts = v.curves[v.curves.active];
        var idx = TONE[v.curves.active] ? Math.max(1, pts.length - 2) : Math.max(0, pts.length - 2);
        this.command("deleteCurvePoint", { curve: v.curves.active, index: idx });
      }
      return;
    }
    var step = e.shiftKey ? 0.01 : 0.05;
    if (k === "ArrowLeft" || k === "ArrowRight" || k === "ArrowUp" || k === "ArrowDown") {
      var dir = (k === "ArrowRight" || k === "ArrowUp") ? 1 : -1;
      if (v.section === "wheels") {
        var wh = v.wheels[this.focusWheel] || v.wheels.midtones;
        if (k === "ArrowLeft" || k === "ArrowRight") this.command("setWheel", { wheel: this.focusWheel, x: wh.x + dir * step, y: wh.y, luma: wh.luma });
        else this.command("setWheel", { wheel: this.focusWheel, x: wh.x, y: wh.y - dir * step, luma: wh.luma });
      } else if (v.section === "basic") {
        var spec = BASIC_KEYS.filter(function (row) { return row[0] === this.focusBasic; }.bind(this))[0] || BASIC_KEYS[2];
        var bstep = e.shiftKey ? (spec[2] - spec[1]) / 200 : (spec[2] - spec[1]) / 50;
        this.command("setBasic", { key: spec[0], value: v.basic[spec[0]] + dir * bstep });
      } else if (v.section === "curves") {
        var cpts = clone(v.curves[v.curves.active]);
        var mid = Math.min(cpts.length - 1, Math.max(0, (cpts.length / 2) | 0));
        if (TONE[v.curves.active] && (mid === 0 || mid === cpts.length - 1) && cpts.length > 2) mid = 1;
        cpts[mid].y = clamp(cpts[mid].y + dir * step, 0, 1);
        this.command("setCurvePoints", { curve: v.curves.active, points: cpts });
      } else if (v.section === "looks") {
        this.command("setLookIntensity", { value: v.lookIntensity + dir * step });
      } else if (v.section === "hsl") {
        var range = v.hsl[this.focusHsl] || v.hsl.hue;
        var edge = ["loSoft", "lo", "hi", "hiSoft"].indexOf(this.focusHslEdge) >= 0 ? this.focusHslEdge : "hi";
        var hslArgs = { range: this.focusHsl || "hue", lo: range.lo, hi: range.hi, loSoft: range.loSoft, hiSoft: range.hiSoft };
        hslArgs[edge] = range[edge] + dir * step;
        this.command("setHsl", hslArgs);
      }
      if (e.preventDefault) e.preventDefault();
    }
  };

  ColorPanel.prototype.measureDraw = function () {
    var t0 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    this.draw();
    var t1 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    return t1 - t0;
  };

  function factory(host, options) {
    return new ColorPanel(host, options);
  }
  factory.TEXT = TEXT;
  factory.normalize = normalize;
  factory.evalCurve = evalCurve;
  factory.defaultState = defaultState;

  root.DCUI = root.DCUI || {};
  root.DCUI.color_panel = factory;
})(typeof globalThis !== "undefined" ? globalThis : this);
