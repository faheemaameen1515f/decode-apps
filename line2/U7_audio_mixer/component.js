(function (root) {
  "use strict";

  var TEXT = {
    track: "Track mixer",
    clip: "Clip mixer",
    master: "Master",
    mute: "M",
    solo: "S",
    arm: "R",
    off: "Off",
    read: "Read",
    latch: "Latch",
    touch: "Touch",
    write: "Write",
    panel: "Audio mixer",
    sends: "Sends",
    inserts: "Inserts"
  };

  var MODES = ["off", "read", "latch", "touch", "write"];
  var FADER_MIN = -60;
  var FADER_MAX = 12;
  var INF_DB = -96;

  function num(v, d) {
    var n = typeof v === "number" ? v : parseFloat(v);
    return isFinite(n) ? n : d;
  }
  function clamp(v, a, b) {
    if (v < a) return a;
    if (v > b) return b;
    return v;
  }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  function dbToY(db) {
    var x = clamp(num(db, 0), FADER_MIN, FADER_MAX);
    if (x <= FADER_MIN) return 1;
    var t = (x - FADER_MIN) / (FADER_MAX - FADER_MIN);
    return 1 - Math.pow(t, 0.65);
  }
  function yToDb(y) {
    var t = 1 - clamp(y, 0, 1);
    var db = FADER_MIN + Math.pow(t, 1 / 0.65) * (FADER_MAX - FADER_MIN);
    if (db <= FADER_MIN + 0.05) return INF_DB;
    return Math.round(db * 10) / 10;
  }
  function formatDb(db) {
    if (db <= FADER_MIN || db <= INF_DB + 0.01) return "-inf";
    var n = Math.round(db * 10) / 10;
    return (n > 0 ? "+" : "") + n.toFixed(1);
  }

  function cleanMeter(raw) {
    var m = raw && typeof raw === "object" ? raw : {};
    var l = clamp(num(m.l, 0), 0, 4);
    var r = clamp(num(m.r, 0), 0, 4);
    var peakL = m.peakL == null ? l : clamp(num(m.peakL, l), 0, 4);
    var peakR = m.peakR == null ? r : clamp(num(m.peakR, r), 0, 4);
    var clip = !!m.clip || l >= 1 || r >= 1;
    return { l: l, r: r, peakL: peakL, peakR: peakR, clip: clip };
  }

  function cleanSend(raw, i) {
    var s = raw && typeof raw === "object" ? raw : {};
    return {
      id: s.id == null ? "send-" + i : String(s.id),
      name: s.name == null ? "Send " + (i + 1) : String(s.name),
      db: clamp(num(s.db, -60), INF_DB, FADER_MAX),
      mute: !!s.mute
    };
  }

  function cleanInsert(raw, i) {
    var s = raw && typeof raw === "object" ? raw : {};
    return {
      id: s.id == null ? "ins-" + i : String(s.id),
      name: s.name == null ? "Slot " + (i + 1) : String(s.name),
      bypass: !!s.bypass
    };
  }

  function cleanStrip(raw, i, master) {
    var s = raw && typeof raw === "object" ? raw : {};
    var sends = Array.isArray(s.sends) ? s.sends.map(cleanSend) : [];
    var inserts = Array.isArray(s.inserts) ? s.inserts.map(cleanInsert) : [];
    var mode = MODES.indexOf(s.automation) >= 0 ? s.automation : "read";
    var db = num(s.faderDb, 0);
    if (db < FADER_MIN) db = INF_DB;
    else db = clamp(db, FADER_MIN, FADER_MAX);
    return {
      id: s.id == null ? (master ? "master" : "t" + i) : String(s.id),
      name: s.name == null ? (master ? TEXT.master : "Track " + (i + 1)) : String(s.name),
      mute: !!s.mute,
      solo: master ? false : !!s.solo,
      arm: master ? false : !!s.arm,
      faderDb: db,
      pan: clamp(num(s.pan, 0), -1, 1),
      automation: mode,
      meter: cleanMeter(s.meter),
      sends: sends,
      inserts: inserts,
      wave: Array.isArray(s.wave) ? s.wave.slice(0, 256).map(function (n) { return clamp(num(n, 0), -1, 1); }) : [],
      keys: Array.isArray(s.keys) ? s.keys.map(function (k) {
        k = k && typeof k === "object" ? k : {};
        return { time: Math.max(0, num(k.time, 0)), param: k.param === "pan" ? "pan" : "fader", value: num(k.value, 0) };
      }).sort(function (a, b) { return a.time - b.time; }) : []
    };
  }

  function addKey(strip, param, time, value) {
    strip.keys.push({ time: Math.max(0, num(time, 0)), param: param === "pan" ? "pan" : "fader", value: value });
    strip.keys.sort(function (a, b) { return a.time - b.time; });
  }

  function readKey(strip, param, time, fallback) {
    if (strip.automation !== "read" || !strip.keys.length) return fallback;
    var prev = null, next = null, i, k;
    for (i = 0; i < strip.keys.length; i++) {
      k = strip.keys[i];
      if (k.param !== param) continue;
      if (k.time <= time) prev = k;
      else { next = k; break; }
    }
    if (!prev && !next) return fallback;
    if (!prev) return next.value;
    if (!next || next.time === prev.time) return prev.value;
    var t = (time - prev.time) / (next.time - prev.time);
    return prev.value + (next.value - prev.value) * t;
  }

  function defaultState() {
    return {
      kind: "track",
      time: 0,
      selected: [],
      tracks: [],
      master: cleanStrip({ id: "master", name: TEXT.master }, 0, true)
    };
  }

  function normalize(input) {
    var d = defaultState();
    var s = input && typeof input === "object" ? input : {};
    d.kind = s.kind === "clip" ? "clip" : "track";
    d.time = Math.max(0, num(s.time, 0));
    var tracks = Array.isArray(s.tracks) ? s.tracks : [];
    var i;
    for (i = 0; i < tracks.length; i++) d.tracks.push(cleanStrip(tracks[i], i, false));
    d.master = cleanStrip(s.master, 0, true);
    d.selected = Array.isArray(s.selected) ? s.selected.map(String) : [];
    return d;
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
    return isFinite(d) && d > 0 ? d : 1;
  }

  function readPaint(node) {
    var out = { ok: "#5cbf74", warn: "#e0a03a", bad: "#ff6b6b", t1: "#d0d0d0", wave: "#5fc2fe" };
    if (!root.getComputedStyle || !node) return out;
    var cs = root.getComputedStyle(node);
    if (!cs || !cs.getPropertyValue) return out;
    function take(name, key) {
      var v = cs.getPropertyValue(name);
      if (v && String(v).trim()) out[key] = String(v).trim();
    }
    take("--ok", "ok");
    take("--warn", "warn");
    take("--bad", "bad");
    take("--t1", "t1");
    take("--wave", "wave");
    return out;
  }

  function rectOf(node) {
    if (node && node.getBoundingClientRect) {
      var r = node.getBoundingClientRect();
      if (r && (r.width || r.height)) return r;
    }
    return { left: 0, top: 0, width: node && node._w ? node._w : 22, height: node && node._h ? node._h : 140 };
  }

  function findStrip(state, id) {
    if (id === "master" || (state.master && state.master.id === id)) return state.master;
    var i;
    for (i = 0; i < state.tracks.length; i++) if (state.tracks[i].id === id) return state.tracks[i];
    return null;
  }

  function Mixer(host, options) {
    this.host = host;
    this.options = options || {};
    this.state = defaultState();
    this.preview = null;
    this.pending = null;
    this.listeners = { change: [] };
    this.drag = null;
    this.focusId = "master";
    this._fromPointer = false;
    this.alive = true;
    this._bound = {};
    this.stripUi = {};
    this._build();
    this._bind();
    this.draw();
  }

  Mixer.prototype.view = function () {
    return this.preview || this.pending || this.state;
  };

  Mixer.prototype._build = function () {
    this.host.innerHTML = "";
    var rootEl = el("div", "dc-mx");
    rootEl.tabIndex = 0;
    rootEl.setAttribute("role", "region");
    rootEl.setAttribute("aria-label", TEXT.panel);
    this.rootEl = rootEl;
    var top = el("div", "dc-mx-top");
    this.btnTrack = el("button", "dc-mx-btn", { type: "button", text: TEXT.track, title: TEXT.track + " (1)" });
    this.btnClip = el("button", "dc-mx-btn", { type: "button", text: TEXT.clip, title: TEXT.clip + " (2)" });
    top.appendChild(this.btnTrack);
    top.appendChild(this.btnClip);
    rootEl.appendChild(top);
    this.body = el("div", "dc-mx-body");
    rootEl.appendChild(this.body);
    this.host.appendChild(rootEl);
  };

  Mixer.prototype._bind = function () {
    var self = this;
    this._bound.down = function (e) { self._onDown(e); };
    this._bound.move = function (e) { self._onMove(e); };
    this._bound.up = function (e) { self._onUp(e); };
    this._bound.key = function (e) { self._onKey(e); };
    this._bound.dbl = function (e) { self._onDbl(e); };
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
    this.rootEl.addEventListener("dblclick", this._bound.dbl);
    this.rootEl.addEventListener("change", this._bound.change);
  };

  Mixer.prototype._unbind = function () {
    this.rootEl.removeEventListener("pointerdown", this._bound.down);
    this.rootEl.removeEventListener("mousedown", this._bound.down);
    if (root.removeEventListener) {
      root.removeEventListener("pointermove", this._bound.move);
      root.removeEventListener("mousemove", this._bound.move);
      root.removeEventListener("pointerup", this._bound.up);
      root.removeEventListener("mouseup", this._bound.up);
    }
    this.rootEl.removeEventListener("keydown", this._bound.key);
    this.rootEl.removeEventListener("dblclick", this._bound.dbl);
    this.rootEl.removeEventListener("change", this._bound.change);
  };

  Mixer.prototype.set = function (state) {
    if (!this.alive) return;
    this.state = normalize(state);
    this.preview = null;
    this.pending = null;
    this.drag = null;
    this.draw();
  };

  Mixer.prototype.get = function () { return clone(this.state); };

  Mixer.prototype.on = function (name, fn) {
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  };

  Mixer.prototype._emit = function (payload) {
    var list = this.listeners.change || [];
    var i;
    for (i = 0; i < list.length; i++) list[i](payload);
  };

  Mixer.prototype.commands = function () {
    return [
      { name: "setKind", label: "Track or clip mixer", keys: "1 / 2", args: { kind: "track" } },
      { name: "select", label: "Select strip", keys: "Click", args: { id: "master" } },
      { name: "setFader", label: "Set fader dB", keys: "Arrows", args: { id: "master", db: 0 } },
      { name: "setPan", label: "Set pan", keys: "", args: { id: "master", pan: 0 } },
      { name: "setMute", label: "Mute", keys: "M", args: { id: "master", mute: true } },
      { name: "setSolo", label: "Solo", keys: "S", args: { id: "", solo: true } },
      { name: "setArm", label: "Arm record", keys: "", args: { id: "", arm: true } },
      { name: "setAutomation", label: "Automation mode", keys: "", args: { id: "", mode: "read" } },
      { name: "setSend", label: "Set send", keys: "", args: { id: "", send: "S1", db: -12 } },
      { name: "setSendMute", label: "Mute send", keys: "", args: { id: "", send: "S1", mute: true } },
      { name: "setInsertBypass", label: "Bypass insert", keys: "", args: { id: "", insert: "I1", bypass: true } },
      { name: "resetFader", label: "Reset fader", keys: "Double-click", args: { id: "master" } },
      { name: "resetPan", label: "Reset pan", keys: "Double-click", args: { id: "master" } }
    ];
  };

  Mixer.prototype._records = function (strip) {
    return strip && (strip.automation === "touch" || strip.automation === "latch" || strip.automation === "write");
  };

  Mixer.prototype.command = function (name, args) {
    if (!this.alive) return this.get();
    args = args || {};
    var before = clone(this.state);
    var s = clone(this.state);
    var strip = findStrip(s, args.id == null ? this.focusId : String(args.id));
    var type = name;
    var extra = clone(args);
    if (name === "setKind") {
      s.kind = args.kind === "clip" ? "clip" : "track";
    } else if (name === "select") {
      s.selected = args.id ? [String(args.id)] : [];
      this.focusId = args.id ? String(args.id) : this.focusId;
    } else if (name === "setFader" && strip) {
      var db = num(args.db, strip.faderDb);
      strip.faderDb = db < FADER_MIN ? INF_DB : clamp(db, FADER_MIN, FADER_MAX);
      if (this._records(strip)) {
        type = "keyframe";
        extra = { id: strip.id, param: "faderDb", time: s.time, value: strip.faderDb, mode: strip.automation };
        addKey(strip, "fader", s.time, strip.faderDb);
      }
    } else if (name === "setPan" && strip) {
      strip.pan = clamp(num(args.pan, strip.pan), -1, 1);
      if (this._records(strip)) {
        type = "keyframe";
        extra = { id: strip.id, param: "pan", time: s.time, value: strip.pan, mode: strip.automation };
        addKey(strip, "pan", s.time, strip.pan);
      }
    } else if (name === "setMute" && strip) {
      strip.mute = !!args.mute;
    } else if (name === "setSolo" && strip && strip.id !== "master") {
      strip.solo = !!args.solo;
    } else if (name === "setArm" && strip && strip.id !== "master") {
      strip.arm = !!args.arm;
    } else if (name === "setAutomation" && strip) {
      strip.automation = MODES.indexOf(args.mode) >= 0 ? args.mode : strip.automation;
    } else if (name === "setSend" && strip) {
      strip.sends.forEach(function (sd) {
        if (sd.id === String(args.send) || sd.name === String(args.send)) {
          sd.db = clamp(num(args.db, sd.db), INF_DB, FADER_MAX);
        }
      });
    } else if (name === "setSendMute" && strip) {
      strip.sends.forEach(function (sd) {
        if (sd.id === String(args.send) || sd.name === String(args.send)) sd.mute = !!args.mute;
      });
    } else if (name === "setInsertBypass" && strip) {
      strip.inserts.forEach(function (ins) {
        if (ins.id === String(args.insert) || ins.name === String(args.insert)) ins.bypass = !!args.bypass;
      });
    } else if (name === "resetFader" && strip) {
      strip.faderDb = 0;
    } else if (name === "resetPan" && strip) {
      strip.pan = 0;
    } else {
      return this.get();
    }
    s = normalize(s);
    this.pending = s;
    this.draw();
    this._emit({ type: type, args: extra, before: before, after: s });
    return clone(s);
  };

  Mixer.prototype.destroy = function () {
    if (!this.alive) return;
    this._unbind();
    this.alive = false;
    this.state = defaultState();
    this.preview = null;
    this.pending = null;
    this.host.innerHTML = "";
    this.listeners = { change: [] };
  };

  Mixer.prototype._ensureStrips = function (v) {
    var ids = v.tracks.map(function (t) { return t.id; }).concat([v.master.id]);
    var key = ids.join("|") + "|" + v.kind;
    if (this._stripKey === key) return;
    this._stripKey = key;
    this.body.innerHTML = "";
    this.stripUi = {};
    var self = this;
    v.tracks.forEach(function (t) { self.body.appendChild(self._makeStrip(t, false)); });
    this.body.appendChild(this._makeStrip(v.master, true));
  };

  Mixer.prototype._makeStrip = function (strip, master) {
    var box = el("div", "dc-mx-strip" + (master ? " master" : ""));
    box.setAttribute("data-strip", strip.id);
    var name = el("div", "dc-mx-name", { text: strip.name });
    var ms = el("div", "dc-mx-ms");
    var mute = el("button", "m", { type: "button", text: TEXT.mute, title: "Mute (M)" });
    mute.setAttribute("data-mute", strip.id);
    ms.appendChild(mute);
    var solo = null, arm = null;
    if (!master) {
      solo = el("button", "s", { type: "button", text: TEXT.solo, title: "Solo (S)" });
      solo.setAttribute("data-solo", strip.id);
      arm = el("button", "r", { type: "button", text: TEXT.arm, title: "Arm" });
      arm.setAttribute("data-arm", strip.id);
      ms.appendChild(solo);
      ms.appendChild(arm);
    }
    var clip = el("div", "dc-mx-clip");
    clip.setAttribute("data-clip", strip.id);
    var wave = el("canvas", "dc-mx-wave");
    wave.setAttribute("data-wave", strip.id);
    wave._w = 64; wave._h = 28;
    var row = el("div", "dc-mx-rowf");
    var meter = el("canvas", "dc-mx-meter");
    meter.setAttribute("data-meter", strip.id);
    meter._w = 18; meter._h = 140;
    var fader = el("div", "dc-mx-fader");
    fader.setAttribute("data-fader", strip.id);
    fader._w = 22; fader._h = 140;
    var cap = el("div", "dc-mx-fader-cap");
    fader.appendChild(cap);
    row.appendChild(meter);
    row.appendChild(fader);
    var db = el("input", "dc-mx-db");
    db.setAttribute("data-db", strip.id);
    db.setAttribute("aria-label", strip.name + " dB");
    var pan = el("div", "dc-mx-pan");
    pan.setAttribute("data-pan", strip.id);
    pan._w = 58; pan._h = 10;
    var pth = el("div", "dc-mx-pan-thumb");
    pan.appendChild(pth);
    var auto = el("select", "dc-mx-auto");
    auto.setAttribute("data-auto", strip.id);
    MODES.forEach(function (m) {
      var opt = document.createElement("option");
      opt.setAttribute("value", m);
      opt.textContent = TEXT[m];
      auto.appendChild(opt);
    });
    var sends = el("div", "dc-mx-send");
    sends.setAttribute("data-sends", strip.id);
    var inserts = el("div", "dc-mx-ins");
    inserts.setAttribute("data-inserts", strip.id);
    box.appendChild(name);
    box.appendChild(ms);
    box.appendChild(clip);
    box.appendChild(wave);
    box.appendChild(row);
    box.appendChild(db);
    box.appendChild(pan);
    box.appendChild(auto);
    box.appendChild(sends);
    box.appendChild(inserts);
    this.stripUi[strip.id] = {
      box: box, name: name, mute: mute, solo: solo, arm: arm, clip: clip,
      meter: meter, wave: wave, fader: fader, cap: cap, db: db, pan: pan, pth: pth,
      auto: auto, sends: sends, inserts: inserts
    };
    return box;
  };

  Mixer.prototype.draw = function () {
    if (!this.alive) return;
    var v = this.view();
    this.btnTrack.setAttribute("aria-pressed", v.kind === "track" ? "true" : "false");
    this.btnClip.setAttribute("aria-pressed", v.kind === "clip" ? "true" : "false");
    this._ensureStrips(v);
    this._anySolo = false;
    v.tracks.forEach(function (t) { if (t.solo) this._anySolo = true; }.bind(this));
    this._paint = readPaint(this.rootEl);
    this._meterBox = { w: 18, h: 140 };
    var ids = Object.keys(this.stripUi);
    if (ids.length && this.stripUi[ids[0]].meter) {
      var box = rectOf(this.stripUi[ids[0]].meter);
      this._meterBox = { w: box.width || 18, h: box.height || 140 };
    }
    var self = this;
    v.tracks.forEach(function (t) { self._drawStrip(t, v); });
    this._drawStrip(v.master, v);
  };

  Mixer.prototype._drawStrip = function (strip, v) {
    var ui = this.stripUi[strip.id];
    if (!ui) return;
    ui.name.textContent = strip.name;
    var silent = this._anySolo && strip.id !== "master" && strip.id !== v.master.id && !strip.solo;
    ui.box.className = "dc-mx-strip" + (strip.id === "master" || strip.id === v.master.id ? " master" : "") +
      (v.selected.indexOf(strip.id) >= 0 ? " sel" : "") + (silent ? " dim" : "");
    ui.mute.setAttribute("aria-pressed", strip.mute ? "true" : "false");
    if (ui.solo) ui.solo.setAttribute("aria-pressed", strip.solo ? "true" : "false");
    if (ui.arm) ui.arm.setAttribute("aria-pressed", strip.arm ? "true" : "false");
    ui.clip.className = "dc-mx-clip" + (strip.meter.clip ? " on" : "");
    this._drawWave(ui.wave, strip.wave, v.kind === "clip");
    var shownDb = readKey(strip, "fader", v.time, strip.faderDb);
    var shownPan = readKey(strip, "pan", v.time, strip.pan);
    ui.cap.style.top = (dbToY(shownDb) * 100) + "%";
    if (document.activeElement !== ui.db) ui.db.value = formatDb(shownDb);
    ui.pth.style.left = ((clamp(shownPan, -1, 1) + 1) / 2 * 100) + "%";
    ui.auto.value = strip.automation;
    ui.sends.innerHTML = "";
    if (!strip.sends.length) ui.sends.textContent = TEXT.sends;
    strip.sends.forEach(function (s) {
      var row = el("div", "dc-mx-send", { text: s.name + " " + formatDb(s.db) + (s.mute ? " M" : "") });
      row.setAttribute("data-send", strip.id + ":" + s.id);
      row.setAttribute("title", s.name);
      ui.sends.appendChild(row);
    });
    ui.inserts.innerHTML = "";
    if (!strip.inserts.length) ui.inserts.textContent = TEXT.inserts;
    strip.inserts.forEach(function (s) {
      var row = el("div", "dc-mx-ins", { text: s.name + (s.bypass ? " (bypass)" : "") });
      row.setAttribute("data-insert", strip.id + ":" + s.id);
      row.setAttribute("title", s.name);
      ui.inserts.appendChild(row);
    });
    this._drawMeter(ui.meter, strip.meter);
  };

  Mixer.prototype._drawWave = function (cv, wave, show) {
    if (!cv) return;
    cv.style.display = show ? "block" : "none";
    if (!show) return;
    var w = 64, h = 28, p = dpr();
    var pw = Math.round(w * p), ph = Math.round(h * p);
    if (cv.width !== pw) cv.width = pw;
    if (cv.height !== ph) cv.height = ph;
    var ctx = cv.getContext("2d");
    if (!ctx) return;
    if (ctx.setTransform) ctx.setTransform(p, 0, 0, p, 0, 0);
    ctx.clearRect(0, 0, w, h);
    if (!ctx.beginPath || !ctx.moveTo || !ctx.lineTo || !ctx.stroke) return;
    ctx.strokeStyle = (this._paint && this._paint.wave) || "#5fc2fe";
    ctx.beginPath();
    var i, x, y, n = wave && wave.length ? wave.length : 0;
    if (!n) {
      ctx.moveTo(0, h / 2);
      ctx.lineTo(w, h / 2);
    } else {
      for (i = 0; i < n; i++) {
        x = n === 1 ? 0 : i / (n - 1) * w;
        y = h / 2 - wave[i] * (h / 2 - 1);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
    }
    ctx.stroke();
  };

  Mixer.prototype._drawMeter = function (cv, meter) {
    var box = this._meterBox || { w: 18, h: 140 };
    var w = box.w;
    var h = box.h;
    var p = dpr();
    var pw = Math.round(w * p);
    var ph = Math.round(h * p);
    if (cv.width !== pw) cv.width = pw;
    if (cv.height !== ph) cv.height = ph;
    var ctx = cv.getContext("2d");
    if (!ctx) return;
    if (ctx.setTransform) ctx.setTransform(p, 0, 0, p, 0, 0);
    ctx.clearRect(0, 0, w, h);
    var paint = this._paint || {};
    function bar(x, level, peak) {
      var lh = clamp(level, 0, 1) * (h - 2);
      var y = h - 1 - lh;
      ctx.fillStyle = level >= 1 ? (paint.bad || "#ff6b6b") : level > 0.8 ? (paint.warn || "#e0a03a") : (paint.ok || "#5cbf74");
      var bw = Math.max(2, (w - 6) / 2);
      ctx.fillRect(x, y, bw, lh);
      var py = h - 1 - clamp(peak, 0, 1) * (h - 2);
      ctx.fillStyle = paint.t1 || "#d0d0d0";
      ctx.fillRect(x, py, bw, 1);
    }
    var gap = Math.max(2, w * 0.12);
    bar(gap / 2, meter.l, meter.peakL);
    bar(w / 2 + gap / 4, meter.r, meter.peakR);
  };

  Mixer.prototype._hit = function (e) {
    var t = e.target;
    while (t && t !== this.rootEl) {
      if (t === this.btnTrack) return { kind: "kind", id: "track" };
      if (t === this.btnClip) return { kind: "kind", id: "clip" };
      if (t.getAttribute) {
        if (t.getAttribute("data-fader")) return { kind: "fader", id: t.getAttribute("data-fader"), node: t };
        if (t.getAttribute("data-pan")) return { kind: "pan", id: t.getAttribute("data-pan"), node: t };
        if (t.getAttribute("data-mute")) return { kind: "mute", id: t.getAttribute("data-mute") };
        if (t.getAttribute("data-solo")) return { kind: "solo", id: t.getAttribute("data-solo") };
        if (t.getAttribute("data-arm")) return { kind: "arm", id: t.getAttribute("data-arm") };
        if (t.getAttribute("data-send")) return { kind: "send", id: t.getAttribute("data-send"), node: t };
        if (t.getAttribute("data-insert")) return { kind: "insert", id: t.getAttribute("data-insert") };
        if (t.getAttribute("data-strip")) return { kind: "strip", id: t.getAttribute("data-strip") };
      }
      t = t.parentNode;
    }
    return null;
  };

  Mixer.prototype._onDown = function (e) {
    if (!this.alive) return;
    if (e.type === "mousedown" && this._fromPointer) return;
    if (e.type === "pointerdown") this._fromPointer = true;
    var hit = this._hit(e);
    if (!hit) return;
    var v = this.view();
    var strip;
    if (hit.kind === "kind") { this.command("setKind", { kind: hit.id }); return; }
    if (hit.kind === "mute") {
      strip = findStrip(v, hit.id);
      this.command("setMute", { id: hit.id, mute: !(strip && strip.mute) });
      return;
    }
    if (hit.kind === "solo") {
      strip = findStrip(v, hit.id);
      this.command("setSolo", { id: hit.id, solo: !(strip && strip.solo) });
      return;
    }
    if (hit.kind === "arm") {
      strip = findStrip(v, hit.id);
      this.command("setArm", { id: hit.id, arm: !(strip && strip.arm) });
      return;
    }
    if (hit.kind === "send") {
      this.preview = clone(this.state);
      this.drag = { hit: hit, before: clone(this.state), moved: false };
      return;
    }
    if (hit.kind === "insert") {
      var ip = hit.id.split(":");
      strip = findStrip(v, ip[0]);
      var ins = strip && strip.inserts.filter(function (s) { return s.id === ip[1]; })[0];
      this.command("setInsertBypass", { id: ip[0], insert: ip[1], bypass: !(ins && ins.bypass) });
      return;
    }
    if (hit.id) {
      this.focusId = hit.id;
      if (hit.kind === "strip") this.command("select", { id: hit.id });
    }
    if (hit.kind === "fader" || hit.kind === "pan") {
      this.preview = clone(this.state);
      this.drag = { hit: hit, before: clone(this.state), moved: false };
      this._applyDrag(e);
    }
  };

  Mixer.prototype._applyDrag = function (e) {
    if (!this.drag || !this.preview) return;
    var hit = this.drag.hit;
    var r = rectOf(hit.node);
    if (hit.kind === "send") {
      var sp = hit.id.split(":");
      var sendStrip = findStrip(this.preview, sp[0]);
      if (!sendStrip) return;
      this.drag.moved = true;
      var sx = (e.clientX - r.left) / (r.width || 1);
      var sdb = FADER_MIN + clamp(sx, 0, 1) * (FADER_MAX - FADER_MIN);
      sendStrip.sends.forEach(function (sd) {
        if (sd.id === sp[1]) sd.db = Math.round(sdb * 10) / 10;
      });
      this.preview = normalize(this.preview);
      this.draw();
      return;
    }
    var strip = findStrip(this.preview, hit.id);
    if (!strip) return;
    this.drag.moved = true;
    if (hit.kind === "fader") {
      var y = (e.clientY - r.top) / (r.height || 1);
      strip.faderDb = yToDb(y);
    } else {
      var x = (e.clientX - r.left) / (r.width || 1);
      strip.pan = clamp(x * 2 - 1, -1, 1);
    }
    this.preview = normalize(this.preview);
    this.draw();
  };

  Mixer.prototype._onMove = function (e) {
    if (!this.drag) return;
    if (e.type === "mousemove" && this._fromPointer) return;
    this._applyDrag(e);
  };

  Mixer.prototype._onUp = function (e) {
    if (e && e.type === "mouseup" && this._fromPointer) { this._fromPointer = false; return; }
    if (e && e.type === "pointerup") this._fromPointer = false;
    if (!this.drag) return;
    var drag = this.drag;
    var after = normalize(this.preview || this.state);
    this.preview = null;
    this.drag = null;
    if (!drag.moved) {
      if (drag.hit.kind === "send") {
        var muteSp = drag.hit.id.split(":");
        var muteStrip = findStrip(this.state, muteSp[0]);
        var muteSend = muteStrip && muteStrip.sends.filter(function (s) { return s.id === muteSp[1]; })[0];
        this.command("setSendMute", { id: muteSp[0], send: muteSp[1], mute: !(muteSend && muteSend.mute) });
        return;
      }
      this.draw();
      return;
    }
    var strip = findStrip(after, drag.hit.kind === "send" ? drag.hit.id.split(":")[0] : drag.hit.id);
    var type = drag.hit.kind;
    var args = { id: drag.hit.kind === "send" ? drag.hit.id.split(":")[0] : drag.hit.id };
    if (drag.hit.kind === "send") {
      args.send = drag.hit.id.split(":")[1];
      var sent = strip && strip.sends.filter(function (s) { return s.id === args.send; })[0];
      if (sent) args.db = sent.db;
    }
    if (strip && this._records(strip) && (drag.hit.kind === "fader" || drag.hit.kind === "pan")) {
      type = "keyframe";
      args = {
        id: strip.id,
        param: drag.hit.kind === "fader" ? "faderDb" : "pan",
        time: after.time,
        value: drag.hit.kind === "fader" ? strip.faderDb : strip.pan,
        mode: strip.automation
      };
      addKey(strip, drag.hit.kind === "fader" ? "fader" : "pan", after.time, args.value);
      after = normalize(after);
      strip = findStrip(after, strip.id);
      if (strip.automation === "touch") {
        var orig = findStrip(drag.before, strip.id);
        if (orig) {
          if (drag.hit.kind === "fader") strip.faderDb = orig.faderDb;
          else strip.pan = orig.pan;
          after = normalize(after);
        }
      }
    }
    this.pending = after;
    this.draw();
    this._emit({ type: type, args: args, before: drag.before, after: after });
  };

  Mixer.prototype._onDbl = function (e) {
    var hit = this._hit(e);
    if (!hit) return;
    if (hit.kind === "fader") this.command("resetFader", { id: hit.id });
    if (hit.kind === "pan") this.command("resetPan", { id: hit.id });
  };

  Mixer.prototype._onField = function (e) {
    var t = e.target;
    if (!t || !t.getAttribute) return;
    var dbId = t.getAttribute("data-db");
    if (dbId) {
      var raw = String(t.value).replace("+", "").replace("-inf", String(INF_DB));
      this.command("setFader", { id: dbId, db: raw });
      return;
    }
    var autoId = t.getAttribute("data-auto");
    if (autoId) this.command("setAutomation", { id: autoId, mode: t.value });
  };

  Mixer.prototype._onKey = function (e) {
    var k = e.key;
    var v = this.state;
    var strip = findStrip(v, this.focusId) || v.master;
    if (k === "Escape") {
      if (this.drag) {
        this.drag = null;
        this.preview = null;
        this.pending = null;
        this.draw();
        if (e.preventDefault) e.preventDefault();
      }
      return;
    }
    if (k === "1") { this.command("setKind", { kind: "track" }); return; }
    if (k === "2") { this.command("setKind", { kind: "clip" }); return; }
    if (k === "m" || k === "M") { this.command("setMute", { id: strip.id, mute: !strip.mute }); return; }
    if ((k === "s" || k === "S") && strip.id !== "master") { this.command("setSolo", { id: strip.id, solo: !strip.solo }); return; }
    if (k === "ArrowUp" || k === "ArrowDown") {
      var step = e.shiftKey ? 0.1 : 0.5;
      this.command("setFader", { id: strip.id, db: (strip.faderDb <= INF_DB ? FADER_MIN : strip.faderDb) + (k === "ArrowUp" ? step : -step) });
      if (e.preventDefault) e.preventDefault();
    }
    if (k === "ArrowLeft" || k === "ArrowRight") {
      var ids = v.tracks.map(function (t) { return t.id; }).concat([v.master.id]);
      var ix = ids.indexOf(this.focusId);
      if (ix < 0) ix = ids.length - 1;
      ix = clamp(ix + (k === "ArrowRight" ? 1 : -1), 0, ids.length - 1);
      this.command("select", { id: ids[ix] });
      if (e.preventDefault) e.preventDefault();
    }
  };

  Mixer.prototype.measureDraw = function () {
    var t0 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    this.draw();
    var t1 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    return t1 - t0;
  };

  function factory(host, options) { return new Mixer(host, options); }
  factory.TEXT = TEXT;
  factory.normalize = normalize;
  factory.dbToY = dbToY;
  factory.yToDb = yToDb;
  factory.defaultState = defaultState;

  root.DCUI = root.DCUI || {};
  root.DCUI.audio_mixer = factory;
})(typeof globalThis !== "undefined" ? globalThis : this);
