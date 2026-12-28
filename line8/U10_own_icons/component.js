(function (root) {
  "use strict";

  var TEXT = { panel: "Icons", empty: "No icons" };

  function clampScale(v) {
    var n = typeof v === "number" ? v : parseFloat(v);
    if (!(n > 0) || !isFinite(n)) return 1;
    if (n < 0.5) return 0.5;
    if (n > 4) return 4;
    return n;
  }

  function el(tag, cls) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    return n;
  }

  function Sheet(host, options) {
    this.host = host;
    this.options = options || {};
    this.scale = clampScale(this.options.scale);
    this.alive = true;
    this._build();
    this.draw();
  }

  Sheet.prototype._build = function () {
    this.host.innerHTML = "";
    this.rootEl = el("div", "dc-ic");
    this.rootEl.setAttribute("aria-label", TEXT.panel);
    this.host.appendChild(this.rootEl);
  };

  Sheet.prototype.set = function (state) {
    if (!this.alive) return;
    if (state && state.scale != null) this.scale = clampScale(state.scale);
    this.draw();
  };
  Sheet.prototype.get = function () { return { scale: this.scale }; };
  Sheet.prototype.on = function () {};
  Sheet.prototype.command = function (name, args) {
    if (name === "setScale" && args && args.scale != null) {
      this.scale = clampScale(args.scale);
      this.draw();
    }
    return this.get();
  };
  Sheet.prototype.commands = function () {
    return [{ name: "setScale", label: "Set scale", keys: "", args: { scale: 1 } }];
  };
  Sheet.prototype.destroy = function () {
    this.alive = false;
    this.host.innerHTML = "";
  };

  Sheet.prototype.draw = function () {
    if (!this.alive) return;
    var icons = root.DCUI && root.DCUI.icons ? root.DCUI.icons : {};
    var names = Object.keys(icons);
    this.rootEl.innerHTML = "";
    var size = 20 * this.scale;
    var i, cell, svg, path, lab;
    for (i = 0; i < names.length; i++) {
      cell = el("div", "dc-ic-cell");
      svg = document.createElementNS ? document.createElementNS("http://www.w3.org/2000/svg", "svg") : document.createElement("svg");
      svg.setAttribute("viewBox", "0 0 20 20");
      svg.setAttribute("width", String(size));
      svg.setAttribute("height", String(size));
      path = document.createElementNS ? document.createElementNS("http://www.w3.org/2000/svg", "path") : document.createElement("path");
      path.setAttribute("d", icons[names[i]]);
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.4");
      path.setAttribute("stroke-linejoin", "round");
      path.setAttribute("stroke-linecap", "round");
      svg.appendChild(path);
      lab = el("div", "dc-ic-name");
      lab.textContent = names[i];
      cell.appendChild(svg);
      cell.appendChild(lab);
      this.rootEl.appendChild(cell);
    }
    if (!names.length) this.rootEl.textContent = TEXT.empty;
  };

  function factory(host, options) { return new Sheet(host, options); }
  factory.TEXT = TEXT;
  function wrapShared(make) {
    return function (host, options) {
      var c = make(host, options);
      function paint() { if (root.DCUI && root.DCUI.controls) root.DCUI.controls.adopt(host); }
      var rawSet = c.set;
      c.set = function (s) { var r = rawSet.call(c, s); paint(); return r; };
      paint();
      return c;
    };
  }
  var sharedIcons = wrapShared(factory);
  sharedIcons.TEXT = factory.TEXT;
  root.DCUI = root.DCUI || {};
  root.DCUI.own_icons = sharedIcons;
})(typeof globalThis !== "undefined" ? globalThis : this);
