/* site-frame.js: a see-through seasonal frame laid over any website (2026-12-20).
 *
 * It adds one fixed layer on top of the page and changes nothing under it: no page CSS is touched, clicks and
 * scrolling pass straight through (pointer-events: none), screen readers skip it (aria-hidden), it never prints,
 * and it is not shown over full-screen content (the reader's Full screen covers it on its own).
 *
 *     SiteFrame.show("christmas")              fir branches, lights, swinging baubles, holly + bows and presents in the
 *                                              corners (smaller in tall windows), frosted corners, snow at the sides
 *     SiteFrame.show("christmas", {snow: false, strength: 0.7})   strength = opacity, 0.2 to 1 (default 0.72)
 *     SiteFrame.hide()
 *     SiteFrame.current()                       the frame on show, or null
 *     SiteFrame.styles                          the frames there are (add more with SiteFrame.define(name, build))
 *
 * Corners only, the middle stays clear. Gentle on purpose: bulbs twinkle and baubles swing slowly, at most ~28 small flakes, snow pauses in a hidden tab, and visitors who
 * ask for less motion (prefers-reduced-motion) get the frame still, without snow. Self-contained: copy this one
 * file into any app and call SiteFrame.show(...).
 */
(function () {
  "use strict";
  if (window.SiteFrame) return;

  var SVGNS = "http://www.w3.org/2000/svg";
  var Z = 2147483000;  // above dialogs and menus; it can't block anything because it takes no clicks
  var styles = {};
  var live = null;     // {name, root, stop()}

  var CSS = [
    ".sf-root{position:fixed;inset:0;pointer-events:none;z-index:" + Z + ";overflow:hidden;contain:strict;--sf-c:200px}",
    ".sf-root *{pointer-events:none}",
    "@media print{.sf-root{display:none!important}}",
    ".sf-root{opacity:0;transition:opacity .6s ease}",
    ".sf-root.sf-in{opacity:var(--sf-strength,1)}",
    /* frost: a faint glow round the window that gathers in the corners; the middle stays clear */
    ".sf-frost{position:absolute;inset:0;box-shadow:inset 0 0 16px rgba(150,190,230,.18);",
    "background:radial-gradient(calc(var(--sf-c)*1.25) calc(var(--sf-c)*1.1) at 0 0,rgba(225,240,255,.45),transparent 70%),",
    "radial-gradient(calc(var(--sf-c)*1.25) calc(var(--sf-c)*1.1) at 100% 0,rgba(225,240,255,.45),transparent 70%),",
    "radial-gradient(calc(var(--sf-c)*1.1) calc(var(--sf-c)*.8) at 0 100%,rgba(235,245,255,.6),transparent 70%),",
    "radial-gradient(calc(var(--sf-c)*1.1) calc(var(--sf-c)*.8) at 100% 100%,rgba(235,245,255,.6),transparent 70%)}",
    ".sf-c{position:absolute;overflow:visible;filter:drop-shadow(0 3px 3px rgba(20,40,30,.28))}",
    ".sf-top{top:0;width:var(--sf-c);height:var(--sf-c)}",
    ".sf-bot{bottom:0;width:var(--sf-c);height:calc(var(--sf-c)*.6)}",
    ".sf-l{left:0}.sf-r{right:0;transform:scaleX(-1)}",
    /* the two sides differ on purpose: the right corners are smaller and dressed differently */
    ".sf-top.sf-r{width:calc(var(--sf-c)*.78);height:calc(var(--sf-c)*.78)}",
    ".sf-bot.sf-r{width:calc(var(--sf-c)*.7);height:calc(var(--sf-c)*.42)}",
    ".sf-bulb{transform-box:fill-box;transform-origin:center;animation:sf-twinkle 3.2s ease-in-out infinite}",
    "@keyframes sf-twinkle{0%,100%{opacity:1}50%{opacity:.4}}",
    ".sf-swing{transform-box:view-box;animation:sf-swing 5.5s ease-in-out infinite}",
    "@keyframes sf-swing{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(5deg)}}",
    ".sf-snow{position:absolute;inset:0;width:100%;height:100%}",
    "@media (prefers-reduced-motion:reduce){.sf-bulb,.sf-swing{animation:none}.sf-root{transition:none}}"
  ].join("");

  function el(tag, attrs, parent) {
    var n = document.createElementNS(SVGNS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }

  function addCss() {
    if (document.getElementById("sf-css")) return;
    var s = document.createElement("style");
    s.id = "sf-css";
    s.textContent = CSS;
    document.head.appendChild(s);
  }

  function lessMotion() {
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  /* ---------- Christmas: everything happens in the four corners ---------- */

  var BULBS = ["#e2453c", "#f6c445", "#3fa35b", "#4a8fe0", "#f08a3c"];

  /* Corner size from the window's shape: wide windows get big clusters, tall (portrait) ones small ones. */
  function cornerSize() {
    var w = window.innerWidth, h = window.innerHeight;
    var c = w >= h ? 0.27 * h : 0.28 * w;
    return Math.round(Math.max(w >= h ? 120 : 72, Math.min(w >= h ? 240 : 118, c)));
  }

  /* A fir branch: a stem with needles both sides, shorter towards the tip. deg: 0 = right, 90 = down. */
  function branch(g, x, y, deg, len, needle, color, width) {
    var a = deg * Math.PI / 180, dx = Math.cos(a), dy = Math.sin(a), d = "M" + x + "," + y + " l" + (dx * len).toFixed(1) + "," + (dy * len).toFixed(1);
    for (var t = 6; t < len; t += 4.5) {
      var px = x + dx * t, py = y + dy * t, n = needle * (1 - 0.55 * t / len);
      for (var side = -1; side <= 1; side += 2) {
        var b = a + side * 0.95 + 0.25;  // needles lean towards the tip
        d += " M" + px.toFixed(1) + "," + py.toFixed(1) + " l" + (Math.cos(b) * n).toFixed(1) + "," + (Math.sin(b) * n).toFixed(1);
      }
    }
    el("path", {d: d, fill: "none", stroke: color, "stroke-width": width || 2.4, "stroke-linecap": "round"}, g);
  }

  function bauble(g, ax, ay, len, r, col, delay) {
    var sw = el("g", {"class": "sf-swing", style: "transform-origin:" + ax + "px " + ay + "px;animation-delay:" + delay + "s"}, g);
    el("line", {x1: ax, y1: ay, x2: ax, y2: ay + len, stroke: "#b8902f", "stroke-width": 1.3}, sw);
    var cy = ay + len + r;
    el("rect", {x: ax - r * 0.32, y: ay + len - 2, width: r * 0.64, height: r * 0.42, rx: 1.2, fill: "#d9b552", stroke: "#8a6a1e", "stroke-width": 0.8}, sw);
    el("circle", {cx: ax, cy: cy, r: r, fill: col, stroke: "rgba(0,0,0,.25)", "stroke-width": 1}, sw);
    el("path", {d: "M" + (ax - r) + "," + cy + " q" + r + "," + r * 0.45 + " " + 2 * r + ",0", fill: "none", stroke: "rgba(255,255,255,.55)", "stroke-width": r * 0.16}, sw);
    el("ellipse", {cx: ax - r * 0.38, cy: cy - r * 0.4, rx: r * 0.26, ry: r * 0.18, fill: "#fff", opacity: 0.75, transform: "rotate(-35 " + (ax - r * 0.38) + " " + (cy - r * 0.4) + ")"}, sw);
  }

  function holly(g, x, y, k) {
    var leaf = "M0,0 q6,-5 12,-2 q2,-5 8,-4 q-1,5 3,8 q-5,2 -4,8 q-6,-2 -9,2 q-1,-6 -10,-12z";
    [[0, 0, 20, "#2f7d4f"], [-6, 14, 70, "#3b8f5c"], [12, -4, -10, "#2f7d4f"]].forEach(function (l) {
      el("path", {d: leaf, fill: l[3], stroke: "#1f5a3a", "stroke-width": 1.1,
        transform: "translate(" + (x + l[0] * k) + "," + (y + l[1] * k) + ") scale(" + k + ") rotate(" + l[2] + ")"}, g);
    });
    [[8, 14], [13, 11], [12, 18]].forEach(function (b) {
      el("circle", {cx: x + b[0] * k, cy: y + b[1] * k, r: 3.4 * k, fill: "#d8322f", stroke: "#8e1d1b", "stroke-width": 0.8}, g);
      el("circle", {cx: x + (b[0] - 1) * k, cy: y + (b[1] - 1.1) * k, r: 0.9 * k, fill: "#fff", opacity: 0.7}, g);
    });
  }

  function bow(g, x, y, k) {
    var t = "translate(" + x + "," + y + ") scale(" + k + ")", b = el("g", {transform: t}, g);
    el("path", {d: "M0,0 q-16,-14 -20,0 q4,12 20,0z", fill: "#e2453c", stroke: "#8e1d1b", "stroke-width": 1.2}, b);
    el("path", {d: "M0,0 q16,-14 20,0 q-4,12 -20,0z", fill: "#e2453c", stroke: "#8e1d1b", "stroke-width": 1.2}, b);
    el("path", {d: "M-2,1 l-9,22 l5,-2 l3,5z M2,1 l8,21 l2,-5 l5,2z", fill: "#c83a32", stroke: "#8e1d1b", "stroke-width": 1}, b);
    el("circle", {cx: 0, cy: 0, r: 4.2, fill: "#c83a32", stroke: "#8e1d1b", "stroke-width": 1.2}, b);
  }

  /* Top corner, drawn as the top-left (the right is mirrored, smaller and sparser, its own baubles, no bow): a fan of fir branches, a string of lights draped
     across it, baubles swinging from the branches, holly and a red bow right in the corner. viewBox 200 x 200. */
  function topCorner(side) {
    var s = el("svg", {"class": "sf-c sf-top sf-" + side, viewBox: "0 0 200 200"});
    var g = el("g", {}, s);
    var L = side === "l";  // the left is the full cluster; the right (mirrored) is sparser and leans along the top
    (L ? [[3, 196], [24, 150], [46, 128], [66, 150], [87, 196]] : [[2, 200], [16, 165], [36, 120], [62, 110], [84, 140]])
      .forEach(function (b) { branch(g, -6, -6, b[0], b[1], 15, "#1d4d33", 2.8); });
    (L ? [[12, 170], [35, 135], [56, 135], [78, 170]] : [[8, 180], [26, 140], [50, 100]])
      .forEach(function (b) { branch(g, -6, -6, b[0], b[1], 12, "#2c6e46", 2.4); });
    (L ? [[6, 120], [30, 95], [60, 95], [84, 120]] : [[10, 130], [40, 80]])
      .forEach(function (b) { branch(g, -2, -2, b[0], b[1], 8, "#56a06a", 1.8); });
    // a string of lights draped over the branches
    var x0 = 182, y0 = 2, cx = L ? 58 : 80, cy = L ? 58 : 40, x1 = 2, y1 = L ? 182 : 140;  // draped over the branches, ends tucked into the edges
    el("path", {d: "M" + x0 + "," + y0 + " Q" + cx + "," + cy + " " + x1 + "," + y1, fill: "none", stroke: "#20372a", "stroke-width": 1.4}, g);
    for (var i = 1; i < 11; i++) {
      var t = i / 11, u = 1 - t;
      var bx = u * u * x0 + 2 * u * t * cx + t * t * x1, by = u * u * y0 + 2 * u * t * cy + t * t * y1;
      el("ellipse", {cx: bx, cy: by + 4, rx: 3.6, ry: 4.8, fill: BULBS[i % BULBS.length], "class": "sf-bulb",
        style: "animation-delay:" + (-(i * 0.71) % 3.2).toFixed(2) + "s"}, g);
      el("circle", {cx: bx - 1, cy: by + 2.5, r: 1, fill: "#fff", opacity: 0.7}, g);
    }
    if (L) {
      bauble(g, 128, 14, 30, 13, "#e2453c", -1.2);
      bauble(g, 166, 6, 16, 9, "#f6c445", -3.1);
      bauble(g, 62, 58, 30, 11, "#4a8fe0", -0.4);
      bauble(g, 18, 118, 22, 9, "#f6c445", -2.2);
      holly(g, 26, 22, 1.6);
      bow(g, 24, 20, 1.25);
    } else {
      bauble(g, 96, 26, 44, 12, "#3fa35b", -2.6);
      bauble(g, 150, 10, 22, 10, "#e2453c", -0.9);
      bauble(g, 30, 70, 18, 8, "#f08a3c", -1.7);
      holly(g, 14, 14, 1.3);
    }
    return s;
  }

  /* Bottom corner: fir sprigs in a heap of snow, with a present and a bauble on the left, two baubles on the right.
     viewBox 200 x 120. */
  function bottomCorner(side) {
    var s = el("svg", {"class": "sf-c sf-bot sf-" + side, viewBox: "0 0 200 120"});
    var g = el("g", {}, s);
    [[-100, 100], [-82, 112], [-62, 100], [-42, 88], [-22, 70]].forEach(function (b) { branch(g, 12, 124, b[0], b[1], 13, "#1d4d33", 2.6); });
    [[-72, 80], [-50, 70], [-30, 60]].forEach(function (b) { branch(g, 14, 122, b[0], b[1], 9, "#3b8f5c", 2); });
    var L = side === "l";
    if (!L) {  // the right: two baubles resting in the snow instead of a present
      el("circle", {cx: 70, cy: 86, r: 11, fill: "#e2453c", stroke: "rgba(0,0,0,.25)", "stroke-width": 1}, g);
      el("ellipse", {cx: 66, cy: 82, rx: 3, ry: 2, fill: "#fff", opacity: 0.75}, g);
      el("circle", {cx: 92, cy: 92, r: 8, fill: "#f6c445", stroke: "rgba(0,0,0,.25)", "stroke-width": 1}, g);
      el("rect", {x: 89, y: 82, width: 6, height: 4, rx: 1, fill: "#d9b552"}, g);
    }
    // a present
    if (L) el("rect", {x: 58, y: 66, width: 40, height: 34, rx: 3, fill: "#e2453c", stroke: "#8e1d1b", "stroke-width": 1.4}, g);
    if (L) {
      el("rect", {x: 74, y: 66, width: 8, height: 34, fill: "#f6c445"}, g);
      el("rect", {x: 55, y: 60, width: 46, height: 10, rx: 2.5, fill: "#ef5a4c", stroke: "#8e1d1b", "stroke-width": 1.4}, g);
      el("rect", {x: 74, y: 60, width: 8, height: 10, fill: "#f6c445"}, g);
      bow(g, 78, 59, 0.7);
    }
    // the snow heap in front
    el("path", {d: "M0,120 L0,74 Q22,62 46,78 Q70,94 104,92 Q150,90 200,120 Z", fill: "rgba(255,255,255,.95)",
      stroke: "rgba(140,170,205,.6)", "stroke-width": 1.3}, g);
    el("path", {d: "M8,76 Q26,66 44,78", fill: "none", stroke: "#fff", "stroke-width": 2.5, "stroke-linecap": "round"}, g);
    if (L) {
      el("circle", {cx: 128, cy: 96, r: 9, fill: "#3fa35b", stroke: "rgba(0,0,0,.25)", "stroke-width": 1}, g);
      el("ellipse", {cx: 125, cy: 93, rx: 2.4, ry: 1.6, fill: "#fff", opacity: 0.75}, g);
      el("path", {d: "M112,103 Q128,97 146,104 L146,110 L112,110Z", fill: "#fff"}, g);
    }
    return s;
  }

  /* Snow near the sides only (the middle stays clear): few, small, slow flakes with a faint blue edge so they show
     on white pages too. */
  function snow(root) {
    var c = document.createElement("canvas");
    c.className = "sf-snow";
    root.appendChild(c);
    var ctx = c.getContext("2d"), flakes = [], raf = 0, last = 0, dpr = 1, W = 0, H = 0;
    function size() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = window.innerWidth; H = window.innerHeight;
      c.width = W * dpr; c.height = H * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      var want = Math.round(Math.min(28, Math.max(10, W * H / 45000)));
      while (flakes.length < want) flakes.push(flake(true));
      flakes.length = want;
    }
    function flake(anywhere) {
      var d = Math.min(W, 1400) * 0.28 * Math.pow(Math.random(), 1.6);
      return {x: Math.random() < 0.5 ? d : W - d, y: anywhere ? Math.random() * H : -6, r: 1 + Math.random() * 2.2,
        v: 12 + Math.random() * 22, sway: Math.random() * 6.28, a: 0.55 + Math.random() * 0.4};
    }
    function frame(t) {
      raf = requestAnimationFrame(frame);
      var dt = Math.min(0.05, (t - (last || t)) / 1000);
      last = t;
      ctx.clearRect(0, 0, W, H);
      for (var i = 0; i < flakes.length; i++) {
        var f = flakes[i];
        f.y += f.v * dt;
        f.sway += dt * 0.8;
        f.x += Math.sin(f.sway) * 8 * dt;
        if (f.y > H + 6) { flakes[i] = flake(false); continue; }
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, 6.2832);
        ctx.fillStyle = "rgba(255,255,255," + f.a + ")";
        ctx.fill();
        ctx.lineWidth = 0.6;
        ctx.strokeStyle = "rgba(120,150,195," + (f.a * 0.45) + ")";
        ctx.stroke();
      }
    }
    function vis() {
      cancelAnimationFrame(raf); raf = 0; last = 0;
      if (!document.hidden) raf = requestAnimationFrame(frame);
    }
    size();
    vis();
    window.addEventListener("resize", size);
    document.addEventListener("visibilitychange", vis);
    return function stop() {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", size);
      document.removeEventListener("visibilitychange", vis);
    };
  }

  define("christmas", function (root, opts) {
    var stops = [];
    var frost = document.createElement("div");
    frost.className = "sf-frost";
    root.appendChild(frost);
    if (opts.snow !== false && !lessMotion()) stops.push(snow(root));
    root.appendChild(bottomCorner("l"));
    root.appendChild(bottomCorner("r"));
    root.appendChild(topCorner("l"));
    root.appendChild(topCorner("r"));
    function sized() { root.style.setProperty("--sf-c", cornerSize() + "px"); }
    sized();
    window.addEventListener("resize", sized);
    stops.push(function () { window.removeEventListener("resize", sized); });
    return function () { stops.forEach(function (f) { f(); }); };
  });

  /* ---------- the public part ---------- */

  function define(name, build) { styles[name] = build; }

  function hide() {
    if (!live) return;
    var old = live;
    live = null;
    old.stop();
    old.root.classList.remove("sf-in");
    setTimeout(function () { if (old.root.parentNode) old.root.parentNode.removeChild(old.root); }, 650);
  }

  function show(name, opts) {
    opts = opts || {};
    if (!styles[name]) { hide(); return false; }
    if (live && live.name === name && live.key === JSON.stringify(opts)) return true;
    hide();
    addCss();
    var root = document.createElement("div");
    root.className = "sf-root sf-" + name;
    root.setAttribute("aria-hidden", "true");
    root.style.setProperty("--sf-strength", String(Math.max(0.2, Math.min(1, opts.strength == null ? 0.72 : opts.strength))));
    var stop = styles[name](root, opts) || function () {};
    (document.body || document.documentElement).appendChild(root);
    requestAnimationFrame(function () { requestAnimationFrame(function () { root.classList.add("sf-in"); }); });
    live = {name: name, key: JSON.stringify(opts), root: root, stop: stop};
    return true;
  }

  window.SiteFrame = {
    show: show,
    hide: hide,
    define: define,
    styles: styles,
    current: function () { return live ? live.name : null; }
  };
})();
