/* site-frame.js: a see-through seasonal frame laid over any website (2026-12-20).
 *
 * It adds one fixed layer on top of the page and changes nothing under it: no page CSS is touched, clicks and
 * scrolling pass straight through (pointer-events: none), screen readers skip it (aria-hidden), it never prints,
 * and it is not shown over full-screen content (the reader's Full screen covers it on its own).
 *
 *     SiteFrame.show("christmas")              garland + bulbs, holly bows, frosted corners, light snow
 *     SiteFrame.show("christmas", {snow: false, strength: 0.7})   strength = opacity, 0.2 to 1 (default 0.9)
 *     SiteFrame.hide()
 *     SiteFrame.current()                       the frame on show, or null
 *     SiteFrame.styles                          the frames there are (add more with SiteFrame.define(name, build))
 *
 * Gentle on purpose: bulbs twinkle slowly, at most ~40 small flakes, snow pauses in a hidden tab, and visitors who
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
    ".sf-root{position:fixed;inset:0;pointer-events:none;z-index:" + Z + ";overflow:hidden;contain:strict}",
    ".sf-root *{pointer-events:none}",
    "@media print{.sf-root{display:none!important}}",
    ".sf-root{opacity:0;transition:opacity .6s ease}",
    ".sf-root.sf-in{opacity:var(--sf-strength,1)}",
    /* frosted edge: a soft cool glow round the window, strongest in the corners */
    ".sf-frost{position:absolute;inset:0;box-shadow:inset 0 0 28px 2px rgba(150,190,230,.30),inset 0 0 0 1.5px rgba(255,255,255,.35);",
    "background:radial-gradient(120px 90px at 0 100%,rgba(235,245,255,.55),transparent 70%),",
    "radial-gradient(120px 90px at 100% 100%,rgba(235,245,255,.55),transparent 70%),",
    "radial-gradient(90px 70px at 0 0,rgba(235,245,255,.35),transparent 70%),",
    "radial-gradient(90px 70px at 100% 0,rgba(235,245,255,.35),transparent 70%)}",
    ".sf-garland{position:absolute;left:0;top:0;width:100%;height:28px;overflow:visible;filter:drop-shadow(0 2px 2px rgba(20,40,30,.25))}",
    ".sf-bulb{transform-box:fill-box;transform-origin:center;animation:sf-twinkle 3.6s ease-in-out infinite}",
    "@keyframes sf-twinkle{0%,100%{opacity:1}50%{opacity:.45}}",
    ".sf-corner{position:absolute;top:-7px;width:62px;height:62px;filter:drop-shadow(0 2px 2px rgba(20,40,30,.25))}",
    ".sf-corner.sf-l{left:-8px}.sf-corner.sf-r{right:-8px;transform:scaleX(-1)}",
    ".sf-drift{position:absolute;bottom:-2px;width:190px;height:34px}",
    ".sf-drift.sf-l{left:-6px}.sf-drift.sf-r{right:-6px;transform:scaleX(-1)}",
    ".sf-snow{position:absolute;inset:0;width:100%;height:100%}",
    "@media (max-width:640px){.sf-garland{height:20px}.sf-corner{width:42px;height:42px}.sf-drift{width:120px;height:24px}}",
    "@media (prefers-reduced-motion:reduce){.sf-bulb{animation:none}.sf-root{transition:none}}"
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

  /* ---------- Christmas ---------- */

  var BULBS = ["#e2453c", "#f6c445", "#3fa35b", "#4a8fe0", "#f08a3c"];

  /* The pine rope along the top: swags that dip between hooks, a bulb hanging from every swag. Redrawn on resize so
     the swags always fit the width exactly. */
  function drawGarland(svg) {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var w = window.innerWidth, small = w <= 640;
    var span = small ? 120 : 190, n = Math.max(2, Math.round(w / span)), step = w / n;
    var top = small ? 1 : 2, dip = small ? 6 : 9;  // shallow: the bulbs stay above most header text
    svg.setAttribute("viewBox", "0 0 " + w + " " + (small ? 20 : 28));
    var d = "M0," + top;
    for (var i = 0; i < n; i++) {
      var x0 = i * step, x1 = x0 + step;
      d += " Q" + (x0 + step / 2) + "," + (top + dip * 2) + " " + x1 + "," + top;
    }
    var g = el("g", {}, svg);
    el("path", {d: d, fill: "none", stroke: "#1f5a3a", "stroke-width": small ? 6 : 7, "stroke-linecap": "round"}, g);
    // needles: two broken strokes in lighter greens over the rope
    el("path", {d: d, fill: "none", stroke: "#2f7d4f", "stroke-width": small ? 4 : 5, "stroke-dasharray": "3 4",
      "stroke-linecap": "round"}, g);
    el("path", {d: d, fill: "none", stroke: "#4c9a63", "stroke-width": small ? 2 : 2.5, "stroke-dasharray": "1.5 6",
      "stroke-dashoffset": 2, "stroke-linecap": "round"}, g);
    // bulbs: one at the bottom of each swag, one either side of it on the rope
    var r = small ? 2.8 : 3.6, k = 0;
    for (var j = 0; j < n; j++) {
      var cx = j * step + step / 2;
      [[-0.27, 0.62], [0, 1], [0.27, 0.62]].forEach(function (p) {
        var x = cx + p[0] * step, y = top + dip * p[1] + 1;
        var col = BULBS[k % BULBS.length];
        el("rect", {x: x - r * 0.45, y: y - 1, width: r * 0.9, height: r * 0.7, rx: 1, fill: "#c9b37a"}, g);
        el("ellipse", {cx: x, cy: y + r * 1.2, rx: r * 0.8, ry: r, fill: col, "class": "sf-bulb",
          style: "animation-delay:" + (-((k * 0.73) % 3.6)).toFixed(2) + "s"}, g);
        el("ellipse", {cx: x - r * 0.25, cy: y + r * 0.85, rx: r * 0.22, ry: r * 0.35, fill: "#fff", opacity: 0.6}, g);
        k++;
      });
    }
  }

  /* A holly sprig with a red bow for the top corners (the right one is the same, mirrored). */
  function corner(side) {
    var s = el("svg", {"class": "sf-corner sf-" + side, viewBox: "0 0 80 80"});
    var leaf = "M0,0 q6,-5 12,-2 q2,-5 8,-4 q-1,5 3,8 q-5,2 -4,8 q-6,-2 -9,2 q-1,-6 -10,-12z";
    el("path", {d: leaf, fill: "#2f7d4f", stroke: "#1f5a3a", "stroke-width": 1.2, transform: "translate(18,10) rotate(28)"}, s);
    el("path", {d: leaf, fill: "#3b8f5c", stroke: "#1f5a3a", "stroke-width": 1.2, transform: "translate(12,26) rotate(70)"}, s);
    el("path", {d: leaf, fill: "#2f7d4f", stroke: "#1f5a3a", "stroke-width": 1.2, transform: "translate(30,6) rotate(-8)"}, s);
    // berries
    [[26, 24], [31, 21], [30, 28]].forEach(function (p) {
      el("circle", {cx: p[0], cy: p[1], r: 3.6, fill: "#d8322f", stroke: "#8e1d1b", "stroke-width": 0.8}, s);
      el("circle", {cx: p[0] - 1.1, cy: p[1] - 1.2, r: 1, fill: "#fff", opacity: 0.7}, s);
    });
    // bow
    el("path", {d: "M8,8 q10,-8 14,4 q-10,6 -14,-4z", fill: "#e2453c", stroke: "#8e1d1b", "stroke-width": 1}, s);
    el("path", {d: "M22,12 q12,-6 12,6 q-8,2 -12,-6z", fill: "#e2453c", stroke: "#8e1d1b", "stroke-width": 1}, s);
    el("path", {d: "M20,13 l-6,16 l4,-2 l2,4z M22,13 l4,15 l2,-4 l4,1z", fill: "#c83a32", stroke: "#8e1d1b", "stroke-width": 0.8}, s);
    el("circle", {cx: 21, cy: 12.5, r: 3, fill: "#c83a32", stroke: "#8e1d1b", "stroke-width": 1}, s);
    return s;
  }

  /* A soft heap of snow in a bottom corner (bottom middle stays clear: phone tab bars live there). */
  function drift(side) {
    var s = el("svg", {"class": "sf-drift sf-" + side, viewBox: "0 0 190 34", preserveAspectRatio: "none"});
    el("path", {d: "M0,34 L0,8 Q30,-2 62,10 Q92,20 122,22 Q160,25 190,34 Z", fill: "rgba(255,255,255,.88)",
      stroke: "rgba(140,170,205,.55)", "stroke-width": 1.2}, s);
    el("path", {d: "M10,13 Q34,5 58,13", fill: "none", stroke: "rgba(255,255,255,.95)", "stroke-width": 2,
      "stroke-linecap": "round"}, s);
    return s;
  }

  /* Light snow on a canvas: few, small, slow flakes with a faint blue edge so they show on white pages too. */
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
      var want = Math.round(Math.min(40, Math.max(14, W * H / 32000)));
      while (flakes.length < want) flakes.push(flake(true));
      flakes.length = want;
    }
    function flake(anywhere) {
      return {x: Math.random() * W, y: anywhere ? Math.random() * H : -6, r: 1 + Math.random() * 2.2,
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
    root.appendChild(drift("l"));
    root.appendChild(drift("r"));
    if (opts.snow !== false && !lessMotion()) stops.push(snow(root));
    var g = el("svg", {"class": "sf-garland", preserveAspectRatio: "none"});
    root.appendChild(g);
    drawGarland(g);
    var t = 0;
    function resized() { clearTimeout(t); t = setTimeout(function () { drawGarland(g); }, 120); }
    window.addEventListener("resize", resized);
    stops.push(function () { window.removeEventListener("resize", resized); });
    root.appendChild(corner("l"));
    root.appendChild(corner("r"));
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
    root.style.setProperty("--sf-strength", String(Math.max(0.2, Math.min(1, opts.strength == null ? 0.9 : opts.strength))));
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
