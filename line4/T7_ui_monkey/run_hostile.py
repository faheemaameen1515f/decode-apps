"""Run 100 hostile monkey option sets in local Edge."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def main():
    with open(os.path.join(HERE, "hostile.json"), encoding="utf-8") as fh:
        rows = json.load(fh)
    if len(rows) != 100:
        print("need 100 hostile rows, got", len(rows))
        return 1
    html_path = os.path.join(HERE, "hostile.html")
    with open(html_path, encoding="utf-8") as fh:
        html = fh.read()
    inject = "<script>window.HOSTILE_ROWS = %s;</script>\n" % json.dumps(rows)
    html = html.replace("<script src=\"monkey.js\"></script>", inject + "<script src=\"monkey.js\"></script>")
    tmp = os.path.join(HERE, "hostile_run.html")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(html)
    url = "file:///" + tmp.replace("\\", "/")
    cmd = [
        EDGE,
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--virtual-time-budget=20000",
        "--window-size=1280,900",
        "--dump-dom",
        url,
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    text = proc.stdout.decode("utf-8", "replace")
    pre = text.find('id="report"')
    chunk = text[pre:] if pre >= 0 else text
    start = chunk.find("{")
    end = chunk.find("</pre>")
    if start < 0 or end < 0:
        print("no report")
        return 1
    report = json.loads(chunk[start:end].strip())
    crashes = [r for r in report.get("rows", []) if not r.get("ok")]
    print("hostile", report.get("count"), "crash", len(crashes))
    if report.get("count") != 100 or crashes:
        print(crashes[:5])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
