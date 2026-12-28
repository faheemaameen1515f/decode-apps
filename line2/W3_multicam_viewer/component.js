(function (root) {
  "use strict";

  var TEXT = {
    record: "Record",
    follow: "Audio follows video",
    panel: "Multicam",
    empty: "No cameras"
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

  function defaultState() {
    return {
      cameras: [],
      program: 0,
      preview: 0,
      audio: 0,
      followAudio: true,
      playing: false,
      recording: false,
      time: 0,
      cuts: [],
      selectedCut: -1
    };
  }

  function normalize(input) {
    var d = defaultState();
    var s = input && typeof input === "object" ? input : {};
    var cams = Array.isArray(s.cameras) ? s.cameras.slice(0, 9) : [];
    d.cameras = cams.map(function (c, i) {
      c = c && typeof c === "object" ? c : {};
      return {
        id: c.id == null ? "cam" + (i + 1) : String(c.id),
        name: c.name == null ? "Camera " + (i + 1) : String(c.name),
        picture: c.picture == null ? "" : String(c.picture)
      };
    });
    var n = d.cameras.length;
    d.program = n ? clamp(num(s.program, 0) | 0, 0, n - 1) : 0;
    d.preview = n ? clamp(num(s.preview, d.program) | 0, 0, n - 1) : 0;
    d.followAudio = s.followAudio !== false;
    d.audio = n ? clamp(num(s.audio, d.followAudio ? d.program : 0) | 0, 0, n - 1) : 0;
    if (d.followAudio) d.audio = d.program;
    d.playing = !!s.playing;
    d.recording = !!s.recording;
    d.time = Math.max(0, num(s.time, 0));
    d.cuts = Array.isArray(s.cuts) ? s.cuts.map(function (c) {
      c = c && typeof c === "object" ? c : {};
      return {
        time: Math.max(0, num(c.time, 0)),
        camera: n ? clamp(num(c.camera, 0) | 0, 0, n - 1) : 0
      };
    }).sort(function (a, b) { return a.time - b.time; }) : [];
    d.selectedCut = s.selectedCut == null ? -1 : (s.selectedCut | 0);
    if (d.selectedCut < -1 || d.selectedCut >= d.cuts.length) d.selectedCut = -1;
    return d;
  }

  function Viewer(host) {
    this.host = host;
    this.state = defaultState();
    this.pending = null;
    this.preview = null;
    this.listeners = { change: [] };
    this.alive = true;
    this._bound = {};
    this._build();
    this._bind();
    this.draw();
  }

  Viewer.prototype.view = function () { return this.preview || this.pending || this.state; };

  Viewer.prototype._build = function () {
    this.host.innerHTML = "";
    this.rootEl = el("div", "dc-mc");
    this.rootEl.tabIndex = 0;
    this.rootEl.setAttribute("aria-label", TEXT.panel);
    var bar = el("div", "dc-mc-bar");
    this.recBtn = el("button", "dc-mc-btn", { type: "button", text: TEXT.record, title: "Record cuts (R)" });
    this.followBtn = el("button", "dc-mc-btn", { type: "button", text: TEXT.follow, title: TEXT.follow });
    bar.appendChild(this.recBtn);
    bar.appendChild(this.followBtn);
    this.grid = el("div", "dc-mc-grid");
    this.ruler = el("div", "dc-mc-ruler");
    this.cutsEl = el("div", "dc-mc-cuts");
    this.rootEl.appendChild(bar);
    this.rootEl.appendChild(this.grid);
    this.rootEl.appendChild(this.ruler);
    this.rootEl.appendChild(this.cutsEl);
    this.host.appendChild(this.rootEl);
  };

  Viewer.prototype._bind = function () {
    var self = this;
    this._bound.down = function (e) { self._onDown(e); };
    this._bound.key = function (e) { self._onKey(e); };
    this._bound.move = function (e) { self._onMove(e); };
    this._bound.up = function (e) { self._onUp(e); };
    this.rootEl.addEventListener("pointerdown", this._bound.down);
    this.rootEl.addEventListener("mousedown", this._bound.down);
    this.rootEl.addEventListener("keydown", this._bound.key);
    this.rootEl.addEventListener("pointermove", this._bound.move);
    this.rootEl.addEventListener("pointerup", this._bound.up);
    if (root.addEventListener) {
      root.addEventListener("pointermove", this._bound.move);
      root.addEventListener("pointerup", this._bound.up);
    }
  };
  Viewer.prototype._unbind = function () {
    this.rootEl.removeEventListener("pointerdown", this._bound.down);
    this.rootEl.removeEventListener("mousedown", this._bound.down);
    this.rootEl.removeEventListener("keydown", this._bound.key);
    this.rootEl.removeEventListener("pointermove", this._bound.move);
    this.rootEl.removeEventListener("pointerup", this._bound.up);
    if (root.removeEventListener) {
      root.removeEventListener("pointermove", this._bound.move);
      root.removeEventListener("pointerup", this._bound.up);
    }
  };

  Viewer.prototype.set = function (state) {
    if (!this.alive) return;
    this.state = normalize(state);
    this.pending = null;
    this.draw();
  };
  Viewer.prototype.get = function () { return clone(this.state); };
  Viewer.prototype.on = function (name, fn) {
    if (!this.listeners[name]) this.listeners[name] = [];
    this.listeners[name].push(fn);
  };
  Viewer.prototype._commit = function (type, args, after) {
    var before = clone(this.state);
    after = normalize(after);
    this.pending = after;
    this.draw();
    (this.listeners.change || []).forEach(function (fn) {
      fn({ type: type, args: args, before: before, after: after });
    });
  };

  Viewer.prototype.commands = function () {
    return [
      { name: "switchCamera", label: "Switch camera", keys: "1-9", args: { camera: 0 } },
      { name: "setPreview", label: "Set preview camera", keys: "", args: { camera: 0 } },
      { name: "setRecording", label: "Record cuts", keys: "R", args: { recording: true } },
      { name: "setFollowAudio", label: "Audio follows video", keys: "A", args: { follow: true } },
      { name: "setAudio", label: "Set audio camera", keys: "", args: { camera: 0 } },
      { name: "addCut", label: "Add cut", keys: "", args: { time: 0, camera: 0 } },
      { name: "changeCut", label: "Change cut", keys: "", args: { index: 0, camera: 0, time: 0 } },
      { name: "selectCut", label: "Select cut", keys: "", args: { index: 0 } },
      { name: "setTime", label: "Set time", keys: "", args: { time: 0 } },
      { name: "setPlaying", label: "Play or pause", keys: "Space", args: { playing: true } }
    ];
  };

  Viewer.prototype.command = function (name, args) {
    if (!this.alive) return this.get();
    args = args || {};
    var s = clone(this.state);
    var n = s.cameras.length;
    var cam = args.camera == null ? s.preview : (args.camera | 0);
    if (name === "switchCamera") {
      if (n && cam >= 0 && cam < n) {
        s.preview = cam;
        s.program = cam;
        if (s.followAudio) s.audio = cam;
        if (s.recording && s.playing) s.cuts.push({ time: s.time, camera: cam });
      }
    } else if (name === "setPreview") {
      if (n && cam >= 0 && cam < n) s.preview = cam;
    } else if (name === "setRecording") {
      s.recording = !!args.recording;
    } else if (name === "setFollowAudio") {
      s.followAudio = !!args.follow;
      if (s.followAudio) s.audio = s.program;
    } else if (name === "setAudio") {
      if (!s.followAudio && n && cam >= 0 && cam < n) s.audio = cam;
    } else if (name === "addCut") {
      s.cuts.push({ time: args.time, camera: args.camera });
    } else if (name === "changeCut") {
      var ix = args.index | 0;
      if (s.cuts[ix]) {
        if (args.time != null) s.cuts[ix].time = args.time;
        if (args.camera != null) s.cuts[ix].camera = args.camera;
      }
    } else if (name === "selectCut") {
      s.selectedCut = args.index | 0;
    } else if (name === "setTime") {
      s.time = args.time;
    } else if (name === "setPlaying") {
      s.playing = !!args.playing;
    } else return this.get();
    this._commit(name, clone(args), s);
    return clone(normalize(s));
  };

  Viewer.prototype.destroy = function () {
    if (!this.alive) return;
    this._unbind();
    this.alive = false;
    this.state = defaultState();
    this.host.innerHTML = "";
  };

  Viewer.prototype.draw = function () {
    if (!this.alive) return;
    var v = this.view();
    this.recBtn.setAttribute("aria-pressed", v.recording ? "true" : "false");
    this.followBtn.setAttribute("aria-pressed", v.followAudio ? "true" : "false");
    var n = v.cameras.length;
    var cols = n <= 1 ? 1 : n <= 4 ? 2 : 3;
    this.grid.style.gridTemplateColumns = "repeat(" + cols + ", 1fr)";
    var self = this;
    if (!n) {
      this.grid.innerHTML = "";
      this.grid.textContent = TEXT.empty;
      this._tiles = [];
    } else {
      if (!this._tiles || this._tiles.length !== n) {
        this.grid.innerHTML = "";
        this._tiles = [];
        var ti;
        for (ti = 0; ti < n; ti++) {
          var made = el("div", "dc-mc-tile");
          made.setAttribute("data-cam", String(ti));
          var img0 = el("img");
          made.appendChild(img0);
          made.appendChild(el("div", "dc-mc-name"));
          this.grid.appendChild(made);
          this._tiles.push(made);
        }
      }
      v.cameras.forEach(function (cam, i) {
        var tile = self._tiles[i];
        tile.className = "dc-mc-tile" + (i === v.program && i === v.preview ? " both" : i === v.program ? " program" : i === v.preview ? " preview" : "");
        var img = tile.children[0];
        if (cam.picture) {
          if (img.src !== cam.picture) img.src = cam.picture;
          img.setAttribute("alt", cam.name);
          img.style.display = "";
        } else img.style.display = "none";
        tile.children[1].textContent = (i + 1) + "  " + cam.name;
      });
    }
    var span = Math.max(1, v.time);
    var ci;
    for (ci = 0; ci < v.cuts.length; ci++) if (v.cuts[ci].time > span) span = v.cuts[ci].time;
    this.ruler.innerHTML = "";
    var head = el("div", "dc-mc-head");
    head.style.left = (clamp(v.time / span, 0, 1) * 100) + "%";
    this.ruler.appendChild(head);
    v.cuts.forEach(function (cut, i) {
      var mark = el("div", "dc-mc-mark" + (i === v.selectedCut ? " sel" : ""));
      mark.setAttribute("data-cut", String(i));
      mark.setAttribute("title", cut.time.toFixed(2) + "s  cam " + (cut.camera + 1));
      mark.style.left = (clamp(cut.time / span, 0, 1) * 100) + "%";
      self.ruler.appendChild(mark);
    });
    this.cutsEl.innerHTML = "";
    v.cuts.forEach(function (cut, i) {
      var row = el("div", "dc-mc-cut" + (i === v.selectedCut ? " sel" : ""), {
        text: cut.time.toFixed(2) + "s  cam " + (cut.camera + 1)
      });
      row.setAttribute("data-cut", String(i));
      self.cutsEl.appendChild(row);
    });
  };

  Viewer.prototype._onDown = function (e) {
    if (!this.alive) return;
    if (e.type === "mousedown" && this._fromPointer) return;
    if (e.type === "pointerdown") this._fromPointer = true;
    var t = e.target;
    if (t === this.recBtn) {
      this.command("setRecording", { recording: !this.state.recording });
      return;
    }
    if (t === this.followBtn) {
      this.command("setFollowAudio", { follow: !this.state.followAudio });
      return;
    }
    while (t && t !== this.rootEl) {
      if (t.getAttribute && t.getAttribute("data-cam") != null) {
        this.command("switchCamera", { camera: t.getAttribute("data-cam") | 0 });
        return;
      }
      if (t.getAttribute && t.getAttribute("data-cut") != null) {
        var ix = t.getAttribute("data-cut") | 0;
        this.command("selectCut", { index: ix });
        var cut = this.state.cuts[ix];
        if (cut) this._cutDrag = { index: ix, startX: e.clientX, time: cut.time, camera: cut.camera, moved: false };
        return;
      }
      t = t.parentNode;
    }
  };

  Viewer.prototype._onMove = function (e) {
    if (!this._cutDrag) return;
    var dx = e.clientX - this._cutDrag.startX;
    if (Math.abs(dx) < 3 && !this._cutDrag.moved) return;
    this._cutDrag.moved = true;
    var next = clone(this.state);
    var t = Math.max(0, this._cutDrag.time + dx * 0.05);
    this._cutDrag.nextTime = t;
    if (next.cuts[this._cutDrag.index]) next.cuts[this._cutDrag.index].time = t;
    this.preview = next;
    this.draw();
  };

  Viewer.prototype._onUp = function () {
    if (!this._cutDrag) return;
    var drag = this._cutDrag;
    this._cutDrag = null;
    this._fromPointer = false;
    if (!drag.moved || !this.preview) {
      this.preview = null;
      return;
    }
    var after = clone(this.state);
    var t = drag.nextTime == null ? drag.time : drag.nextTime;
    if (after.cuts[drag.index]) after.cuts[drag.index].time = t;
    this.preview = null;
    this._commit("changeCut", { index: drag.index, time: t, camera: drag.camera }, after);
  };

  Viewer.prototype._onKey = function (e) {
    var k = e.key;
    if (k === "Escape" && this._cutDrag) {
      this._cutDrag = null;
      this.preview = null;
      this.draw();
      return;
    }
    var n = k | 0;
    if (n >= 1 && n <= 9) {
      this.command("switchCamera", { camera: n - 1 });
      return;
    }
    if (k === "r" || k === "R") this.command("setRecording", { recording: !this.state.recording });
    if (k === "a" || k === "A") this.command("setFollowAudio", { follow: !this.state.followAudio });
    if (k === " " || k === "Spacebar") {
      this.command("setPlaying", { playing: !this.state.playing });
      if (e.preventDefault) e.preventDefault();
    }
    if ((k === "Delete" || k === "Backspace") && this.state.selectedCut >= 0) {
      var s = clone(this.state);
      s.cuts.splice(s.selectedCut, 1);
      s.selectedCut = -1;
      this._commit("deleteCut", { index: this.state.selectedCut }, s);
    }
    if (this.state.selectedCut >= 0 && (k === "ArrowLeft" || k === "ArrowRight")) {
      var cut = this.state.cuts[this.state.selectedCut];
      var next = cut.camera + (k === "ArrowRight" ? 1 : -1);
      this.command("changeCut", { index: this.state.selectedCut, camera: next, time: cut.time });
    }
  };

  Viewer.prototype.measureDraw = function () {
    var t0 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    this.draw();
    var t1 = (root.performance && root.performance.now) ? root.performance.now() : Date.now();
    return t1 - t0;
  };

  function factory(host) { return new Viewer(host); }
  factory.TEXT = TEXT;
  factory.normalize = normalize;
  factory.defaultState = defaultState;
  root.DCUI = root.DCUI || {};
  root.DCUI.multicam_viewer = factory;
})(typeof globalThis !== "undefined" ? globalThis : this);
