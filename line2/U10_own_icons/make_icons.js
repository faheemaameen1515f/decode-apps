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

var DRAWN = {
  loop: "M5 8 A5 5 0 1 1 8 15 M5 8 L5 5 M5 8 L8 8 M15 12 A5 5 0 1 1 12 5 M15 12 L15 15 M15 12 L12 12",
  jog: "M10 4 A6 6 0 1 1 10 16 A6 6 0 1 1 10 4 Z M10 10 L14 7",
  shuttleJ: "M12 5 L6 10 L12 15 M14 5 L8 10 L14 15",
  shuttleK: "M7 5 H9 V15 H7 Z M11 5 H13 V15 H11 Z",
  shuttleL: "M8 5 L14 10 L8 15 M6 5 L12 10 L6 15",
  markIn: "M6 4 H8 V16 H6 Z M8 6 L15 10 L8 14 Z",
  markOut: "M12 4 H14 V16 H12 Z M12 6 L5 10 L12 14 Z",
  clearIn: "M6 4 H8 V16 H6 Z M11 7 L16 12 M16 7 L11 12",
  clearOut: "M12 4 H14 V16 H12 Z M4 7 L9 12 M9 7 L4 12",
  gotoIn: "M5 4 H7 V16 H5 Z M15 6 L9 10 L15 14 Z",
  gotoOut: "M13 4 H15 V16 H13 Z M5 6 L11 10 L5 14 Z",
  marker: "M6 3 H14 L14 12 L10 17 L6 12 Z",
  markerNext: "M4 5 H10 L10 12 L7 16 L4 12 Z M13 7 L17 10 L13 13",
  markerPrev: "M10 5 H16 L16 12 L13 16 L10 12 Z M7 7 L3 10 L7 13",
  trackSelect: "M4 6 H16 V9 H4 Z M4 11 H16 V14 H4 Z M7 4 L10 7 L7 10",
  ripple: "M3 10 H8 M12 10 H17 M8 7 L11 10 L8 13 M12 7 L9 10 L12 13",
  roll: "M4 5 V15 M16 5 V15 M7 10 H13 M10 7 V13",
  slip: "M4 6 H16 V14 H4 Z M7 10 H13 M7 10 L9 8 M13 10 L11 12",
  slide: "M3 8 H10 V12 H3 Z M10 8 H17 V12 H10 Z M8 5 L10 3 L12 5 M8 15 L10 17 L12 15",
  rateStretch: "M4 6 H10 V14 H4 Z M12 8 H16 V12 H12 Z M10 10 H12",
  pencil: "M4 16 L5 12 L14 3 L17 6 L8 15 Z",
  verticalType: "M5 4 H15 M10 4 V16 M8 16 H12 M14 8 V14",
  roundedRect: "M6 5 H14 A2 2 0 0 1 16 7 V13 A2 2 0 0 1 14 15 H6 A2 2 0 0 1 4 13 V7 A2 2 0 0 1 6 5 Z",
  polygon: "M10 3 L17 8 L14 16 H6 L3 8 Z",
  star: "M10 3 L12 8 H17 L13 11 L15 16 L10 13 L5 16 L7 11 L3 8 H8 Z",
  line: "M4 16 L16 4",
  rotate: "M14 6 A6 6 0 1 0 15 12 M14 6 L14 3 M14 6 L17 6",
  anchor: "M10 3 V17 M6 8 H14 M7 14 A3 3 0 0 0 13 14",
  scale: "M4 4 H9 V6 H6 V9 H4 Z M16 16 H11 V14 H14 V11 H16 Z M7 13 L13 7",
  move: "M10 3 V17 M3 10 H17 M10 3 L8 5 M10 3 L12 5 M10 17 L8 15 M10 17 L12 15 M3 10 L5 8 M3 10 L5 12 M17 10 L15 8 M17 10 L15 12",
  snap: "M4 10 H8 M12 10 H16 M10 4 V8 M10 12 V16 M8 8 L12 12",
  guide: "M10 3 V17 M4 10 H16",
  safeArea: "M3 4 H17 V16 H3 Z M5 6 H15 V14 H5 Z",
  safeShorts: "M7 3 H13 V17 H7 Z M8 5 H12 V15 H8 Z",
  transform: "M4 4 H8 V6 H6 V8 H4 Z M12 4 H16 V8 H14 V6 H12 Z M4 12 H6 V14 H8 V16 H4 Z M14 12 H16 V16 H12 V14 H14 Z",
  mask: "M4 5 H16 V15 H4 Z M7 8 H13 V12 H7 Z",
  maskRect: "M4 5 H16 V15 H4 Z",
  maskEllipse: "M10 5 A6 5 0 1 1 10 15 A6 5 0 1 1 10 5 Z",
  maskPen: "M4 14 L7 6 L12 10 L16 5 M4 14 H8",
  motionPath: "M4 14 C7 4 13 16 16 6 M4 14 A1.5 1.5 0 1 1 4 14.1 M16 6 A1.5 1.5 0 1 1 16 6.1",
  keyframe: "M10 4 L16 10 L10 16 L4 10 Z",
  keyframeAdd: "M9 4 L14 9 L9 14 L4 9 Z M15 12 V17 M12.5 14.5 H17.5",
  keyframeRemove: "M9 4 L14 9 L9 14 L4 9 Z M12.5 14.5 H17.5",
  ease: "M3 15 C8 15 8 5 17 5",
  hold: "M3 14 H10 V6 H17",
  linear: "M3 15 L17 5",
  graph: "M4 16 V4 M4 16 H17 M6 12 L9 8 L12 11 L16 6",
  valueGraph: "M4 16 V4 M4 16 H17 M6 13 C9 13 9 7 16 7",
  speedGraph: "M4 16 V4 M4 16 H17 M6 10 H10 V6 H16",
  binOpen: "M3 8 H8 L10 6 H17 V16 H3 Z M3 8 L5 16",
  folderOpen: "M3 8 H8 L10 6 H17 L15 16 H3 Z",
  project: "M5 3 H12 L16 7 V17 H5 Z M12 3 V7 H16",
  sequence: "M3 6 H17 V14 H3 Z M6 6 V14 M10 6 V14 M14 6 V14",
  clip: "M4 5 H16 V15 H4 Z M4 8 H16",
  video: "M3 6 H12 V14 H3 Z M12 8 L17 6 V14 L12 12 Z",
  audio: "M4 8 H7 L11 5 V15 L7 12 H4 Z M13 8 Q16 10 13 12",
  image: "M3 5 H17 V15 H3 Z M3 13 L7 9 L10 12 L13 8 L17 13",
  offline: "M3 6 H12 V14 H3 Z M12 8 L17 6 V14 L12 12 Z M4 16 L16 4",
  missing: "M4 4 H16 V16 H4 Z M7 7 L13 13 M13 7 L7 13",
  filter: "M4 5 H16 L12 10 V15 L8 17 V10 Z",
  sortAsc: "M6 14 V6 M6 6 L4 8 M6 6 L8 8 M11 7 H16 M11 10 H15 M11 13 H14",
  sortDesc: "M6 6 V14 M6 14 L4 12 M6 14 L8 12 M11 7 H14 M11 10 H15 M11 13 H16",
  listView: "M4 5 H16 M4 10 H16 M4 15 H16",
  iconView: "M4 4 H9 V9 H4 Z M11 4 H16 V9 H11 Z M4 11 H9 V16 H4 Z M11 11 H16 V16 H11 Z",
  rename: "M4 14 H10 M12 4 L16 8 L8 16 H4 V12 Z",
  label: "M4 6 H12 L16 10 L12 14 H4 Z M7 10 A1 1 0 1 1 7 10.1",
  usage: "M4 15 V9 H7 V15 Z M9 15 V5 H12 V15 Z M14 15 V11 H17 V15 Z",
  import: "M10 3 V12 M7 9 L10 12 L13 9 M4 15 H16",
  export: "M10 12 V3 M7 6 L10 3 L13 6 M4 15 H16",
  link: "M7 10 H13 M6 7 H8 A3 3 0 0 1 8 13 H6 A3 3 0 0 1 6 7 Z M12 7 H14 A3 3 0 0 1 14 13 H12",
  unlink: "M4 10 H7 M13 10 H16 M6 7 H8 A3 3 0 0 1 8 13 H6 M12 7 H14 A3 3 0 0 1 14 13 H12 M8 5 L12 15",
  replace: "M4 7 H12 L10 5 M16 13 H8 L10 15",
  arm: "M10 4 A4 4 0 1 1 10 12 A4 4 0 1 1 10 4 Z M10 12 V16 M7 16 H13",
  pan: "M4 10 H16 M10 6 V14 M4 10 L6 8 M16 10 L14 12",
  meter: "M6 16 V8 H8 V16 Z M10 16 V4 H12 V16 Z M14 16 V10 H16 V16 Z",
  send: "M4 14 L10 4 L16 14 M10 8 V16",
  insert: "M4 6 H16 V14 H4 Z M8 10 H12",
  master: "M5 14 V8 H8 V14 Z M9 14 V5 H12 V14 Z M13 14 V9 H16 V14 Z M4 16 H17",
  automation: "M3 14 L7 8 L11 12 L17 5",
  touch: "M8 9 V5 A1 1 0 0 1 10 5 V9 M10 8 V4 A1 1 0 0 1 12 4 V10 L14 9 A1.5 1.5 0 0 1 15 12 L12 16 H8 L6 12 V10 A1 1 0 0 1 8 9 Z",
  latch: "M6 9 V7 A4 4 0 0 1 14 7 V9 H15 V16 H5 V9 Z M10 12 V14",
  write: "M4 15 L6 10 L14 3 L17 6 L9 14 Z",
  read: "M5 4 H15 V16 H5 Z M8 8 H12 M8 11 H12",
  volume: "M4 8 H7 L11 5 V15 L7 12 H4 Z M13 7 Q16 10 13 13",
  volumeMute: "M4 8 H7 L11 5 V15 L7 12 H4 Z M13 8 L17 12 M17 8 L13 12",
  headphone: "M4 11 A6 6 0 0 1 16 11 V15 H13 V11 H16 M4 11 V15 H7 V11 H4",
  mic: "M8 4 H12 V10 A2 2 0 0 1 8 10 Z M6 10 A4 4 0 0 0 14 10 M10 14 V17 M7 17 H13",
  eq: "M4 14 V8 M8 14 V5 M12 14 V10 M16 14 V6",
  compressor: "M4 15 L10 9 L16 6 M4 15 H16",
  limiter: "M4 15 L9 10 H16 M4 8 H16",
  gate: "M4 14 H8 V6 H12 V14 H16",
  reverb: "M4 10 Q7 4 10 10 Q13 16 16 10 M4 14 Q7 10 10 14",
  deesser: "M4 12 H8 L10 6 L12 14 L14 10 H16",
  spectrum: "M4 15 V11 M7 15 V7 M10 15 V4 M13 15 V9 M16 15 V6",
  parade: "M3 15 V8 H6 V15 Z M8 15 V5 H11 V15 Z M13 15 V10 H16 V15 Z",
  scopeLayout: "M3 4 H9 V9 H3 Z M11 4 H17 V9 H11 Z M3 11 H9 V16 H3 Z M11 11 H17 V16 H11 Z",
  cam1: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M7 10 H9 V13",
  cam2: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M6 10 H10 V11.5 H6 V13 H10",
  cam3: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M6 10 H10 M6 11.5 H10 M6 13 H10",
  cam4: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M6 10 V12 H10 M10 10 V13",
  cam5: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M10 10 H6 V11.5 H10 V13 H6",
  cam6: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M10 10 H6 V13 H10 V11.5 H6",
  cam7: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M6 10 H10 L8 13",
  cam8: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M6 10 H10 V13 H6 Z M6 11.5 H10",
  cam9: "M3 7 H12 V15 H3 Z M12 9 L16 7 V15 L12 13 Z M6 13 H10 V10 H6 V11.5 H10",
  cut: "M5 5 L15 15 M15 5 L5 15 M5 5 A2 2 0 1 1 5 5.1 M15 5 A2 2 0 1 1 15 5.1",
  audioFollow: "M4 8 H7 L10 5 V15 L7 12 H4 Z M13 7 L16 10 L13 13",
  color: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M10 3 V17 M3 10 H17",
  look: "M4 5 H16 V15 H4 Z M4 10 H16",
  wipe: "M4 4 H16 V16 H4 Z M10 4 V16",
  before: "M4 4 H10 V16 H4 Z M12 6 H16 V14 H12 Z",
  after: "M4 6 H8 V14 H4 Z M10 4 H16 V16 H10 Z",
  hsl: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M10 10 L14 6",
  temperature: "M9 4 H11 V11 A3 3 0 1 1 9 11 Z",
  tint: "M10 3 C10 3 5 9 5 12 A5 5 0 0 0 15 12 C15 9 10 3 10 3 Z",
  saturation: "M4 14 A6 6 0 0 1 16 14 M10 14 V8",
  exposure: "M10 4 V7 M10 13 V16 M4 10 H7 M13 10 H16 M6 6 L8 8 M14 6 L12 8 M6 14 L8 12 M14 14 L12 12",
  contrast: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M10 3 V17",
  highlights: "M4 14 L10 5 L16 14 Z",
  shadows: "M4 6 L10 15 L16 6 Z",
  whites: "M5 5 H15 V15 H5 Z",
  blacks: "M5 5 H15 V15 H5 Z M7 7 H13 V13 H7 Z",
  effect: "M6 4 H14 L16 10 L14 16 H6 L4 10 Z M8 10 H12",
  effectOn: "M6 4 H14 L16 10 L14 16 H6 L4 10 Z M8 10 L10 12 L13 8",
  effectOff: "M6 4 H14 L16 10 L14 16 H6 L4 10 Z M8 8 L12 12 M12 8 L8 12",
  preset: "M5 4 H15 V16 H5 Z M8 8 H12 M8 11 H12",
  reset: "M14 6 A6 6 0 1 0 15 12 M14 6 H17 M14 6 V3",
  undo: "M6 8 H12 A4 4 0 1 1 12 16 H8 M6 8 L9 5 M6 8 L9 11",
  redo: "M14 8 H8 A4 4 0 1 0 8 16 H12 M14 8 L11 5 M14 8 L11 11",
  copy: "M7 6 H16 V16 H7 Z M4 4 H13 V6",
  paste: "M6 5 H14 V17 H6 Z M8 3 H12 V6 H8 Z",
  cutClip: "M5 6 L15 16 M15 6 L5 16",
  duplicate: "M5 7 H13 V16 H5 Z M8 4 H16 V13",
  delete: "M6 6 H14 L13 16 H7 Z M5 6 H15 M8 6 V4 H12 V6",
  unlock: "M6 9 V7 A4 4 0 0 1 13 5 M5 9 H15 V17 H5 Z",
  eyeOff: "M2 10 Q10 3 18 10 Q10 17 2 10 Z M4 4 L16 16",
  soloLayer: "M10 3 L12 8 H17 L13 11 L15 16 L10 13 L5 16 L7 11 L3 8 H8 Z",
  shy: "M4 10 H16 M7 7 L4 10 L7 13 M13 7 L16 10 L13 13",
  parent: "M6 4 H14 V9 H6 Z M10 9 V13 M5 13 H15 V17 H5 Z",
  nullObject: "M5 5 H15 V15 H5 Z M5 5 L15 15 M15 5 L5 15",
  adjustment: "M4 6 H16 V14 H4 Z M7 10 H13",
  precompose: "M4 5 H12 V13 H4 Z M8 8 H16 V16 H8 Z",
  alignLeft: "M4 4 V16 M7 7 H16 V10 H7 Z M7 12 H13 V15 H7 Z",
  alignCenter: "M10 4 V16 M5 7 H15 V10 H5 Z M7 12 H13 V15 H7 Z",
  alignRight: "M16 4 V16 M4 7 H13 V10 H4 Z M7 12 H13 V15 H7 Z",
  alignTop: "M4 4 H16 M7 7 V16 H10 V7 Z M12 7 V13 H15 V7 Z",
  alignMiddle: "M4 10 H16 M7 5 V15 H10 V5 Z M12 7 V13 H15 V7 Z",
  alignBottom: "M4 16 H16 M7 4 V13 H10 V4 Z M12 7 V13 H15 V7 Z",
  distributeH: "M4 5 V15 M16 5 V15 M8 8 H12 V12 H8 Z",
  distributeV: "M5 4 H15 M5 16 H15 M8 8 H12 V12 H8 Z",
  opacity: "M4 10 A6 6 0 1 1 16 10 A6 6 0 1 1 4 10 Z M10 4 V16",
  blend: "M7 7 A4 4 0 1 1 7 15 A4 4 0 1 1 7 7 Z M13 5 A4 4 0 1 1 13 13 A4 4 0 1 1 13 5 Z",
  trackMatte: "M4 5 H16 V15 H4 Z M7 8 H13 V12 H7 Z",
  collapse: "M5 8 L10 13 L15 8",
  newItem: "M5 4 H12 L15 7 V16 H5 Z M10 9 V14 M7.5 11.5 H12.5",
  newBin: "M3 6 H8 L10 8 H17 V16 H3 Z M10 10 V14 M8 12 H12",
  newSequence: "M3 6 H17 V14 H3 Z M10 8 V12 M8 10 H12",
  settings: "M10 7 A3 3 0 1 1 10 13 A3 3 0 1 1 10 7 Z M10 3 V5 M10 15 V17 M3 10 H5 M15 10 H17 M5 5 L6.5 6.5 M13.5 13.5 L15 15 M15 5 L13.5 6.5 M6.5 13.5 L5 15",
  help: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M8 8 A2 2 0 1 1 11 10 V12 M10 14 V15",
  minimize: "M4 14 H16",
  maximize: "M5 5 H15 V15 H5 Z",
  menu: "M4 6 H16 M4 10 H16 M4 14 H16",
  more: "M5 10 A1.2 1.2 0 1 1 5 10.1 M10 10 A1.2 1.2 0 1 1 10 10.1 M15 10 A1.2 1.2 0 1 1 15 10.1",
  error: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M7 7 L13 13 M13 7 L7 13",
  info: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M10 9 V14 M10 6 V7",
  chevronLeft: "M12 4 L6 10 L12 16",
  chevronRight: "M8 4 L14 10 L8 16",
  chevronUp: "M4 12 L10 6 L16 12",
  chevronDown: "M4 8 L10 14 L16 8",
  arrowLeft: "M16 10 H5 M5 10 L9 6 M5 10 L9 14",
  arrowRight: "M4 10 H15 M15 10 L11 6 M15 10 L11 14",
  arrowUp: "M10 16 V5 M10 5 L6 9 M10 5 L14 9",
  arrowDown: "M10 4 V15 M10 15 L6 11 M10 15 L14 11",
  fullscreen: "M4 8 V4 H8 M12 4 H16 V8 M16 12 V16 H12 M8 16 H4 V12",
  fit: "M4 7 V4 H7 M13 4 H16 V7 M16 13 V16 H13 M7 16 H4 V13 M7 8 H13 V12 H7 Z",
  percent100: "M4 6 H7 V14 H4 Z M10 6 A3 4 0 1 1 10 14 A3 4 0 1 1 10 6 Z M15 6 A2 4 0 1 1 15 14 A2 4 0 1 1 15 6 Z",
  proxy: "M4 6 H12 V14 H4 Z M12 8 L16 6 V14 L12 12 Z M6 16 H14",
  render: "M4 5 H16 V15 H4 Z M8 8 L13 10 L8 12 Z",
  preview: "M3 10 Q10 4 17 10 Q10 16 3 10 Z M10 8 A2 2 0 1 1 10 12 A2 2 0 1 1 10 8 Z",
  timecode: "M3 6 H17 V14 H3 Z M6 10 H8 M10 10 H12 M14 10 H15",
  duration: "M10 4 A6 6 0 1 1 10 16 A6 6 0 1 1 10 4 Z M10 7 V10 L13 12",
  fps: "M4 6 H16 V14 H4 Z M7 10 H13",
  dropFrame: "M4 6 H16 V14 H4 Z M8 8 V12 M12 8 V12 M8 10 H12",
  caption: "M3 6 H17 V14 H3 Z M6 9 H10 M6 12 H14",
  title: "M5 5 H15 M10 5 V15 M7 15 H13",
  shape: "M4 12 L8 4 L16 7 L13 16 Z",
  light: "M10 3 L12 8 H8 Z M7 10 H13 V13 H7 Z M8 15 H12",
  cameraLayer: "M3 7 H12 V15 H3 Z M12 9 L17 7 V15 L12 13 Z",
  brush: "M5 15 L8 12 L15 5 L17 7 L10 14 Z M5 15 H8",
  clone: "M5 6 H12 V14 H5 Z M8 4 H15 V12",
  eraser: "M4 12 L10 6 L16 12 L12 16 H8 Z",
  puppet: "M10 4 A2 2 0 1 1 10 8 A2 2 0 1 1 10 4 Z M10 8 V13 M6 10 H14 M7 17 L10 13 L13 17",
  tracker: "M4 4 H8 V6 H6 V8 H4 Z M12 4 H16 V8 H14 V6 H12 Z M4 12 H6 V14 H8 V16 H4 Z M14 12 H16 V16 H12 V14 H14 Z M10 8 V12 M8 10 H12",
  stabilizer: "M4 10 H8 L10 6 L12 14 L14 10 H16",
  warp: "M4 6 C8 4 12 8 16 6 M4 14 C8 16 12 12 16 14 M4 6 V14 M16 6 V14",
  blur: "M6 10 A4 4 0 1 1 14 10 A4 4 0 1 1 6 10 Z M4 10 A6 6 0 1 1 16 10",
  sharpen: "M10 3 L16 16 H4 Z",
  glow: "M10 6 A4 4 0 1 1 10 14 A4 4 0 1 1 10 6 Z M10 3 V5 M10 15 V17 M3 10 H5 M15 10 H17",
  dropShadow: "M5 4 H13 V12 H5 Z M8 8 H16 V16 H8 Z",
  stroke: "M4 6 H16 V14 H4 Z",
  fill: "M5 8 L10 3 L15 8 L10 16 Z",
  gradient: "M4 5 H16 V15 H4 Z M4 5 L16 15",
  nest: "M4 5 H11 V12 H4 Z M8 8 H16 V15 H8 Z",
  multicamAudio: "M3 5 H8 V9 H3 Z M10 5 H15 V9 H10 Z M6 12 H9 L12 10 V16 L9 14 H6 Z",
  sync: "M5 8 A5 5 0 0 1 15 8 M15 8 L15 5 M15 8 L12 8 M15 12 A5 5 0 0 1 5 12 M5 12 L5 15 M5 12 L8 12",
  merge: "M4 5 H9 V10 H4 Z M11 10 H16 V15 H11 Z M9 8 L11 12",
  razorAll: "M3 15 L12 4 L14 6 L5 17 Z M10 4 L16 10 M14 8 L17 11",
  lift: "M4 12 H16 M10 12 V5 M7 8 L10 5 L13 8",
  extract: "M4 6 H8 V14 H4 Z M12 6 H16 V14 H12 Z M8 10 H12",
  overwrite: "M3 7 H10 V13 H3 Z M8 5 H17 V15 H8 Z",
  insertEdit: "M3 7 H8 V13 H3 Z M12 7 H17 V13 H12 Z M9 10 H11",
  matchFrame: "M4 5 H12 V15 H4 Z M12 8 L16 6 V14 L12 12 Z M7 10 H9",
  reveal: "M3 10 Q10 3 17 10 Q10 17 3 10 Z M10 7 A3 3 0 1 1 10 13 A3 3 0 1 1 10 7 Z M15 4 L18 4 L18 7",
  enable: "M4 10 L8 14 L16 5",
  disable: "M5 5 L15 15 M15 5 L5 15",
  group: "M4 5 H9 V10 H4 Z M11 5 H16 V10 H11 Z M4 12 H16 V16 H4 Z",
  ungroup: "M4 5 H9 V10 H4 Z M11 5 H16 V10 H11 Z M7 13 H13",
  bringForward: "M6 8 H14 V16 H6 Z M8 4 H16 V12",
  sendBack: "M6 4 H14 V12 H6 Z M4 8 H12 V16 H4 Z",
  comment: "M4 4 H16 V12 H9 L6 16 V12 H4 Z",
  chapter: "M5 4 H15 V16 H5 Z M8 8 H12 M8 11 H12",
  flag: "M6 3 V17 M6 4 H15 L13 8 L15 12 H6",
  rating: "M10 3 L12 8 H17 L13 11 L15 16 L10 13 L5 16 L7 11 L3 8 H8 Z",
  cloudOff: "M6 14 H14 A3 3 0 0 0 14 8 A4 4 0 0 0 7 7 A3 3 0 0 0 6 14 Z M4 4 L16 16",
  disk: "M4 4 H14 L16 6 V16 H4 Z M7 4 V8 H13 V4 M7 12 H13 V16 H7 Z",
  save: "M4 4 H13 L16 7 V16 H4 Z M7 4 V8 H12 V4 M10 10 V15 M8 13 L10 15 L12 13",
  saveAs: "M4 4 H12 L15 7 V12 M4 4 V16 H11 M13 14 L17 10 L18 11 L14 15 H13 Z",
  print: "M6 4 H14 V8 H6 Z M4 8 H16 V14 H14 V17 H6 V14 H4 Z",
  share: "M14 4 A2 2 0 1 1 14 8 A2 2 0 1 1 14 4 Z M6 8 A2 2 0 1 1 6 12 A2 2 0 1 1 6 8 Z M14 12 A2 2 0 1 1 14 16 A2 2 0 1 1 14 12 Z M8 9 L12 6 M8 11 L12 14",
  user: "M10 4 A3 3 0 1 1 10 10 A3 3 0 1 1 10 4 Z M4 17 A6 5 0 0 1 16 17",
  team: "M7 5 A2.5 2.5 0 1 1 7 10 A2.5 2.5 0 1 1 7 5 Z M13 6 A2 2 0 1 1 13 10 A2 2 0 1 1 13 6 Z M3 16 A4 4 0 0 1 11 16 M11 16 A4 3 0 0 1 17 16",
  clock: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M10 6 V10 L13 12",
  history: "M5 8 A6 6 0 1 1 6 14 M5 8 H3 M5 8 V5 M10 7 V10 L13 12",
  progress: "M4 9 H16 V11 H4 Z M4 9 H11 V11 H4 Z",
  cancel: "M10 3 A7 7 0 1 1 10 17 A7 7 0 1 1 10 3 Z M7 7 L13 13 M13 7 L7 13",
  playhead: "M10 3 V17 M7 3 H13 L10 7 Z",
  workArea: "M4 6 H16 V14 H4 Z M7 6 V14 M13 6 V14",
  inOut: "M5 5 H7 V15 H5 Z M13 5 H15 V15 H13 Z M7 10 H13",
  audioGain: "M4 14 L10 6 L16 14 M7 11 H13",
  normalize: "M4 15 V10 H7 V15 Z M9 15 V5 H12 V15 Z M14 15 V8 H17 V15 Z M4 4 H17",
  remix: "M4 7 H10 L8 5 M16 13 H10 L12 15 M6 13 H8 M12 7 H14",
  channelLeft: "M8 6 H12 V14 H8 Z M5 8 V12",
  channelRight: "M8 6 H12 V14 H8 Z M15 8 V12",
  stereo: "M5 7 H8 V13 H5 Z M12 7 H15 V13 H12 Z",
  mono: "M8 6 H12 V14 H8 Z",
  surround: "M10 8 A2 2 0 1 1 10 12 A2 2 0 1 1 10 8 Z M4 6 H7 V9 H4 Z M13 6 H16 V9 H13 Z M4 12 H7 V15 H4 Z M13 12 H16 V15 H13 Z",
  loudness: "M4 14 V10 M7 14 V7 M10 14 V4 M13 14 V8 M16 14 V11",
  proxyOn: "M4 6 H12 V14 H4 Z M12 8 L16 6 V14 L12 12 Z M7 10 L9 12 L12 8",
  hiRes: "M4 5 H16 V15 H4 Z M7 8 H13 V12 H7 Z",
  compare: "M4 4 H9 V16 H4 Z M11 4 H16 V16 H11 Z",
  splitView: "M3 4 H17 V16 H3 Z M10 4 V16",
  onion: "M6 8 A4 4 0 1 1 6 16 A4 4 0 1 1 6 8 Z M10 5 A4 4 0 1 1 10 13 A4 4 0 1 1 10 5 Z",
  bones: "M6 6 A2 2 0 1 1 6 10 A2 2 0 1 1 6 6 Z M14 10 A2 2 0 1 1 14 14 A2 2 0 1 1 14 10 Z M8 8 L12 12",
  mesh: "M4 4 H16 V16 H4 Z M4 10 H16 M10 4 V16 M4 4 L16 16",
  pathfinder: "M5 5 H12 V12 H5 Z M8 8 H15 V15 H8 Z",
  booleanUnion: "M5 7 A4 4 0 1 1 5 15 A4 4 0 1 1 5 7 Z M11 5 A4 4 0 1 1 11 13 A4 4 0 1 1 11 5 Z",
  booleanMinus: "M4 6 H12 V14 H4 Z M10 8 H16 V16 H10 Z",
  booleanIntersect: "M5 6 H12 V13 H5 Z M8 8 H15 V15 H8 Z",
  corner: "M5 15 V8 H12",
  smooth: "M4 14 C8 14 8 6 16 6",
  magnet: "M6 4 H9 V10 A1 1 0 0 0 11 10 V4 H14 V10 A4 4 0 0 1 6 10 Z",
  snapGrid: "M4 4 H16 V16 H4 Z M4 10 H16 M10 4 V16 M8 8 H12 V12 H8 Z",
  snapGuide: "M10 3 V17 M4 10 H16 M8 8 H12 V12 H8 Z",
  pixel: "M5 5 H9 V9 H5 Z M11 5 H15 V9 H11 Z M5 11 H9 V15 H5 Z M11 11 H15 V15 H11 Z",
  vector: "M4 14 L8 6 L16 8 M8 6 A1.5 1.5 0 1 1 8 6.1 M16 8 A1.5 1.5 0 1 1 16 8.1",
  hdr: "M3 6 H17 V14 H3 Z M6 9 V12 M6 10.5 H8 M8 9 V12 M11 9 H13 V12 H11 Z",
  lut: "M4 5 H16 V15 H4 Z M4 9 H16 M4 12 H16 M8 5 V15 M12 5 V15",
  display: "M3 5 H17 V13 H3 Z M8 15 H12 M10 13 V15",
  gpuOff: "M4 6 H16 V14 H4 Z M7 9 H13 V11 H7 Z M4 4 L16 16",
  cpu: "M6 6 H14 V14 H6 Z M8 8 H12 V12 H8 Z M8 4 V6 M12 4 V6 M8 14 V16 M12 14 V16 M4 8 H6 M4 12 H6 M14 8 H16 M14 12 H16",
  memory: "M4 7 H16 V13 H4 Z M6 13 V15 M10 13 V15 M14 13 V15 M6 7 V5 M14 7 V5",
  cache: "M5 5 H15 V15 H5 Z M8 8 H12 V12 H8 Z",
  log: "M5 4 H15 V16 H5 Z M8 8 H12 M8 11 H12 M8 14 H11",
  console: "M3 5 H17 V15 H3 Z M6 8 L9 10 L6 12 M10 12 H14",
  keyboard: "M3 6 H17 V14 H3 Z M5 9 H7 M9 9 H11 M13 9 H15 M6 12 H14",
  mouse: "M7 4 H13 A3 3 0 0 1 16 7 V13 A6 6 0 0 1 4 13 V7 A3 3 0 0 1 7 4 Z M10 4 V8",
  tablet: "M6 3 H14 V17 H6 Z M9 15 H11",
  phone: "M7 3 H13 V17 H7 Z M9 15 H11",
  monitor: "M3 4 H17 V13 H3 Z M8 15 H12 M10 13 V15",
  program: "M3 5 H17 V14 H3 Z M8 8 L13 10 L8 12 Z",
  source: "M3 5 H17 V14 H3 Z M6 8 H14 V12 H6 Z",
  timeline: "M3 6 H17 V8 H3 Z M3 10 H12 V12 H3 Z M3 14 H15 V16 H3 Z",
  layers: "M4 8 L10 5 L16 8 L10 11 Z M4 11 L10 14 L16 11 M4 14 L10 17 L16 14",
  effectsPanel: "M4 4 H16 V16 H4 Z M7 8 H13 M7 11 H11",
  audioPanel: "M4 4 H16 V16 H4 Z M7 12 V8 M10 12 V6 M13 12 V9",
  colorPanel: "M4 4 H16 V16 H4 Z M10 7 A3 3 0 1 1 10 13 A3 3 0 1 1 10 7 Z",
  projectPanel: "M4 4 H16 V16 H4 Z M4 8 H16 M8 8 V16",
  scopesPanel: "M4 4 H16 V16 H4 Z M6 12 L8 8 L10 11 L12 7 L14 12",
  mixerPanel: "M4 4 H16 V16 H4 Z M7 6 V14 M10 6 V14 M13 6 V14 M6 9 H8 M9 11 H11 M12 8 H14",
  exportQueue: "M4 5 H16 V9 H4 Z M4 11 H16 V15 H4 Z M12 6 L14 7 L12 8",
  mediaBrowser: "M3 5 H17 V15 H3 Z M3 9 H17 M7 5 V15"
};

function iconFor(name, i) {
  var k = i % 12;
  var a = 3 + (i % 5);
  var b = 14 - (i % 4);
  var c = 6 + (i % 7);
  if (DRAWN[name]) return DRAWN[name];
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
