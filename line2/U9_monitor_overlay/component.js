(function (root) {
  "use strict";

  var TEXT = {
    select: "Select",
    crop: "Crop",
    mask: "Mask",
    pen: "Pen",
    hand: "Hand",
    grid: "Grid",
    rulers: "Rulers",
    safe: "Safe",
    shorts: "Shorts",
    snap: "Snap",
    trim: "Trim",
    panel: "Monitor overlay"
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

  function cleanPoint(p) {
    p = p && typeof p === "object" ? p : {};
    return {
      x: num(p.x, 0), y: num(p.y, 0),
      inX: num(p.inX, num(p.x, 0)), inY: num(p.inY, num(p.y, 0)),
      outX: num(p.outX, num(p.x, 0)), outY: num(p.outY, num(p.y, 0))
    };
  }

  function cleanMask(raw, i) {
    var s = raw && typeof raw === "object" ? raw : {};
    var type = s.type === "ellipse" || s.type === "pen" ? s.type : "rect";
    var pts = Array.isArray(s.points) ? s.points.map(cleanPoint) : [];
    return {
      id: s.id == null ? "mask-" + i : String(s.id),
      name: s.name == null ? "Mask " + (i + 1) : String(s.name),
      type: type,
      closed: s.closed !== false,
      x: num(s.x, 0.25), y: num(s.y, 0.25),
      w: Math.max(0.01, num(s.w, 0.5)), h: Math.max(0.01, num(s.h, 0.5)),
      points: pts
    };
  }

  function cleanPicture(p) {
    if (!p || typeof p !== "object") return null;
    var w = Math.max(0, num(p.width, 0) | 0);
    var h = Math.max(0, num(p.height, 0) | 0);
    var data = p.data;
    if (!data || !w || !h || data.length < w * h * 3) return null;
    return {
      width: w,
      height: h,
      data: data,
      bytes: p.bytes !== false,
      channels: p.channels === 4 ? 4 : 3
    };
  }

  function defaultState() {
    return {
      compW: 1920, compH: 1080,
      zoom: 1, panX: 0, panY: 0,
      tool: "select",
      time: 0,
      transform: { x: 0.5, y: 0.5, scaleX: 1, scaleY: 1, rotation: 0, anchorX: 0.5, anchorY: 0.5 },
      bounds: { w: 0.4, h: 0.4 },
      crop: { l: 0, t: 0, r: 1, b: 1 },
      masks: [],
      motion: [],
      guides: [],
      grid: 0.1,
      show: { rulers: true, grid: false, safe169: true, safeShorts: false, snap: true },
      trim: { enabled: false, cut: 0.5, outPicture: null, inPicture: null },
      picture: null,
      shuttle: { rate: 0 }
    };
  }

  function normalize(input) {
    var d = defaultState();
    var s = input && typeof input === "object" ? input : {};
    d.compW = Math.max(1, num(s.compW, 1920));
    d.compH = Math.max(1, num(s.compH, 1080));
    d.zoom = clamp(num(s.zoom, 1), 0.05, 32);
    d.panX = num(s.panX, 0);
    d.panY = num(s.panY, 0);
    d.tool = ["select", "crop", "mask", "pen", "hand"].indexOf(s.tool) >= 0 ? s.tool : "select";
    d.time = Math.max(0, num(s.time, 0));
    var t = s.transform && typeof s.transform === "object" ? s.transform : {};
    d.transform = {
      x: num(t.x, 0.5), y: num(t.y, 0.5),
      scaleX: Math.max(0.01, num(t.scaleX, 1)),
      scaleY: Math.max(0.01, num(t.scaleY, 1)),
      rotation: num(t.rotation, 0),
      anchorX: num(t.anchorX, 0.5),
      anchorY: num(t.anchorY, 0.5)
    };
    var bd = s.bounds && typeof s.bounds === "object" ? s.bounds : {};
    d.bounds = { w: Math.max(0.01, num(bd.w, 0.4)), h: Math.max(0.01, num(bd.h, 0.4)) };
    var c = s.crop && typeof s.crop === "object" ? s.crop : {};
    d.crop = {
      l: clamp(num(c.l, 0), 0, 1), t: clamp(num(c.t, 0), 0, 1),
      r: clamp(num(c.r, 1), 0, 1), b: clamp(num(c.b, 1), 0, 1)
    };
    if (d.crop.l > d.crop.r) { var tmp = d.crop.l; d.crop.l = d.crop.r; d.crop.r = tmp; }
    if (d.crop.t > d.crop.b) { tmp = d.crop.t; d.crop.t = d.crop.b; d.crop.b = tmp; }
    d.masks = Array.isArray(s.masks) ? s.masks.map(cleanMask) : [];
    d.motion = Array.isArray(s.motion) ? s.motion.map(function (k) {
      k = k && typeof k === "object" ? k : {};
      return { t: Math.max(0, num(k.t, 0)), x: num(k.x, 0.5), y: num(k.y, 0.5) };
    }).sort(function (a, b) { return a.t - b.t; }) : [];
    d.guides = Array.isArray(s.guides) ? s.guides.map(function (g, i) {
      g = g && typeof g === "object" ? g : {};
      return { id: g.id == null ? "g" + i : String(g.id), axis: g.axis === "h" ? "h" : "v", pos: clamp(num(g.pos, 0.5), 0, 1) };
    }) : [];
    d.grid = Math.max(0.01, num(s.grid, 0.1));
    var sh = s.show && typeof s.show === "object" ? s.show : {};
    d.show = {
      rulers: sh.rulers !== false,
      grid: !!sh.grid,
      safe169: sh.safe169 !== false,
      safeShorts: !!sh.safeShorts,
      snap: sh.snap !== false
    };
    var tr = s.trim && typeof s.trim === "object" ? s.trim : {};
    d.trim = {
      enabled: !!tr.enabled,
      cut: clamp(num(tr.cut, 0.5), 0, 1),
      outPicture: cleanPicture(tr.outPicture),
      inPicture: cleanPicture(tr.inPicture)
    };
    d.picture = cleanPicture(s.picture);
    var st = s.shuttle && typeof s.shuttle === "object" ? s.shuttle : {};
    d.shuttle = { rate: clamp(num(st.rate, 0), -8, 8) };
    return d;
  }

  function Overlay(host) {
    this.host = host;
    this.state = defaultState();
    this.preview = null;
    this.pending = null;
    this.listeners = { change: [] };
    this.drag = null;
    this._fromPointer = false;
    this.alive = true;
    this._bound = {};
    this._build();
    this._bind();
    this.draw();
  }

  Overlay.prototype.view = function () { return this.preview || this.pending || this.state; };

  Overlay.prototype._build = function () {
    this.host.innerHTML = "";
    var rootEl = el("div", "dc-mo");
    rootEl.tabIndex = 0;
    rootEl.setAttribute("aria-label", TEXT.panel);
    this.rootEl = rootEl;
    var bar = el("div", "dc-mo-bar");
    this.btns = {};
    var self = this;
    ["select", "crop", "mask", "pen", "hand", "grid", "rulers", "safe", "shorts", "snap", "trim"].forEach(function (id) {
      var b = el("button", "dc-mo-btn", { type: "button", text: TEXT[id], title: TEXT[id] });
      b.setAttribute("data-tool", id);
      bar.appendChild(b);
      self.btns[id] = b;
    });
    this.canvas = el("canvas");
    this.hud = el("div", "dc-mo-hud");
    rootEl.appendChild(this.canvas);
    rootEl.appendChild(bar);
    rootEl.appendChild(this.hud);
    this.host.appendChild(rootEl);
  };

  Overlay.prototype._bind = function () {
    var self = this;
    this._bound.down = function (e) { self._onDown(e); };
    this._bound.move = function (e) { self._onMove(e); };
    this._bound.up = function (e) { self._onUp(e); };
    this._bound.key = function (e) { self._onKey(e); };
    this._bound.wheel = function (e) { self._onWheel(e); };
    this.rootEl.addEventListener("pointerdown", this._bound.down);
    this.rootEl.addEventListener("mousedown", this._bound.down);
    if (root.addEventListener) {
      root.addEventListener("pointermove", this._bound.move);
      root.addEventListener("mousemove", this._bound.move);
      root.addEventListener("pointerup", this._bound.up);
      root.addEventListener("mouseup", this._bound.up);
    }
    this.rootEl.addEventListener("keydown", this._bound.key);
    this.rootEl.addEventListener("wheel", this._bound.wheel);
  };

  Overlay.prototype._unbind = function () {
    this.rootEl.removeEventListener("pointerdown", this._bound.down);
    this.rootEl.removeEventListener("mousedown", this._bound.down);
    if (root.removeEventListener) {
      root.removeEventListener("pointermove", this._bound.move);
      root.removeEventListener("mousemove", this._bound.move);
      root.removeEventListener("pointerup", this._bound.up);
      root.removeEventListener("mouseup", this._bound.up);
    }
    this.rootEl.removeEventListener("keydown", this._bound.key);
    this.rootEl.removeEventListener("wheel", this._bound.wheel);
  };

  Overlay.prototype.set = function (state) {
    if (!this.alive) return;
    this.state = normalize(state);
    this.preview = null;
    this.pending = null;
    this.drag = null;
    this.draw();
  };
  Overlay.prototype.get = function () { return clone(this.state); };
  Overlay.prototype.on = function (name, fn) {
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  };
  Overlay.prototype._emit = function (p) {
    (this.listeners.change || []).forEach(function (fn) { fn(p); });
  };
  Overlay.prototype._commit = function (type, args, after) {
    var before = clone(this.state);
    after = normalize(after);
    this.pending = after;
    this.preview = null;
    this.drag = null;
    this.draw();
    this._emit({ type: type, args: args, before: before, after: after });
  };

  Overlay.prototype.commands = function () {
    return [
      { name: "setTool", label: "Set tool", keys: "V C M P H", args: { tool: "select" } },
      { name: "setView", label: "Zoom and pan", keys: "Wheel", args: { zoom: 1, panX: 0, panY: 0 } },
      { name: "setTransform", label: "Set transform", keys: "Drag", args: { x: 0.5, y: 0.5 } },
      { name: "setCrop", label: "Set crop", keys: "Drag", args: { l: 0, t: 0, r: 1, b: 1 } },
      { name: "addMask", label: "Add mask", keys: "", args: { type: "rect" } },
      { name: "setMask", label: "Set mask", keys: "", args: { id: "", mask: {} } },
      { name: "addPenPoint", label: "Add pen point", keys: "Click", args: { x: 0.5, y: 0.5 } },
      { name: "addGuide", label: "Add guide", keys: "", args: { axis: "v", pos: 0.5 } },
      { name: "setGuide", label: "Move guide", keys: "Drag", args: { id: "", pos: 0.5 } },
      { name: "setShow", label: "Toggle overlay", keys: "", args: { grid: false } },
      { name: "setTrim", label: "Trim monitor", keys: "", args: { enabled: true, cut: 0.5 } },
      { name: "shuttle", label: "JKL shuttle", keys: "J K L", args: { key: "k" } },
      { name: "setTime", label: "Set time", keys: "", args: { time: 0 } }
    ];
  };

  Overlay.prototype.command = function (name, args) {
    if (!this.alive) return this.get();
    args = args || {};
    var s = clone(this.state);
    if (name === "setTool") {
      if (["select", "crop", "mask", "pen", "hand"].indexOf(args.tool) >= 0) s.tool = args.tool;
    } else if (name === "setView") {
      if (args.zoom != null) s.zoom = args.zoom;
      if (args.panX != null) s.panX = args.panX;
      if (args.panY != null) s.panY = args.panY;
    } else if (name === "setTransform") {
      Object.keys(s.transform).forEach(function (k) {
        if (args[k] != null) s.transform[k] = args[k];
      });
    } else if (name === "setCrop") {
      ["l", "t", "r", "b"].forEach(function (k) { if (args[k] != null) s.crop[k] = args[k]; });
    } else if (name === "addMask") {
      s.masks.push(cleanMask({ type: args.type || "rect", name: args.name }, s.masks.length));
    } else if (name === "setMask") {
      s.masks = s.masks.map(function (m) {
        if (m.id !== String(args.id)) return m;
        return cleanMask(Object.assign({}, m, args.mask || {}), 0);
      });
    } else if (name === "addPenPoint") {
      var pen = null, i;
      for (i = 0; i < s.masks.length; i++) if (s.masks[i].type === "pen") pen = s.masks[i];
      if (!pen) {
        pen = cleanMask({ type: "pen", points: [] }, s.masks.length);
        s.masks.push(pen);
      }
      var pt = cleanPoint({ x: args.x, y: args.y });
      var prev = pen.points.length ? pen.points[pen.points.length - 1] : null;
      var hx = 0.04, hy = 0;
      if (prev) {
        var dx = pt.x - prev.x, dy = pt.y - prev.y;
        var len = Math.sqrt(dx * dx + dy * dy) || 1;
        hx = dx / len * 0.04;
        hy = dy / len * 0.04;
        if (prev.outX === prev.x && prev.outY === prev.y) {
          prev.outX = clamp(prev.x + hx, 0, 1);
          prev.outY = clamp(prev.y + hy, 0, 1);
        }
      }
      pt.inX = clamp(pt.x - hx, 0, 1);
      pt.inY = clamp(pt.y - hy, 0, 1);
      pt.outX = clamp(pt.x + hx, 0, 1);
      pt.outY = clamp(pt.y + hy, 0, 1);
      pen.points.push(pt);
    } else if (name === "addGuide") {
      s.guides.push({ id: "g" + s.guides.length, axis: args.axis === "h" ? "h" : "v", pos: args.pos });
    } else if (name === "setGuide") {
      s.guides.forEach(function (g) { if (g.id === String(args.id)) g.pos = args.pos; });
    } else if (name === "setShow") {
      Object.keys(s.show).forEach(function (k) { if (args[k] != null) s.show[k] = !!args[k]; });
    } else if (name === "setTrim") {
      if (args.enabled != null) s.trim.enabled = !!args.enabled;
      if (args.cut != null) s.trim.cut = args.cut;
    } else if (name === "shuttle") {
      var key = String(args.key || "k").toLowerCase();
      if (key === "k") s.shuttle.rate = 0;
      else if (key === "l") s.shuttle.rate = s.shuttle.rate <= 0 ? 1 : Math.min(8, s.shuttle.rate * 2);
      else if (key === "j") s.shuttle.rate = s.shuttle.rate >= 0 ? -1 : Math.max(-8, s.shuttle.rate * 2);
    } else if (name === "setTime") {
      s.time = args.time;
    } else return this.get();
    this._commit(name, clone(args), s);
    return clone(normalize(s));
  };

  Overlay.prototype.destroy = function () {
    if (!this.alive) return;
    this._unbind();
    this.alive = false;
    this.state = defaultState();
    this.host.innerHTML = "";
    this.listeners = { change: [] };
  };

  Overlay.prototype._size = function () {
    var r = this.rootEl.getBoundingClientRect ? this.rootEl.getBoundingClientRect() : null;
    var w = r && r.width ? r.width : 640;
    var h = r && r.height ? r.height : 360;
    return { w: Math.max(1, w), h: Math.max(1, h) };
  };

  Overlay.prototype._map = function (v) {
    var sz = this._size();
    var fit = Math.min(sz.w / v.compW, sz.h / v.compH) * v.zoom;
    var dw = v.compW * fit;
    var dh = v.compH * fit;
    var ox = (sz.w - dw) / 2 + v.panX;
    var oy = (sz.h - dh) / 2 + v.panY;
    return { sz: sz, fit: fit, dw: dw, dh: dh, ox: ox, oy: oy };
  };

  Overlay.prototype.toScreen = function (x, y, v) {
    var m = this._map(v || this.view());
    return { x: m.ox + x * m.dw, y: m.oy + y * m.dh };
  };
  Overlay.prototype.toComp = function (sx, sy, v) {
    var m = this._map(v || this.view());
    return { x: (sx - m.ox) / m.dw, y: (sy - m.oy) / m.dh };
  };

  Overlay.prototype.draw = function () {
    if (!this.alive) return;
    var v = this.view();
    var m = this._map(v);
    var dpr = root.devicePixelRatio > 0 ? root.devicePixelRatio : 1;
    var cw = Math.round(m.sz.w * dpr);
    var ch = Math.round(m.sz.h * dpr);
    if (this.canvas.width !== cw) this.canvas.width = cw;
    if (this.canvas.height !== ch) this.canvas.height = ch;
    var ctx = this.canvas.getContext("2d");
    if (!ctx) return;
    if (ctx.setTransform) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, m.sz.w, m.sz.h);
    if (v.picture) this._paintPicture(ctx, v.picture, m.ox, m.oy, m.dw, m.dh);
    this._drawPictureFrame(ctx, m, v);
    if (v.show.grid) this._drawGrid(ctx, m, v);
    if (v.show.safe169) this._drawSafe169(ctx, m);
    if (v.show.safeShorts) this._drawSafeShorts(ctx, m);
    this._drawGuides(ctx, m, v);
    this._drawSnap(ctx, m);
    this._drawMotion(ctx, v);
    this._drawMasks(ctx, v);
    if (v.tool === "crop" || v.crop.l > 0 || v.crop.t > 0 || v.crop.r < 1 || v.crop.b < 1) this._drawCrop(ctx, v);
    this._drawTransform(ctx, v);
    if (v.trim.enabled) this._drawTrim(ctx, m, v);
    if (v.show.rulers) this._drawRulers(ctx, m);
    this._drawButtons(v);
    this.hud.textContent = Math.round(v.zoom * 100) + "%  " + (v.shuttle.rate === 0 ? "K" : (v.shuttle.rate > 0 ? "L" : "J") + " x" + Math.abs(v.shuttle.rate));
  };

  Overlay.prototype._drawPictureFrame = function (ctx, m, v) {
    ctx.strokeStyle = "#303030";
    ctx.strokeRect(m.ox, m.oy, m.dw, m.dh);
    if (v.trim.enabled) {
      ctx.fillStyle = "rgba(0,0,0,0.15)";
      ctx.fillRect(m.ox, m.oy, m.dw * v.trim.cut, m.dh);
    }
  };

  Overlay.prototype._drawGrid = function (ctx, m, v) {
    ctx.strokeStyle = "rgba(176,176,176,0.25)";
    ctx.beginPath();
    var x, y;
    for (x = 0; x <= 1.0001; x += v.grid) {
      ctx.moveTo(m.ox + x * m.dw, m.oy);
      ctx.lineTo(m.ox + x * m.dw, m.oy + m.dh);
    }
    for (y = 0; y <= 1.0001; y += v.grid) {
      ctx.moveTo(m.ox, m.oy + y * m.dh);
      ctx.lineTo(m.ox + m.dw, m.oy + y * m.dh);
    }
    ctx.stroke();
  };

  Overlay.prototype._drawSafe169 = function (ctx, m) {
    ctx.strokeStyle = "#e0a03a";
    ctx.strokeRect(m.ox + m.dw * 0.05, m.oy + m.dh * 0.05, m.dw * 0.9, m.dh * 0.9);
    ctx.strokeStyle = "#ff6b6b";
    ctx.strokeRect(m.ox + m.dw * 0.1, m.oy + m.dh * 0.1, m.dw * 0.8, m.dh * 0.8);
    if (ctx.fillText) {
      ctx.fillStyle = "#e0a03a";
      ctx.fillText("Action", m.ox + m.dw * 0.05 + 4, m.oy + m.dh * 0.05 + 12);
      ctx.fillStyle = "#ff6b6b";
      ctx.fillText("Title", m.ox + m.dw * 0.1 + 4, m.oy + m.dh * 0.1 + 12);
    }
  };

  Overlay.prototype._drawSafeShorts = function (ctx, m) {
    var w = m.dh * 9 / 16;
    var x = m.ox + (m.dw - w) / 2;
    ctx.strokeStyle = "#4096f3";
    ctx.strokeRect(x, m.oy, w, m.dh);
    ctx.strokeRect(x + w * 0.06, m.oy + m.dh * 0.08, w * 0.88, m.dh * 0.72);
    if (ctx.fillText) {
      ctx.fillStyle = "#4096f3";
      ctx.fillText("9:16", x + 4, m.oy + 12);
    }
  };

  Overlay.prototype._drawSnap = function (ctx, m) {
    if (!this.drag) return;
    ctx.strokeStyle = "#5fc2fe";
    if (this.drag.snapX != null) {
      ctx.beginPath();
      ctx.moveTo(m.ox + this.drag.snapX * m.dw, m.oy);
      ctx.lineTo(m.ox + this.drag.snapX * m.dw, m.oy + m.dh);
      ctx.stroke();
    }
    if (this.drag.snapY != null) {
      ctx.beginPath();
      ctx.moveTo(m.ox, m.oy + this.drag.snapY * m.dh);
      ctx.lineTo(m.ox + m.dw, m.oy + this.drag.snapY * m.dh);
      ctx.stroke();
    }
  };

  Overlay.prototype._drawGuides = function (ctx, m, v) {
    ctx.strokeStyle = "#5fc2fe";
    v.guides.forEach(function (g) {
      ctx.beginPath();
      if (g.axis === "v") {
        ctx.moveTo(m.ox + g.pos * m.dw, m.oy);
        ctx.lineTo(m.ox + g.pos * m.dw, m.oy + m.dh);
      } else {
        ctx.moveTo(m.ox, m.oy + g.pos * m.dh);
        ctx.lineTo(m.ox + m.dw, m.oy + g.pos * m.dh);
      }
      ctx.stroke();
    });
  };

  Overlay.prototype._drawMotion = function (ctx, v) {
    if (!v.motion.length) return;
    var self = this;
    ctx.strokeStyle = "#4096f3";
    ctx.beginPath();
    v.motion.forEach(function (k, i) {
      var p = self.toScreen(k.x, k.y, v);
      if (i === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    });
    ctx.stroke();
    v.motion.forEach(function (k) {
      var p = self.toScreen(k.x, k.y, v);
      ctx.fillStyle = Math.abs(k.t - v.time) < 1e-4 ? "#f0f000" : "#4096f3";
      ctx.fillRect(p.x - 3, p.y - 3, 6, 6);
    });
  };

  Overlay.prototype._drawMasks = function (ctx, v) {
    var self = this;
    v.masks.forEach(function (mask) {
      ctx.strokeStyle = "#f0f000";
      if (mask.type === "rect") {
        var a = self.toScreen(mask.x, mask.y, v);
        var b = self.toScreen(mask.x + mask.w, mask.y + mask.h, v);
        ctx.strokeRect(a.x, a.y, b.x - a.x, b.y - a.y);
      } else if (mask.type === "ellipse") {
        var c = self.toScreen(mask.x + mask.w / 2, mask.y + mask.h / 2, v);
        var rx = Math.abs(self.toScreen(mask.x + mask.w, mask.y, v).x - self.toScreen(mask.x, mask.y, v).x) / 2;
        var ry = Math.abs(self.toScreen(mask.x, mask.y + mask.h, v).y - self.toScreen(mask.x, mask.y, v).y) / 2;
        ctx.beginPath();
        if (ctx.ellipse) ctx.ellipse(c.x, c.y, Math.max(1, rx), Math.max(1, ry), 0, 0, Math.PI * 2);
        else ctx.arc(c.x, c.y, Math.max(rx, ry), 0, Math.PI * 2);
        ctx.stroke();
      } else if (mask.points.length) {
        ctx.beginPath();
        mask.points.forEach(function (p, i) {
          var s = self.toScreen(p.x, p.y, v);
          if (i === 0) ctx.moveTo(s.x, s.y);
          else {
            var prev = mask.points[i - 1];
            var c1 = self.toScreen(prev.outX, prev.outY, v);
            var c2 = self.toScreen(p.inX, p.inY, v);
            ctx.bezierCurveTo(c1.x, c1.y, c2.x, c2.y, s.x, s.y);
          }
        });
        if (mask.closed && mask.points.length > 2) ctx.closePath();
        ctx.stroke();
        mask.points.forEach(function (p) {
          var s = self.toScreen(p.x, p.y, v);
          ctx.fillStyle = "#f0f000";
          ctx.fillRect(s.x - 3, s.y - 3, 6, 6);
        });
      }
    });
  };

  Overlay.prototype._drawCrop = function (ctx, v) {
    var a = this.toScreen(v.crop.l, v.crop.t, v);
    var b = this.toScreen(v.crop.r, v.crop.b, v);
    ctx.strokeStyle = "#d0d0d0";
    ctx.strokeRect(a.x, a.y, b.x - a.x, b.y - a.y);
  };

  Overlay.prototype._box = function (v) {
    var t = v.transform;
    var bw = v.bounds && v.bounds.w ? v.bounds.w : 0.4;
    var bh = v.bounds && v.bounds.h ? v.bounds.h : 0.4;
    var hw = (bw / 2) * t.scaleX;
    var hh = (bh / 2) * t.scaleY;
    return { cx: t.x, cy: t.y, hw: hw, hh: hh, rot: t.rotation * Math.PI / 180, ax: t.anchorX, ay: t.anchorY };
  };

  Overlay.prototype._corners = function (v) {
    var b = this._box(v);
    var pts = [[-b.hw, -b.hh], [b.hw, -b.hh], [b.hw, b.hh], [-b.hw, b.hh]];
    var self = this;
    return pts.map(function (p) {
      var x = p[0], y = p[1];
      var xr = x * Math.cos(b.rot) - y * Math.sin(b.rot);
      var yr = x * Math.sin(b.rot) + y * Math.cos(b.rot);
      return self.toScreen(b.cx + xr, b.cy + yr, v);
    });
  };

  Overlay.prototype._drawTransform = function (ctx, v) {
    var cs = this._corners(v);
    ctx.strokeStyle = "#4096f3";
    ctx.beginPath();
    ctx.moveTo(cs[0].x, cs[0].y);
    var i;
    for (i = 1; i < 4; i++) ctx.lineTo(cs[i].x, cs[i].y);
    ctx.closePath();
    ctx.stroke();
    cs.forEach(function (p) {
      ctx.fillStyle = "#d0d0d0";
      ctx.fillRect(p.x - 4, p.y - 4, 8, 8);
    });
    var anc = this.toScreen(v.transform.anchorX, v.transform.anchorY, v);
    ctx.beginPath();
    ctx.arc(anc.x, anc.y, 5, 0, Math.PI * 2);
    ctx.stroke();
    var top = { x: (cs[0].x + cs[1].x) / 2, y: (cs[0].y + cs[1].y) / 2 };
    ctx.beginPath();
    ctx.moveTo(top.x, top.y);
    ctx.lineTo(top.x, top.y - 18);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(top.x, top.y - 18, 4, 0, Math.PI * 2);
    ctx.stroke();
  };

  Overlay.prototype._paintPicture = function (ctx, pic, x, y, w, h) {
    if (!pic || !ctx.createImageData || !ctx.putImageData) return false;
    var off = this._trimOff;
    if (!off) {
      off = document.createElement("canvas");
      this._trimOff = off;
    }
    if (off.width !== pic.width) off.width = pic.width;
    if (off.height !== pic.height) off.height = pic.height;
    var octx = off.getContext("2d");
    if (!octx || !octx.createImageData) return false;
    var img = octx.createImageData(pic.width, pic.height);
    var d = img.data;
    var src = pic.data;
    var stride = pic.channels === 4 ? 4 : 3;
    var scale = pic.bytes ? 1 : 255;
    var i, p, n = pic.width * pic.height;
    for (i = 0; i < n; i++) {
      p = i * 4;
      d[p] = src[i * stride] * scale;
      d[p + 1] = src[i * stride + 1] * scale;
      d[p + 2] = src[i * stride + 2] * scale;
      d[p + 3] = 255;
    }
    octx.putImageData(img, 0, 0);
    if (ctx.drawImage) ctx.drawImage(off, x, y, w, h);
    return true;
  };

  Overlay.prototype._drawTrim = function (ctx, m, v) {
    var x = m.ox + v.trim.cut * m.dw;
    if ((v.trim.outPicture || v.trim.inPicture) && ctx.save && ctx.clip && ctx.rect) {
      ctx.save();
      ctx.beginPath();
      ctx.rect(m.ox, m.oy, Math.max(0, x - m.ox), m.dh);
      ctx.clip();
      this._paintPicture(ctx, v.trim.outPicture, m.ox, m.oy, m.dw, m.dh);
      ctx.restore();
      ctx.save();
      ctx.beginPath();
      ctx.rect(x, m.oy, Math.max(0, m.ox + m.dw - x), m.dh);
      ctx.clip();
      this._paintPicture(ctx, v.trim.inPicture, m.ox, m.oy, m.dw, m.dh);
      ctx.restore();
    }
    ctx.strokeStyle = "#4096f3";
    ctx.beginPath();
    ctx.moveTo(x, m.oy);
    ctx.lineTo(x, m.oy + m.dh);
    ctx.stroke();
    ctx.fillStyle = "#d0d0d0";
    ctx.fillText("Out", m.ox + 8, m.oy + 16);
    ctx.fillText("In", x + 8, m.oy + 16);
  };

  Overlay.prototype._drawRulers = function (ctx, m) {
    ctx.fillStyle = "rgba(29,29,29,0.85)";
    ctx.fillRect(0, 24, 18, m.sz.h);
    ctx.fillRect(0, 24, m.sz.w, 16);
    ctx.fillStyle = "#6a6a6a";
    var i;
    for (i = 0; i <= 10; i++) {
      ctx.fillRect(m.ox + (i / 10) * m.dw, 36, 1, 4);
      ctx.fillRect(14, m.oy + (i / 10) * m.dh, 4, 1);
    }
  };

  Overlay.prototype._drawButtons = function (v) {
    var self = this;
    ["select", "crop", "mask", "pen", "hand"].forEach(function (id) {
      self.btns[id].setAttribute("aria-pressed", v.tool === id ? "true" : "false");
    });
    this.btns.grid.setAttribute("aria-pressed", v.show.grid ? "true" : "false");
    this.btns.rulers.setAttribute("aria-pressed", v.show.rulers ? "true" : "false");
    this.btns.safe.setAttribute("aria-pressed", v.show.safe169 ? "true" : "false");
    this.btns.shorts.setAttribute("aria-pressed", v.show.safeShorts ? "true" : "false");
    this.btns.snap.setAttribute("aria-pressed", v.show.snap ? "true" : "false");
    this.btns.trim.setAttribute("aria-pressed", v.trim.enabled ? "true" : "false");
  };

  Overlay.prototype._local = function (e) {
    var r = this.rootEl.getBoundingClientRect ? this.rootEl.getBoundingClientRect() : { left: 0, top: 0 };
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };

  Overlay.prototype._snap = function (v, x, y) {
    if (!v.show.snap) return { x: x, y: y };
    var pts = [0, 0.5, 1];
    v.guides.forEach(function (g) { pts.push(g.pos); });
    function nearest(val) {
      var best = val, d = 0.02, i, dd;
      for (i = 0; i < pts.length; i++) {
        dd = Math.abs(pts[i] - val);
        if (dd < d) { d = dd; best = pts[i]; }
      }
      return best;
    }
    return { x: nearest(x), y: nearest(y) };
  };

  Overlay.prototype._hitPen = function (sx, sy, v) {
    var mi, pi, mask, p, s;
    for (mi = 0; mi < v.masks.length; mi++) {
      mask = v.masks[mi];
      if (mask.type !== "pen") continue;
      for (pi = 0; pi < mask.points.length; pi++) {
        p = mask.points[pi];
        s = this.toScreen(p.inX, p.inY, v);
        if (Math.abs(s.x - sx) <= 7 && Math.abs(s.y - sy) <= 7) return { kind: "penHandle", mask: mi, point: pi, which: "in" };
        s = this.toScreen(p.outX, p.outY, v);
        if (Math.abs(s.x - sx) <= 7 && Math.abs(s.y - sy) <= 7) return { kind: "penHandle", mask: mi, point: pi, which: "out" };
        s = this.toScreen(p.x, p.y, v);
        if (Math.abs(s.x - sx) <= 7 && Math.abs(s.y - sy) <= 7) return { kind: "penPoint", mask: mi, point: pi };
      }
    }
    return null;
  };

  Overlay.prototype._hitHandle = function (sx, sy, v) {
    var cs = this._corners(v);
    var i;
    for (i = 0; i < 4; i++) {
      if (Math.abs(cs[i].x - sx) <= 7 && Math.abs(cs[i].y - sy) <= 7) return { kind: "scale", index: i };
    }
    var top = { x: (cs[0].x + cs[1].x) / 2, y: (cs[0].y + cs[1].y) / 2 - 18 };
    if (Math.abs(top.x - sx) <= 8 && Math.abs(top.y - sy) <= 8) return { kind: "rotate" };
    var anc = this.toScreen(v.transform.anchorX, v.transform.anchorY, v);
    if (Math.abs(anc.x - sx) <= 8 && Math.abs(anc.y - sy) <= 8) return { kind: "anchor" };
    var c = this.toScreen(v.transform.x, v.transform.y, v);
    if (Math.abs(c.x - sx) <= 40 && Math.abs(c.y - sy) <= 40) return { kind: "move" };
    return null;
  };

  Overlay.prototype._onDown = function (e) {
    if (!this.alive) return;
    if (e.type === "mousedown" && this._fromPointer) return;
    if (e.type === "pointerdown") this._fromPointer = true;
    var t = e.target;
    if (t && t.getAttribute && t.getAttribute("data-tool")) {
      var id = t.getAttribute("data-tool");
      if (id === "grid") this.command("setShow", { grid: !this.state.show.grid });
      else if (id === "rulers") this.command("setShow", { rulers: !this.state.show.rulers });
      else if (id === "safe") this.command("setShow", { safe169: !this.state.show.safe169 });
      else if (id === "shorts") this.command("setShow", { safeShorts: !this.state.show.safeShorts });
      else if (id === "snap") this.command("setShow", { snap: !this.state.show.snap });
      else if (id === "trim") this.command("setTrim", { enabled: !this.state.trim.enabled });
      else this.command("setTool", { tool: id });
      return;
    }
    var loc = this._local(e);
    var v = this.view();
    var comp = this.toComp(loc.x, loc.y, v);
    if (v.tool === "pen") {
      var hitPen = this._hitPen(loc.x, loc.y, v);
      if (hitPen) {
        this.preview = clone(this.state);
        this.drag = { before: clone(this.state), start: loc, startComp: comp, moved: false, handle: hitPen };
        return;
      }
      this.command("addPenPoint", { x: comp.x, y: comp.y });
      return;
    }
    this.preview = clone(this.state);
    this.drag = { before: clone(this.state), start: loc, startComp: comp, moved: false, handle: null };
    if (v.tool === "hand") this.drag.handle = { kind: "pan" };
    else if (v.trim.enabled && Math.abs(this.toScreen(v.trim.cut, 0.5, v).x - loc.x) < 6) this.drag.handle = { kind: "trim" };
    else if (v.show.rulers && loc.y >= 24 && loc.y <= 40 && loc.x > 18) {
      var hid = "g" + this.preview.guides.length;
      this.preview.guides.push({ id: hid, axis: "h", pos: clamp(comp.y, 0, 1) });
      this.drag.handle = { kind: "guide", id: hid, axis: "h" };
      this.drag.moved = true;
    } else if (v.show.rulers && loc.x >= 0 && loc.x <= 18 && loc.y > 40) {
      var vid = "g" + this.preview.guides.length;
      this.preview.guides.push({ id: vid, axis: "v", pos: clamp(comp.x, 0, 1) });
      this.drag.handle = { kind: "guide", id: vid, axis: "v" };
      this.drag.moved = true;
    } else if (v.tool === "mask") {
      var kind = e.shiftKey ? "ellipse" : "rect";
      this.preview.masks.push(cleanMask({ type: kind, x: comp.x, y: comp.y, w: 0.01, h: 0.01 }, this.preview.masks.length));
      this.drag.handle = { kind: "maskNew", index: this.preview.masks.length - 1 };
    } else {
      var gi, g, gp, edge = null;
      for (gi = 0; gi < v.guides.length; gi++) {
        g = v.guides[gi];
        gp = g.axis === "v" ? this.toScreen(g.pos, 0.5, v).x : this.toScreen(0.5, g.pos, v).y;
        if (g.axis === "v" && Math.abs(gp - loc.x) < 5) edge = { kind: "guide", id: g.id, axis: "v" };
        if (g.axis === "h" && Math.abs(gp - loc.y) < 5) edge = { kind: "guide", id: g.id, axis: "h" };
      }
      if (!edge && v.tool === "crop") {
        var cl = this.toScreen(v.crop.l, v.crop.t, v);
        var cr = this.toScreen(v.crop.r, v.crop.b, v);
        if (Math.abs(loc.x - cl.x) < 6) edge = { kind: "cropEdge", edge: "l" };
        else if (Math.abs(loc.x - cr.x) < 6) edge = { kind: "cropEdge", edge: "r" };
        else if (Math.abs(loc.y - cl.y) < 6) edge = { kind: "cropEdge", edge: "t" };
        else if (Math.abs(loc.y - cr.y) < 6) edge = { kind: "cropEdge", edge: "b" };
        else edge = { kind: "cropNew" };
      }
      this.drag.handle = edge || this._hitHandle(loc.x, loc.y, v) || { kind: "move" };
    }
  };

  Overlay.prototype._applyDrag = function (e) {
    if (!this.drag || !this.preview) return;
    var loc = this._local(e);
    var v = this.preview;
    var comp = this.toComp(loc.x, loc.y, v);
    var dx = loc.x - this.drag.start.x;
    var dy = loc.y - this.drag.start.y;
    this.drag.moved = true;
    var h = this.drag.handle;
    if (h.kind === "pan") {
      v.panX = this.drag.before.panX + dx;
      v.panY = this.drag.before.panY + dy;
    } else if (h.kind === "move") {
      var rawX = this.drag.before.transform.x + (comp.x - this.drag.startComp.x);
      var rawY = this.drag.before.transform.y + (comp.y - this.drag.startComp.y);
      var sn = this._snap(v, rawX, rawY);
      v.transform.x = sn.x;
      v.transform.y = sn.y;
      this.drag.snapX = sn.x !== rawX ? sn.x : null;
      this.drag.snapY = sn.y !== rawY ? sn.y : null;
    } else if (h.kind === "scale") {
      var bw = (v.bounds && v.bounds.w ? v.bounds.w : 0.4) / 2;
      var bh = (v.bounds && v.bounds.h ? v.bounds.h : 0.4) / 2;
      var sx = Math.max(0.01, Math.abs(comp.x - v.transform.x) / bw);
      var sy = Math.max(0.01, Math.abs(comp.y - v.transform.y) / bh);
      if (e.shiftKey) sx = sy = Math.max(sx, sy);
      v.transform.scaleX = sx;
      v.transform.scaleY = sy;
    } else if (h.kind === "rotate") {
      var ang = Math.atan2(comp.y - v.transform.anchorY, comp.x - v.transform.anchorX) * 180 / Math.PI;
      if (this.drag.rot0 == null) {
        this.drag.rot0 = this.drag.before.transform.rotation;
        this.drag.ang0 = ang;
      }
      v.transform.rotation = this.drag.rot0 + (ang - this.drag.ang0);
    } else if (h.kind === "maskNew") {
      var m = v.masks[h.index];
      if (m) {
        m.x = Math.min(this.drag.startComp.x, comp.x);
        m.y = Math.min(this.drag.startComp.y, comp.y);
        m.w = Math.max(0.01, Math.abs(comp.x - this.drag.startComp.x));
        m.h = Math.max(0.01, Math.abs(comp.y - this.drag.startComp.y));
      }
    } else if (h.kind === "anchor") {
      v.transform.anchorX = comp.x;
      v.transform.anchorY = comp.y;
    } else if (h.kind === "cropNew") {
      v.crop.l = clamp(Math.min(this.drag.startComp.x, comp.x), 0, 1);
      v.crop.t = clamp(Math.min(this.drag.startComp.y, comp.y), 0, 1);
      v.crop.r = clamp(Math.max(this.drag.startComp.x, comp.x), 0, 1);
      v.crop.b = clamp(Math.max(this.drag.startComp.y, comp.y), 0, 1);
    } else if (h.kind === "cropEdge") {
      v.crop[h.edge] = clamp(h.edge === "l" || h.edge === "r" ? comp.x : comp.y, 0, 1);
    } else if (h.kind === "guide") {
      v.guides.forEach(function (g) {
        if (g.id === h.id) g.pos = clamp(h.axis === "v" ? comp.x : comp.y, 0, 1);
      });
    } else if (h.kind === "trim") {
      v.trim.cut = clamp(comp.x, 0, 1);
    } else if (h.kind === "penPoint" || h.kind === "penHandle") {
      var pm = v.masks[h.mask];
      var pp = pm && pm.points[h.point];
      if (pp) {
        if (h.kind === "penPoint") {
          var ddx = comp.x - pp.x, ddy = comp.y - pp.y;
          pp.x = comp.x; pp.y = comp.y;
          pp.inX += ddx; pp.inY += ddy;
          pp.outX += ddx; pp.outY += ddy;
        } else if (h.which === "in") {
          pp.inX = comp.x; pp.inY = comp.y;
        } else {
          pp.outX = comp.x; pp.outY = comp.y;
        }
      }
    }
    this.preview = normalize(v);
    this.draw();
  };

  Overlay.prototype._onMove = function (e) {
    if (!this.drag) return;
    if (e.type === "mousemove" && this._fromPointer) return;
    this._applyDrag(e);
  };

  Overlay.prototype._onUp = function (e) {
    if (e && e.type === "mouseup" && this._fromPointer) { this._fromPointer = false; return; }
    if (e && e.type === "pointerup") this._fromPointer = false;
    if (!this.drag) return;
    var drag = this.drag;
    var after = normalize(this.preview || this.state);
    this.preview = null;
    this.drag = null;
    if (!drag.moved) {
      if (drag.handle && drag.handle.kind === "maskNew") {
        var mm = after.masks[drag.handle.index];
        if (mm) {
          mm.x = clamp(drag.startComp.x - 0.1, 0, 0.8);
          mm.y = clamp(drag.startComp.y - 0.1, 0, 0.8);
          mm.w = 0.2;
          mm.h = 0.2;
          after = normalize(after);
        }
      } else {
        this.draw();
        return;
      }
    }
    this.pending = after;
    this.draw();
    this._emit({ type: drag.handle.kind, args: { handle: drag.handle.kind }, before: drag.before, after: after });
  };

  Overlay.prototype._onWheel = function (e) {
    var v = this.state;
    var z = v.zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1);
    this.command("setView", { zoom: z, panX: v.panX, panY: v.panY });
    if (e.preventDefault) e.preventDefault();
  };

  Overlay.prototype._onKey = function (e) {
    var k = e.key;
    if (k === "Escape") {
      if (this.drag) {
        this.drag = null;
        this.preview = null;
        this.pending = null;
        this.draw();
      }
      return;
    }
    if (k === "v" || k === "V") this.command("setTool", { tool: "select" });
    if (k === "c" || k === "C") this.command("setTool", { tool: "crop" });
    if (k === "m" || k === "M") this.command("setTool", { tool: "mask" });
    if (k === "p" || k === "P") this.command("setTool", { tool: "pen" });
    if (k === "h" || k === "H") this.command("setTool", { tool: "hand" });
    if (k === "j" || k === "J" || k === "k" || k === "K" || k === "l" || k === "L") this.command("shuttle", { key: k });
    if (k === "'" ) this.command("setShow", { grid: !this.state.show.grid });
  };

  Overlay.prototype.measureDraw = function () {
    var t0 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    this.draw();
    var t1 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    return t1 - t0;
  };

  function factory(host) { return new Overlay(host); }
  factory.TEXT = TEXT;
  factory.normalize = normalize;
  factory.defaultState = defaultState;
  root.DCUI = root.DCUI || {};
  root.DCUI.monitor_overlay = factory;
})(typeof globalThis !== "undefined" ? globalThis : this);
