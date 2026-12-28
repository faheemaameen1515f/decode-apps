(function (root) {
  "use strict";

  function clone(v) { return JSON.parse(JSON.stringify(v)); }

  function picture(w, h, hue) {
    var data = [];
    var x, y, r, g, b;
    for (y = 0; y < h; y++) {
      for (x = 0; x < w; x++) {
        r = ((x / w) * 180 + hue) % 255;
        g = ((y / h) * 140 + 40) % 255;
        b = 80 + ((x + y) % 80);
        data.push(r, g, b);
      }
    }
    return { width: w, height: h, data: data, bytes: true, channels: 3 };
  }

  function drawPicture(canvas, img) {
    if (!canvas || !canvas.getContext) return;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    canvas.width = img.width;
    canvas.height = img.height;
    var id = ctx.createImageData(img.width, img.height);
    var i, p = 0;
    for (i = 0; i < img.data.length; i += 3) {
      id.data[p++] = img.data[i];
      id.data[p++] = img.data[i + 1];
      id.data[p++] = img.data[i + 2];
      id.data[p++] = 255;
    }
    ctx.putImageData(id, 0, 0);
  }

  function sampleProject() {
    var items = [];
    var i;
    for (i = 0; i < 48; i++) {
      items.push({
        id: "clip" + i,
        name: i === 0 ? "Harbour नमस्ते" : "Clip " + (i + 1),
        bin: i < 24 ? "day1" : "day2",
        type: i % 5 === 0 ? "audio" : "video",
        duration: 4 + (i % 7),
        fps: 25,
        size: 12000000 + i * 1000,
        codec: "H.264",
        label: i % 2 ? "A" : "B",
        usage: i % 3,
        missing: i === 7,
        in: 0,
        out: 1,
        thumb: "",
        frames: []
      });
    }
    return {
      view: "list",
      bins: [{ id: "day1", name: "Day 1", parent: "root" }, { id: "day2", name: "Day 2", parent: "root" }],
      currentBin: "root",
      items: items,
      sort: { column: "name", dir: "asc" },
      search: "",
      filters: { type: "", label: "", missing: false, children: true },
      selected: ["clip0"],
      scroll: 0,
      colW: { name: 128, label: 52, duration: 72, fps: 40, size: 64, codec: 56, usage: 48, status: 52 }
    };
  }

  function mount(host) {
    if (!host) throw new Error("shell needs a host element");
    var doc = host.ownerDocument || root.document;
    var bus = root.DCUI.controls.bus();
    var tip = root.DCUI.controls.tooltip(doc);
    doc.body.appendChild(tip.el);

    var state = {
      page: "start",
      time: 2.5,
      playing: false,
      project: sampleProject(),
      selectedClip: "clip0",
      image: picture(160, 90, 20)
    };

    host.innerHTML = "";
    var shell = doc.createElement("div");
    shell.className = "dc-shell";
    host.appendChild(shell);

    var bar = doc.createElement("div");
    bar.className = "dc-menubar";
    bar.appendChild(doc.createElement("span")).className = "brand";
    bar.querySelector(".brand").textContent = "Decode";
    var pages = [
      ["start", "Start"],
      ["edit", "Edit"],
      ["colour", "Colour"],
      ["audio", "Audio"],
      ["captions", "Captions"],
      ["export", "Export"],
      ["review", "Review"],
      ["prefs", "Preferences"],
      ["more", "More"]
    ];
    pages.forEach(function (p) {
      var b = root.DCUI.controls.button(doc, p[1], {
        title: p[1],
        onClick: function () { api.command("showPage", { page: p[0] }); }
      });
      b.setAttribute("data-page", p[0]);
      bar.appendChild(b);
    });
    shell.appendChild(bar);

    function pane(title, id) {
      var box = doc.createElement("div");
      box.className = "dc-pane";
      var h = doc.createElement("h3");
      h.textContent = title;
      var body = doc.createElement("div");
      body.className = "host";
      body.id = id;
      box.appendChild(h);
      box.appendChild(body);
      return box;
    }

    var startPage = doc.createElement("div");
    startPage.className = "dc-page";
    startPage.id = "page-start";
    var startHost = doc.createElement("div");
    startHost.className = "host";
    startHost.id = "host-start";
    startPage.appendChild(startHost);
    var iconHost = doc.createElement("div");
    iconHost.className = "host dc-icons";
    iconHost.id = "host-icons";
    startPage.appendChild(iconHost);
    shell.appendChild(startPage);

    var editPage = doc.createElement("div");
    editPage.className = "dc-page on";
    editPage.id = "page-edit";
    var work = doc.createElement("div");
    work.className = "dc-work";
    work.appendChild(pane("Project", "host-project"));
    var monitors = doc.createElement("div");
    monitors.className = "dc-pane";
    var mh = doc.createElement("h3");
    mh.textContent = "Source / Program";
    var mon = doc.createElement("div");
    mon.className = "dc-monitors";
    var srcBox = doc.createElement("div");
    srcBox.className = "dc-monitor";
    var srcCanvas = doc.createElement("canvas");
    srcCanvas.id = "source-canvas";
    srcBox.appendChild(srcCanvas);
    var pgmBox = doc.createElement("div");
    pgmBox.className = "dc-monitor";
    var pgmCanvas = doc.createElement("canvas");
    pgmCanvas.id = "program-canvas";
    pgmBox.appendChild(pgmCanvas);
    var pgmHost = doc.createElement("div");
    pgmHost.className = "host";
    pgmHost.id = "host-overlay";
    pgmBox.appendChild(pgmHost);
    mon.appendChild(srcBox);
    mon.appendChild(pgmBox);
    monitors.appendChild(mh);
    monitors.appendChild(mon);
    work.appendChild(monitors);
    work.appendChild(pane("Effect Controls", "host-effects-side"));
    var bottom = doc.createElement("div");
    bottom.className = "dc-pane";
    bottom.style.gridColumn = "1 / span 3";
    var bh = doc.createElement("h3");
    bh.textContent = "Timeline";
    var tl = doc.createElement("div");
    tl.className = "dc-timeline";
    tl.id = "host-timeline";
    bottom.appendChild(bh);
    bottom.appendChild(tl);
    work.appendChild(bottom);
    editPage.appendChild(work);
    shell.appendChild(editPage);

    function splitPage(id, hosts) {
      var page = doc.createElement("div");
      page.className = "dc-page";
      page.id = "page-" + id;
      hosts.forEach(function (hid) {
        var hst = doc.createElement("div");
        hst.className = "host";
        hst.id = hid;
        page.appendChild(hst);
      });
      shell.appendChild(page);
    }
    splitPage("colour", ["host-colour", "host-scopes"]);
    splitPage("audio", ["host-audio", "host-audio-ed"]);
    splitPage("captions", ["host-captions"]);
    splitPage("export", ["host-export"]);
    splitPage("review", ["host-review"]);
    splitPage("prefs", ["host-prefs", "host-shortcuts"]);
    splitPage("more", ["host-multicam", "host-markers", "host-text", "host-template"]);

    var status = doc.createElement("div");
    status.className = "dc-status";
    status.id = "shell-status";
    status.textContent = "Ready";
    shell.appendChild(status);

    var parts = {};
    function need(id) { return doc.getElementById(id); }

    function showPage(page) {
      state.page = page;
      var nodes = shell.querySelectorAll(".dc-page");
      for (var i = 0; i < nodes.length; i++) {
        nodes[i].className = "dc-page" + (nodes[i].id === "page-" + page ? " on" : "");
      }
      bus.emit("layout.page", { page: page });
      status.textContent = "Page " + page;
      if (page === "edit" && parts.overlay && parts.overlay.get) parts.overlay.set(parts.overlay.get());
    }

    function drawTimeline() {
      var box = need("host-timeline");
      box.innerHTML = "";
      var ruler = doc.createElement("div");
      ruler.className = "dc-tl-ruler";
      ruler.textContent = "00:00:02:12   V1  A1";
      box.appendChild(ruler);
      var tracks = doc.createElement("div");
      tracks.className = "dc-tl-tracks";
      ["video", "audio"].forEach(function (kind) {
        var row = doc.createElement("div");
        row.className = "dc-tl-row";
        state.project.items.filter(function (it) { return it.type === kind; }).slice(0, 6).forEach(function (it) {
          var clip = doc.createElement("div");
          clip.className = "dc-tl-clip" + (it.id === state.selectedClip ? " on" : "");
          clip.textContent = it.name;
          clip.style.width = Math.max(72, it.duration * 18) + "px";
          clip.addEventListener("click", function () {
            state.selectedClip = it.id;
            bus.emit("timeline.select", { id: it.id });
            drawTimeline();
          });
          row.appendChild(clip);
        });
        tracks.appendChild(row);
      });
      box.appendChild(tracks);
    }

    function boot() {
      var t0 = Date.now();
      parts.start = root.DCUI.start_and_palette(need("host-start"));
      parts.start.set({
        recents: [{ id: "p1", name: "Harbour", path: "D:/Harbour.proj", thumb: "#004b67", modified: "Today" }],
        templates: [{ id: "t1", name: "Interview" }],
        crash: null
      });
      parts.start.on("run", function (ev) {
        bus.emit("command.run", ev);
        if (ev.id === "file.new" || ev.id === "openRecent" || ev.id === "file.open") showPage("edit");
      });
      parts.start.on("change", function (ev) { parts.start.set(ev.after); });

      parts.project = root.DCUI.project_browser(need("host-project"));
      parts.project.set(state.project);
      parts.project.on("change", function (ev) {
        state.project = ev.after;
        parts.project.set(ev.after);
        bus.emit("project.select", { ids: ev.after.selected });
      });

      parts.overlay = root.DCUI.monitor_overlay(need("host-overlay"));
      parts.overlay.set({ time: state.time, compW: 1920, compH: 1080 });
      parts.overlay.on("change", function (ev) {
        parts.overlay.set(ev.after);
        if (ev.after && ev.after.time != null) {
          state.time = ev.after.time;
          bus.emit("monitor.time", { time: state.time });
        }
      });

      parts.effects = root.DCUI.effects_browser(need("host-effects-side"));
      parts.effects.set({ query: "", selectedId: "fx.gaussian", frameIndex: 0 });
      parts.effects.on("change", function (ev) {
        parts.effects.set(ev.after);
        bus.emit("effect.change", ev.after);
      });

      parts.color = root.DCUI.color_panel(need("host-colour"));
      parts.color.set({});
      parts.color.on("change", function (ev) {
        parts.color.set(ev.after);
        bus.emit("colour.change", ev.after);
      });

      parts.mixer = root.DCUI.audio_mixer(need("host-audio"));
      parts.mixer.set({
        kind: "track",
        tracks: [
          { id: "A1", name: "Dialogue", faderDb: -6, pan: 0, mute: false, solo: false, arm: false },
          { id: "A2", name: "Music", faderDb: -12, pan: 0.2, mute: false, solo: false, arm: false }
        ]
      });
      parts.mixer.on("change", function (ev) {
        parts.mixer.set(ev.after);
        bus.emit("mixer.change", ev.after);
      });

      parts.scopes = root.DCUI.scopes(need("host-scopes"));
      parts.scopes.set({ image: state.image, layout: ["waveform", "parade", "vector", "histogram"] });
      bus.emit("scopes.image", { width: state.image.width, height: state.image.height });

      parts.captions = root.DCUI.captions_panel(need("host-captions"));
      parts.captions.set({
        duration: 30,
        fps: 25,
        playhead: 2,
        captions: [
          { id: "a", start: 0, end: 2, text: "Hello there friends", speaker: "Ann" },
          { id: "b", start: 2, end: 4.5, text: "नमस्ते दुनिया", speaker: "Bo" }
        ],
        selected: ["a"]
      });
      parts.captions.on("change", function (ev) {
        parts.captions.set(ev.after);
        bus.emit("captions.change", ev.after);
      });

      parts.export = root.DCUI.export_window(need("host-export"));
      parts.export.set({
        source: { name: "Harbour Interview 04", duration: 186.4, width: 1920, height: 1080, fps: 25, hasAudio: true, hasCaptions: true, workIn: 12, workOut: 140 },
        inPoint: 8,
        outPoint: 172,
        playhead: 24,
        fileName: "Harbour_export",
        folder: "D:/Exports",
        format: "h264"
      });
      parts.export.on("change", function (ev) { parts.export.set(ev.after); });
      parts.export.on("queue", function (job) { bus.emit("export.queue", job); status.textContent = "Queued " + (job.id || "export"); });

      var reviewCanvas = doc.createElement("canvas");
      reviewCanvas.id = "review-canvas";
      parts.review = root.DCUI.review_page(need("host-review"), { videoHost: reviewCanvas });
      parts.review.set({
        index: 0,
        playhead: 1.24,
        places: [{ id: "p1", time: 1.24, reason: "Jump cut on the speaker", takes: [{ id: "t1", label: "Keep both", thumb: "#004b67" }, { id: "t2", label: "Trim 8 frames", thumb: "#195d76" }] }]
      });
      parts.review.on("change", function (ev) {
        parts.review.set(ev.after);
        bus.emit("review.change", ev.after);
      });

      parts.prefs = root.DCUI.preferences(need("host-prefs"));
      parts.prefs.set({ pageId: "general", query: "", values: { openLast: true, autosave: 0, uiScale: 125, cacheFolder: "D:/Cache/Harbour", labelColour: "red", playKey: "Space" } });
      parts.prefs.on("change", function (ev) { parts.prefs.set(ev.after); });

      parts.text = root.DCUI.text_panels(need("host-text"));
      parts.markers = root.DCUI.markers_history_info(need("host-markers"));
      parts.multicam = root.DCUI.multicam_viewer(need("host-multicam"));
      parts.audioEd = root.DCUI.audio_editors(need("host-audio-ed"));
      parts.shortcuts = root.DCUI.shortcuts_editor(need("host-shortcuts"));
      parts.template = root.DCUI.template_controls(need("host-template"));
      parts.icons = root.DCUI.own_icons(need("host-icons"), { scale: 1 });

      parts.text.set({
        tab: "character",
        fonts: [{ family: "Segoe UI", favourite: true }, { family: "नमस्ते Sans", favourite: false }],
        fontQuery: "",
        layers: [{ id: "t1", selected: true, x: 10, y: 20, w: 100, h: 40, font: "Segoe UI", size: 48, leading: 58, leadingAuto: true, tracking: 0, fill: "#ffffff", text: "Title" }],
        paragraph: { align: "left", indentLeft: 0, indentRight: 0, firstLine: 0, spaceBefore: 0, spaceAfter: 0 },
        alignRelative: "selection",
        spacing: 12,
        composition: { width: 1920, height: 1080 }
      });
      parts.markers.set({
        tab: "markers",
        duration: 30,
        markers: [{ id: "m1", time: 1, duration: 0, colour: "#5cbf74", comment: "Open", chapter: true, name: "Start" }]
      });
      var camA = picture(160, 90, 20);
      var camB = picture(160, 90, 90);
      var urlA = "";
      var urlB = "";
      if (doc.createElement("canvas").toDataURL) {
        var ca = doc.createElement("canvas");
        var cb = doc.createElement("canvas");
        drawPicture(ca, camA);
        drawPicture(cb, camB);
        urlA = ca.toDataURL();
        urlB = cb.toDataURL();
      }
      parts.multicam.set({
        cameras: [{ id: "c0", name: "Cam 1", picture: urlA }, { id: "c1", name: "कैमरा 2", picture: urlB }],
        program: 0,
        preview: 1,
        playing: false,
        time: 0
      });
      parts.audioEd.set({ effect: "eq" });
      parts.shortcuts.set({ setId: "premiere", panel: "all", query: "", selectedId: "file.export", listening: false });
      parts.template.set({
        mode: "user",
        playhead: 24,
        selectedId: "size",
        keys: { size: [0] },
        controls: [{ id: "size", type: "slider", label: "Size", value: 72, min: 8, max: 200 }]
      });

      drawPicture(srcCanvas, state.image);
      drawPicture(pgmCanvas, state.image);
      drawPicture(reviewCanvas, state.image);
      drawTimeline();
      var hash = root.location && root.location.hash ? String(root.location.hash).replace("#", "") : "";
      showPage(hash || "start");
      root.DCUI.controls.adopt(shell);
      var origin = root.performance && root.performance.timeOrigin ? root.performance.timeOrigin : t0;
      state.startMs = Date.now() - origin;
      state.dragMs = api.measureDrag();
      status.textContent = "Started in " + Math.round(state.startMs) + " ms, drag " + state.dragMs + " ms, max step " + (Math.round(state.dragMaxMs * 100) / 100) + " ms";
    }

    var api = {
      bus: bus,
      parts: parts,
      get: function () { return clone(state); },
      command: function (name, args) {
        args = args || {};
        if (name === "showPage") showPage(args.page || "edit");
        if (name === "play") { state.playing = true; bus.emit("monitor.time", { time: state.time, playing: true }); }
        if (name === "pause") { state.playing = false; }
        return api.get();
      },
      measureDrag: function () {
        var field = root.DCUI.controls.field(doc, { value: 10, scrub: true, step: 0.2 });
        shell.appendChild(field);
        var now = function () { return (root.performance && root.performance.now) ? root.performance.now() : Date.now(); };
        var t0 = now();
        var maxStep = 0;
        try {
          var down = root.PointerEvent ? new PointerEvent("pointerdown", { clientX: 10, bubbles: true }) : { type: "pointerdown", clientX: 10 };
          field.dispatchEvent(down);
          var i;
          for (i = 1; i <= 24; i++) {
            var s0 = now();
            var move = root.PointerEvent ? new PointerEvent("pointermove", { clientX: 10 + i, bubbles: true }) : { type: "pointermove", clientX: 10 + i };
            field.dispatchEvent(move);
            var step = now() - s0;
            if (step > maxStep) maxStep = step;
          }
          var up = root.PointerEvent ? new PointerEvent("pointerup", { clientX: 34, bubbles: true }) : { type: "pointerup", clientX: 34 };
          field.dispatchEvent(up);
        } catch (err) {
          state.dragError = String(err && err.message ? err.message : err);
        }
        var t1 = now();
        if (field.parentNode) field.parentNode.removeChild(field);
        state.dragMaxMs = maxStep;
        return Math.round((t1 - t0) * 100) / 100;
      },
      destroy: function () {
        Object.keys(parts).forEach(function (k) {
          if (parts[k] && parts[k].destroy) parts[k].destroy();
        });
        bus.clear();
        tip.destroy();
        host.innerHTML = "";
      }
    };

    if (doc.addEventListener) {
      doc.addEventListener("keydown", function (ev) {
        if ((ev.ctrlKey || ev.metaKey) && (ev.key === "k" || ev.key === "K")) {
          showPage("start");
          parts.start.command("openPalette");
        }
        if (ev.key === " " && state.page === "edit") {
          state.playing = !state.playing;
          ev.preventDefault();
        }
      });
    }

    boot();
    return api;
  }

  var DCUI = root.DCUI || (root.DCUI = {});
  DCUI.shell = mount;
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
