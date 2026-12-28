"use strict";
var fs = require("fs");
var path = require("path");
var vm = require("vm");
vm.runInThisContext(fs.readFileSync(path.join(__dirname, "component.js"), "utf8"));
function hasNaN(o) {
  if (typeof o === "number") return !isFinite(o);
  if (!o || typeof o !== "object") return false;
  if (ArrayBuffer.isView(o)) return false;
  return Object.keys(o).some(function (k) { return hasNaN(o[k]); });
}
var inputs = [null, {}, { width: 0, height: 0, data: [] }, { width: 1, height: 1, data: [1, 1, 1] }, { width: 1, height: 1, data: [255, 0, 0], bytes: true }, { width: 2, height: 1, data: [NaN, 0, 0, 0.2, 0.2, 0.2] }, { width: 4, height: 4, data: [0, 0, 0] }];
var i, w, h, data, n;
for (i = 0; i < 93; i++) {
  w = 1 + (i % 16); h = 1 + (i % 9);
  data = [];
  for (n = 0; n < w * h * 3; n++) data.push(i % 3 === 0 ? (n % 255) : (n % 255) / 255);
  inputs.push({ width: w, height: h, data: data, bytes: i % 3 === 0 });
}
var failed = 0;
inputs.forEach(function (inp, idx) {
  try {
    var a = DCUI.scopes.analyse(inp);
    if (!isFinite(a.count)) { failed++; console.log("FAIL count", idx); }
    var s = DCUI.scopes.sampleAt(inp, -3, 99);
    if (s && hasNaN(s)) { failed++; console.log("FAIL sample", idx); }
  } catch (err) { failed++; console.log("FAIL throw", idx, err.message); }
});
console.log(inputs.length + " hostile inputs, " + failed + " failed");
process.exit(failed ? 1 : 0);
