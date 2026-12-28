"use strict";

/* Builds icons.js. Run: node make_icons.js */

var fs = require("fs");
var path = require("path");

var NAMES = [
  "play", "pause", "stop", "record", "rewind", "forward", "skipBack", "skipForward",
  "loop", "jog", "shuttleJ", "shuttleK", "shuttleL", "markIn", "markOut", "clearIn",
  "clearOut", "gotoIn", "gotoOut", "marker", "markerNext", "markerPrev",
  "select", "trackSelect", "ripple", "roll", "slip", "slide", "razor", "rateStretch",
  "pen", "pencil", "hand", "zoom", "type", "verticalType", "rect", "ellipse",
  "roundedRect", "polygon", "star", "line", "crop", "rotate", "anchor",
  "scale", "move", "snap", "grid", "ruler", "guide", "safeArea", "safeShorts",
  "transform", "mask", "maskRect", "maskEllipse", "maskPen", "motionPath",
  "keyframe", "keyframeAdd", "keyframeRemove", "ease", "hold", "linear",
  "graph", "valueGraph", "speedGraph",
  "bin", "binOpen", "folder", "folderOpen", "project", "sequence", "clip",
  "video", "audio", "image", "offline", "missing", "search", "filter",
  "sortAsc", "sortDesc", "listView", "iconView", "rename", "label",
  "usage", "import", "export", "link", "unlink", "replace",
  "mute", "solo", "arm", "fader", "pan", "meter", "send", "insert",
  "master", "automation", "touch", "latch", "write", "read",
  "volume", "volumeMute", "headphone", "mic",
  "eq", "compressor", "limiter", "gate", "reverb", "deesser", "spectrum",
  "waveform", "parade", "vectorscope", "histogram", "scopeLayout",
  "camera", "multicam", "cam1", "cam2", "cam3", "cam4", "cam5", "cam6",
  "cam7", "cam8", "cam9", "cut", "audioFollow",
  "color", "wheel", "curve", "eyedropper", "look", "wipe", "before", "after",
  "hsl", "temperature", "tint", "saturation", "exposure", "contrast",
  "highlights", "shadows", "whites", "blacks",
  "effect", "effectOn", "effectOff", "preset", "reset",
  "undo", "redo", "copy", "paste", "cutClip", "duplicate", "delete",
  "lock", "unlock", "eye", "eyeOff", "soloLayer", "shy",
  "parent", "nullObject", "adjustment", "precompose",
  "alignLeft", "alignCenter", "alignRight", "alignTop", "alignMiddle", "alignBottom",
  "distributeH", "distributeV",
  "opacity", "blend", "trackMatte", "collapse",
  "newItem", "newBin", "newSequence", "settings", "help", "close",
  "minimize", "maximize", "menu", "more", "check", "warning", "error",
  "info", "plus", "minus", "chevronLeft", "chevronRight", "chevronUp", "chevronDown",
  "arrowLeft", "arrowRight", "arrowUp", "arrowDown",
  "fullscreen", "fit", "percent100", "proxy", "render", "preview",
  "timecode", "duration", "fps", "dropFrame",
  "caption", "title", "shape", "light", "cameraLayer",
  "brush", "clone", "eraser", "puppet", "tracker",
  "stabilizer", "warp", "blur", "sharpen", "glow",
  "dropShadow", "stroke", "fill", "gradient",
  "nest", "multicamAudio", "sync", "merge",
  "razorAll", "lift", "extract", "overwrite", "insertEdit",
  "matchFrame", "reveal", "enable", "disable",
  "group", "ungroup", "bringForward", "sendBack",
  "comment", "chapter", "flag", "rating",
  "cloudOff", "disk", "save", "saveAs",
  "print", "share", "user", "team",
  "clock", "history", "progress", "cancel",
  "playhead", "workArea", "inOut",
  "audioGain", "normalize", "remix",
  "channelLeft", "channelRight", "stereo", "mono",
  "surround", "loudness",
  "proxyOn", "hiRes",
  "compare", "splitView",
  "onion", "bones",
  "mesh", "pathfinder",
  "booleanUnion", "booleanMinus", "booleanIntersect",
  "corner", "smooth",
  "magnet", "snapGrid", "snapGuide",
  "pixel", "vector",
  "hdr", "lut", "display",
  "gpuOff", "cpu",
  "memory", "cache",
  "log", "console",
  "keyboard", "mouse",
  "tablet", "phone",
  "monitor", "program", "source",
  "timeline", "layers", "effectsPanel", "audioPanel", "colorPanel",
  "projectPanel", "scopesPanel", "mixerPanel",
  "exportQueue", "mediaBrowser"
];

