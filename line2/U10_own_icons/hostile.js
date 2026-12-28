"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "icons.js"), "utf8"));
var names = ["", "play", "PLAY", "nope", "दिन", "🎬", "play ", " wheel", null, undefined, 0, "a".repeat(200)];
var i;
for (i = 0; i < 88; i++) names.push(Object.keys(DCUI.icons)[i % Object.keys(DCUI.icons).length]);
var failed = 0;
names.forEach(function (n, idx) {
  try {
    var p = DCUI.iconPath(n);
    if (typeof p !== "string") { failed++; console.log("FAIL type", idx); }
  } catch (err) { failed++; console.log("FAIL throw", idx, err.message); }
});
if (Object.keys(DCUI.icons).length < 220) { failed++; console.log("FAIL count"); }
console.log(names.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
