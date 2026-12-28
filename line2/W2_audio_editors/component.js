(function (root) {
  "use strict";

  var TEXT = {
    eq: "EQ", compressor: "Compressor", limiter: "Limiter", gate: "Gate",
    reverb: "Reverb", deesser: "De-esser", bypass: "Bypass", preset: "Preset",
    panel: "Audio editors"
  };
  var EFFECTS = ["eq", "compressor", "limiter", "gate", "reverb", "deesser"];
  var NYQUIST = 20000;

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

  function defaultBand(i) {
    var freqs = [80, 200, 500, 1200, 3000, 6000, 10000, 14000];
    return { freq: freqs[i] || 1000, gain: 0, q: 1, type: i === 0 ? "lowshelf" : i === 7 ? "highshelf" : "peak" };
  }

  function defaultState() {
    var bands = [], i;
    for (i = 0; i < 6; i++) bands.push(defaultBand(i));
    return {
      effect: "eq",
      bypass: { eq: false, compressor: false, limiter: false, gate: false, reverb: false, deesser: false },
      eq: { bands: bands },
      compressor: { threshold: -18, ratio: 4, knee: 6, attack: 10, release: 80, makeup: 0, gr: 0 },
      limiter: { ceiling: -1, release: 50, gr: 0 },
      gate: { threshold: -40, range: -60, attack: 5, hold: 20, release: 80, gr: 0 },
      reverb: { size: 0.4, decay: 1.8, mix: 0.2, predelay: 20 },
      deesser: { freq: 6500, threshold: -24, range: -8 },
      spectrum: [],
      preset: "Default"
    };
  }

  function cleanBand(b, i) {
    b = b && typeof b === "object" ? b : {};
    return {
      freq: clamp(num(b.freq, defaultBand(i).freq), 20, NYQUIST),
      gain: clamp(num(b.gain, 0), -24, 24),
      q: clamp(num(b.q, 1), 0.1, 18),
      type: b.type === "lowshelf" || b.type === "highshelf" ? b.type : "peak"
    };
  }

  function normalize(input) {
    var d = defaultState();
    var s = input && typeof input === "object" ? input : {};
    d.effect = EFFECTS.indexOf(s.effect) >= 0 ? s.effect : "eq";
    var bp = s.bypass && typeof s.bypass === "object" ? s.bypass : {};
    EFFECTS.forEach(function (k) { d.bypass[k] = !!bp[k]; });
    var bands = s.eq && Array.isArray(s.eq.bands) ? s.eq.bands : d.eq.bands;
    d.eq.bands = bands.slice(0, 8).map(cleanBand);
    function take(dst, src, keys, mins, maxs) {
      src = src && typeof src === "object" ? src : {};
      keys.forEach(function (k, i) { dst[k] = clamp(num(src[k], dst[k]), mins[i], maxs[i]); });
    }
    take(d.compressor, s.compressor, ["threshold", "ratio", "knee", "attack", "release", "makeup", "gr"],
      [-60, 1, 0, 0.1, 1, -12, 0], [0, 20, 24, 200, 2000, 24, 36]);
    take(d.limiter, s.limiter, ["ceiling", "release", "gr"], [-12, 1, 0], [0, 1000, 36]);
    take(d.gate, s.gate, ["threshold", "range", "attack", "hold", "release", "gr"], [-80, -80, 0.1, 0, 1, 0], [0, 0, 200, 500, 2000, 36]);
    take(d.reverb, s.reverb, ["size", "decay", "mix", "predelay"], [0, 0.1, 0, 0], [1, 10, 1, 200]);
    take(d.deesser, s.deesser, ["freq", "threshold", "range"], [2000, -60, -24], [16000, 0, 0]);
    d.spectrum = Array.isArray(s.spectrum) ? s.spectrum.map(function (v) { return clamp(num(v, 0), 0, 1); }) : [];
    d.preset = s.preset == null ? "Default" : String(s.preset);
    return d;
  }

  function freqToX(f) {
    var a = Math.log(20), b = Math.log(NYQUIST);
    return (Math.log(clamp(f, 20, NYQUIST)) - a) / (b - a);
  }
  function xToFreq(x) {
    var a = Math.log(20), b = Math.log(NYQUIST);
    return Math.exp(a + clamp(x, 0, 1) * (b - a));
  }

  var EQ_FS = 48000;

  function biquadDb(b, freq) {
    var A = Math.pow(10, b.gain / 40);
    var w0 = 2 * Math.PI * clamp(b.freq, 20, EQ_FS * 0.45) / EQ_FS;
    var cos = Math.cos(w0);
    var sin = Math.sin(w0);
    var q = Math.max(0.1, b.q);
    var alpha = sin / (2 * q);
    var b0, b1, b2, a0, a1, a2, two, S;
    if (b.type === "peak") {
      b0 = 1 + alpha * A;
      b1 = -2 * cos;
      b2 = 1 - alpha * A;
      a0 = 1 + alpha / A;
      a1 = -2 * cos;
      a2 = 1 - alpha / A;
    } else if (b.type === "lowshelf") {
      S = clamp(q, 0.1, 1);
      alpha = sin / 2 * Math.sqrt((A + 1 / A) * (1 / S - 1) + 2);
      two = 2 * Math.sqrt(A) * alpha;
      b0 = A * ((A + 1) - (A - 1) * cos + two);
      b1 = 2 * A * ((A - 1) - (A + 1) * cos);
      b2 = A * ((A + 1) - (A - 1) * cos - two);
      a0 = (A + 1) + (A - 1) * cos + two;
      a1 = -2 * ((A - 1) + (A + 1) * cos);
      a2 = (A + 1) + (A - 1) * cos - two;
    } else {
      S = clamp(q, 0.1, 1);
      alpha = sin / 2 * Math.sqrt((A + 1 / A) * (1 / S - 1) + 2);
      two = 2 * Math.sqrt(A) * alpha;
      b0 = A * ((A + 1) + (A - 1) * cos + two);
      b1 = -2 * A * ((A - 1) + (A + 1) * cos);
      b2 = A * ((A + 1) + (A - 1) * cos - two);
      a0 = (A + 1) - (A - 1) * cos + two;
      a1 = 2 * ((A - 1) - (A + 1) * cos);
      a2 = (A + 1) - (A - 1) * cos - two;
    }
    var w = 2 * Math.PI * clamp(freq, 1, EQ_FS * 0.49) / EQ_FS;
    var c1 = Math.cos(w), s1 = Math.sin(w);
    var c2 = Math.cos(2 * w), s2 = Math.sin(2 * w);
    var nr = b0 + b1 * c1 + b2 * c2;
    var ni = -(b1 * s1 + b2 * s2);
    var dr = a0 + a1 * c1 + a2 * c2;
    var di = -(a1 * s1 + a2 * s2);
    var mag = Math.sqrt((nr * nr + ni * ni) / Math.max(1e-20, dr * dr + di * di));
    if (!(mag > 0)) return 0;
    return 20 * Math.log(mag) / Math.LN10;
  }

  function eqGainAt(bands, freq) {
    var g = 0, i;
    for (i = 0; i < bands.length; i++) g += biquadDb(bands[i], freq);
    return g;
  }

  function compOut(cin, c) {
    var t = c.threshold, r = c.ratio, k = c.knee;
    var over = cin - t;
    if (k > 0 && Math.abs(over) < k / 2) {
      var x = over + k / 2;
      over = (x * x) / (2 * k);
      return cin - over * (1 - 1 / r);
    }
    if (cin <= t) return cin;
    return t + (cin - t) / r;
  }

  var PRESETS = {
    Default: null,
    Voice: { effect: "eq", eq: { bands: [
      { freq: 80, gain: -2, q: 0.7, type: "lowshelf" },
      { freq: 250, gain: -1, q: 1, type: "peak" },
      { freq: 3000, gain: 2, q: 1.2, type: "peak" },
      { freq: 10000, gain: 1, q: 0.7, type: "highshelf" }
    ] }, compressor: { threshold: -18, ratio: 2.5, knee: 6, attack: 12, release: 80, makeup: 1, gr: 0 },
      deesser: { freq: 6500, threshold: -22, range: -6 },
      limiter: { ceiling: -1.5, release: 80, gr: 0 },
      gate: { threshold: -48, range: -40, attack: 8, hold: 30, release: 90, gr: 0 },
      reverb: { size: 0.22, decay: 0.7, mix: 0.08, predelay: 12 } },
    Punch: { effect: "compressor", compressor: { threshold: -16, ratio: 3, knee: 4, attack: 8, release: 60, makeup: 2, gr: 0 } }
  };

  function Editor(host) {
    this.host = host;
    this.state = defaultState();
    this.preview = null;
    this.pending = null;
    this.listeners = { change: [] };
    this.drag = null;
    this._fromPointer = false;
    this.alive = true;
    this._bound = {};
    this.fields = {};
    this._build();
    this._bind();
    this.draw();
  }

  Editor.prototype.view = function () { return this.preview || this.pending || this.state; };

  Editor.prototype._build = function () {
    this.host.innerHTML = "";
    this.rootEl = el("div", "dc-ae");
    this.rootEl.tabIndex = 0;
    this.rootEl.setAttribute("aria-label", TEXT.panel);
    this.tabs = el("div", "dc-ae-tabs");
    this.tabBtns = {};
    var self = this;
    EFFECTS.forEach(function (id) {
      var b = el("button", "dc-ae-btn", { type: "button", text: TEXT[id] });
      b.setAttribute("data-effect", id);
      self.tabs.appendChild(b);
      self.tabBtns[id] = b;
    });
    var bar = el("div", "dc-ae-bar");
    this.bypassBtn = el("button", "dc-ae-btn", { type: "button", text: TEXT.bypass });
    this.presetSel = el("select");
    Object.keys(PRESETS).forEach(function (n) {
      var o = document.createElement("option");
      o.setAttribute("value", n);
      o.textContent = n;
      self.presetSel.appendChild(o);
    });
    bar.appendChild(this.bypassBtn);
    bar.appendChild(this.presetSel);
    this.canvas = el("canvas");
    this.canvas._w = 480; this.canvas._h = 220;
    this.knobs = el("div", "dc-ae-knobs");
    this.rootEl.appendChild(this.tabs);
    this.rootEl.appendChild(bar);
    this.rootEl.appendChild(this.canvas);
    this.rootEl.appendChild(this.knobs);
    this.host.appendChild(this.rootEl);
  };

  Editor.prototype._bind = function () {
    var self = this;
    this._bound.down = function (e) { self._onDown(e); };
    this._bound.move = function (e) { self._onMove(e); };
    this._bound.up = function (e) { self._onUp(e); };
    this._bound.key = function (e) { self._onKey(e); };
    this._bound.change = function (e) { self._onField(e); };
    this.rootEl.addEventListener("pointerdown", this._bound.down);
    this.rootEl.addEventListener("mousedown", this._bound.down);
    if (root.addEventListener) {
      root.addEventListener("pointermove", this._bound.move);
      root.addEventListener("mousemove", this._bound.move);
      root.addEventListener("pointerup", this._bound.up);
      root.addEventListener("mouseup", this._bound.up);
    }
    this.rootEl.addEventListener("keydown", this._bound.key);
    this.rootEl.addEventListener("change", this._bound.change);
  };
  Editor.prototype._unbind = function () {
    this.rootEl.removeEventListener("pointerdown", this._bound.down);
    this.rootEl.removeEventListener("mousedown", this._bound.down);
    if (root.removeEventListener) {
      root.removeEventListener("pointermove", this._bound.move);
      root.removeEventListener("mousemove", this._bound.move);
      root.removeEventListener("pointerup", this._bound.up);
      root.removeEventListener("mouseup", this._bound.up);
    }
    this.rootEl.removeEventListener("keydown", this._bound.key);
    this.rootEl.removeEventListener("change", this._bound.change);
  };

  Editor.prototype.set = function (state) {
    if (!this.alive) return;
    this.state = normalize(state);
    this.preview = null;
    this.pending = null;
    this.drag = null;
    this.draw();
  };
  Editor.prototype.get = function () { return clone(this.state); };
  Editor.prototype.on = function (name, fn) {
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  };
  Editor.prototype._commit = function (type, args, after) {
    var before = clone(this.state);
    after = normalize(after);
    this.pending = after;
    this.preview = null;
    this.drag = null;
    this.draw();
    (this.listeners.change || []).forEach(function (fn) {
      fn({ type: type, args: args, before: before, after: after });
    });
  };

  Editor.prototype.commands = function () {
    return [
      { name: "setEffect", label: "Show effect", keys: "1-6", args: { effect: "eq" } },
      { name: "setBypass", label: "Bypass", keys: "B", args: { effect: "eq", bypass: true } },
      { name: "setParam", label: "Set parameter", keys: "", args: { effect: "compressor", key: "ratio", value: 4 } },
      { name: "setBand", label: "Set EQ band", keys: "Drag", args: { index: 0, freq: 1000, gain: 0, q: 1 } },
      { name: "loadPreset", label: "Load preset", keys: "", args: { name: "Default" } }
    ];
  };

  Editor.prototype.command = function (name, args) {
    if (!this.alive) return this.get();
    args = args || {};
    var s = clone(this.state);
    if (name === "setEffect") {
      if (EFFECTS.indexOf(args.effect) >= 0) s.effect = args.effect;
    } else if (name === "setBypass") {
      var ef = EFFECTS.indexOf(args.effect) >= 0 ? args.effect : s.effect;
      s.bypass[ef] = !!args.bypass;
    } else if (name === "setParam") {
      if (s[args.effect] && args.key) s[args.effect][args.key] = args.value;
    } else if (name === "setBand") {
      var i = args.index | 0;
      if (s.eq.bands[i]) {
        if (args.freq != null) s.eq.bands[i].freq = args.freq;
        if (args.gain != null) s.eq.bands[i].gain = args.gain;
        if (args.q != null) s.eq.bands[i].q = args.q;
      }
    } else if (name === "loadPreset") {
      var p = PRESETS[args.name];
      s.preset = args.name || "Default";
      if (p) {
        if (p.effect) s.effect = p.effect;
        if (p.eq) s.eq = p.eq;
        if (p.compressor) s.compressor = Object.assign({}, s.compressor, p.compressor);
        if (p.deesser) s.deesser = Object.assign({}, s.deesser, p.deesser);
        if (p.limiter) s.limiter = Object.assign({}, s.limiter, p.limiter);
        if (p.gate) s.gate = Object.assign({}, s.gate, p.gate);
        if (p.reverb) s.reverb = Object.assign({}, s.reverb, p.reverb);
      }
    } else return this.get();
    this._commit(name, clone(args), s);
    return clone(normalize(s));
  };

  Editor.prototype.destroy = function () {
    if (!this.alive) return;
    this._unbind();
    this.alive = false;
    this.state = defaultState();
    this.host.innerHTML = "";
  };

  Editor.prototype.draw = function () {
    if (!this.alive) return;
    var v = this.view();
    var self = this;
    EFFECTS.forEach(function (id) {
      self.tabBtns[id].setAttribute("aria-pressed", v.effect === id ? "true" : "false");
    });
    this.bypassBtn.setAttribute("aria-pressed", v.bypass[v.effect] ? "true" : "false");
    this.presetSel.value = PRESETS[v.preset] !== undefined || v.preset === "Default" ? v.preset : "Default";
    this._drawCanvas(v);
    this._drawKnobs(v);
  };

  Editor.prototype._drawCanvas = function (v) {
    var w = 480, h = 220;
    var dpr = root.devicePixelRatio > 0 ? root.devicePixelRatio : 1;
    if (this.canvas.width !== Math.round(w * dpr)) this.canvas.width = Math.round(w * dpr);
    if (this.canvas.height !== Math.round(h * dpr)) this.canvas.height = Math.round(h * dpr);
    var ctx = this.canvas.getContext("2d");
    if (!ctx) return;
    if (ctx.setTransform) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#0e0e0e";
    ctx.fillRect(0, 0, w, h);
    if (v.effect === "eq") this._drawEq(ctx, v, w, h);
    else if (v.effect === "compressor" || v.effect === "limiter" || v.effect === "gate") this._drawDyn(ctx, v, w, h);
    else this._drawTime(ctx, v, w, h);
  };

  Editor.prototype._drawEq = function (ctx, v, w, h) {
    var i, x, y, spec = v.spectrum;
    if (spec.length) {
      ctx.fillStyle = "rgba(95,194,254,0.25)";
      for (i = 0; i < spec.length; i++) {
        x = i / spec.length * w;
        y = (1 - spec[i]) * h;
        ctx.fillRect(x, y, Math.max(1, w / spec.length), h - y);
      }
    }
    ctx.strokeStyle = "#303030";
    ctx.beginPath();
    ctx.moveTo(0, h / 2);
    ctx.lineTo(w, h / 2);
    ctx.stroke();
    ctx.strokeStyle = v.bypass.eq ? "#6a6a6a" : "#4096f3";
    ctx.beginPath();
    for (i = 0; i <= 128; i++) {
      var f = xToFreq(i / 128);
      var g = eqGainAt(v.eq.bands, f);
      x = i / 128 * w;
      y = h / 2 - g / 24 * (h / 2 - 8);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
    v.eq.bands.forEach(function (b) {
      x = freqToX(b.freq) * w;
      y = h / 2 - b.gain / 24 * (h / 2 - 8);
      ctx.fillStyle = "#d0d0d0";
      ctx.beginPath();
      ctx.arc(x, y, 5, 0, Math.PI * 2);
      ctx.fill();
    });
  };

  Editor.prototype._drawDyn = function (ctx, v, w, h) {
    ctx.strokeStyle = "#303030";
    ctx.strokeRect(20, 10, w - 50, h - 20);
    ctx.strokeStyle = "#4096f3";
    ctx.beginPath();
    var i, cin, cout, x, y;
    for (i = 0; i <= 60; i++) {
      cin = -60 + i;
      if (v.effect === "compressor") cout = compOut(cin, v.compressor);
      else if (v.effect === "limiter") cout = Math.min(cin, v.limiter.ceiling);
      else cout = cin < v.gate.threshold ? cin + v.gate.range : cin;
      x = 20 + (cin + 60) / 60 * (w - 50);
      y = 10 + (1 - (cout + 60) / 60) * (h - 20);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
    var gr = v.effect === "compressor" ? v.compressor.gr : v.effect === "limiter" ? v.limiter.gr : v.gate.gr;
    ctx.fillStyle = "#5cbf74";
    ctx.fillRect(w - 22, 10, 12, h - 20);
    ctx.fillStyle = "#e0a03a";
    var gh = clamp(gr / 24, 0, 1) * (h - 20);
    ctx.fillRect(w - 22, 10, 12, gh);
  };

  Editor.prototype._drawTime = function (ctx, v, w, h) {
    ctx.strokeStyle = "#4096f3";
    ctx.beginPath();
    var i, x, y;
    if (v.effect === "reverb") {
      for (i = 0; i < w; i++) {
        y = h / 2 + Math.sin(i * 0.08) * (h * 0.3) * Math.exp(-i / (40 + v.reverb.decay * 40)) * v.reverb.mix * 2;
        if (i === 0) ctx.moveTo(i, y); else ctx.lineTo(i, y);
      }
    } else {
      var cx = freqToX(v.deesser.freq) * w;
      if (v.spectrum.length) {
        ctx.strokeStyle = "#5fc2fe";
        ctx.beginPath();
        for (i = 0; i < v.spectrum.length; i++) {
          x = v.spectrum.length === 1 ? 0 : i / (v.spectrum.length - 1) * w;
          y = h - 8 - v.spectrum[i] * (h - 16);
          if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.stroke();
        ctx.strokeStyle = "#4096f3";
      }
      ctx.beginPath();
      ctx.moveTo(cx, 10);
      ctx.lineTo(cx, h - 10);
      ctx.stroke();
      ctx.fillStyle = "rgba(224,160,58,0.3)";
      ctx.fillRect(cx - 20, 10, 40, h - 20);
    }
    ctx.stroke();
  };

  Editor.prototype._drawKnobs = function (v) {
    this.knobs.innerHTML = "";
    this.fields = {};
    var self = this;
    function add(effect, key, label) {
      var row = el("div", "dc-ae-row");
      var lab = el("label", "", { text: label });
      var inp = el("input");
      inp.setAttribute("data-effect", effect);
      inp.setAttribute("data-key", key);
      inp.value = String(Math.round(v[effect][key] * 100) / 100);
      row.appendChild(lab);
      row.appendChild(inp);
      self.knobs.appendChild(row);
    }
    if (v.effect === "eq") {
      v.eq.bands.forEach(function (b, i) {
        addBand(i, "freq", "F" + (i + 1));
        addBand(i, "gain", "G" + (i + 1));
      });
    } else if (v.effect === "compressor") {
      ["threshold", "ratio", "knee", "attack", "release", "makeup"].forEach(function (k) { add("compressor", k, k); });
    } else if (v.effect === "limiter") {
      ["ceiling", "release"].forEach(function (k) { add("limiter", k, k); });
    } else if (v.effect === "gate") {
      ["threshold", "range", "attack", "hold", "release"].forEach(function (k) { add("gate", k, k); });
    } else if (v.effect === "reverb") {
      ["size", "decay", "mix", "predelay"].forEach(function (k) { add("reverb", k, k); });
    } else {
      ["freq", "threshold", "range"].forEach(function (k) { add("deesser", k, k); });
    }
    function addBand(i, key, label) {
      var row = el("div", "dc-ae-row");
      row.appendChild(el("label", "", { text: label }));
      var inp = el("input");
      inp.setAttribute("data-band", String(i));
      inp.setAttribute("data-key", key);
      inp.value = String(Math.round(v.eq.bands[i][key] * 100) / 100);
      row.appendChild(inp);
      self.knobs.appendChild(row);
    }
  };

  Editor.prototype._onDown = function (e) {
    if (!this.alive) return;
    if (e.type === "mousedown" && this._fromPointer) return;
    if (e.type === "pointerdown") this._fromPointer = true;
    var t = e.target;
    if (t && t.getAttribute && t.getAttribute("data-effect") && t.tagName === "BUTTON") {
      this.command("setEffect", { effect: t.getAttribute("data-effect") });
      return;
    }
    if (t === this.bypassBtn) {
      this.command("setBypass", { effect: this.state.effect, bypass: !this.state.bypass[this.state.effect] });
      return;
    }
    if (this.view().effect !== "eq") return;
    var r = this.canvas.getBoundingClientRect ? this.canvas.getBoundingClientRect() : { left: 0, top: 0, width: 480, height: 220 };
    var x = (e.clientX - r.left) / (r.width || 1);
    var y = (e.clientY - r.top) / (r.height || 1);
    var v = this.view();
    var best = -1, bd = 0.06, i, dx, dy, d;
    v.eq.bands.forEach(function (b, idx) {
      dx = freqToX(b.freq) - x;
      dy = (0.5 - b.gain / 48) - y;
      d = Math.sqrt(dx * dx + dy * dy);
      if (d < bd) { bd = d; best = idx; }
    });
    if (best < 0) return;
    this.preview = clone(this.state);
    this.drag = { index: best, before: clone(this.state), moved: false };
    this._applyDrag(e);
  };

  Editor.prototype._applyDrag = function (e) {
    if (!this.drag || !this.preview) return;
    var r = this.canvas.getBoundingClientRect ? this.canvas.getBoundingClientRect() : { left: 0, top: 0, width: 480, height: 220 };
    var x = (e.clientX - r.left) / (r.width || 1);
    var y = (e.clientY - r.top) / (r.height || 1);
    var b = this.preview.eq.bands[this.drag.index];
    if (e.altKey) {
      b.q = clamp(0.1 + (1 - y) * 17.9, 0.1, 18);
    } else {
      b.freq = xToFreq(x);
      b.gain = clamp((0.5 - y) * 48, -24, 24);
    }
    this.drag.moved = true;
    this.preview = normalize(this.preview);
    this.draw();
  };
  Editor.prototype._onMove = function (e) {
    if (!this.drag) return;
    if (e.type === "mousemove" && this._fromPointer) return;
    this._applyDrag(e);
  };
  Editor.prototype._onUp = function (e) {
    if (e && e.type === "mouseup" && this._fromPointer) { this._fromPointer = false; return; }
    if (e && e.type === "pointerup") this._fromPointer = false;
    if (!this.drag) return;
    var drag = this.drag;
    var after = normalize(this.preview || this.state);
    this.preview = null;
    this.drag = null;
    if (!drag.moved) { this.draw(); return; }
    this.pending = after;
    this.draw();
    (this.listeners.change || []).forEach(function (fn) {
      fn({ type: "eqBand", args: { index: drag.index }, before: drag.before, after: after });
    });
  };
  Editor.prototype._onField = function (e) {
    var t = e.target;
    if (!t || !t.getAttribute) return;
    if (t === this.presetSel) { this.command("loadPreset", { name: t.value }); return; }
    if (t.getAttribute("data-band") != null) {
      var args = { index: t.getAttribute("data-band") | 0 };
      args[t.getAttribute("data-key")] = t.value;
      this.command("setBand", args);
      return;
    }
    if (t.getAttribute("data-effect")) {
      this.command("setParam", { effect: t.getAttribute("data-effect"), key: t.getAttribute("data-key"), value: t.value });
    }
  };
  Editor.prototype._onKey = function (e) {
    if (e.key === "Escape" && this.drag) {
      this.drag = null; this.preview = null; this.pending = null; this.draw();
      return;
    }
    if (e.key === "b" || e.key === "B") this.command("setBypass", { effect: this.state.effect, bypass: !this.state.bypass[this.state.effect] });
    var n = e.key | 0;
    if (n >= 1 && n <= 6) this.command("setEffect", { effect: EFFECTS[n - 1] });
  };

  Editor.prototype.measureDraw = function () {
    var t0 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    this.draw();
    var t1 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    return t1 - t0;
  };

  function factory(host) { return new Editor(host); }
  factory.TEXT = TEXT;
  factory.normalize = normalize;
  factory.eqGainAt = eqGainAt;
  factory.compOut = compOut;
  factory.freqToX = freqToX;
  factory.xToFreq = xToFreq;
  factory.defaultState = defaultState;
  root.DCUI = root.DCUI || {};
  root.DCUI.audio_editors = factory;
})(typeof globalThis !== "undefined" ? globalThis : this);