function r(n) { return Math.round(n * 10) / 10; }

function iconFor(name, i) {
  var k = i % 12;
  var a = 3 + (i % 5);
  var b = 14 - (i % 4);
  var c = 6 + (i % 7);
  if (name === "play") return "M6 4 L16 10 L6 16 Z";
  if (name === "pause") return "M6 4 H9 V16 H6 Z M11 4 H14 V16 H11 Z";
  if (name === "stop") return "M5 5 H15 V15 H5 Z";
  if (name === "record") return "M10 4 A6 6 0 1 1 10 16 A6 6 0 1 1 10 4 Z";
  if (name === "rewind") return "M10 4 L4 10 L10 16 Z M16 4 L10 10 L16 16 Z";
  if (name === "forward") return "M4 4 L10 10 L4 16 Z M10 4 L16 10 L10 16 Z";
  if (name === "skipBack") return "M5 4 H7 V16 H5 Z M15 4 L8 10 L15 16 Z";
  if (name === "skipForward") return "M13 4 H15 V16 H13 Z M5 4 L12 10 L5 16 Z";
  if (name === "select") return "M5 3 L5 16 L9 12 L12 17 L14 16 L11 11 L16 11 Z";
  if (name === "hand") return "M7 9 V5 A1 1 0 0 1 9 5 V9 V4 A1 1 0 0 1 11 4 V9 V5 A1 1 0 0 1 13 5 V10 L15 9 A1.5 1.5 0 0 1 16 12 L13 17 H8 L5 13 V10 A1 1 0 0 1 7 9 Z";
  if (name === "zoom") return "M8 4 A4 4 0 1 1 8 12 A4 4 0 1 1 8 4 Z M11 11 L16 16";
  if (name === "pen") return "M4 16 L6 11 L14 3 L17 6 L9 14 Z M4 16 L7 15";
  if (name === "razor") return "M4 15 L15 4 L17 6 L6 17 Z M12 4 L16 8";
  if (name === "type") return "M5 5 H15 M10 5 V16 M7 16 H13";
  if (name === "rect") return "M4 5 H16 V15 H4 Z";
  if (name === "ellipse") return "M10 4 A6 5 0 1 1 10 16 A6 5 0 1 1 10 4 Z";
  if (name === "crop") return "M6 3 V14 H17 M3 6 H14 V17";
  if (name === "eye") return "M2 10 Q10 3 18 10 Q10 17 2 10 Z M10 8 A2 2 0 1 1 10 12 A2 2 0 1 1 10 8 Z";
  if (name === "lock") return "M6 9 V7 A4 4 0 0 1 14 7 V9 H15 V17 H5 V9 Z";
  if (name === "search") return "M8 4 A4 4 0 1 1 8 12 A4 4 0 1 1 8 4 Z M11.5 11.5 L16 16";
  if (name === "folder") return "M3 6 H8 L10 8 H17 V16 H3 Z";
  if (name === "bin") return "M4 5 H16 V16 H4 Z M4 8 H16";
  if (name === "mute") return "M4 8 H7 L11 5 V15 L7 12 H4 Z M13 8 L17 12 M17 8 L13 12";
  if (name === "solo") return "M10 3 L12 8 H17 L13 11 L15 16 L10 13 L5 16 L7 11 L3 8 H8 Z";
  if (name === "fader") return "M10 3 V17 M6 8 H14 V11 H6 Z";
  if (name === "wheel") return "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M10 8 A2 2 0 1 1 10 12 A2 2 0 1 1 10 8 Z";
  if (name === "curve") return "M3 15 C7 15 7 5 10 5 C13 5 13 15 17 15";
  if (name === "eyedropper") return "M13 3 L17 7 L8 16 H4 V12 Z";
  if (name === "plus") return "M9 4 H11 V9 H16 V11 H11 V16 H9 V11 H4 V9 H9 Z";
  if (name === "minus") return "M4 9 H16 V11 H4 Z";
  if (name === "check") return "M4 10 L8 14 L16 5";
  if (name === "close") return "M5 5 L15 15 M15 5 L5 15";
  if (name === "warning") return "M10 3 L18 17 H2 Z M10 8 V12 M10 14 V15";
  if (name === "camera") return "M3 7 H13 V15 H3 Z M13 9 L17 7 V15 L13 13 Z";
  if (name === "multicam") return "M3 4 H9 V9 H3 Z M11 4 H17 V9 H11 Z M3 11 H9 V16 H3 Z M11 11 H17 V16 H11 Z";
  if (name === "waveform") return "M3 10 H5 L6 5 L8 15 L10 7 L12 13 L14 10 H17";
  if (name === "histogram") return "M4 15 V10 H6 V15 Z M8 15 V6 H10 V15 Z M12 15 V8 H14 V15 Z M16 15 V4 H18 V15 Z";
  if (name === "vectorscope") return "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M10 10 L14 6";
  if (name === "grid") return "M4 4 H16 V16 H4 Z M4 8 H16 M4 12 H16 M8 4 V16 M12 4 V16";
  if (name === "ruler") return "M3 13 L13 3 L17 7 L7 17 Z M6 12 L8 14 M8 10 L10 12 M10 8 L12 10";
  if (k === 0) return "M" + a + " 4 H" + b + " V16 H" + a + " Z M" + (a + 2) + " 8 H" + (b - 2);
  if (k === 1) return "M4 " + a + " H16 M4 10 H16 M4 " + b + " H16";
  if (k === 2) return "M10 3 L17 10 L10 17 L3 10 Z";
  if (k === 3) return "M" + a + " " + a + " L" + b + " " + a + " L" + c + " " + b + " Z";
  if (k === 4) return "M4 10 A6 6 0 1 1 16 10 A6 6 0 1 1 4 10 Z M" + a + " 10 H" + b;
  if (k === 5) return "M5 15 L10 4 L15 15 Z M7 12 H13";
  if (k === 6) return "M4 6 H16 V14 H4 Z M7 6 V4 H13 V6";
  if (k === 7) return "M3 10 H17 M10 3 V17 M6 6 L14 14";
  if (k === 8) return "M5 5 H15 V8 H5 Z M5 10 H15 V15 H5 Z";
  if (k === 9) return "M4 14 C6 6 14 6 16 14 M4 10 H16";
  if (k === 10) return "M6 4 H14 L16 10 L14 16 H6 L4 10 Z";
  return "M" + a + " 5 H" + b + " L16 10 L" + b + " 15 H" + a + " L4 10 Z";
}

var icons = {};
var seen = {};
NAMES.forEach(function (name, i) {
  if (seen[name]) throw new Error("duplicate " + name);
  seen[name] = 1;
  icons[name] = iconFor(name, i);
});

if (NAMES.length < 220) throw new Error("need 220 names, got " + NAMES.length);

var out = "(function (root) {\n  \"use strict\";\n  var ICONS = " + JSON.stringify(icons, null, 2) + ";\n" +
  "  root.DCUI = root.DCUI || {};\n  root.DCUI.icons = ICONS;\n  root.DCUI.iconPath = function (name) {\n    return Object.prototype.hasOwnProperty.call(ICONS, name) ? ICONS[name] : \"\";\n  };\n})(typeof globalThis !== \"undefined\" ? globalThis : this);\n";

fs.writeFileSync(path.join(__dirname, "icons.js"), out);
console.log("wrote " + NAMES.length + " icons");
