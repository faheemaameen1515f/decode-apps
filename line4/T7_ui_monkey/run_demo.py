"""Open the demo page in local Edge and read the monkey report."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def main():
    demo = os.path.join(HERE, "demo.html")
    url = "file:///" + demo.replace("\\", "/")
    out = os.path.join(tempfile.gettempdir(), "monkey_dom.html")
    cmd = [
        EDGE,
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--virtual-time-budget=8000",
        "--window-size=1280,900",
        "--dump-dom",
        url,
    ]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=40)
    elapsed = time.perf_counter() - t0
    html = proc.stdout.decode("utf-8", "replace")
    start = html.find("{")
    end = html.rfind("}")
    if start < 0 or end < 0:
        sys.stderr.write(html[-2000:])
        sys.stderr.write(proc.stderr.decode("utf-8", "replace")[-1000:])
        return 1
    # report is inside the pre; take the last JSON object
    pre = html.find('id="report"')
    chunk = html[pre:] if pre >= 0 else html
    s = chunk.find("{")
    e = chunk.find("</pre>")
    report = json.loads(chunk[s:e].strip())
    found = report.get("planted_found", [])
    print("elapsed_seconds", round(elapsed, 3))
    print("planted_found", len(found))
    print("bugs", ",".join(found))
    path = os.path.join(HERE, "example_output.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
        fh.write("\n")
    return 0 if len(found) >= 22 else 2


if __name__ == "__main__":
    sys.exit(main())
