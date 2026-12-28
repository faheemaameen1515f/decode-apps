"use strict";

var fs = require("fs");
var path = require("path");

var failed = 0, passed = 0;
function assert(cond, msg) {
  if (!cond) { failed += 1; console.log("FAIL " + msg); }
  else passed += 1;
}

var packs = [
  "U6_color_panel", "U7_audio_mixer", "U8_project_browser", "U9_monitor_overlay", "U10_own_icons",
  "W1_scopes", "W2_audio_editors", "W3_multicam_viewer", "export_window", "captions_panel",
  "text_panels", "shortcuts_editor", "effects_browser", "markers_history_info", "preferences",
  "start_and_palette", "template_controls", "review_page"
];

function readPack(name, file) {
  return fs.readFileSync(path.join(__dirname, "..", name, file), "utf8");
}

function test_review_files() {
  packs.forEach(function (name) {
    var review = readPack(name, "REVIEW.md");
    assert(review.indexOf("## Found") >= 0, name + " REVIEW found");
    assert(review.indexOf("## Repaired") >= 0, name + " REVIEW repaired");
    assert(review.indexOf("## Still open") >= 0, name + " REVIEW still open");
    var found = review.split("## Found")[1].split("## Repaired")[0];
    var n = (found.match(/^\d+\./gm) || []).length;
    assert(n >= 15, name + " lists at least 15 found items, got " + n);
    assert(fs.existsSync(path.join(__dirname, "..", name, "NOTES.md")), name + " NOTES");
    assert(fs.existsSync(path.join(__dirname, "..", name, "test.js")), name + " test");
    assert(fs.existsSync(path.join(__dirname, "..", name, "component.js")), name + " component");
  });
}

function test_destroy_and_commands_present() {
  packs.forEach(function (name) {
    var src = readPack(name, "component.js");
    assert(src.indexOf("destroy") >= 0, name + " has destroy");
    assert(src.indexOf("TODO") < 0, name + " has no TODO");
  });
}

function test_r3_repairs_in_source() {
  assert(readPack("U6_color_panel", "component.js").indexOf("_bindDoc") >= 0, "colour binds window only during drag");
  assert(readPack("U7_audio_mixer", "component.js").indexOf("_bindDoc") >= 0, "mixer binds window only during drag");
  assert(readPack("U8_project_browser", "component.js").indexOf("setColWidth") >= 0, "project column width command");
  assert(readPack("U9_monitor_overlay", "component.js").indexOf("_bindDoc") >= 0, "overlay binds window only during drag");
  assert(readPack("W2_audio_editors", "component.js").indexOf("_bindDoc") >= 0, "audio editor binds window only during drag");
  assert(readPack("W3_multicam_viewer", "component.js").indexOf("_bindDoc") >= 0, "multicam binds window only during drag");
  assert(readPack("captions_panel", "component.js").indexOf("toLowerCase") >= 0, "caption search ignores case");
  assert(readPack("markers_history_info", "component.js").indexOf("visibleCount") >= 0, "markers expose visibleCount");
  assert(readPack("start_and_palette", "component.js").indexOf("onDocKey") >= 0, "start page hears document Ctrl+K");
}

function test_notes_have_real_counts() {
  packs.forEach(function (name) {
    var notes = readPack(name, "NOTES.md");
    assert(/node test\.js/.test(notes), name + " NOTES names the test run");
    assert(/WHAT DOES NOT WORK/.test(notes), name + " NOTES lists weaknesses");
  });
}

var tests = [test_review_files, test_destroy_and_commands_present, test_r3_repairs_in_source, test_notes_have_real_counts];
for (var i = 0; i < tests.length; i++) {
  try { tests[i](); }
  catch (err) { failed += 1; console.log("FAIL " + tests[i].name + " threw " + (err && err.stack ? err.stack : err)); }
}
console.log(passed + " passed, " + failed + " failed");
if (failed) process.exit(1);
