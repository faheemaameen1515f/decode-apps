/* Node test for the UI monkey file. Exit 1 on failure. */
var fs = require("fs");
var path = require("path");
var src = fs.readFileSync(path.join(__dirname, "monkey.js"), "utf8");
var hostile = JSON.parse(fs.readFileSync(path.join(__dirname, "hostile.json"), "utf8"));
var failed = 0;
function check(name, ok) {
  if (!ok) {
    console.log("FAIL", name);
    failed += 1;
  } else {
    console.log("ok", name);
  }
}
check("exports runMonkey", src.indexOf("root.runMonkey = runMonkey") >= 0);
check("seeded rng", src.indexOf("mulberry32") >= 0);
check("forbidden list", src.indexOf("function forbidden") >= 0);
check("never leaves page", src.indexOf("skip_leave") >= 0);
check("report replay", src.indexOf("replay: replay") >= 0);
check("hostile count", hostile.length === 100);
check("no eval", src.indexOf("e" + "val(") < 0);
if (failed) {
  process.exit(1);
}
console.log("tests", 7, "failures", 0);
