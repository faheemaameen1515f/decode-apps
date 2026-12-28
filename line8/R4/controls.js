(function (root) {
  "use strict";

  var EVENTS = [
    "project.select",
    "project.open",
    "monitor.time",
    "timeline.select",
    "effect.change",
    "mixer.change",
    "colour.change",
    "scopes.image",
    "captions.change",
    "export.queue",
    "command.run",
    "layout.page",
    "markers.change",
    "review.change"
  ];

  function bus() {
    var listeners = {};
    EVENTS.forEach(function (name) { listeners[name] = []; });
    return {
      events: function () { return EVENTS.slice(); },
      on: function (name, fn) {
        if (!listeners[name]) throw new Error("unknown event " + name);
        listeners[name].push(fn);
        return function () {
          listeners[name] = listeners[name].filter(function (f) { return f !== fn; });
        };
      },
      emit: function (name, payload) {
        if (!listeners[name]) throw new Error("unknown event " + name);
        listeners[name].slice().forEach(function (fn) { fn(payload); });
      },
      clear: function () {
        EVENTS.forEach(function (name) { listeners[name] = []; });
      },
      count: function () {
        var n = 0;
        EVENTS.forEach(function (name) { n += listeners[name].length; });
        return n;
      }
    };
  }

  function el(doc, tag, cls, text) {
    var n = doc.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function button(doc, label, opts) {
    opts = opts || {};
    var b = el(doc, "button", "dc-btn" + (opts.cta ? " cta" : ""), label);
    b.type = "button";
    if (opts.title) b.title = opts.title;
    if (opts.disabled) b.disabled = true;
    if (opts.onClick) b.addEventListener("click", opts.onClick);
    return b;
  }

  function field(doc, opts) {
    opts = opts || {};
    var inp = el(doc, "input", "dc-field" + (opts.scrub ? " scrub" : ""));
    inp.type = "text";
    inp.value = opts.value == null ? "" : String(opts.value);
    var startX = 0, startV = 0, dragging = false, before = inp.value;
    function num(v) {
      var n = parseFloat(v);
      return isFinite(n) ? n : 0;
    }
    if (opts.scrub) {
      inp.addEventListener("pointerdown", function (ev) {
        dragging = true;
        startX = ev.clientX;
        startV = num(inp.value);
        before = inp.value;
        if (inp.setPointerCapture && ev.pointerId != null) inp.setPointerCapture(ev.pointerId);
      });
      inp.addEventListener("pointermove", function (ev) {
        if (!dragging) return;
        var next = startV + (ev.clientX - startX) * (opts.step || 0.1);
        inp.value = String(Math.round(next * 1000) / 1000);
        if (opts.onPreview) opts.onPreview(inp.value);
      });
      function end(commit) {
        if (!dragging) return;
        dragging = false;
        if (!commit) {
          inp.value = before;
          if (opts.onPreview) opts.onPreview(inp.value);
          return;
        }
        if (opts.onCommit) opts.onCommit(inp.value);
      }
      inp.addEventListener("pointerup", function () { end(true); });
      inp.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape") end(false);
        if (ev.key === "Enter" && opts.onCommit) opts.onCommit(inp.value);
      });
    } else if (opts.onCommit) {
      inp.addEventListener("change", function () { opts.onCommit(inp.value); });
    }
    return inp;
  }

  function slider(doc, opts) {
    opts = opts || {};
    var inp = el(doc, "input", "dc-slider");
    inp.type = "range";
    inp.min = String(opts.min == null ? 0 : opts.min);
    inp.max = String(opts.max == null ? 100 : opts.max);
    inp.step = String(opts.step == null ? 1 : opts.step);
    inp.value = String(opts.value == null ? 0 : opts.value);
    inp.addEventListener("input", function () { if (opts.onPreview) opts.onPreview(Number(inp.value)); });
    inp.addEventListener("change", function () { if (opts.onCommit) opts.onCommit(Number(inp.value)); });
    return inp;
  }

  function dropdown(doc, items, value, onChange) {
    var sel = el(doc, "select", "dc-drop");
    (items || []).forEach(function (it) {
      var o = doc.createElement("option");
      o.value = it.value;
      o.textContent = it.label;
      sel.appendChild(o);
    });
    if (value != null) sel.value = value;
    sel.addEventListener("change", function () { if (onChange) onChange(sel.value); });
    return sel;
  }

  function tabs(doc, items, value, onChange) {
    var box = el(doc, "div", "dc-tabs");
    (items || []).forEach(function (it) {
      var b = el(doc, "button", it.id === value ? "on" : "", it.label);
      b.type = "button";
      b.addEventListener("click", function () { if (onChange) onChange(it.id); });
      box.appendChild(b);
    });
    return box;
  }

  function menu(doc, items) {
    var box = el(doc, "div", "dc-menu");
    (items || []).forEach(function (it) {
      var b = el(doc, "button", "", it.label);
      b.type = "button";
      b.addEventListener("click", function () { if (it.onClick) it.onClick(); });
      box.appendChild(b);
    });
    return box;
  }

  function dialog(doc, opts) {
    opts = opts || {};
    var mask = el(doc, "div", "dc-dialog-mask");
    var box = el(doc, "div", "dc-dialog");
    box.appendChild(el(doc, "h2", "", opts.title || "Dialog"));
    if (opts.body) box.appendChild(typeof opts.body === "string" ? el(doc, "div", "", opts.body) : opts.body);
    var actions = el(doc, "div", "dc-dialog-actions");
    actions.appendChild(button(doc, opts.cancelLabel || "Cancel", { onClick: function () { if (opts.onCancel) opts.onCancel(); if (mask.parentNode) mask.parentNode.removeChild(mask); } }));
    actions.appendChild(button(doc, opts.okLabel || "OK", { cta: true, onClick: function () { if (opts.onOk) opts.onOk(); if (mask.parentNode) mask.parentNode.removeChild(mask); } }));
    box.appendChild(actions);
    mask.appendChild(box);
    return mask;
  }

  function tooltip(doc) {
    var tip = el(doc, "div", "dc-tip-float");
    tip.style.display = "none";
    var timer = null;
    function hide() {
      if (timer && root.clearTimeout) root.clearTimeout(timer);
      timer = null;
      tip.style.display = "none";
    }
    function show(text, x, y, delay) {
      hide();
      var apply = function () {
        tip.textContent = text || "";
        tip.style.left = (x + 8) + "px";
        tip.style.top = (y + 8) + "px";
        tip.style.display = "block";
      };
      if (!delay) apply();
      else if (root.setTimeout) timer = root.setTimeout(apply, delay);
    }
    return { el: tip, show: show, hide: hide, destroy: hide };
  }

  function adopt(host) {
    if (!host || !host.querySelectorAll) return;
    if ((" " + (host.className || "") + " ").indexOf(" dc-adopt ") < 0) {
      host.className = (host.className ? host.className + " " : "") + "dc-adopt";
    }
    var buttons = host.querySelectorAll("button");
    for (var i = 0; i < buttons.length; i++) {
      if ((" " + buttons[i].className + " ").indexOf(" dc-btn ") < 0) buttons[i].className += (buttons[i].className ? " " : "") + "dc-btn";
    }
    var inputs = host.querySelectorAll("input");
    for (i = 0; i < inputs.length; i++) {
      var t = inputs[i].type;
      if (t === "range") {
        if ((" " + inputs[i].className + " ").indexOf(" dc-slider ") < 0) inputs[i].className += (inputs[i].className ? " " : "") + "dc-slider";
      } else if (t === "text" || t === "number" || t === "search" || !t) {
        if ((" " + inputs[i].className + " ").indexOf(" dc-field ") < 0) inputs[i].className += (inputs[i].className ? " " : "") + "dc-field";
      }
    }
    var sels = host.querySelectorAll("select");
    for (i = 0; i < sels.length; i++) {
      if ((" " + sels[i].className + " ").indexOf(" dc-drop ") < 0) sels[i].className += (sels[i].className ? " " : "") + "dc-drop";
    }
  }

  var DCUI = root.DCUI || (root.DCUI = {});
  DCUI.controls = {
    EVENTS: EVENTS,
    bus: bus,
    button: button,
    field: field,
    slider: slider,
    dropdown: dropdown,
    tabs: tabs,
    menu: menu,
    dialog: dialog,
    tooltip: tooltip,
    adopt: adopt
  };
  if (typeof module !== "undefined" && module.exports) module.exports = DCUI;
})(typeof globalThis !== "undefined" ? globalThis : this);
