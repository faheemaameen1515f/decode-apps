(function (root) {
  "use strict";

  var TEXT = {
    title: "Export",
    source: "Source",
    fileName: "File Name",
    folder: "Location",
    browse: "Browse",
    presets: "Preset",
    searchPresets: "Search presets",
    favourite: "Favourite",
    savePreset: "Save Preset",
    deletePreset: "Delete Preset",
    format: "Format",
    video: "Video",
    audio: "Audio",
    captions: "Captions",
    loudness: "Loudness",
    range: "Range",
    width: "Width",
    height: "Height",
    fps: "Frame Rate",
    field: "Field Order",
    aspect: "Aspect",
    quality: "Quality",
    crf: "CRF",
    bitrate: "Target Bitrate",
    maxBitrate: "Max Bitrate",
    codec: "Codec",
    sampleRate: "Sample Rate",
    channels: "Channels",
    audioBitrate: "Bitrate",
    captionsNone: "None",
    captionsBurn: "Burn In",
    captionsFile: "Create Sidecar File",
    loudnessOn: "Normalize Loudness",
    loudnessTarget: "Target",
    truePeak: "True Peak",
    rangeEntire: "Entire Source",
    rangeInOut: "Source In to Out",
    rangeWork: "Work Area",
    queue: "Queue",
    estimate: "Estimated Size",
    duration: "Duration",
    inPoint: "In",
    outPoint: "Out",
    play: "Play",
    pause: "Pause",
    progressive: "Progressive",
    upper: "Upper First",
    lower: "Lower First",
    square: "Square Pixels",
    wide: "Widescreen 16:9",
    vertical: "Vertical 9:16",
    match: "Match Source",
    vbr1: "VBR, 1 Pass",
    vbr2: "VBR, 2 Pass",
    crfMode: "CRF",
    noSource: "No source is loaded.",
    emptyPresets: "No presets match.",
    noteOdd: "Width and height were made even for this format.",
    noteSize: "Frame size was clamped to 16–8192.",
    noteFps: "Frame rate was set to a valid value.",
    noteVertical: "This preset uses a vertical 1080×1920 frame.",
    noteAspect: "Source aspect differs from the export frame; the picture will be fit with bars.",
    noteGifAudio: "GIF has no audio. Audio, loudness, and burn-in captions were turned off.",
    notePngAudio: "PNG sequence has no audio. Audio, loudness, and burn-in captions were turned off.",
    noteCaptions: "The source has no captions. Captions were set to None.",
    noteLoudness: "Loudness needs audio. Loudness was turned off.",
    noteField: "This format is progressive. Field order was set to Progressive.",
    noteBitrate: "A target bitrate was filled in for VBR.",
    noteCrf: "CRF was clamped to 0–51.",
    noteInOut: "In and Out were corrected to lie inside the source.",
    noteName: "The file name was cleaned.",
    noteFolder: "Location is empty.",
    noteWork: "Work area is missing. Range was set to Entire Source.",
    noteGifFps: "GIF frame rate was limited to 50.",
    queued: "Added to the queue."
  };

  var FORMATS = [
    { id: "h264", label: "H.264", audio: true, even: true, progressiveOnly: true, ext: "mp4" },
    { id: "hevc", label: "HEVC", audio: true, even: true, progressiveOnly: true, ext: "mp4" },
    { id: "prores", label: "QuickTime ProRes", audio: true, even: false, progressiveOnly: false, ext: "mov" },
    { id: "dnxhd", label: "DNxHD", audio: true, even: false, progressiveOnly: false, ext: "mxf" },
    { id: "gif", label: "Animated GIF", audio: false, even: false, progressiveOnly: true, ext: "gif" },
    { id: "png", label: "PNG Sequence", audio: false, even: false, progressiveOnly: true, ext: "png" }
  ];

  var FPS_LIST = [23.976, 24, 25, 29.97, 30, 50, 59.94, 60];

  function clone(v) {
    return JSON.parse(JSON.stringify(v));
  }

  function isNum(n) {
    return typeof n === "number" && isFinite(n);
  }

  function num(n, fallback) {
    return isNum(n) ? n : fallback;
  }

  function clamp(n, a, b) {
    if (n < a) return a;
    if (n > b) return b;
    return n;
  }

  function formatById(id) {
    for (var i = 0; i < FORMATS.length; i++) {
      if (FORMATS[i].id === id) return FORMATS[i];
    }
    return FORMATS[0];
  }

  function builtinPresets() {
    return [
      preset("match", "Match Source – High Bitrate", true, {
        format: "h264",
        video: { width: 0, height: 0, fps: 0, field: "progressive", aspect: "square", qualityMode: "vbr1", crf: 18, bitrate: 16, maxBitrate: 20 },
        audio: { enabled: true, codec: "aac", sampleRate: 48000, channels: 2, bitrate: 320 },
        captions: "none",
        loudness: { enabled: false, target: -14, truePeak: -1 }
      }),
      preset("yt1080", "YouTube 1080p Full HD", true, {
        format: "h264",
        video: { width: 1920, height: 1080, fps: 0, field: "progressive", aspect: "wide", qualityMode: "vbr2", crf: 18, bitrate: 12, maxBitrate: 16 },
        audio: { enabled: true, codec: "aac", sampleRate: 48000, channels: 2, bitrate: 320 },
        captions: "none",
        loudness: { enabled: true, target: -14, truePeak: -1 }
      }),
      preset("yt2160", "YouTube 2160p 4K", true, {
        format: "h264",
        video: { width: 3840, height: 2160, fps: 0, field: "progressive", aspect: "wide", qualityMode: "vbr2", crf: 18, bitrate: 40, maxBitrate: 50 },
        audio: { enabled: true, codec: "aac", sampleRate: 48000, channels: 2, bitrate: 320 },
        captions: "none",
        loudness: { enabled: true, target: -14, truePeak: -1 }
      }),
      preset("shorts", "YouTube Shorts 1080×1920", true, verticalPreset()),
      preset("reels", "Instagram Reels 1080×1920", true, verticalPreset()),
      preset("tiktok", "TikTok 1080×1920", true, verticalPreset()),
      preset("gif", "Animated GIF", false, {
        format: "gif",
        video: { width: 640, height: 360, fps: 15, field: "progressive", aspect: "square", qualityMode: "crf", crf: 23, bitrate: 2, maxBitrate: 2 },
        audio: { enabled: false, codec: "aac", sampleRate: 48000, channels: 2, bitrate: 128 },
        captions: "none",
        loudness: { enabled: false, target: -14, truePeak: -1 }
      }),
      preset("prores", "Apple ProRes 422 HQ", false, {
        format: "prores",
        video: { width: 0, height: 0, fps: 0, field: "progressive", aspect: "square", qualityMode: "vbr1", crf: 18, bitrate: 220, maxBitrate: 220 },
        audio: { enabled: true, codec: "pcm", sampleRate: 48000, channels: 2, bitrate: 1536 },
        captions: "none",
        loudness: { enabled: false, target: -23, truePeak: -1 }
      })
    ];
  }

  function verticalPreset() {
    return {
      format: "h264",
      video: { width: 1080, height: 1920, fps: 30, field: "progressive", aspect: "vertical", qualityMode: "vbr1", crf: 20, bitrate: 10, maxBitrate: 12 },
      audio: { enabled: true, codec: "aac", sampleRate: 48000, channels: 2, bitrate: 192 },
      captions: "none",
      loudness: { enabled: true, target: -14, truePeak: -1 }
    };
  }

  function preset(id, name, fav, settings) {
    return { id: id, name: name, favourite: !!fav, builtin: true, settings: settings };
  }

  function defaultState() {
    return {
      source: {
        name: "Untitled",
        duration: 10,
        width: 1920,
        height: 1080,
        fps: 25,
        hasAudio: true,
        hasCaptions: false,
        workIn: 0,
        workOut: 10
      },
      inPoint: 0,
      outPoint: 10,
      playhead: 0,
      playing: false,
      fileName: "Untitled",
      folder: "",
      presetId: "match",
      presetQuery: "",
      presets: builtinPresets(),
      format: "h264",
      video: { width: 1920, height: 1080, fps: 25, field: "progressive", aspect: "square", qualityMode: "vbr1", crf: 18, bitrate: 16, maxBitrate: 20 },
      audio: { enabled: true, codec: "aac", sampleRate: 48000, channels: 2, bitrate: 320 },
      captions: "none",
      loudness: { enabled: false, target: -14, truePeak: -1 },
      range: "entire",
      tab: "video",
      queue: [],
      queueSeq: 0,
      showFolderNote: false,
      notes: []
    };
  }

  function mergeState(base, incoming) {
    var s = clone(base);
    if (!incoming || typeof incoming !== "object") return s;
    var keys = Object.keys(incoming);
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      if (k === "source" || k === "video" || k === "audio" || k === "loudness") {
        s[k] = Object.assign({}, s[k] || {}, incoming[k] || {});
      } else if (k === "presets" && Array.isArray(incoming.presets)) {
        s.presets = clone(incoming.presets);
      } else if (k === "queue" && Array.isArray(incoming.queue)) {
        s.queue = clone(incoming.queue);
      } else {
        s[k] = incoming[k];
      }
    }
    if (!Array.isArray(s.presets) || !s.presets.length) s.presets = builtinPresets();
    if (!Array.isArray(s.queue)) s.queue = [];
    if (!s.source) s.source = defaultState().source;
    if (!s.video) s.video = defaultState().video;
    if (!s.audio) s.audio = defaultState().audio;
    if (!s.loudness) s.loudness = defaultState().loudness;
    return s;
  }

  function sourceDuration(state) {
    var d = num(state.source && state.source.duration, 0);
    return d < 0 ? 0 : d;
  }

  function sourceFps(state) {
    var f = num(state.source && state.source.fps, 25);
    return f > 0 ? f : 25;
  }

  function cleanFileName(name) {
    var s = String(name == null ? "" : name);
    s = s.replace(/[\\\/:\*\?"<>\|]/g, "_");
    s = s.replace(/^\s+|\s+$/g, "");
    if (!s) s = "Untitled";
    return s;
  }

  function evenSize(n) {
    n = Math.round(n);
    if (n % 2 !== 0) n += 1;
    return n;
  }

  function resolveMatchSize(state, video) {
    var w = num(video.width, 0);
    var h = num(video.height, 0);
    if (w <= 0) w = num(state.source && state.source.width, 1920);
    if (h <= 0) h = num(state.source && state.source.height, 1080);
    return { width: w, height: h };
  }

  function correctState(input) {
    var state = mergeState(defaultState(), input);
    var notes = [];
    var srcDur = sourceDuration(state);
    var srcFps = sourceFps(state);
    var fmt = formatById(state.format);
    state.format = fmt.id;

    var inn = num(state.inPoint, 0);
    var out = num(state.outPoint, srcDur);
    var ph = num(state.playhead, 0);
    var inOutChanged = false;
    if (inn < 0) { inn = 0; inOutChanged = true; }
    if (out < 0) { out = 0; inOutChanged = true; }
    if (inn > srcDur) { inn = srcDur; inOutChanged = true; }
    if (out > srcDur) { out = srcDur; inOutChanged = true; }
    if (out < inn) {
      var tmp = inn; inn = out; out = tmp; inOutChanged = true;
    }
    if (srcDur > 0 && out === inn) {
      out = Math.min(srcDur, inn + 1 / srcFps);
      if (out === inn) inn = Math.max(0, out - 1 / srcFps);
      inOutChanged = true;
    }
    if (ph < 0) ph = 0;
    if (ph > srcDur) ph = srcDur;
    state.inPoint = inn;
    state.outPoint = out;
    state.playhead = ph;
    if (inOutChanged) notes.push(TEXT.noteInOut);

    var cleaned = cleanFileName(state.fileName);
    if (cleaned !== String(state.fileName == null ? "" : state.fileName)) notes.push(TEXT.noteName);
    state.fileName = cleaned;
    state.folder = String(state.folder == null ? "" : state.folder);
    if (!state.folder && state.showFolderNote) notes.push(TEXT.noteFolder);

    var video = Object.assign({}, state.video);
    var size = resolveMatchSize(state, video);
    var w = size.width;
    var h = size.height;
    if (!isNum(video.width) || !isNum(video.height) || video.width < 0 || video.height < 0) {
      notes.push(TEXT.noteSize);
    }
    if (w < 16 || h < 16 || w > 8192 || h > 8192) notes.push(TEXT.noteSize);
    w = clamp(Math.round(w) || 16, 16, 8192);
    h = clamp(Math.round(h) || 16, 16, 8192);
    if (fmt.even && (w % 2 || h % 2)) {
      w = evenSize(w);
      h = evenSize(h);
      notes.push(TEXT.noteOdd);
    }
    video.width = w;
    video.height = h;

    var fps = num(video.fps, 0);
    if (fps <= 0) fps = srcFps;
    if (!isNum(video.fps) || video.fps < 0) notes.push(TEXT.noteFps);
    if (fps < 1) { fps = 1; notes.push(TEXT.noteFps); }
    if (fps > 120) { fps = 120; notes.push(TEXT.noteFps); }
    if (fmt.id === "gif" && fps > 50) { fps = 50; notes.push(TEXT.noteGifFps); }
    video.fps = fps;

    if (fmt.progressiveOnly && video.field && video.field !== "progressive") {
      video.field = "progressive";
      notes.push(TEXT.noteField);
    }
    if (video.field !== "progressive" && video.field !== "upper" && video.field !== "lower") {
      video.field = "progressive";
    }
    if (video.aspect !== "square" && video.aspect !== "wide" && video.aspect !== "vertical") {
      video.aspect = "square";
    }

    var pid = state.presetId;
    if (pid === "shorts" || pid === "reels" || pid === "tiktok") {
      if (video.width !== 1080 || video.height !== 1920) {
        video.width = 1080;
        video.height = 1920;
        notes.push(TEXT.noteVertical);
      }
      video.aspect = "vertical";
    }

    var srcW = num(state.source && state.source.width, w);
    var srcH = num(state.source && state.source.height, h);
    if (srcW > 0 && srcH > 0) {
      var srcA = srcW / srcH;
      var dstA = video.width / video.height;
      if (Math.abs(srcA - dstA) > 0.02) notes.push(TEXT.noteAspect);
    }

    if (video.qualityMode !== "crf" && video.qualityMode !== "vbr1" && video.qualityMode !== "vbr2") {
      video.qualityMode = "vbr1";
    }
    var crf = num(video.crf, 18);
    if (crf < 0 || crf > 51 || !isNum(video.crf)) {
      crf = clamp(Math.round(crf) || 18, 0, 51);
      notes.push(TEXT.noteCrf);
    }
    video.crf = crf;
    var bitrate = num(video.bitrate, 0);
    var maxBitrate = num(video.maxBitrate, 0);
    if ((video.qualityMode === "vbr1" || video.qualityMode === "vbr2") && bitrate <= 0) {
      bitrate = defaultBitrate(video.width, video.height, video.fps, fmt.id);
      notes.push(TEXT.noteBitrate);
    }
    if (maxBitrate < bitrate) maxBitrate = bitrate;
    video.bitrate = bitrate;
    video.maxBitrate = maxBitrate;
    state.video = video;

    var audio = Object.assign({}, state.audio);
    if (!fmt.audio || !(state.source && state.source.hasAudio)) {
      if (audio.enabled) {
        audio.enabled = false;
        notes.push(fmt.id === "gif" ? TEXT.noteGifAudio : (fmt.id === "png" ? TEXT.notePngAudio : TEXT.noteLoudness));
      } else if (!fmt.audio && (state.loudness && state.loudness.enabled || state.captions === "burn")) {
        notes.push(fmt.id === "gif" ? TEXT.noteGifAudio : TEXT.notePngAudio);
      }
      audio.enabled = false;
    }
    if (audio.codec !== "aac" && audio.codec !== "pcm" && audio.codec !== "mp3") audio.codec = "aac";
    audio.sampleRate = num(audio.sampleRate, 48000) > 0 ? num(audio.sampleRate, 48000) : 48000;
    audio.channels = audio.channels === 1 ? 1 : 2;
    audio.bitrate = num(audio.bitrate, 192) > 0 ? num(audio.bitrate, 192) : 192;
    state.audio = audio;

    if (state.captions !== "none" && state.captions !== "burn" && state.captions !== "file") {
      state.captions = "none";
    }
    if (state.captions !== "none" && !(state.source && state.source.hasCaptions)) {
      state.captions = "none";
      notes.push(TEXT.noteCaptions);
    }
    if (state.captions === "burn" && !fmt.audio && fmt.id !== "h264") {
      /* burn-in is a picture operation; GIF/PNG can burn captions */
    }
    if ((fmt.id === "gif" || fmt.id === "png") && state.captions === "file") {
      /* sidecar still allowed */
    }

    var loud = Object.assign({ enabled: false, target: -14, truePeak: -1 }, state.loudness);
    loud.target = num(loud.target, -14);
    loud.truePeak = num(loud.truePeak, -1);
    if (loud.enabled && !audio.enabled) {
      loud.enabled = false;
      notes.push(TEXT.noteLoudness);
    }
    state.loudness = loud;

    if (state.range !== "entire" && state.range !== "inout" && state.range !== "work") {
      state.range = "entire";
    }
    if (state.range === "work") {
      var wi = num(state.source && state.source.workIn, NaN);
      var wo = num(state.source && state.source.workOut, NaN);
      if (!isNum(wi) || !isNum(wo) || wo <= wi) {
        state.range = "entire";
        notes.push(TEXT.noteWork);
      }
    }

    if (state.tab !== "video" && state.tab !== "audio" && state.tab !== "captions" && state.tab !== "loudness") {
      state.tab = "video";
    }

    state.notes = uniqueNotes(notes);
    return state;
  }

  function uniqueNotes(notes) {
    var out = [];
    for (var i = 0; i < notes.length; i++) {
      if (out.indexOf(notes[i]) < 0) out.push(notes[i]);
    }
    return out;
  }

  function defaultBitrate(w, h, fps, format) {
    if (format === "prores") return 220;
    if (format === "dnxhd") return 185;
    if (format === "gif" || format === "png") return 2;
    var px = w * h * Math.max(fps, 1);
    var mbps = px / (1920 * 1080 * 30) * 12;
    return Math.max(1, Math.round(mbps * 10) / 10);
  }

  function exportDuration(state) {
    var c = state.notes ? state : correctState(state);
    var dur = sourceDuration(c);
    if (c.range === "inout") return Math.max(0, c.outPoint - c.inPoint);
    if (c.range === "work") {
      return Math.max(0, num(c.source.workOut, dur) - num(c.source.workIn, 0));
    }
    return dur;
  }

  function bitsPerPixel(crf, format) {
    if (format === "prores") return 2.2;
    if (format === "dnxhd") return 1.8;
    if (format === "gif") return 0.35;
    if (format === "png") return 4;
    var base = format === "hevc" ? 0.045 : 0.07;
    return base * Math.pow(2, (23 - crf) / 6);
  }

  function estimateBytes(state) {
    var c = correctState(state);
    var dur = exportDuration(c);
    var v = c.video;
    var videoBits = 0;
    if (v.qualityMode === "crf") {
      videoBits = v.width * v.height * v.fps * dur * bitsPerPixel(v.crf, c.format);
    } else {
      videoBits = v.bitrate * 1000000 * dur;
    }
    var audioBits = 0;
    if (c.audio.enabled) audioBits = c.audio.bitrate * 1000 * dur;
    var total = (videoBits + audioBits) * 1.01;
    if (!isFinite(total) || total < 0) total = 0;
    return Math.round(total / 8);
  }

  function formatBytes(n) {
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
    if (n < 1024 * 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + " MB";
    return (n / (1024 * 1024 * 1024)).toFixed(2) + " GB";
  }

  function pad(n, w) {
    var s = String(Math.floor(Math.abs(n)));
    while (s.length < w) s = "0" + s;
    return s;
  }

  function timecode(seconds, fps) {
    fps = fps > 0 ? fps : 25;
    var sign = seconds < 0 ? "-" : "";
    var t = Math.abs(num(seconds, 0));
    var ff = Math.round((t - Math.floor(t)) * fps);
    var whole = Math.floor(t);
    if (ff >= Math.round(fps)) { ff = 0; whole += 1; }
    var ss = whole % 60;
    var mm = Math.floor(whole / 60) % 60;
    var hh = Math.floor(whole / 3600);
    return sign + pad(hh, 2) + ":" + pad(mm, 2) + ":" + pad(ss, 2) + ":" + pad(ff, 2);
  }

  function filterPresets(presets, query) {
    var q = String(query || "").toLowerCase();
    var list = [];
    for (var i = 0; i < presets.length; i++) {
      var p = presets[i];
      if (!q || String(p.name || "").toLowerCase().indexOf(q) >= 0) list.push(p);
    }
    list.sort(function (a, b) {
      if (!!b.favourite - !!a.favourite) return !!b.favourite - !!a.favourite;
      return String(a.name).localeCompare(String(b.name));
    });
    return list;
  }

  function applyPreset(state, presetId) {
    var next = mergeState(defaultState(), state);
    var found = null;
    for (var i = 0; i < next.presets.length; i++) {
      if (next.presets[i].id === presetId) found = next.presets[i];
    }
    if (!found) return next;
    next.presetId = found.id;
    var st = found.settings || {};
    if (st.format) next.format = st.format;
    if (st.video) next.video = Object.assign({}, next.video, clone(st.video));
    if (st.audio) next.audio = Object.assign({}, next.audio, clone(st.audio));
    if (st.captions) next.captions = st.captions;
    if (st.loudness) next.loudness = Object.assign({}, next.loudness, clone(st.loudness));
    if (next.video.width === 0) next.video.width = num(next.source.width, 1920);
    if (next.video.height === 0) next.video.height = num(next.source.height, 1080);
    if (next.video.fps === 0) next.video.fps = sourceFps(next);
    return next;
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
      }
      else if (k === "checked") node.checked = !!v;
      else if (k === "disabled") node.disabled = !!v;
      else if (k.slice(0, 2) === "on") node.addEventListener(k.slice(2).toLowerCase(), v);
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

  function onlyPlayheadChanged(a, b) {
    if (!a || !b) return false;
    var keys = ["inPoint", "outPoint", "fileName", "folder", "presetId", "presetQuery", "format", "captions", "range", "tab", "queueSeq", "playing", "showFolderNote"];
    for (var i = 0; i < keys.length; i++) {
      if (a[keys[i]] !== b[keys[i]]) return false;
    }
    if (JSON.stringify(a.source) !== JSON.stringify(b.source)) return false;
    if (JSON.stringify(a.video) !== JSON.stringify(b.video)) return false;
    if (JSON.stringify(a.audio) !== JSON.stringify(b.audio)) return false;
    if (JSON.stringify(a.loudness) !== JSON.stringify(b.loudness)) return false;
    if (JSON.stringify(a.presets) !== JSON.stringify(b.presets)) return false;
    if (JSON.stringify(a.queue) !== JSON.stringify(b.queue)) return false;
    return true;
  }

  function exportWindow(host, options) {
    if (!host) throw new Error("export_window needs a host element");
    options = options || {};
    var doc = host.ownerDocument || root.document;
    var state = defaultState();
    var listeners = { change: [], queue: [] };
    var drag = null;
    var destroyed = false;
    var focusId = "root";

    var rootEl = el(doc, "div", { className: "dc-export", tabindex: "0", role: "application", "aria-label": TEXT.title });
    host.appendChild(rootEl);

    function emit(type, payload) {
      var list = listeners[type] || [];
      for (var i = 0; i < list.length; i++) list[i](payload);
    }

    function commit(type, args, next) {
      var before = clone(state);
      var after = correctState(next);
      emit("change", { type: type, args: args || {}, before: before, after: after });
    }

    function view() {
      return correctState(state);
    }

    function onDocMove(ev) {
      if (!drag) return;
      var v = view();
      var rect = drag.bar.getBoundingClientRect();
      var w = Math.max(1, rect.width);
      var x = clamp((ev.clientX - rect.left) / w, 0, 1);
      var t = x * sourceDuration(v);
      drag.preview = t;
      drawBar(v, t, drag.kind);
    }

    function onDocUp() {
      if (!drag) return;
      var kind = drag.kind;
      var t = drag.preview;
      var bar = drag.bar;
      drag = null;
      unbindDoc();
      if (kind === "in") commit("setIn", { time: t }, Object.assign(clone(state), { inPoint: t }));
      else if (kind === "out") commit("setOut", { time: t }, Object.assign(clone(state), { outPoint: t }));
      else commit("setPlayhead", { time: t }, Object.assign(clone(state), { playhead: t }));
      if (bar) drawAll();
    }

    function onDocKey(ev) {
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
      doc.addEventListener("mousemove", onDocMove);
      doc.addEventListener("mouseup", onDocUp);
      doc.addEventListener("keydown", onDocKey);
    }

    function unbindDoc() {
      if (!docBound) return;
      docBound = false;
      doc.removeEventListener("mousemove", onDocMove);
      doc.removeEventListener("mouseup", onDocUp);
      doc.removeEventListener("keydown", onDocKey);
    }

    function drawPreview(v) {
      var canvas = rootEl.querySelector("canvas");
      if (!canvas) return;
      var dpr = root.devicePixelRatio || 1;
      var cssW = canvas.clientWidth || 640;
      var cssH = canvas.clientHeight || 360;
      if (cssW < 2) cssW = 640;
      if (cssH < 2) cssH = 360;
      canvas.width = Math.round(cssW * dpr);
      canvas.height = Math.round(cssH * dpr);
      var ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = "#0e0e0e";
      ctx.fillRect(0, 0, cssW, cssH);
      var srcW = Math.max(1, num(v.source.width, 1920));
      var srcH = Math.max(1, num(v.source.height, 1080));
      var scale = Math.min(cssW / srcW, cssH / srcH);
      var dw = srcW * scale;
      var dh = srcH * scale;
      var dx = (cssW - dw) / 2;
      var dy = (cssH - dh) / 2;
      var g = ctx.createLinearGradient(dx, dy, dx + dw, dy + dh);
      g.addColorStop(0, "#004b67");
      g.addColorStop(1, "#195d76");
      ctx.fillStyle = g;
      ctx.fillRect(dx, dy, dw, dh);
      ctx.fillStyle = "#d0d0d0";
      ctx.font = "12px Segoe UI, sans-serif";
      ctx.fillText(v.source.name || TEXT.source, dx + 10, dy + 20);
      ctx.fillStyle = "#4096f3";
      ctx.fillText(timecode(v.playhead, sourceFps(v)), dx + 10, dy + 38);
      var meta = rootEl.querySelector(".dc-export-preview-meta");
      if (meta) meta.textContent = timecode(v.playhead, sourceFps(v)) + "  " + v.video.width + "×" + v.video.height;
    }

    function drawBar(v, previewTime, kind) {
      var bar = rootEl.querySelector(".dc-export-bar");
      if (!bar) return;
      var dur = Math.max(sourceDuration(v), 0.0001);
      var inn = v.inPoint;
      var out = v.outPoint;
      var ph = v.playhead;
      if (kind === "in") inn = previewTime;
      if (kind === "out") out = previewTime;
      if (kind === "play") ph = previewTime;
      if (out < inn) { var t = inn; inn = out; out = t; }
      var rangeEl = bar.querySelector(".dc-export-bar-range");
      var inEl = bar.querySelector(".dc-export-bar-in");
      var outEl = bar.querySelector(".dc-export-bar-out");
      var playEl = bar.querySelector(".dc-export-bar-play");
      if (rangeEl) {
        rangeEl.style.left = (inn / dur) * 100 + "%";
        rangeEl.style.width = ((out - inn) / dur) * 100 + "%";
      }
      if (inEl) inEl.style.left = (inn / dur) * 100 + "%";
      if (outEl) outEl.style.left = (out / dur) * 100 + "%";
      if (playEl) playEl.style.left = (ph / dur) * 100 + "%";
    }

    function fieldRow(label, control) {
      return el(doc, "div", { className: "dc-export-row" }, [
        el(doc, "label", { text: label }),
        el(doc, "div", { className: "dc-grow" }, [control])
      ]);
    }

    function textInput(id, value, onCommit, disabled) {
      var inp = el(doc, "input", { type: "text", id: id, value: value == null ? "" : String(value), disabled: !!disabled });
      inp.addEventListener("change", function () { onCommit(inp.value); });
      inp.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") { onCommit(inp.value); ev.preventDefault(); }
      });
      return inp;
    }

    function numInput(id, value, onCommit, disabled) {
      var inp = el(doc, "input", { type: "number", id: id, value: String(value), disabled: !!disabled });
      inp.addEventListener("change", function () { onCommit(Number(inp.value)); });
      return inp;
    }

    function selectInput(id, value, items, onCommit, disabled) {
      var sel = el(doc, "select", { id: id, disabled: !!disabled });
      items.forEach(function (it) {
        var opt = el(doc, "option", { value: it.id, text: it.label });
        if (String(it.id) === String(value)) opt.selected = true;
        sel.appendChild(opt);
      });
      sel.value = String(value);
      sel.addEventListener("change", function () { onCommit(sel.value); });
      return sel;
    }

    function drawAll() {
      if (destroyed) return;
      var v = view();
      clear(rootEl);

      var head = el(doc, "div", { className: "dc-export-head" }, [
        el(doc, "h1", { text: TEXT.title }),
        el(doc, "span", { className: "dc-muted", text: v.source && v.source.name ? v.source.name : TEXT.noSource })
      ]);

      var canvas = el(doc, "canvas", { width: "640", height: "360" });
      var preview = el(doc, "div", { className: "dc-export-preview" }, [
        canvas,
        el(doc, "div", { className: "dc-export-preview-meta" })
      ]);

      var bar = el(doc, "div", { className: "dc-export-bar", tabindex: "0", title: TEXT.inPoint + " / " + TEXT.outPoint });
      bar.appendChild(el(doc, "div", { className: "dc-export-bar-range" }));
      bar.appendChild(el(doc, "div", { className: "dc-export-bar-in", title: TEXT.inPoint }));
      bar.appendChild(el(doc, "div", { className: "dc-export-bar-out", title: TEXT.outPoint }));
      bar.appendChild(el(doc, "div", { className: "dc-export-bar-play", title: TEXT.play }));

      function startDrag(kind, ev) {
        drag = { kind: kind, bar: bar, preview: v.playhead };
        bindDoc();
        onDocMove(ev);
        ev.preventDefault();
      }
      bar.querySelector(".dc-export-bar-in").addEventListener("mousedown", function (ev) { startDrag("in", ev); });
      bar.querySelector(".dc-export-bar-out").addEventListener("mousedown", function (ev) { startDrag("out", ev); });
      bar.querySelector(".dc-export-bar-play").addEventListener("mousedown", function (ev) { startDrag("play", ev); });
      bar.addEventListener("mousedown", function (ev) {
        if (ev.target !== bar && ev.target.className !== "dc-export-bar-range") return;
        startDrag("play", ev);
      });

      var times = el(doc, "div", { className: "dc-export-times" }, [
        el(doc, "span", { text: TEXT.inPoint + " " + timecode(v.inPoint, sourceFps(v)) }),
        el(doc, "span", { text: TEXT.duration + " " + timecode(exportDuration(v), sourceFps(v)) }),
        el(doc, "span", { text: TEXT.outPoint + " " + timecode(v.outPoint, sourceFps(v)) })
      ]);

      var left = el(doc, "div", { className: "dc-export-left" }, [preview, bar, times]);

      var search = textInput("preset-search", state.presetQuery || "", function (val) {
        commit("searchPresets", { query: val }, Object.assign(clone(state), { presetQuery: val }));
      });
      search.setAttribute("placeholder", TEXT.searchPresets);

      var plist = el(doc, "div", { className: "dc-export-presets", tabindex: "0" });
      var shown = filterPresets(v.presets, state.presetQuery);
      if (!shown.length) {
        plist.appendChild(el(doc, "div", { className: "dc-export-preset dc-muted", text: TEXT.emptyPresets }));
      }
      shown.forEach(function (p) {
        var star = el(doc, "button", {
          className: "dc-star" + (p.favourite ? " on" : ""),
          title: TEXT.favourite,
          text: p.favourite ? "★" : "☆"
        });
        star.addEventListener("click", function (ev) {
          ev.stopPropagation();
          api.command("toggleFavorite", { id: p.id });
        });
        var row = el(doc, "div", {
          className: "dc-export-preset" + (p.id === v.presetId ? " on" : ""),
          "data-id": p.id
        }, [star, el(doc, "span", { text: p.name })]);
        row.addEventListener("click", function () { api.command("setPreset", { id: p.id }); });
        plist.appendChild(row);
      });

      var presetBtns = el(doc, "div", { className: "dc-export-row" }, [
        el(doc, "button", { text: TEXT.savePreset, title: TEXT.savePreset, onclick: function () { api.command("savePreset", { name: v.fileName + " preset" }); } }),
        el(doc, "button", { text: TEXT.deletePreset, title: TEXT.deletePreset, onclick: function () { api.command("deletePreset", { id: v.presetId }); } })
      ]);

      var nameRow = fieldRow(TEXT.fileName, textInput("file-name", state.fileName, function (val) {
        commit("setFileName", { fileName: val }, Object.assign(clone(state), { fileName: val }));
      }));
      var folderInput = textInput("folder", state.folder, function (val) {
        commit("setFolder", { folder: val }, Object.assign(clone(state), { folder: val }));
      });
      var browse = el(doc, "button", { text: TEXT.browse, title: TEXT.browse });
      browse.addEventListener("click", function () {
        emit("change", { type: "browseFolder", args: {}, before: clone(state), after: clone(state) });
      });
      var folderRow = el(doc, "div", { className: "dc-export-row" }, [
        el(doc, "label", { text: TEXT.folder }),
        el(doc, "div", { className: "dc-grow" }, [folderInput]),
        browse
      ]);

      var formatSel = selectInput("format", v.format, FORMATS.map(function (f) { return { id: f.id, label: f.label }; }), function (val) {
        api.command("setFormat", { format: val });
      });

      var tabs = el(doc, "div", { className: "dc-export-tabs" }, [
        tabBtn("video", TEXT.video, v.tab),
        tabBtn("audio", TEXT.audio, v.tab),
        tabBtn("captions", TEXT.captions, v.tab),
        tabBtn("loudness", TEXT.loudness, v.tab)
      ]);

      var panel = el(doc, "div", { className: "dc-export-section" });
      if (v.tab === "video") {
        panel.appendChild(fieldRow(TEXT.width, numInput("width", v.video.width, function (n) { api.command("setVideo", { width: n }); })));
        panel.appendChild(fieldRow(TEXT.height, numInput("height", v.video.height, function (n) { api.command("setVideo", { height: n }); })));
        panel.appendChild(fieldRow(TEXT.fps, selectInput("fps", String(v.video.fps), FPS_LIST.map(function (f) { return { id: String(f), label: String(f) }; }).concat(
          FPS_LIST.indexOf(v.video.fps) < 0 ? [{ id: String(v.video.fps), label: String(v.video.fps) }] : []
        ), function (val) { api.command("setVideo", { fps: Number(val) }); })));
        panel.appendChild(fieldRow(TEXT.field, selectInput("field", v.video.field, [
          { id: "progressive", label: TEXT.progressive },
          { id: "upper", label: TEXT.upper },
          { id: "lower", label: TEXT.lower }
        ], function (val) { api.command("setVideo", { field: val }); }, formatById(v.format).progressiveOnly)));
        panel.appendChild(fieldRow(TEXT.aspect, selectInput("aspect", v.video.aspect, [
          { id: "square", label: TEXT.square },
          { id: "wide", label: TEXT.wide },
          { id: "vertical", label: TEXT.vertical }
        ], function (val) { api.command("setVideo", { aspect: val }); })));
        panel.appendChild(fieldRow(TEXT.quality, selectInput("quality", v.video.qualityMode, [
          { id: "crf", label: TEXT.crfMode },
          { id: "vbr1", label: TEXT.vbr1 },
          { id: "vbr2", label: TEXT.vbr2 }
        ], function (val) { api.command("setVideo", { qualityMode: val }); })));
        if (v.video.qualityMode === "crf") {
          panel.appendChild(fieldRow(TEXT.crf, numInput("crf", v.video.crf, function (n) { api.command("setVideo", { crf: n }); })));
        } else {
          panel.appendChild(fieldRow(TEXT.bitrate, numInput("bitrate", v.video.bitrate, function (n) { api.command("setVideo", { bitrate: n }); })));
          panel.appendChild(fieldRow(TEXT.maxBitrate, numInput("max-bitrate", v.video.maxBitrate, function (n) { api.command("setVideo", { maxBitrate: n }); })));
        }
      } else if (v.tab === "audio") {
        var audioOff = !formatById(v.format).audio || !v.source.hasAudio;
        panel.appendChild(fieldRow(TEXT.audio, selectInput("audio-on", v.audio.enabled ? "1" : "0", [
          { id: "1", label: "On" }, { id: "0", label: "Off" }
        ], function (val) { api.command("setAudio", { enabled: val === "1" }); }, audioOff)));
        panel.appendChild(fieldRow(TEXT.codec, selectInput("acodec", v.audio.codec, [
          { id: "aac", label: "AAC" }, { id: "mp3", label: "MP3" }, { id: "pcm", label: "PCM" }
        ], function (val) { api.command("setAudio", { codec: val }); }, audioOff || !v.audio.enabled)));
        panel.appendChild(fieldRow(TEXT.sampleRate, selectInput("arate", String(v.audio.sampleRate), [
          { id: "44100", label: "44100" }, { id: "48000", label: "48000" }
        ], function (val) { api.command("setAudio", { sampleRate: Number(val) }); }, audioOff || !v.audio.enabled)));
        panel.appendChild(fieldRow(TEXT.channels, selectInput("ach", String(v.audio.channels), [
          { id: "1", label: "Mono" }, { id: "2", label: "Stereo" }
        ], function (val) { api.command("setAudio", { channels: Number(val) }); }, audioOff || !v.audio.enabled)));
        panel.appendChild(fieldRow(TEXT.audioBitrate, numInput("abitrate", v.audio.bitrate, function (n) { api.command("setAudio", { bitrate: n }); }, audioOff || !v.audio.enabled)));
      } else if (v.tab === "captions") {
        panel.appendChild(fieldRow(TEXT.captions, selectInput("captions", v.captions, [
          { id: "none", label: TEXT.captionsNone },
          { id: "burn", label: TEXT.captionsBurn },
          { id: "file", label: TEXT.captionsFile }
        ], function (val) { api.command("setCaptions", { captions: val }); })));
      } else {
        panel.appendChild(fieldRow(TEXT.loudnessOn, selectInput("loud-on", v.loudness.enabled ? "1" : "0", [
          { id: "1", label: "On" }, { id: "0", label: "Off" }
        ], function (val) { api.command("setLoudness", { enabled: val === "1" }); }, !v.audio.enabled)));
        panel.appendChild(fieldRow(TEXT.loudnessTarget, numInput("loud-target", v.loudness.target, function (n) { api.command("setLoudness", { target: n }); }, !v.loudness.enabled)));
        panel.appendChild(fieldRow(TEXT.truePeak, numInput("true-peak", v.loudness.truePeak, function (n) { api.command("setLoudness", { truePeak: n }); }, !v.loudness.enabled)));
      }

      var rangeSel = selectInput("range", v.range, [
        { id: "entire", label: TEXT.rangeEntire },
        { id: "inout", label: TEXT.rangeInOut },
        { id: "work", label: TEXT.rangeWork }
      ], function (val) { api.command("setRange", { range: val }); });

      var notesBox = null;
      if (v.notes && v.notes.length) {
        notesBox = el(doc, "div", { className: "dc-export-notes", role: "status" });
        v.notes.forEach(function (n) { notesBox.appendChild(el(doc, "div", { text: n })); });
      }

      var right = el(doc, "div", { className: "dc-export-right" }, [
        el(doc, "div", { className: "dc-export-section" }, [
          el(doc, "h2", { text: TEXT.presets }),
          search,
          plist,
          presetBtns
        ]),
        nameRow,
        folderRow,
        fieldRow(TEXT.format, formatSel),
        tabs,
        panel,
        fieldRow(TEXT.range, rangeSel),
        notesBox
      ]);

      var body = el(doc, "div", { className: "dc-export-body" }, [left, right]);
      var queueBtn = el(doc, "button", { className: "dc-cta", text: TEXT.queue, title: TEXT.queue + " (Enter)" });
      queueBtn.addEventListener("click", function () { api.command("queue"); });
      var playBtn = el(doc, "button", { text: v.playing ? TEXT.pause : TEXT.play, title: "Space" });
      playBtn.addEventListener("click", function () { api.command(v.playing ? "pause" : "play"); });
      var foot = el(doc, "div", { className: "dc-export-foot" }, [
        playBtn,
        el(doc, "span", { className: "dc-export-est", text: TEXT.estimate + ": " + formatBytes(estimateBytes(v)) }),
        el(doc, "span", { className: "dc-spacer" }),
        queueBtn
      ]);

      rootEl.appendChild(head);
      rootEl.appendChild(body);
      rootEl.appendChild(foot);
      drawPreview(v);
      drawBar(v);
    }

    function tabBtn(id, label, current) {
      var b = el(doc, "button", { className: current === id ? "on" : "", text: label, title: label });
      b.addEventListener("click", function () { api.command("setTab", { tab: id }); });
      return b;
    }

    function onRootKey(ev) {
      var key = ev.key;
      var tag = ev.target && ev.target.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") {
        if (key === "Escape" && drag) {
          drag = null;
          unbindDoc();
          drawAll();
          ev.preventDefault();
        }
        return;
      }
      var v = view();
      if (key === " " || key === "Spacebar") {
        api.command(v.playing ? "pause" : "play");
        ev.preventDefault();
      } else if (key === "i" || key === "I") {
        api.command("setIn", { time: v.playhead });
        ev.preventDefault();
      } else if (key === "o" || key === "O") {
        api.command("setOut", { time: v.playhead });
        ev.preventDefault();
      } else if (key === "ArrowLeft") {
        api.command("nudge", { frames: ev.shiftKey ? -10 : -1 });
        ev.preventDefault();
      } else if (key === "ArrowRight") {
        api.command("nudge", { frames: ev.shiftKey ? 10 : 1 });
        ev.preventDefault();
      } else if (key === "Enter" && ev.target && ev.target.tagName !== "INPUT" && ev.target.tagName !== "SELECT") {
        api.command("queue");
        ev.preventDefault();
      } else if (key === "Escape" && drag) {
        drag = null;
        unbindDoc();
        drawAll();
        ev.preventDefault();
      }
    }

    rootEl.addEventListener("keydown", onRootKey);

    var api = {
      set: function (next) {
        var prev = state;
        state = mergeState(defaultState(), next || {});
        if (onlyPlayheadChanged(prev, state) && rootEl.querySelector("canvas")) {
          var v = view();
          drawPreview(v);
          drawBar(v);
          var playBtn = rootEl.querySelector(".dc-export-foot button");
          if (playBtn) playBtn.textContent = v.playing ? TEXT.pause : TEXT.play;
        } else {
          drawAll();
        }
        return api;
      },
      get: function () {
        return clone(state);
      },
      on: function (name, fn) {
        if (!listeners[name]) listeners[name] = [];
        listeners[name].push(fn);
        return api;
      },
      command: function (name, args) {
        args = args || {};
        var next = clone(state);
        var v = view();
        if (name === "setPreset") {
          commit("setPreset", args, applyPreset(next, args.id));
        } else if (name === "searchPresets") {
          next.presetQuery = String(args.query == null ? "" : args.query);
          commit("searchPresets", args, next);
        } else if (name === "toggleFavorite") {
          next.presets = next.presets.map(function (p) {
            if (p.id !== args.id) return p;
            var c = clone(p);
            c.favourite = !c.favourite;
            return c;
          });
          commit("toggleFavorite", args, next);
        } else if (name === "savePreset") {
          var id = "own-" + (next.presets.length + 1) + "-" + cleanFileName(args.name || "preset");
          next.presets.push({
            id: id,
            name: String(args.name || "Own preset"),
            favourite: false,
            builtin: false,
            settings: {
              format: v.format,
              video: clone(v.video),
              audio: clone(v.audio),
              captions: v.captions,
              loudness: clone(v.loudness)
            }
          });
          next.presetId = id;
          commit("savePreset", args, next);
        } else if (name === "deletePreset") {
          var target = null;
          next.presets.forEach(function (p) { if (p.id === (args.id || next.presetId)) target = p; });
          if (target && !target.builtin) {
            next.presets = next.presets.filter(function (p) { return p.id !== target.id; });
            if (next.presetId === target.id) next.presetId = "match";
            commit("deletePreset", args, next);
          }
        } else if (name === "setFormat") {
          next.format = args.format;
          commit("setFormat", args, next);
        } else if (name === "setVideo") {
          next.video = Object.assign({}, next.video, args);
          commit("setVideo", args, next);
        } else if (name === "setAudio") {
          next.audio = Object.assign({}, next.audio, args);
          commit("setAudio", args, next);
        } else if (name === "setCaptions") {
          next.captions = args.captions;
          commit("setCaptions", args, next);
        } else if (name === "setLoudness") {
          next.loudness = Object.assign({}, next.loudness, args);
          commit("setLoudness", args, next);
        } else if (name === "setRange") {
          next.range = args.range;
          commit("setRange", args, next);
        } else if (name === "setFileName") {
          next.fileName = args.fileName;
          commit("setFileName", args, next);
        } else if (name === "setFolder") {
          next.folder = args.folder;
          commit("setFolder", args, next);
        } else if (name === "setIn") {
          next.inPoint = num(args.time, v.playhead);
          commit("setIn", args, next);
        } else if (name === "setOut") {
          next.outPoint = num(args.time, v.playhead);
          commit("setOut", args, next);
        } else if (name === "setPlayhead") {
          next.playhead = num(args.time, 0);
          commit("setPlayhead", args, next);
        } else if (name === "nudge") {
          var fps = sourceFps(v);
          next.playhead = v.playhead + (num(args.frames, 0) / fps);
          commit("nudge", args, next);
        } else if (name === "setTab") {
          next.tab = args.tab;
          commit("setTab", args, next);
        } else if (name === "play") {
          next.playing = true;
          commit("play", args, next);
        } else if (name === "pause") {
          next.playing = false;
          commit("pause", args, next);
        } else if (name === "queue") {
          var corrected = correctState(next);
          if (!corrected.folder) {
            next.showFolderNote = true;
            commit("queueBlocked", args, next);
            return api;
          }
          var seq = num(corrected.queueSeq, 0) + 1;
          var job = {
            id: "job-" + seq,
            fileName: corrected.fileName,
            folder: corrected.folder,
            format: corrected.format,
            video: clone(corrected.video),
            audio: clone(corrected.audio),
            captions: corrected.captions,
            loudness: clone(corrected.loudness),
            range: corrected.range,
            inPoint: corrected.inPoint,
            outPoint: corrected.outPoint,
            estimateBytes: estimateBytes(corrected)
          };
          corrected.queue = (corrected.queue || []).concat([job]);
          corrected.queueSeq = seq;
          var before = clone(state);
          emit("change", { type: "queue", args: { job: job }, before: before, after: corrected });
          emit("queue", job);
        } else if (name === "correct") {
          commit("correct", args, next);
        }
        return api;
      },
      commands: function () {
        return [
          { name: "setPreset", label: TEXT.presets, keys: [], args: { id: "string" } },
          { name: "searchPresets", label: TEXT.searchPresets, keys: [], args: { query: "string" } },
          { name: "toggleFavorite", label: TEXT.favourite, keys: [], args: { id: "string" } },
          { name: "savePreset", label: TEXT.savePreset, keys: [], args: { name: "string" } },
          { name: "deletePreset", label: TEXT.deletePreset, keys: [], args: { id: "string" } },
          { name: "setFormat", label: TEXT.format, keys: [], args: { format: "string" } },
          { name: "setVideo", label: TEXT.video, keys: [], args: {} },
          { name: "setAudio", label: TEXT.audio, keys: [], args: {} },
          { name: "setCaptions", label: TEXT.captions, keys: [], args: { captions: "string" } },
          { name: "setLoudness", label: TEXT.loudness, keys: [], args: {} },
          { name: "setRange", label: TEXT.range, keys: [], args: { range: "string" } },
          { name: "setIn", label: TEXT.inPoint, keys: ["I"], args: { time: "number" } },
          { name: "setOut", label: TEXT.outPoint, keys: ["O"], args: { time: "number" } },
          { name: "nudge", label: "Nudge playhead", keys: ["ArrowLeft", "ArrowRight"], args: { frames: "number" } },
          { name: "play", label: TEXT.play, keys: ["Space"], args: {} },
          { name: "pause", label: TEXT.pause, keys: ["Space"], args: {} },
          { name: "queue", label: TEXT.queue, keys: ["Enter"], args: {} },
          { name: "correct", label: "Correct settings", keys: [], args: {} }
        ];
      },
      destroy: function () {
        if (destroyed) return;
        destroyed = true;
        drag = null;
        unbindDoc();
        rootEl.removeEventListener("keydown", onRootKey);
        if (rootEl.parentNode) rootEl.parentNode.removeChild(rootEl);
      },
      corrected: function () {
        return correctState(state);
      },
      estimateBytes: function () {
        return estimateBytes(state);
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
  DCUI.export_window = wrapShared(exportWindow);
  DCUI._export = {
    TEXT: TEXT,
    defaultState: defaultState,
    correctState: correctState,
    estimateBytes: estimateBytes,
    formatBytes: formatBytes,
    timecode: timecode,
    filterPresets: filterPresets,
    applyPreset: applyPreset,
    builtinPresets: builtinPresets,
    exportDuration: exportDuration,
    cleanFileName: cleanFileName
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = DCUI;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
