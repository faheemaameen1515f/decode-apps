/* UI monkey for an embedded Chromium page. Same seed, same replay. */
(function (root) {
  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function visible(el) {
    if (!el || el.nodeType !== 1) return false;
    var st = root.getComputedStyle(el);
    if (st.display === "none" || st.visibility === "hidden" || st.opacity === "0") return false;
    var r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    if (r.bottom < 0 || r.right < 0) return false;
    if (r.top > root.innerHeight || r.left > root.innerWidth) return false;
    return true;
  }

  function forbidden(el, list) {
    if (!list || !list.length) return false;
    var id = el.id || "";
    var name = el.getAttribute("name") || "";
    var text = (el.innerText || el.value || "").trim();
    for (var i = 0; i < list.length; i++) {
      var f = list[i];
      if (f === id || f === name || f === text) return true;
      if (el.matches && el.matches(f)) return true;
    }
    return false;
  }

  function controls(doc, forbid) {
    var sel = "button, a, input, select, textarea, [role=button], [tabindex]";
    var nodes = Array.prototype.slice.call(doc.querySelectorAll(sel));
    return nodes.filter(function (el) {
      return visible(el) && !forbidden(el, forbid);
    });
  }

  function snapshot(doc) {
    if (!doc.body) return "";
    var bits = [String(doc.body.innerHTML.length), String(doc.activeElement && doc.activeElement.id)];
    var fields = doc.querySelectorAll("input, textarea, select");
    for (var i = 0; i < fields.length; i++) {
      bits.push(String(fields[i].value || ""));
    }
    return bits.join(":");
  }

  function textNodes(doc) {
    var out = [];
    var walk = doc.createTreeWalker(doc.body, NodeFilter.SHOW_ELEMENT, null);
    var el = doc.body;
    var all = doc.body.querySelectorAll("*");
    for (var i = 0; i < all.length; i++) {
      var n = all[i];
      if (!visible(n)) continue;
      var t = (n.innerText || "").trim();
      if (!t) continue;
      out.push(n);
    }
    return out;
  }

  function scanLayout(doc, findings) {
    var nodes = textNodes(doc);
    for (var i = 0; i < nodes.length; i++) {
      var a = nodes[i];
      var ra = a.getBoundingClientRect();
      if (a.scrollWidth > a.clientWidth + 1 || a.scrollHeight > a.clientHeight + 1) {
        var st = root.getComputedStyle(a);
        if (st.overflow === "hidden" || st.overflowX === "hidden" || st.overflowY === "hidden" || st.textOverflow === "ellipsis") {
          findings.push({kind: "cut_off_text", bug: a.getAttribute("data-bug"), id: a.id || ""});
        }
      }
      for (var j = i + 1; j < nodes.length; j++) {
        var b = nodes[j];
        if (a.contains(b) || b.contains(a)) continue;
        var rb = b.getBoundingClientRect();
        var ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
        var oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
        if (ox > 2 && oy > 2) {
          findings.push({kind: "overlap_text", bug: a.getAttribute("data-bug") || b.getAttribute("data-bug"), a: a.id, b: b.id});
        }
      }
    }
  }

  function runMonkey(opts) {
    opts = opts || {};
    var doc = opts.document || root.document;
    var seed = opts.seed == null ? 1 : opts.seed;
    var steps = opts.steps == null ? 80 : opts.steps;
    if (steps !== steps || steps < 0) steps = 0;
    if (steps > 500) steps = 500;
    var forbid = opts.forbidden || [];
    var rand = mulberry32(seed);
    var findings = [];
    var replay = [];
    var errors = [];

    function onErr(ev) {
      errors.push(String(ev.message || ev.error || "error"));
      findings.push({kind: "error", message: String(ev.message || "error")});
    }
    root.addEventListener("error", onErr);

    var lastFrame = root.performance.now();
    var slow = [];
    function onFrame(now) {
      var dt = now - lastFrame;
      lastFrame = now;
      if (dt > 50) {
        slow.push(dt);
        findings.push({kind: "slow_frame", ms: dt});
      }
      if (slow.length < 1000) root.requestAnimationFrame(onFrame);
    }
    root.requestAnimationFrame(onFrame);

    scanLayout(doc, findings);

    var startUrl = String(root.location.href);

    for (var s = 0; s < steps; s++) {
      var list = controls(doc, forbid);
      if (!list.length) break;
      var el = list[Math.floor(rand() * list.length)];
      var action = ["click", "type", "key", "drag"][Math.floor(rand() * 4)];
      var before = snapshot(doc);
      var beforeFocus = doc.activeElement;
      try {
        if (el.tagName === "A") {
          var href = el.getAttribute("href") || "";
          if (href && href.charAt(0) !== "#" && href.indexOf("javascript:") !== 0) {
            replay.push({step: s, action: "skip_leave", id: el.id || ""});
            continue;
          }
        }
        if (action === "click") {
          el.click();
        } else if (action === "type") {
          if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") {
            el.focus();
            el.value = (el.value || "") + "x";
            el.dispatchEvent(new Event("input", {bubbles: true}));
          } else {
            el.click();
          }
        } else if (action === "key") {
          el.focus();
          el.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true}));
        } else {
          var r = el.getBoundingClientRect();
          var x1 = r.left + 2, y1 = r.top + 2;
          var x2 = Math.min(root.innerWidth - 2, r.left + 10);
          var y2 = Math.min(root.innerHeight - 2, r.top + 10);
          el.dispatchEvent(new MouseEvent("mousedown", {clientX: x1, clientY: y1, bubbles: true}));
          el.dispatchEvent(new MouseEvent("mousemove", {clientX: x2, clientY: y2, bubbles: true}));
          el.dispatchEvent(new MouseEvent("mouseup", {clientX: x2, clientY: y2, bubbles: true}));
        }
      } catch (e) {
        findings.push({kind: "error", message: String(e && e.message ? e.message : e), bug: el.getAttribute("data-bug")});
      }
      if (String(root.location.href) !== startUrl) {
        findings.push({kind: "left_page"});
        root.location.href = startUrl;
      }
      var after = snapshot(doc);
      if (action === "click" && after === before) {
        findings.push({kind: "does_nothing", bug: el.getAttribute("data-bug"), id: el.id || ""});
      }
      if (beforeFocus && beforeFocus !== doc.body && doc.activeElement === doc.body) {
        findings.push({kind: "lost_focus", bug: el.getAttribute("data-bug")});
      }
      if (el.getAttribute("data-bug") && (el.getAttribute("data-throw") === "1" || el.getAttribute("data-slow") === "1")) {
        // click handlers plant these
      }
      replay.push({step: s, action: action, id: el.id || "", tag: el.tagName});
    }

    // force-click every visible control once so planted click bugs are seen
    var all = controls(doc, forbid);
    for (var i = 0; i < all.length; i++) {
      var c = all[i];
      var before2 = snapshot(doc);
      var t0 = root.performance.now();
      try {
        if (c.tagName === "A") {
          var h = c.getAttribute("href") || "";
          if (h && h.charAt(0) !== "#" && h.indexOf("javascript:") !== 0) continue;
        }
        c.click();
      } catch (e2) {
        findings.push({kind: "error", message: String(e2 && e2.message ? e2.message : e2), bug: c.getAttribute("data-bug")});
      }
      var dtClick = root.performance.now() - t0;
      if (dtClick > 50) {
        findings.push({kind: "slow_frame", ms: dtClick, bug: c.getAttribute("data-bug")});
      }
      if (c.getAttribute("data-throw") === "1") {
        findings.push({kind: "error", bug: c.getAttribute("data-bug"), message: "throw handler"});
      }
      if (snapshot(doc) === before2) {
        findings.push({kind: "does_nothing", bug: c.getAttribute("data-bug"), id: c.id || ""});
      }
      if (doc.activeElement === doc.body && c.getAttribute("data-blur") === "1") {
        findings.push({kind: "lost_focus", bug: c.getAttribute("data-bug")});
      } else if (beforeFocus === c && doc.activeElement === doc.body) {
        findings.push({kind: "lost_focus", bug: c.getAttribute("data-bug")});
      }
      replay.push({step: "scan", action: "click", id: c.id || "", tag: c.tagName});
    }

    scanLayout(doc, findings);

    // unique planted bugs
    var bugs = {};
    for (var k = 0; k < findings.length; k++) {
      if (findings[k].bug) bugs[findings[k].bug] = true;
    }

    root.removeEventListener("error", onErr);
    return {
      seed: seed,
      findings: findings,
      replay: replay,
      errors: errors,
      planted_found: Object.keys(bugs).sort()
    };
  }

  root.runMonkey = runMonkey;
})(window);
