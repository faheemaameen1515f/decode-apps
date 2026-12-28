(function (root) {
  "use strict";

  var TEXT = {
    waveform: "Waveform",
    parade: "Parade",
    vector: "Vectorscope",
    histogram: "Histogram",
    clip: "Clip",
    panel: "Scopes"
  };

  var WAVE_W = 256;
  var WAVE_H = 256;
  var VEC = 256;
  var HIST = 256;

  function num(v, d) {
    var n = typeof v === "number" ? v : parseFloat(v);
    return isFinite(n) ? n : d;
  }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  function defaultState() {
    return {
      layout: ["waveform", "parade", "vector", "histogram"],
      mode: "rgb",
      brightness: 1,
      scale: "100",
      image: null,
      hover: null
    };
  }

  function normalize(input) {
    var d = defaultState();
    var s = input && typeof input === "object" ? input : {};
    var allowed = { waveform: 1, parade: 1, vector: 1, histogram: 1 };
    if (Array.isArray(s.layout) && s.layout.length) {
      d.layout = s.layout.filter(function (x) { return allowed[x]; }).slice(0, 4);
      if (!d.layout.length) d.layout = ["waveform"];
    }
    d.mode = s.mode === "luma" ? "luma" : "rgb";
    d.brightness = clamp(num(s.brightness, 1), 0.1, 4);
    d.scale = "100";
    d.image = s.image && typeof s.image === "object" ? s.image : null;
    d.hover = s.hover && typeof s.hover === "object" ? s.hover : null;
    return d;
  }

  function readImage(image) {
    if (!image || typeof image !== "object") return { w: 0, h: 0, data: null, bytes: false };
    var w = Math.max(0, num(image.width, 0) | 0);
    var h = Math.max(0, num(image.height, 0) | 0);
    var data = image.data;
    if (!data || !w || !h) return { w: 0, h: 0, data: null, bytes: false };
    var need = w * h * (image.channels === 4 ? 4 : 3);
    if (data.length < w * h * 3) return { w: 0, h: 0, data: null, bytes: false };
    var bytes = image.bytes;
    if (bytes == null) {
      var i, mx = 0, step = Math.max(1, (data.length / 64) | 0);
      for (i = 0; i < data.length; i += step) if (data[i] > mx) mx = data[i];
      bytes = mx > 1.5;
    }
    return { w: w, h: h, data: data, bytes: !!bytes, stride: image.channels === 4 ? 4 : 3 };
  }

  function analyse(image) {
    var img = readImage(image);
    var waveY = new Uint16Array(WAVE_W * WAVE_H);
    var waveR = new Uint16Array(WAVE_W * WAVE_H);
    var waveG = new Uint16Array(WAVE_W * WAVE_H);
    var waveB = new Uint16Array(WAVE_W * WAVE_H);
    var vec = new Uint16Array(VEC * VEC);
    var histY = new Uint32Array(HIST);
    var histR = new Uint32Array(HIST);
    var histG = new Uint32Array(HIST);
    var histB = new Uint32Array(HIST);
    var clipLow = 0, clipHigh = 0, count = 0;
    var x, y, i, r, g, b, luma, wx, wy, vx, vy, cb, cr, data, stride, scale, xMap;
    if (!img.data) {
      return {
        waveY: waveY, waveR: waveR, waveG: waveG, waveB: waveB, vec: vec,
        histY: histY, histR: histR, histG: histG, histB: histB,
        clipLow: 0, clipHigh: 0, count: 0, w: 0, h: 0
      };
    }
    data = img.data;
    stride = img.stride;
    scale = img.bytes ? 1 / 255 : 1;
    var xs = new Uint8Array(img.w);
    xMap = img.w === 1 ? 0 : (WAVE_W - 1) / (img.w - 1);
    for (x = 0; x < img.w; x++) xs[x] = img.w === 1 ? 0 : (x * xMap + 0.5) | 0;
    i = 0;
    for (y = 0; y < img.h; y++) {
      for (x = 0; x < img.w; x++) {
        r = data[i] * scale; g = data[i + 1] * scale; b = data[i + 2] * scale;
        i += stride;
        if (!(r === r) || !(g === g) || !(b === b)) continue;
        if (r < 0) r = 0; else if (r > 1) r = 1;
        if (g < 0) g = 0; else if (g > 1) g = 1;
        if (b < 0) b = 0; else if (b > 1) b = 1;
        count++;
        if (r <= 0 || g <= 0 || b <= 0) clipLow++;
        if (r >= 1 || g >= 1 || b >= 1) clipHigh++;
        luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        wx = xs[x];
        waveY[(((1 - luma) * 255 + 0.5) | 0) * WAVE_W + wx]++;
        waveR[(((1 - r) * 255 + 0.5) | 0) * WAVE_W + wx]++;
        waveG[(((1 - g) * 255 + 0.5) | 0) * WAVE_W + wx]++;
        waveB[(((1 - b) * 255 + 0.5) | 0) * WAVE_W + wx]++;
        cb = -0.1146 * r - 0.3854 * g + 0.5 * b;
        cr = 0.5 * r - 0.4542 * g - 0.0458 * b;
        vx = ((cb + 0.5) * 255 + 0.5) | 0;
        vy = ((0.5 - cr) * 255 + 0.5) | 0;
        if (vx < 0) vx = 0; else if (vx > 255) vx = 255;
        if (vy < 0) vy = 0; else if (vy > 255) vy = 255;
        vec[vy * VEC + vx]++;
        histY[(luma * 255 + 0.5) | 0]++;
        histR[(r * 255 + 0.5) | 0]++;
        histG[(g * 255 + 0.5) | 0]++;
        histB[(b * 255 + 0.5) | 0]++;
      }
    }
    return {
      waveY: waveY, waveR: waveR, waveG: waveG, waveB: waveB, vec: vec,
      histY: histY, histR: histR, histG: histG, histB: histB,
      clipLow: clipLow, clipHigh: clipHigh, count: count, w: img.w, h: img.h
    };
  }

  function sampleAt(image, x, y) {
    var img = readImage(image);
    if (!img.data) return null;
    x = clamp(x | 0, 0, img.w - 1);
    y = clamp(y | 0, 0, img.h - 1);
    var i = (y * img.w + x) * img.stride;
    var scale = img.bytes ? 1 / 255 : 1;
    var r = img.data[i] * scale, g = img.data[i + 1] * scale, b = img.data[i + 2] * scale;
    if (!(r === r) || !(g === g) || !(b === b)) return null;
    r = clamp(r, 0, 1); g = clamp(g, 0, 1); b = clamp(b, 0, 1);
    var luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    return { x: x, y: y, r: r, g: g, b: b, luma: luma, ire: luma * 100 };
  }

  function el(tag, cls) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    return n;
  }

  function Scopes(host) {
    this.host = host;
    this.state = defaultState();
    this.bins = analyse(null);
    this.listeners = { change: [] };
    this.alive = true;
    this._bound = {};
    this._build();
    this._bind();
    this.draw();
  }

  Scopes.prototype._build = function () {
    this.host.innerHTML = "";
    this.rootEl = el("div", "dc-sc");
    this.rootEl.tabIndex = 0;
    this.rootEl.setAttribute("aria-label", TEXT.panel);
    this.bar = el("div", "dc-sc-bar");
    this.canvas = el("canvas", "dc-sc-cv");
    this.read = el("div", "dc-sc-read");
    this.rootEl.appendChild(this.bar);
    this.rootEl.appendChild(this.canvas);
    this.rootEl.appendChild(this.read);
    this.host.appendChild(this.rootEl);
  };

  Scopes.prototype._bind = function () {
    var self = this;
    this._bound.move = function (e) { self._onMove(e); };
    this._bound.key = function (e) { self._onKey(e); };
    this.canvas.addEventListener("pointermove", this._bound.move);
    this.canvas.addEventListener("mousemove", this._bound.move);
    this.rootEl.addEventListener("keydown", this._bound.key);
  };
  Scopes.prototype._unbind = function () {
    this.canvas.removeEventListener("pointermove", this._bound.move);
    this.canvas.removeEventListener("mousemove", this._bound.move);
    this.rootEl.removeEventListener("keydown", this._bound.key);
  };

  Scopes.prototype.set = function (state) {
    if (!this.alive) return;
    this.state = normalize(state);
    this.bins = analyse(this.state.image);
    this.draw();
  };
  Scopes.prototype.get = function () { return clone(this.state); };
  Scopes.prototype.on = function (name, fn) {
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  };
  Scopes.prototype.commands = function () {
    return [
      { name: "setLayout", label: "Set scope layout", keys: "1-4", args: { layout: ["waveform"] } },
      { name: "setMode", label: "Luma or RGB waveform", keys: "M", args: { mode: "rgb" } },
      { name: "setBrightness", label: "Trace brightness", keys: "", args: { brightness: 1 } }
    ];
  };
  Scopes.prototype.command = function (name, args) {
    if (!this.alive) return this.get();
    args = args || {};
    var s = clone(this.state);
    if (name === "setLayout") s.layout = args.layout;
    else if (name === "setMode") s.mode = args.mode;
    else if (name === "setBrightness") s.brightness = args.brightness;
    else return this.get();
    var before = clone(this.state);
    this.state = normalize(s);
    this.draw();
    var after = clone(this.state);
    (this.listeners.change || []).forEach(function (fn) {
      fn({ type: name, args: args, before: before, after: after });
    });
    return after;
  };
  Scopes.prototype.destroy = function () {
    if (!this.alive) return;
    this._unbind();
    this.alive = false;
    this.state = defaultState();
    this.host.innerHTML = "";
  };

  Scopes.prototype._size = function () {
    var r = this.rootEl.getBoundingClientRect ? this.rootEl.getBoundingClientRect() : null;
    return { w: r && r.width ? r.width : 640, h: r && r.height ? Math.max(80, r.height - 40) : 320 };
  };

  Scopes.prototype.draw = function () {
    if (!this.alive) return;
    var v = this.state;
    var sz = this._size();
    var dpr = root.devicePixelRatio > 0 ? root.devicePixelRatio : 1;
    var cw = Math.round(sz.w * dpr), ch = Math.round(sz.h * dpr);
    if (this.canvas.width !== cw) this.canvas.width = cw;
    if (this.canvas.height !== ch) this.canvas.height = ch;
    var ctx = this.canvas.getContext("2d");
    if (!ctx) return;
    if (ctx.setTransform) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#0e0e0e";
    ctx.fillRect(0, 0, sz.w, sz.h);
    var n = v.layout.length;
    var cols = n === 1 ? 1 : 2;
    var rows = n <= 2 ? 1 : 2;
    var i, x, y, w, h;
    for (i = 0; i < n; i++) {
      x = (i % cols) * (sz.w / cols);
      y = Math.floor(i / cols) * (sz.h / rows);
      w = sz.w / cols;
      h = sz.h / rows;
      this._drawOne(ctx, v.layout[i], x, y, w, h, v);
    }
    var clip = this.bins.clipHigh || this.bins.clipLow;
    this.read.textContent = (clip ? TEXT.clip + "  " : "") +
      (v.hover ? ("x " + v.hover.x + " y " + v.hover.y + "  IRE " + v.hover.ire.toFixed(1)) : "");
    this.read.style.color = clip ? "#ff6b6b" : "#4096f3";
  };

  Scopes.prototype._drawScale = function (ctx, x, y, w, h) {
    ctx.fillStyle = "#6a6a6a";
    ctx.fillText("100", x + 2, y + 10);
    ctx.fillText("50", x + 2, y + h / 2);
    ctx.fillText("0", x + 2, y + h - 2);
    ctx.strokeStyle = "#303030";
    ctx.beginPath();
    ctx.moveTo(x, y + h / 2);
    ctx.lineTo(x + w, y + h / 2);
    ctx.stroke();
  };

  Scopes.prototype._binsToCanvas = function (bins, bw, bh, rgb, bright) {
    if (!this._off) {
      this._off = document.createElement("canvas");
      this._off.width = bw;
      this._off.height = bh;
    }
    if (this._off.width !== bw) this._off.width = bw;
    if (this._off.height !== bh) this._off.height = bh;
    var octx = this._off.getContext("2d");
    if (!octx || !octx.createImageData) return null;
    var img = octx.createImageData(bw, bh);
    var d = img.data;
    var i, v, a, p;
    for (i = 0; i < bins.length; i++) {
      v = bins[i];
      if (!v) continue;
      a = Math.log(1 + v) / 6 * bright;
      if (a < 0.08) a = 0.08;
      if (a > 1) a = 1;
      p = i * 4;
      d[p] = rgb[0];
      d[p + 1] = rgb[1];
      d[p + 2] = rgb[2];
      d[p + 3] = (a * 255) | 0;
    }
    octx.putImageData(img, 0, 0);
    return this._off;
  };

  Scopes.prototype._plotBins = function (ctx, bins, bw, bh, x, y, w, h, rgb, bright) {
    var off = this._binsToCanvas(bins, bw, bh, rgb, bright);
    if (off && ctx.drawImage) ctx.drawImage(off, x, y, w, h);
  };

  Scopes.prototype._drawOne = function (ctx, kind, x, y, w, h, v) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    this._drawScale(ctx, x, y, w, h);
    var b = this.bins;
    var br = v.brightness;
    if (kind === "waveform") {
      if (v.mode === "luma") this._plotBins(ctx, b.waveY, WAVE_W, WAVE_H, x, y, w, h, [208, 208, 208], br);
      else {
        this._plotBins(ctx, b.waveR, WAVE_W, WAVE_H, x, y, w, h, [255, 107, 107], br);
        this._plotBins(ctx, b.waveG, WAVE_W, WAVE_H, x, y, w, h, [92, 191, 116], br);
        this._plotBins(ctx, b.waveB, WAVE_W, WAVE_H, x, y, w, h, [64, 150, 243], br);
      }
    } else if (kind === "parade") {
      var pw = w / 3;
      this._plotBins(ctx, b.waveR, WAVE_W, WAVE_H, x, y, pw, h, [255, 107, 107], br);
      this._plotBins(ctx, b.waveG, WAVE_W, WAVE_H, x + pw, y, pw, h, [92, 191, 116], br);
      this._plotBins(ctx, b.waveB, WAVE_W, WAVE_H, x + pw * 2, y, pw, h, [64, 150, 243], br);
    } else if (kind === "vector") {
      this._plotBins(ctx, b.vec, VEC, VEC, x, y, w, h, [208, 208, 208], br);
      ctx.strokeStyle = "#e0a03a";
      ctx.beginPath();
      var cx = x + w / 2, cy = y + h / 2;
      var ang = 123 * Math.PI / 180;
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(ang) * w * 0.42, cy - Math.sin(ang) * h * 0.42);
      ctx.stroke();
    } else if (kind === "histogram") {
      var max = 1, i;
      for (i = 0; i < 256; i++) if (b.histY[i] > max) max = b.histY[i];
      ctx.fillStyle = "rgba(208,208,208,0.7)";
      for (i = 0; i < 256; i++) {
        var hh = (b.histY[i] / max) * (h - 4);
        ctx.fillRect(x + i * w / 256, y + h - hh, Math.max(1, w / 256), hh);
      }
    }
    ctx.restore();
  };

  Scopes.prototype._onMove = function (e) {
    var img = readImage(this.state.image);
    if (!img.w) return;
    var r = this.canvas.getBoundingClientRect ? this.canvas.getBoundingClientRect() : { left: 0, top: 0, width: 640, height: 320 };
    var x = Math.floor((e.clientX - r.left) / (r.width || 1) * img.w);
    var y = Math.floor((e.clientY - r.top) / (r.height || 1) * img.h);
    var s = sampleAt(this.state.image, x, y);
    this.state.hover = s;
    this.draw();
  };

  Scopes.prototype._onKey = function (e) {
    if (e.key === "1") this.command("setLayout", { layout: ["waveform"] });
    if (e.key === "2") this.command("setLayout", { layout: ["waveform", "parade"] });
    if (e.key === "3") this.command("setLayout", { layout: ["waveform", "parade", "vector"] });
    if (e.key === "4") this.command("setLayout", { layout: ["waveform", "parade", "vector", "histogram"] });
    if (e.key === "m" || e.key === "M") this.command("setMode", { mode: this.state.mode === "luma" ? "rgb" : "luma" });
  };

  Scopes.prototype.measure = function () {
    var t0 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    this.bins = analyse(this.state.image);
    this.draw();
    var t1 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    return t1 - t0;
  };

  function factory(host) { return new Scopes(host); }
  factory.TEXT = TEXT;
  factory.analyse = analyse;
  factory.sampleAt = sampleAt;
  factory.normalize = normalize;
  factory.readImage = readImage;
  root.DCUI = root.DCUI || {};
  root.DCUI.scopes = factory;
})(typeof globalThis !== "undefined" ? globalThis : this);
