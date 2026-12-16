/* lh-3d-scene.js: the 3D lab's story pictures (2026-12-16). It runs the ordinary drawing function of a page with LH.tag3d on,
   reads what was drawn (trees, bears, a table, the hero...) and where, and builds the same picture as a real little stage:
   ground you could walk on, light, shadows, fog, weather, a lens. The vector drawing stays the truth: every thing ends up
   where the drawing has it, seen from the same spot.
   Camera: at the origin, HH above the ground, looking along -z. A thing at depth d is drawn at scale k = d / F, so a picture
   point (px, py) at depth d is the world point ((px - 500) k, HH - (py - HY) k, -d).
   L.stage(svg) -> {tick(t), draw(canvas, w, h, view, sway), heroes, dispose()}. Builders: lh-3d-set.js, -world.js, -things.js. */
(function () {
  'use strict';
  var LH = window.LH, L = LH.l3d, T = L.T, V3 = T.Vector3, C = LH.SC, INK = LH.INK, shade = LH.shade;
  var F = 1700, HH = 330, HY = 330, WALLD;
  function flat(y) { return HH * F / Math.max(6, y - HY); }
  function col(c) { return new T.Color(c); }
  function mix(a, b, t) { return '#' + col(a).lerp(col(b), t).getHexString(); }
  function hsl(c) { var o = {}; col(c).getHSL(o, T.SRGBColorSpace); return o; }
  L.F = F; L.HH = HH; L.HY = HY;

  /* ================================================================== reading the drawing */
  var DESCEND = { popcorn: 1, zzz: 1, flowers: 1 }, INNER = { sleigh: 1, basket: 1, thought: 1, shelf: 1 };
  var ENV = { sky: 1, room: 1, hills: 1, ground: 1, snowGround: 1, riverBand: 1, pond: 1, puddle: 1, flood: 1, waves: 1, blanket: 1, grassTufts: 1, rain: 1,
    snowfall: 1, leaves: 1, windowSnow: 1, rainWindow: 1, stars: 1, skyDots: 1, mountains: 1, wheatField: 1, heartOfStars: 1 };
  function builder(k) { return L.set[k] || L.world[k]; }
  function kidsShapes(node, m, op, out) {
    [].forEach.call(node.children, function (el) {
      var tag = el.tagName.toLowerCase();
      if (tag === 'g') { if (el.hasAttribute('data-k') && el.getAttribute('data-k') !== 'blob') return; var t = el.getAttribute('transform'), o = el.getAttribute('opacity'); kidsShapes(el, t ? L.matMul(m, L.matOf(t)) : m, op * (o == null ? 1 : +o), out); }
      else if (tag !== 'clippath' && tag !== 'defs') { var s = L.rawShape(el, m, op); if (s) out.push(s); }
    });
    return out;
  }
  function read(svg) {
    var doc = new DOMParser().parseFromString('<body><svg>' + svg + '</svg></body>', 'text/html'), out = [];
    function walk(node, m, op, parent, tagsOnly) {
      [].forEach.call(node.children, function (el) {
        var tag = el.tagName.toLowerCase();
        if (tag === 'clippath' || tag === 'defs' || tag === 'text') return;
        if (tag !== 'g') { if (!tagsOnly) out.push({ kind: 'raw', el: el, m: m, op: op, parent: parent }); return; }
        var t = el.getAttribute('transform'), o = el.getAttribute('opacity'), m2 = t ? L.matMul(m, L.matOf(t)) : m, op2 = op * (o == null ? 1 : +o);
        if (m2[3] < 0 && m2[0] > 0) return;                             // a drawn reflection: real water reflects by itself
        var k = el.getAttribute('data-k');
        if (!k) { walk(el, m2, op2, parent, tagsOnly); return; }
        if (k === 'blob' && tagsOnly) return;
        if (!el.children.length) return;
        if (DESCEND[k]) { walk(el, m2, op2, parent, tagsOnly); return; }
        var a = []; try { a = JSON.parse(el.getAttribute('data-a')); } catch (e) { a = []; }
        var it = { kind: k, a: a, m: m2, op: op2, node: el, parent: parent };
        it.shapes = function () { return kidsShapes(el, m2, op2, []); };
        out.push(it);
        if (INNER[k] || (!ENV[k] && !builder(k) && k !== 'figure')) walk(el, m2, op2, it, true);
      });
    }
    walk(doc.querySelector('svg'), [1, 0, 0, 1, 0, 0], 1, null, false);
    return out;
  }
  L.readDrawing = read;

  /* ================================================================== the plan: what is ground, sky, wall, thing */
  function topOf(shape) {  // the upper edge of a filled shape as a function of x (null where it isn't)
    var tb = {}, b = shape.box;
    shape.subs.forEach(function (s) {
      for (var i = 0, n = s.pts.length; i < n; i++) {
        var p = s.pts[i], q = s.pts[(i + 1) % n], x0 = Math.min(p[0], q[0]), x1 = Math.max(p[0], q[0]);
        for (var c = Math.ceil(x0 / 5); c <= Math.floor(x1 / 5); c++) { var t = x1 - x0 < .01 ? 0 : (c * 5 - p[0]) / (q[0] - p[0]), y = p[1] + (q[1] - p[1]) * t; if (tb[c] == null || y < tb[c]) tb[c] = y; }
      }
    });
    var lo = Math.ceil(b[0] / 5), hi = Math.floor(b[2] / 5), wl = b[0] <= 5, wr = b[2] >= 995;
    return function (x) { var c = Math.round(x / 5); if (c < lo) { if (!wl) return null; c = lo; } if (c > hi) { if (!wr) return null; c = hi; } return tb[c] == null ? (tb[c + 1] == null ? tb[c - 1] : tb[c + 1]) : tb[c]; };
  }
  function Plan(list) {
    var P = { layers: [], paint: [], water: [], things: [], weather: {}, tufts: [], sky: null, night: 0, room: null, dim: 0, kinds: {}, stars: [] }, run = null, n = 0;
    function layer(shape, color, o) {
      var top = topOf(shape), w = shape.box[2] - shape.box[0], last = P.layers[P.layers.length - 1];
      if (w < 900 && last) {                                             // a bank or a hillock: joins the ground in front
        var old = last.top; last.top = function (x) { var a = old(x), b = top(x); return a == null ? b : b == null ? a : Math.min(a, b); };
        P.paint.push({ s: shape, c: color, into: last }); return last;
      }
      var l = Object.assign({ top: top, color: color, i: P.layers.length, rect: shape.tag === 'rect' }, o || {});
      P.layers.push(l); P.paint.push({ s: shape, c: color, layer: l });
      return l;
    }
    P.topAt = function (x) { var y = null; P.layers.forEach(function (l) { var t = l.top(x); if (t != null && (y == null || t < y)) y = t; }); return y; };
    function raw(it) {
      var s = L.rawShape(it.el, it.m, it.op); if (!s) return;
      var b = s.box, w = b[2] - b[0], h = b[3] - b[1], fy = P.room ? P.room.fy || 520 : 0, lum = s.fill ? hsl(s.fill).l : 1;
      if (s.fill && w >= 990 && h >= 640) {
        if (s.op < .97) { if (lum < .35) P.dim = Math.max(P.dim, s.op); return; }
        if (!P.sky && !P.things.length) { P.sky = s.fill; return; }
      }
      var wet = P.water[P.water.length - 1], wb = wet && wet.s.box;
      if (wet && !s.fill && !it.parent && s.sw < 8 && h < 60 && /^#(FFFFFF|DFF1FF|E3F4FF)$/i.test(s.stroke) && b[0] > wb[0] - 4 && b[2] < wb[2] + 4 && b[1] > wb[1] && b[3] < wb[3] + 4) { (wet.pads = wet.pads || []).push(s); return; }
      var prev = P.things[P.things.length - 1];                            // the table top some pages draw twice
      if (s.tag === 'rect' && P.things.some(function (q) { return q.kind === 'table' && Math.abs(q.a[0] - (b[0] + b[2]) / 2) < 4 && Math.abs(q.a[1] - 118 - b[1]) < 4 && Math.abs(q.a[2] - w) < 8; })) return;
      if (P.room) {
        if (s.fill && b[1] >= fy - 4 && w > 260 && w > h * 2.4) { P.paint.push({ s: s }); return; }
        if (!s.fill && b[1] > fy + 20 && w > 200 && w > h * 2) { P.paint.push({ s: s }); return; }
      } else {
        if (s.fill && b[3] >= 698 && w >= 300 && b[1] > 150 && s.op > .9 && !/^#7FC8F8$/i.test(s.fill)) { layer(s, s.fill); return; }
        var top = P.topAt((b[0] + b[2]) / 2), on = top != null && b[3] > top + 20;
        if (s.fill && /^#(7FC8F8|86CCF2|A9DAF2)$/i.test(s.fill) && on && (b[3] >= 700 && b[1] < 560 || w > h * 2.5)) { var wade = P.things.filter(function (t) { return t.kind === 'troll' && Math.abs(t.a[0] - (b[0] + b[2]) / 2) < 30; })[0]; if (wade) { wade.wade = b[1] + 16; return; } P.water.push({ s: s, c: s.fill, over: P.layers.length }); return; }
        if (s.fill && on && b[1] > top && w > 170 && w > h * 2.2) { P.paint.push({ s: s }); return; }
        if (!s.fill && on && b[1] > top - 30 && ((w > 180 && w > h * 1.5 && b[3] > 520) || s.sw >= 28)) { P.paint.push({ s: s }); return; }
      }
      if (!s.fill && !it.parent && /^#FFFFFF$/i.test(s.stroke) && s.sw >= 6 && s.sw <= 8 && s.op > .7 && s.op < .95 && s.subs.length) { P.things.push({ kind: 'wisp', a: [s.subs.map(function (q) { return q.pts; })], m: [1, 0, 0, 1, 0, 0], op: 1, parent: null, n: n++, shapes: function () { return [s]; } }); return; }
      var last = run && run.shapes0, R = run && run.rb;
      if (run && prev === run && run.parent === it.parent && b[0] < R[2] + 6 && b[2] > R[0] - 6 && b[1] < R[3] + 6 && b[3] > R[1] - 6) { last.push(s); R[0] = Math.min(R[0], b[0]); R[1] = Math.min(R[1], b[1]); R[2] = Math.max(R[2], b[2]); R[3] = Math.max(R[3], b[3]); return; }
      run = { kind: 'relief', a: [], m: [1, 0, 0, 1, 0, 0], op: 1, parent: it.parent, shapes0: [s], rb: b.slice(), n: n++, shapes: function () { return this.shapes0; } };
      P.things.push(run);
    }
    list.forEach(function (it) {
      var k = it.kind, a = it.a || [];
      if (k === 'raw') { raw(it); return; }
      P.kinds[k] = (P.kinds[k] || 0) + 1;
      if (it.parent && it.parent.kind === 'sleigh') return;                      // the sleigh seats St Nick and carries the sack itself
      it.on = P.layers.length;
      if (k === 'waterFront') {                                          // whoever was drawn before it swims in it
        P.things.forEach(function (t) { var y = t.a && t.a[1]; if (L.world[t.kind] && y > a[0] + 8 && !t.parent && t.a[2] < 2) t.wade = a[0] + 14; });
        return;
      }
      if (k === 'waves') { var wt = P.water[P.water.length - 1]; if (wt) wt.pads = (wt.pads || []).concat(it.shapes()); return; }
      if (it.parent || !ENV[k]) { it.n = n++; if (!(ENV[k] && it.parent)) P.things.push(it); if (k === 'blob') blobby(it); return; }
      var sh = it.shapes();
      if (k === 'sky') { P.sky = a[0] || C.sky; if (P.sky === C.night) P.night = 1; }
      else if (k === 'room') { P.room = a[0] || {}; if (P.room.night) P.night = Math.max(P.night, .6); layer({ tag: 'rect', subs: [{ pts: [[-10, P.room.fy || 520], [1010, P.room.fy || 520], [1010, 710], [-10, 710]] }], box: [-10, P.room.fy || 520, 1010, 710] }, P.room.floor || C.floor, { floor: 1 }); }
      else if (k === 'hills') sh.forEach(function (s) { layer(s, s.fill); });
      else if (k === 'ground' || k === 'snowGround') layer(sh[0], sh[0].fill, k === 'snowGround' ? { snow: 1 } : null);
      else if (k === 'flood') { P.things = P.things.filter(function (t) { return !(t.kind === 'relief' && t.rb[1] >= 520); }); layer(sh[0], sh[0].fill, { wet: 1, ytop: a[0] }); P.bubbles = sh.slice(1).map(function (s) { return [(s.box[0] + s.box[2]) / 2, (s.box[1] + s.box[3]) / 2, (s.box[2] - s.box[0]) / 2]; }); }
      else if (k === 'riverBand' || k === 'pond' || k === 'puddle') { if (!P.layers.length) layer(sh[0], sh[0].fill); P.water.push({ s: sh[0], c: sh[0].fill, over: P.layers.length, band: k === 'riverBand', pads: k === 'pond' ? sh.slice(1) : [], ice: k === 'pond' && a[4] && a[4].ice }); }
      else if (k === 'blanket') P.paint.push({ s: sh[0], cloth: 1 }, { s: sh[1] });
      else if (k === 'grassTufts') sh.forEach(function (s) { P.tufts.push([(s.box[0] + s.box[2]) / 2, s.box[3]]); });
      else if (k === 'stars' || k === 'skyDots' || k === 'heartOfStars') { it.list = sh.map(function (s) { return [(s.box[0] + s.box[2]) / 2, (s.box[1] + s.box[3]) / 2, (s.box[3] - s.box[1]) / 2]; }); it.n = n++; P.things.push(it); }
      else if (k === 'mountains') { it.n = n++; P.things.push(it); }
      else if (k === 'wheatField') { it.list = [].map.call(it.node.children, function (w) { try { return JSON.parse(w.getAttribute('data-a')); } catch (e) { return null; } }).filter(Boolean); it.n = n++; P.things.push(it); }
      else if (k === 'windowSnow' || k === 'rainWindow') { (P.panes = P.panes || []).push({ kind: k, a: a }); }
      else P.weather[k] = a;
    });
    function blobby(it) {                                                  // a bank of white clouds along the bottom edge is the floor up in the sky
      var b = L.set.blob(it.a).box;
      if (b[2] - b[0] > 700 && b[3] > 690 && !P.room) {
        P.things.pop(); P.cloudFloor = it.a[0];
        var pts = [], x, y; for (x = -10; x <= 1010; x += 10) { y = 700; it.a[0].forEach(function (c) { var q = c[2] * c[2] - (x - c[0]) * (x - c[0]); if (q > 0) y = Math.min(y, c[1] - Math.sqrt(q)); }); pts.push([x, Math.max(y, 520)]); }
        layer({ tag: 'path', subs: [{ pts: pts.concat([[1010, 710], [-10, 710]]) }], box: [-10, 480, 1010, 710] }, '#FFFFFF', { cloud: 1 });
      }
    }
    if (P.dim) P.night = Math.max(P.night, Math.min(1, .55 + P.dim));
    if (P.room && hsl(P.room.wall || C.wall).l < .42) P.night = Math.max(P.night, .9);
    if (!P.sky) P.sky = C.sky;
    if (!P.room && hsl(P.sky).l < .42) P.night = Math.max(P.night, .75);
    return P;
  }

  /* ================================================================== ground */
  var X0 = -10, X1 = 1010, YB = 800;
  function groundDepths(P) {
    var N = P.layers.length;
    P.layers.forEach(function (l, i) {
      var j = N - 1 - i, a = 2900 + j * 650, b = a + 1000, off = j * 260;
      if (l.wet) {                                                       // porridge as deep as the drawing has it: up to the house fronts (or the table)
        var dd = P.room ? 1560 : flat(520), H = Math.max(20, HH - (l.ytop - HY) * dd / F);
        l.high = H; l.depth = function (y) { return (HH - H) * F / Math.max(6, y - HY); }; return;
      }
      l.depth = P.room ? flat : function (y) { var d = flat(y); return (d <= a ? d : a + (b - a) * (1 - Math.exp(-(d - a) / (b - a)))) + off; };
    });
    P.at = function (x, y, before) {                                      // the ground depth under a picture point, null = not ground
      for (var i = N - 1; i >= 0; i--) { if (P.layers[i].wet && before != null && i >= before) continue; var t = P.layers[i].top(x); if (t != null && y >= t - 4) return P.layers[i].depth(Math.max(y, t)); }
      return null;
    };
  }
  function world(x, y, d) { var k = d / F; return new V3((x - 500) * k, HH - (y - HY) * k, -d); }
  function groundTexture(P) {
    var ymin = 700; P.layers.forEach(function (l) { for (var x = 0; x <= 1000; x += 20) { var t = l.top(x); if (t != null) ymin = Math.min(ymin, t); } });
    ymin -= 12;
    var K = 2, w = (X1 - X0) * K, h = Math.round((YB - ymin) * K), c = document.createElement('canvas'); c.width = w; c.height = h;
    var x = c.getContext('2d', { willReadFrequently: true }), r = L.rng(17), i;
    function trace(s) { x.beginPath(); s.subs.forEach(function (q) { q.pts.forEach(function (p, n) { if (n) x.lineTo(p[0], p[1]); else x.moveTo(p[0], p[1]); }); if (q.closed !== false) x.closePath(); }); }
    x.setTransform(K, 0, 0, K, -X0 * K, -ymin * K);
    x.lineJoin = x.lineCap = 'round';
    P.paint.forEach(function (p) {
      var s = p.s, cc = p.c || s.fill;
      if (p.layer || p.into) {
        var l = p.layer || p.into, gr = x.createLinearGradient(0, s.box[1], 0, 760);
        if (l.floor) { gr.addColorStop(0, shade(cc, -.1)); gr.addColorStop(1, shade(cc, .04)); } else { gr.addColorStop(0, mix(cc, '#FFF3C8', .28)); gr.addColorStop(.3, cc); gr.addColorStop(1, shade(cc, -.1)); }
        trace(s); x.fillStyle = gr; x.fill();
        x.save(); trace(s); x.clip(); x.fillRect(X0, 690, X1 - X0, 200);
        if (l.floor) {                                                     // floorboards, nearer ones wider
          var rows = [0, 16, 36, 60, 90, 128, 176, 236, 310], fy = s.box[1];
          rows.forEach(function (q, n) {
            var y0 = fy + q, y1 = fy + (rows[n + 1] || 400), px = X0 - r() * 200;
            while (px < X1) { var bw = (150 + r() * 170) * (.7 + q / 260); x.fillStyle = shade(cc, (r() - .55) * .14); x.fillRect(px, y0, bw, y1 - y0); x.fillStyle = 'rgba(60,30,20,.28)'; x.fillRect(px, y0, 1.6, y1 - y0); for (var gx = 0; gx < 4; gx++) { x.fillStyle = 'rgba(70,35,15,.07)'; x.fillRect(px + r() * bw * .5, y0 + r() * (y1 - y0), bw * (.2 + r() * .4), 1.2); } px += bw; }
            x.fillStyle = 'rgba(60,30,20,.34)'; x.fillRect(X0, y0, X1 - X0, 1.8 + q / 120);
          });
        } else if (l.wet) {                                                // thick porridge: slow swirls
          for (i = 0; i < 70; i++) { var wy = s.box[1] + Math.pow(r(), .7) * 260, wx = r() * 1000, wr = (30 + r() * 80) * Math.max(.1, (wy - HY) / 370); x.strokeStyle = r() < .6 ? 'rgba(255,250,232,.5)' : 'rgba(190,140,80,.16)'; x.lineWidth = 3 + r() * 5; x.beginPath(); x.ellipse(wx, wy, wr * 1.7, wr * .42, 0, r() * 6, r() * 6 + 2.4); x.stroke(); }
        } else for (i = 0; i < (l.cloud ? 60 : 520); i++) {
          var py = ymin + Math.pow(r(), .8) * (YB - ymin), q = Math.max(.02, (py - HY) / 370), rad = (8 + r() * 46) * q, light = r() < .5;
          x.fillStyle = l.snow || l.cloud ? (light ? 'rgba(255,255,255,.10)' : 'rgba(150,170,230,.07)') : light ? 'rgba(255,246,190,.075)' : 'rgba(20,60,50,.06)';
          x.beginPath(); x.ellipse(X0 + r() * (X1 - X0), py, rad * 1.9, rad * .55, 0, 0, 7); x.fill();
        }
        x.restore();
      } else if (p.cloth) {
        x.save(); x.shadowColor = 'rgba(40,20,60,.4)'; x.shadowBlur = 14; x.shadowOffsetY = 8; trace(s); x.fillStyle = cc; x.fill(); x.restore();
        x.save(); trace(s); x.clip(); x.globalAlpha = .22; x.fillStyle = '#FFFFFF'; for (i = s.box[0]; i < s.box[2]; i += 34) x.fillRect(i, s.box[1], 15, 200); for (i = s.box[1]; i < s.box[3]; i += 20) x.fillRect(s.box[0], i, 999, 9); x.restore();
      } else {
        x.globalAlpha = s.op; trace(s);
        if (s.fill) { x.save(); x.shadowColor = 'rgba(40,20,60,.3)'; x.shadowBlur = 8; x.fillStyle = s.fill; x.fill(); x.restore(); }
        else if (s.stroke && s.stroke.toUpperCase() !== INK || s.sw < 8) { if (s.dash) x.setLineDash(s.dash.split(/[ ,]+/).map(Number)); x.strokeStyle = s.stroke; x.lineWidth = s.sw; if (s.sw > 20) { x.save(); x.globalAlpha = .25; x.strokeStyle = shade(s.stroke, -.4); x.lineWidth = s.sw + 10; x.stroke(); x.restore(); } x.stroke(); x.setLineDash([]); }
        x.globalAlpha = 1;
      }
    });
    P.water.forEach(function (q) { trace(q.s); x.fillStyle = '#5FA8D8'; x.fill(); });
    var tx = new T.CanvasTexture(c); tx.colorSpace = T.SRGBColorSpace; tx.anisotropy = 16;
    return { tex: tx, ymin: ymin, K: K, w: w, h: h, data: function () { return (this._d = this._d || x.getImageData(0, 0, w, h).data); },
      pick: function (px, py) { var d = this.data(), u = Math.round((px - X0) * K), v = Math.round((py - ymin) * K); if (u < 0 || v < 0 || u >= w || v >= h) return null; var o = (v * w + u) * 4; return d[o + 3] < 128 ? null : [d[o], d[o + 1], d[o + 2]]; } };
  }
  function layerMesh(P, l, G) {
    var cols = [], x, y, i, j, pos = [], uv = [], idx = [], R = 46, ok = [], back = l.rect ? [[160, 0], [420, 0], [760, -20]] : l.floor ? [[60, 0], [140, 0]] : [[70, -10], [200, -60], [520, -330]];
    for (x = -300; x <= 1300; x += 12.5) cols.push(x);
    var rows = R + back.length;
    cols.forEach(function (cx) {
      var t = l.top(cx); ok.push(t != null); if (t == null) t = 700;
      var edge = world(cx, t, l.depth(t));
      for (i = 0; i < R; i++) { var v = i / (R - 1), yy = YB + (t - YB) * (1 - Math.pow(1 - v, 1.6)), p = world(cx, yy, l.depth(yy)); pos.push(p.x, p.y, p.z); uv.push((Math.min(X1 - 1, Math.max(X0 + 1, cx)) - X0) / (X1 - X0), 1 - (yy + (i === R - 1 ? 1.5 : 0) - G.ymin) / (YB - G.ymin)); }
      back.forEach(function (b) { pos.push(edge.x * (1 + b[0] / -edge.z), edge.y + b[1], edge.z - b[0]); uv.push((Math.min(X1 - 1, Math.max(X0 + 1, cx)) - X0) / (X1 - X0), 1 - (t + 2 - G.ymin) / (YB - G.ymin)); });
    });
    for (i = 0; i < cols.length - 1; i++) { if (!ok[i] || !ok[i + 1]) continue; for (j = 0; j < rows - 1; j++) { var a = i * rows + j, b = a + rows; idx.push(a, b, a + 1, b, b + 1, a + 1); } }
    var g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
    var m = l.floor ? new T.MeshPhysicalMaterial({ map: G.tex, roughness: .46, clearcoat: .35, clearcoatRoughness: .35 }) : l.wet ? new T.MeshPhysicalMaterial({ map: G.tex, roughness: .38, clearcoat: .6, clearcoatRoughness: .3 })
      : new T.MeshPhysicalMaterial({ map: G.tex, roughness: .95, sheen: l.snow || l.cloud ? .5 : .35, sheenRoughness: .6, sheenColor: col(l.snow || l.cloud ? '#FFFFFF' : mix(l.color, '#FFFFC0', .5)) });
    m.userData.own = true; m.side = T.DoubleSide;
    var me = new T.Mesh(g, m); me.receiveShadow = true; me.castShadow = !l.floor;
    return me;
  }
  function waterMesh(P, q) {
    var b = q.s.box, x0 = Math.max(-40, b[0]), x1 = Math.min(1040, b[2]), y0 = b[1], y1 = Math.min(YB - 5, b[3] >= 700 ? YB - 5 : b[3]), nx = Math.max(4, Math.round((x1 - x0) / 16)), ny = Math.max(4, Math.round((y1 - y0) / 8)), pos = [], uv = [], uv1 = [], idx = [], i, j;
    var layers = P.layers.slice(0, q.over), one = (q.band || b[2] - b[0] < 960 && b[3] < 700) && layers.length ? layers[layers.length - 1] : null, dep = function (x, y) { if (one) return one.depth(y); for (var n = layers.length - 1; n >= 0; n--) { var t = layers[n].top(x); if (t != null && y >= t) return layers[n].depth(y); } return layers.length ? layers[0].depth(Math.max(y, 345)) : flat(y); };
    for (i = 0; i <= nx; i++) for (j = 0; j <= ny; j++) { var x = x0 + (x1 - x0) * i / nx, y = y0 + (y1 - y0) * j / ny, p = world(x, y, dep(x, y) - 2); pos.push(p.x, p.y + 2.5, p.z); uv.push(i / nx, 1 - j / ny); uv1.push(p.x / 420, p.z / 420); }
    for (i = 0; i < nx; i++) for (j = 0; j < ny; j++) { var a = i * (ny + 1) + j, c = a + ny + 1; idx.push(a, a + 1, c, c, a + 1, c + 1); }
    var g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setAttribute('uv1', new T.Float32BufferAttribute(uv1, 2)); g.setIndex(idx); g.computeVertexNormals();
    var W = 1024, Hh = Math.max(128, Math.min(1024, Math.round(1024 * (y1 - y0) / (x1 - x0) * 1.6)));
    var tx = L.canvasTex(W, Hh, function (c2) {
      c2.setTransform(W / (x1 - x0), 0, 0, Hh / (y1 - y0), -x0 * W / (x1 - x0), -y0 * Hh / (y1 - y0));
      c2.beginPath(); q.s.subs.forEach(function (s) { s.pts.forEach(function (p, n) { var yy = p[1] >= 700 ? YB + 20 : p[1]; if (n) c2.lineTo(p[0], yy); else c2.moveTo(p[0], yy); }); c2.closePath(); });
      var gr = c2.createLinearGradient(0, y0, 0, y1), base = q.ice ? '#DDF3FF' : q.c; gr.addColorStop(0, mix(base, '#FFFFFF', .3)); gr.addColorStop(.35, base); gr.addColorStop(1, shade(base, q.ice ? -.06 : -.2));
      c2.fillStyle = gr; c2.fill(); c2.clip(); c2.strokeStyle = 'rgba(255,255,255,.55)'; c2.lineWidth = 9; c2.stroke(); c2.strokeStyle = 'rgba(255,255,255,.85)'; c2.lineWidth = 4; c2.stroke();
      (q.pads || []).forEach(function (s) { c2.beginPath(); s.subs.forEach(function (z) { z.pts.forEach(function (p, n) { if (n) c2.lineTo(p[0], p[1]); else c2.moveTo(p[0], p[1]); }); if (s.fill) c2.closePath(); }); if (s.fill) { c2.fillStyle = s.fill; c2.fill(); } else { c2.strokeStyle = s.stroke; c2.lineWidth = s.sw; c2.globalAlpha = .85; c2.lineCap = 'round'; c2.stroke(); c2.globalAlpha = 1; } });
      if (q.ice) { c2.strokeStyle = 'rgba(255,255,255,.8)'; c2.lineWidth = 2; var r = L.rng(9); for (var n = 0; n < 26; n++) { c2.beginPath(); var px = x0 + r() * (x1 - x0), py = y0 + r() * (y1 - y0); c2.moveTo(px, py); for (var z = 0; z < 4; z++) { px += (r() - .5) * 90; py += (r() - .5) * 22; c2.lineTo(px, py); } c2.stroke(); } }
    });
    var rip = L.ripples().clone(); rip.channel = 1; rip.needsUpdate = true;
    var m = new T.MeshPhysicalMaterial({ map: tx, transparent: true, roughness: q.ice ? .16 : .34, clearcoat: q.band ? .25 : .6, clearcoatRoughness: .2, normalMap: rip, normalScale: new T.Vector2(q.ice ? .08 : .24, q.ice ? .08 : .24), envMapIntensity: q.band ? .5 : .9, emissive: '#FFFFFF', emissiveMap: tx, emissiveIntensity: P.night > .5 ? .05 : .32 });
    m.userData.own = m.userData.ownMap = true;
    var me = new T.Mesh(g, m); me.receiveShadow = true; me.renderOrder = 1;
    return { obj: me, tick: q.ice ? null : function (t) { rip.offset.set(t * .012, t * .035); } };
  }
  /* Grass: thousands of small clumps, coloured by the ground under them, waving a little. */
  var clump = null, wind = { value: 0 };
  function clumpGeo() {
    if (clump) return clump;
    var bits = [], r = L.rng(3);
    for (var i = 0; i < 5; i++) { var h = 11 + r() * 9, g = new T.ConeGeometry(1.7, h, 4, 2); g.deleteAttribute('uv'); g.translate(0, h / 2, 0); var p = g.attributes.position, a = r() * 6.28, ln = .25 + r() * .4; for (var j = 0; j < p.count; j++) { var y = p.getY(j) / h; p.setX(j, p.getX(j) + Math.cos(a) * ln * h * y * y); p.setZ(j, p.getZ(j) + Math.sin(a) * ln * h * y * y * .6); } g.translate((i - 2) * 3.4, 0, (r() - .5) * 7); g.computeVertexNormals(); bits.push(g); }
    clump = T.mergeGeometries(bits); clump.userData.keep = true;
    var n = clump.attributes.normal; for (i = 0; i < n.count; i++) { var v = new V3(n.getX(i) * .4, 1, n.getZ(i) * .4 + .25).normalize(); n.setXYZ(i, v.x, v.y, v.z); }
    return clump;
  }
  var grassMat = null;
  function grass(P, G) {
    var list = [], r = L.rng(41), c = new T.Color(), o = {}, N = 5200;
    function add(x, y, big) {
      var px = G.pick(Math.max(0, Math.min(1000, x)), y); if (!px) return;
      c.setRGB(px[0] / 255, px[1] / 255, px[2] / 255, T.SRGBColorSpace); c.getHSL(o, T.SRGBColorSpace);
      var hue = o.h * 360; if (!(o.s > .22 && o.l < .8 && hue < 175 && (hue > 62 || (hue > 41 && o.s > .62 && o.l < .74)))) return;
      var d = P.at(x, y); if (!d) return;
      list.push([x, y, d, (big ? 1.7 : .55 + r() * .75), c.clone().offsetHSL((r() - .5) * .035, .04, (r() - .62) * .13)]);
    }
    for (var i = 0; i < N; i++) { var x = -200 + r() * 1400, t = P.topAt(Math.max(0, Math.min(1000, x))); if (t == null) continue; add(x, t + 2 + Math.pow(r(), 1.25) * (740 - t)); }
    P.tufts.forEach(function (q) { add(q[0], q[1], 1); add(q[0] + 7, q[1] + 2, 1); });
    if (!list.length) return null;
    if (!grassMat) {
      grassMat = new T.MeshStandardMaterial({ roughness: .8, side: T.DoubleSide });
      grassMat.onBeforeCompile = function (s) { s.uniforms.uWind = wind; s.vertexShader = 'uniform float uWind;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n vec3 ip = vec3(instanceMatrix[3][0], instanceMatrix[3][1], instanceMatrix[3][2]); float hh = position.y * .06; transformed.x += (sin(uWind * 1.6 + ip.x * .006 + ip.z * .004) * 2.4 + sin(uWind * 3.1 + ip.x * .02) * .8) * hh * hh;'); };
    }
    var im = new T.InstancedMesh(clumpGeo(), grassMat, list.length), m = new T.Matrix4(), q4 = new T.Quaternion(), e = new T.Euler();
    list.forEach(function (q, n) { var p = world(q[0], q[1], q[2]), k = q[3]; e.set(0, r() * 1.4 - .7, 0); q4.setFromEuler(e); m.compose(p, q4, new V3(k, k * (.8 + r() * .5), k)); im.setMatrixAt(n, m); im.setColorAt(n, q[4]); });
    im.receiveShadow = true; im.frustumCulled = false;
    return im;
  }

  /* ================================================================== a room */
  function roomSet(P, G0) {
    var o = P.room, fy = o.fy || 520, d = WALLD = flat(fy) + 6, k = d / F, g = new T.Group(), wall = o.wall || C.wall, i;
    var tx = L.canvasTex(1600, 1100, function (x) {
      var r = L.rng(o.seed || 11); x.fillStyle = wall; x.fillRect(0, 0, 1600, 1100);
      for (i = 0; i < 1600; i += 120) { x.fillStyle = shade(wall, .12); x.globalAlpha = .35; x.fillRect(i, 0, 60, 1100); } x.globalAlpha = 1;
      if (o.paper !== false) for (var row = 0, y = -300; y < fy - 40; y += 60, row++) for (var xx = (Math.round(y / 60) % 2 ? 30 : 60) - 300; xx < 1300; xx += 60) { var u = xx + 300, v = y + 530; x.fillStyle = o.dot || '#FFD08A'; x.globalAlpha = .85; for (var f = 0; f < 5; f++) { x.beginPath(); x.arc(u + Math.cos(f * 1.257) * 4.4, v + Math.sin(f * 1.257) * 4.4, 3.2, 0, 7); x.fill(); } x.fillStyle = shade(wall, .5); x.beginPath(); x.arc(u, v, 2.4, 0, 7); x.fill(); } x.globalAlpha = 1;
      for (i = 0; i < 900; i++) { x.fillStyle = r() < .5 ? 'rgba(255,255,255,.05)' : 'rgba(80,40,30,.035)'; x.fillRect(r() * 1600, r() * 1100, 2 + r() * 30, 1.5); }
    });
    var m = new T.Mesh(new T.PlaneGeometry(1600, 1100), new T.MeshStandardMaterial({ map: tx, roughness: .9 })); m.material.userData.own = m.material.userData.ownMap = true; m.receiveShadow = true;
    m.position.set(0, HY - (fy - 1100 + 550) + 0, 0);
    var W = new T.Group(); W.scale.setScalar(k); W.position.set(0, HH, -d);          // inside W: picture units, origin at (500, HY)
    m.position.set(0, HY - (fy - 550), 0); W.add(m);
    var B = L.kitbits;
    B.bx(W, 1600, 30, 14, 0, HY - fy, 7, shade(wall, .35), '', 4); B.bx(W, 1600, 8, 20, 0, HY - fy + 28, 8, shade(wall, .5), '', 3);
    if (o.window) {
      var ww = o.window[2] || 170, wh = o.window[3] || 150, w = L.windowOn(ww, wh, { night: o.night, curtain: o.curtain || C.red, frost: o.frost });
      w.position.set(o.window[0] - 500, HY - o.window[1], 0); W.add(w);
    }
    if (o.picture) { var px = o.picture[0] - 500 + 55, py = HY - o.picture[1] - 43; B.bx(W, 118, 94, 12, px, py - 47, 6, C.wood2, '', 5); B.bx(W, 98, 74, 6, px, py - 37, 11, '#DDF2FF', '', 2); B.ball(W, 30, px - 18, py - 34, 13, '#6CC46A', '', .8, .12); B.ball(W, 26, px + 24, py - 36, 13.5, '#59B45E', '', .8, .12); B.ball(W, 9, px + 26, py + 18, 14, C.sun, '', 1, .4); }
    g.add(W);
    return g;
  }

  /* ================================================================== the things, each at its depth */
  var BIRDS = { bird: 3600, flyer: 2500, kite: 2600, reindeer: 2500, sleigh: 2500, starFriend: 2300 };
  var litMats = {};
  function lit(o) {                                                        // words keep their colour in the dark
    o.traverse(function (m) { if (!m.isMesh) return; var k = m.material.uuid; if (!litMats[k]) { var c = litMats[k] = m.material.clone(); c.emissive = c.color.clone(); c.emissiveIntensity = .42; } m.material = litMats[k]; });
  }
  function build(it) {
    var r = null, k = it.kind;
    try {
      if (k === 'figure') {
        var look = it.a[0], o = it.a[1] || {};
        if (!L.hero || !L.hero.build) return null;
        var c = L.hero.build(look, { pose: o.pose, mood: o.mood, ghost: o.ghost });
        r = { obj: c.obj, char: c, x: o.x || 0, y: o.y || 0, s: o.s || 1, flip: !!o.flip, rot: o.rot || 0, r: 46, half: 62, h: -c.headY + 90, o: o, look: look, tick: function (t) { c.idle(t); } };
      } else if (k === 'relief') r = L.relief(it.shapes());
      else if (k === 'stars' || k === 'skyDots') r = L.set.starfield(it.list);
      else if (k === 'heartOfStars') { r = L.set.starfield(it.list.map(function (q) { return [q[0], q[1], q[2] * 1.5]; }), '#FFD76A'); r.depth = 4600; }
            else if (k === 'wheatField') r = wheatField(it);
      else if (builder(k)) { var fn = builder(k); r = L.set[k] ? fn(it.a, it) : fn.length > 1 ? fn.apply(null, it.a.map(function (v) { return v === null ? undefined : v; })) : fn(it.a); }
      else { var sh = it.shapes(); if (sh.length) r = L.relief(sh); }
    } catch (e) { console.error('3D ' + k, e); r = null; }
    if (!r || !r.obj) return null;
    if (r.seat && L.hero) { var n = L.hero.build(LH.PEOPLE.stnick, { pose: r.seat.pose, mood: r.seat.mood }), tk = r.tick; n.obj.position.set(r.seat.x, r.seat.y, r.seat.z); n.obj.scale.setScalar(r.seat.s); n.obj.rotation.y = (r.seat.yaw || 0) * Math.PI / 180; r.obj.add(n.obj); r.char2 = n; r.tick = function (t) { if (tk) tk(t); n.idle(t); }; }
    if (r.text) lit(r.obj);
    r.s = r.s == null ? 1 : r.s; r.light = r.light || []; r.place = r.place || 'ground';
    return r;
  }
  function wheatField(it) {
    if (!L.world.wheat) return null; var W = function (a) { return L.world.wheat.apply(null, a); };
    var g = new T.Group(), ys = 0, ticks = [];
    it.list.forEach(function (a) { ys += a[1] / it.list.length; });
    it.list.forEach(function (a, i) { var w = W(a); if (!w) return; w.obj.position.set(a[0] - 500, ys - a[1], (i % 3 - 1) * 16 + (a[1] - ys) * 2); w.obj.scale.setScalar(w.s == null ? a[2] : w.s); g.add(w.obj); if (w.tick) ticks.push(w.tick); });
    return { obj: g, x: 500, y: ys, r: 30, h: 0, half: 500, tick: ticks.length ? function (t) { ticks.forEach(function (f) { f(t); }); } : null };
  }
  function place(P, things) {
    var items = [], box = new T.Box3(), room = !!P.room;
    things.forEach(function (it) {
      var r = build(it); if (!r) return;
      var m = it.m, sc = Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2])), q = Object.assign(it, r);
      q.X = m[0] * r.x + m[2] * r.y + m[4]; q.Y = m[1] * r.x + m[3] * r.y + m[5];
      q.S = r.s * sc; q.flipX = !!r.flip !== (m[0] * m[3] - m[1] * m[2] < 0);
      q.ang = (r.rot || 0) + Math.atan2(m[1], m[0]) * 180 / Math.PI * (m[0] < 0 ? 0 : 1);
      r.obj.position.set(0, 0, 0); r.obj.rotation.z = -q.ang * Math.PI / 180; r.obj.scale.set((q.flipX ? -1 : 1) * q.S, q.S, q.S); r.obj.updateMatrixWorld(true);
      box.makeEmpty(); r.obj.traverse(function (n) { if (n.isMesh && !n.userData.fx) { if (n.isInstancedMesh && !n.boundingBox) n.computeBoundingBox(); box.expandByObject(n, false); } });
      if (box.isEmpty()) box.set(new V3(-10, 0, -10), new V3(10, 20, 10));
      q.bb = [q.X + box.min.x, q.Y - box.max.y, q.X + box.max.x, q.Y - box.min.y]; q.zf = Math.max(4, Math.min(170, box.max.z)); q.zb = Math.max(4, Math.min(170, -box.min.z));
      q.d = null; q.o2 = it.kind === 'dragon' && it.a[3] && it.a[3].fly; items.push(q);
    });
    function over(a, b, pad) { return a.bb[0] < b.bb[2] + (pad || 0) && a.bb[2] > b.bb[0] - (pad || 0) && a.bb[1] < b.bb[3] && a.bb[3] > b.bb[1]; }
    function inside(a, b) { return a.X > b.bb[0] && a.X < b.bb[2] && a.Y > b.bb[1] && a.Y < b.bb[3]; }
    /* a small thing just beside somebody, at hand height: they hold it (the marshmallow stick, the biscuit on the fox's nose) */
    function near(a, b) { var w = (b.bb[2] - b.bb[0]) * .3; return (a.centre || a.kind === 'gingerbread') && a.X > b.bb[0] - w && a.X < b.bb[2] + w && a.Y > b.bb[1] + (b.bb[3] - b.bb[1]) * .25 && a.Y < b.bb[3] - (b.bb[3] - b.bb[1]) * .2; }
    function base(q) { var d = P.at(q.X, q.Y, q.on); return d == null && q.Y >= 696 ? flat(700) : d; }
    var N = items.length, i, j, a, b;
    function low(q) { var y = Math.min(699, q.bb[3]), d = room ? (y > 524 ? flat(y) : null) : P.at(q.X, y); return d == null ? 1e9 : d - q.zb * d / F; }
    function lies(q) { return Math.abs(Math.abs(q.ang) - 90) < 25; }
    /* 1. what stands on what */
    for (i = 0; i < N; i++) {
      a = items[i];
      if (a.parent) { a.how = 'inner'; continue; }
      if (a.place === 'sky' || a.place === 'front') { a.how = a.place; continue; }
      if (a.place === 'wall') { a.how = 'loose'; continue; }
      if (a.windowOf) { for (j = i - 1; j >= 0; j--) if (items[j].inside) { a.how = 'with'; a.host = items[j]; a.gap = 26; break; } if (a.how) continue; }
      if (a.kind === 'blob' && items[i + 1] && items[i + 1].kind === 'bowl' && Math.abs(items[i + 1].X - a.X) < 40) { a.how = 'with'; a.host = items[i + 1]; a.gap = 0; a.Y -= 20; continue; }
      if (a.onbed) { for (j = i - 1; j >= 0; j--) if (items[j].bed) { a.how = 'with'; a.host = items[j]; a.gap = 0; break; } if (a.how) continue; }
      for (j = i - 1; j >= 0 && !a.how; j--) {
        b = items[j]; if (b.parent) continue;
        if (b.inside && a.kind === 'figure' && a.X > b.inside[0] && a.X < b.inside[0] + b.inside[2]) { a.how = 'with'; a.host = b; a.gap = -90; a.keepY = 1; }
        else if (b.bed && a.kind === 'figure' && a.X > b.bb[0] && a.X < b.bb[2] + 30 && a.Y < b.Y - 8 && a.Y > b.Y - b.h - 16) { a.how = 'with'; a.host = b; a.gap = 0; a.keepY = 1; a.lift = 0; if (lies(a)) { b.asleep = 1; var hd = a.char.headY * a.S, hr = 74 * a.char.B.hs * a.S; a.X = b.X - (b.half - 66) * b.S + hd; a.Y = b.Y - (b.h + 26) * b.S - hr * .8; } }   // the cheek on the pillow, the face clear of the quilt
        else if (b.top || b.stand || (b.relief && b.half * b.S > 60)) { var ty = b.top ? b.top(a.X) : b.Y - b.h * b.S; if (!(b.bed && a.kind !== 'figure') && Math.abs(a.Y - ty) <= (b.top ? 12 : 17) && Math.abs(a.X - b.X) <= b.half * b.S + 14) { a.how = 'on'; a.host = b; a.topY = ty; } }
      }
      if (a.how) continue;
      var bd = base(a), h = a.bb[3] - a.bb[1];
      if (a.wade) { a.how = 'ground'; a.d = flat(a.wade); a.keepD = 1; continue; }
      if (a.foot) { a.how = 'ground'; a.d = P.at(a.X, a.Y + a.foot) || flat(a.Y + a.foot); a.keepD = 1; continue; }
      if (a.place === 'ground' && bd != null) {
        for (j = i - 1; j >= 0; j--) { b = items[j]; if ((b.kind === 'figure' || L.world[b.kind]) && b.how !== 'front' && b.how !== 'sky' && (inside(a, b) || near(a, b)) && a.Y < b.bb[3] - (b.bb[3] - b.bb[1]) * .17 && h < (b.bb[3] - b.bb[1]) * .75) { a.how = 'held'; a.host = b; break; } }
        if (!a.how) { a.how = 'ground'; a.d = bd; }
      } else a.how = 'loose';
    }
    function isHero(q) { return q.kind === 'figure' && q.o.hero; }
    /* 1b. what somebody holds never covers the face: it goes down to the hands. What stands on a table behind the child moves beside them */
    items.forEach(function (f, n) {
      if (f.kind !== 'figure' || lies(f) || !f.char) return;
      var R = 74 * f.char.B.hs * f.S, cy = f.Y - f.char.headY * f.S, chin = cy + R * .92, down = 0, list = [];
      items.forEach(function (q, m) {
        if (q === f || q.kind === 'figure' || q.kind === 'mouse' || q.kind === 'townMouse' || q.how === 'sky' || q.how === 'front' || q.parent) return;
        if (q.kind === 'scarf' || q.kind === 'wisp') return;
        if (q.kind === 'flower' && q.how === 'ground' && m > n && Math.abs(q.X - f.X) < 100 * f.S && q.Y < f.Y - 80 * f.S && q.Y > cy - R) { q.how = 'held'; q.host = f; var fd = Math.max(0, chin + 10 * f.S - q.bb[1]); q.Y += fd; q.bb[1] += fd; q.bb[3] += fd; return; }
        var mine = q.how === 'held' && q.host === f || (q.how === 'ground' || q.how === 'loose' && q.bb[1] > cy - R) && m > n && q.bb[3] < f.Y - 30 * f.S && Math.abs(q.X - f.X) < R, w = q.bb[2] - q.bb[0], qh = q.bb[3] - q.bb[1];
        if (!mine || Math.abs((q.bb[0] + q.bb[2]) / 2 - f.X) > R * .8 || w < 26 * f.S || qh < 20 * f.S || q.bb[3] < cy - R * .2) return;
        q.how = 'held'; q.host = f; list.push(q); down = Math.max(down, chin - q.bb[1]);
      });
      if (isHero(f)) items.forEach(function (q) {
        var w = (q.bb[2] - q.bb[0]) / 2, mx = (q.bb[0] + q.bb[2]) / 2, dx = 0;
        if ((q.kind === 'mouse' || q.kind === 'townMouse') && (q.how === 'held' || q.how === 'loose') && Math.abs(mx - f.X) < R + w * .6 && q.bb[3] > cy - R * .4 && q.bb[3] < f.Y - 60 * f.S) dx = f.X + (mx < f.X ? -1 : 1) * (R * .98 + w * .7) - mx;
        else if (q.text && q.bb[3] > cy - R * 1.3 && q.bb[1] < f.Y) { var gap = R * (q.bb[1] > chin ? .8 : 1.12) + w - Math.abs(mx - f.X); if (gap > 0 && Math.abs(mx - f.X) > R * .5) { dx = (mx < f.X ? -1 : 1) * Math.min(gap, 110); if (mx + dx - w < 14) dx = Math.min(0, 14 + w - mx); if (mx + dx + w > 986) dx = Math.max(0, 986 - w - mx); } }
        if (dx) { q.X += dx; q.bb[0] += dx; q.bb[2] += dx; }
      });
      down = Math.min(down, 130 * f.S);
      if (down > 4) list.forEach(function (q) { q.Y += down; q.bb[1] += down; q.bb[3] += down; });
      if (isHero(f)) items.forEach(function (q) {
        if (q.how !== 'on' || q.host.kind !== 'table' || q.kind === 'figure' || q.bb[0] > f.X + R * .5 || q.bb[2] < f.X - R * .5 || q.bb[3] < cy) return;
        var w = (q.bb[2] - q.bb[0]) / 2 + 8, best = null, low2 = 1e9;
        [f.X - R - w, f.X + R + w].forEach(function (x) {
          if (Math.abs(x - q.host.X) > q.host.half * q.host.S - w * .6) return;
          var s = Math.abs(x - q.X) * .2; items.forEach(function (o) { if (o !== q && o !== f && o !== q.host && (o.how === 'on' || o.kind === 'figure')) s += Math.max(0, Math.min(x + w, o.bb[2]) - Math.max(x - w, o.bb[0])) * 2; });
          if (s < low2) { low2 = s; best = x; }
        });
        if (best != null) { q.bb[0] += best - q.X; q.bb[2] += best - q.X; q.X = best; }
      });
    });
    items.forEach(function (f) {
      if (!isHero(f)) return; var dr = items.filter(function (q) { return q.kind === 'dragon' && q.o2 && over(q, f); })[0];
      if (dr) { f.d = null; f.how = 'with'; f.host = dr; f.gap = dr.zf * .55 + 30; f.X = dr.X - 92 * dr.S; f.Y = dr.Y - 96 * dr.S; }
      var li = items.filter(function (q) { return q.kind === 'lion' && f.Y < q.Y - 50 && f.X > q.bb[0] && f.X < q.bb[2] && f.Y > q.bb[1]; })[0];
      if (li) { f.d = null; f.how = 'with'; f.host = li; f.gap = li.zf * .8 + 20; f.keepY = 1; }
    });
    items.forEach(function (q) { if (q.kind === 'mouse' && q.host && q.host.kind === 'lion' && q.bb[3] < q.host.bb[1] + (q.host.bb[3] - q.host.bb[1]) * .45) { q.d = null; q.how = 'with'; q.gap = q.host.zf * .6; q.Y = q.host.bb[1] + 16; } });   // on top of his head, not on his brow
    /* 2. neighbours on the ground keep their drawing order without growing into each other */
    for (var pass = 0; pass < 7; pass++) for (i = 0; i < N; i++) for (j = i + 1; j < N; j++) {
      a = items[i]; b = items[j]; if (a.how !== 'ground' || b.how !== 'ground') continue;
      if (isHero(a) && b.Y <= 705) { a = items[j]; b = items[i]; }        // the child is always the one in front
      var sunk = a.Y > 705 && b.Y <= 705, sunkB = b.Y > 705 && a.Y <= 705;
      if (Math.abs(a.Y - b.Y) > 70 && !sunk && !sunkB && !(isHero(b) && a.Y > b.Y)) continue;
      var ox = Math.min(a.bb[2], b.bb[2]) - Math.max(a.bb[0], b.bb[0]); if (ox < .14 * Math.min(a.bb[2] - a.bb[0], b.bb[2] - b.bb[0]) || !over(a, b)) continue;
      var need = (a.zf * a.d / F + b.zb * b.d / F) * .82 - (a.d - b.d); if (need <= 1) continue;
      if (sunk) a.d += need; else if (sunkB) b.d = Math.max(1150, b.d - need);
      else { var up = b.d - need * .5 < 1330 ? b.d - 1330 : need * .5; b.d -= Math.max(0, up); a.d += need - Math.max(0, up); }
      if (room) { a.d = Math.min(a.d, WALLD - a.zb * 1.5); }
    }
    /* 3. the rest follows its host, hangs on the wall, or floats */
    function settle(q, depth) {
      if (q.d != null || depth > 6) return q.d;
      var hst = q.host || q.parent;
      if (q.how === 'inner') { var pd = settle(q.parent, depth + 1) || 2300; q.d = pd - (q.parent.inner == null ? q.parent.zf * .5 : q.parent.inner) * pd / F * (q.parent.S || 1); }
      else if (hst) { var hd = settle(hst, depth + 1), k = hd / F; q.d = q.how === 'on' ? hd + (hst.zb - hst.zf) * 0 : q.how === 'held' ? hd - ((hst.host && hst.host.bed ? 112 : hst.zf * .75) + q.zb * .8) * k : hd - (q.gap || 0) * k; }
      return q.d;
    }
    for (i = 0; i < N; i++) {
      a = items[i];
      if (a.how === 'sky') a.d = room ? WALLD - 26 - i * .6 : a.depth || 5000;
      else if (a.how === 'loose') {
        var best = null, score = 0;
        for (j = 0; j < N; j++) { b = items[j]; if (b === a || (a.place === 'wall' && j > i) || b.parent || b.how === 'sky' || b.how === 'front' || (j > i && b.how !== 'ground' && b.how !== 'loose') || !over(a, b)) continue;
          var ow = (Math.min(a.bb[2], b.bb[2]) - Math.max(a.bb[0], b.bb[0])) * (Math.min(a.bb[3], b.bb[3]) - Math.max(a.bb[1], b.bb[1])) / Math.max(1, (a.bb[2] - a.bb[0]) * (a.bb[3] - a.bb[1]));
          if (b.kind === 'figure') ow *= 1.5; if (b.how === 'loose' && j > i) ow *= .8; if (ow > score && ow > .12) { score = ow; best = [b, j]; } }
        if (best && !(best[0].how === 'loose' && best[0].host === a)) { a.host = best[0]; a.how = best[1] < i ? 'held' : 'with'; a.gap = best[1] < i ? 0 : -(a.zf + best[0].zb) * .95; if (best[0].how === 'loose' && best[0].d == null && best[1] > i) best[0].d = BIRDS[best[0].kind] || (room ? WALLD - 20 : 2300); }
        else a.d = (BIRDS[a.kind] && Math.min(BIRDS[a.kind], low(a))) || (!room && a.place === 'wall' ? base(a) || 2900 : 0) || (room && (a.place === 'wall' || a.relief || a.kind === 'stocking' || a.kind === 'crownIcon' || a.kind === 'mouseHole' || a.kind === 'blob') ? WALLD - 2 - a.zb : 2300);
      }
    }
    for (i = 0; i < N; i++) settle(items[i], 0);
    for (i = 0; i < N; i++) { a = items[i]; if ((a.how === 'held' || a.how === 'with' || a.how === 'ground') && (a.centre || a.kind === 'starFriend') && a.d != null && !(a.host && a.host.kind === 'bed')) { var lw = low(a); if (lw < a.d) { items.forEach(function (q) { if (q.host === a && q.d != null) q.d += lw - a.d; }); a.d = lw; } } }   // nothing sinks into the grass
    for (i = 0; i < N; i++) {                                               // a cloud of soot behind whoever falls through it; eyes under a bridge in front of its posts
      a = items[i]; if (a.kind !== 'soot' && a.kind !== 'relief') continue;
      for (j = 0; j < N; j++) {
        b = items[j]; if (b.d == null || !over(a, b)) continue;
        if (a.kind === 'soot' && b.kind === 'figure') a.d = b.d + (b.zb + a.zf) * b.d / F; else if (a.kind === 'relief' && b.foot && j < i && a.how === 'ground') { a.d = b.d - (b.zf + a.zb) * b.d / F; a.how = 'loose'; }
      }
    }
    for (i = 0; i < N; i++) { a = items[i]; if (a.how !== 'front') continue; var dd = 1780, dk = 0; for (j = 0; j < N; j++) { b = items[j]; if (b.how === 'front' || b.how === 'sky' || b.d == null || !over(a, b, 4)) continue; if (b.kind === 'figure' && !a.text && a.kind !== 'speech') { dk = Math.max(dk, b.d + (b.zb + a.zf) * b.d / F); continue; } dd = Math.min(dd, b.d - (b.zf + a.zb) * b.d / F - 14); } a.d = Math.max(820, dd, dk); }
    for (i = 0; i < N; i++) if (items[i].how === 'inner') { items[i].d = null; settle(items[i], 0); }
    /* 4. put them there */
    items.forEach(function (q) {
      var d = q.d || 2300, k = d / F, y = HH - (q.Y - HY) * k;
      if (q.how === 'ground') { var d0 = base(q), y0 = HH - (q.Y - HY) * d0 / F; y = q.Y > 705 || q.keepD ? y : y0; q.Y0 = y0; }
      if (q.how === 'on') { var hk = q.host.d / F; y = (q.host.obj.position.y || 0) + (q.host.Y - q.topY) * hk; }
      if (q.lift) y += q.lift * k;
      if (q.onbed && q.host && !q.host.asleep) y -= 30 * k;
      q.k = k; q.obj.position.set((q.X - 500) * k, y, -d); q.obj.scale.multiplyScalar(k);
    });
    return items;
  }

  /* ================================================================== light, air and weather */
  function moodOf(P) {
    var sky = P.sky, h = hsl(sky), n = P.night, sunIt = P.things.filter(function (t) { return t.kind === 'sun'; })[0], sx = sunIt && sunIt.a[0] > 500 ? 1 : -1, w = P.weather;
    var grey = h.s < .42 && h.l < .9 && !n, warm = h.h < .14 && h.s > .4;
    if (P.room) {
      var wx = P.room.window ? (P.room.window[0] + (P.room.window[2] || 170) / 2 - 500) / 500 : -.5; sx = wx >= 0 ? 1 : -1;
      if (n > .5 && hsl(P.room.wall || C.wall).l > .6 && !P.dim) return { name: 'evening', hemi: ['#FFFBF4', '#E2D0C8', 1.42], key: ['#FFF2E0', 1.4], dir: [sx * .8, 1.05, .95], env: .34, rim: ['#AFC0FF', .5], fog: [mix(P.room.wall || C.wall, '#FFE8CC', .4), 2600, 13000], mist: 0, mistC: '#FFF3DC', lamp: 1, dust: '#FFDFA0', grade: [1.01, .995, .98], vig: .36, bloom: .5, dof: .5, ray: 0 };
      if (n > .5) return { name: 'roomnight', hemi: ['#B4AEF0', '#6A5878', 1.75 - P.dim * .7], key: ['#CDD4FF', 1.45 - P.dim * .6], dir: [sx * .7, 1, .9], env: .3, rim: ['#8FA8FF', .35], fog: [mix(P.room.wall || C.wall, '#3A3474', .6), 2400, 11000], mist: .1, mistC: '#A9A4FF', lamp: 1, dust: '#FFDFA0', grade: [1.02, .98, 1.1], vig: .42, bloom: .6, dof: .55, ray: 0 };
      return { name: 'room', hemi: ['#FFFFFF', '#E6D6CC', 1.55], key: ['#FFF4E2', 1.95], dir: [sx * .85, 1.05, .95], env: .42, rim: ['#FFEACC', .5], fog: [mix(P.room.wall || C.wall, '#FFFAF0', .4), 2700, 14000], mist: .05, mistC: '#FFF3DC', dust: '#FFF0C8', grade: [1, 1, 1], vig: .3, bloom: .45, dof: .5, ray: P.room.window ? 1 : 0, rayX: wx };
    }
    if (n > .5) return { name: 'night', hemi: ['#98A0F0', '#3E3F78', 1.5], key: ['#DCE2FF', 1.95], dir: [P.kinds.moon || P.kinds.moonBig ? .6 : -.5, 1.1, .8], env: .22, rim: ['#8FA8FF', 1.3], fog: [w.rain ? '#555A88' : '#4A4594', 1900, 8600], mist: .34, mistC: '#A6A8FF', dust: w.rain || w.snowfall ? null : '#FFE27A', fly: 1, grade: [.98, .98, 1.1], vig: .42, bloom: .75, dof: .8, ray: .35, rayC: '#B8C2FF' };
    if (w.snowfall || P.layers.some(function (l) { return l.snow || hsl(l.color).l > .9 && !l.cloud; })) return { name: 'winter', hemi: ['#DCE8FF', '#C6D2F2', 1.45], key: ['#FFEFE0', 1.75], dir: [sx * .8, .95, .8], env: .34, rim: ['#DCE8FF', 1.1], fog: [mix(sky, '#EAF1FF', .5), 1900, 9000], mist: .4, mistC: '#FFFFFF', dust: null, grade: [.97, .99, 1.06], vig: .26, bloom: .35, dof: .8, ray: .3, rayC: '#FFFFFF' };
    if (w.rain || grey) return { name: 'grey', hemi: ['#E3EBF6', '#A9B8A0', 1.75], key: ['#F3F0EA', 1.45], dir: [sx * .5, 1.2, .8], env: .4, rim: ['#DDE8FF', .6], fog: [mix(sky, '#EEF2F8', .55), 1700, 8200], mist: .42, mistC: '#F4F7FF', dust: null, grade: [.99, 1, 1.03], vig: .3, bloom: .35, dof: .8, ray: .25, rayC: '#FFFFFF' };
    if (warm) return { name: 'gold', hemi: ['#FFF4E6', '#E2C9A4', 1.45], key: ['#FFE0B4', 2.2], dir: [sx * .9, .8, .75], env: .4, rim: ['#FFB060', 1.4], fog: [mix(sky, '#FFF2DC', .5), 2500, 13000], mist: .2, mistC: '#FFF2DC', dust: '#FFE3A0', grade: [1.01, 1, .98], vig: .32, bloom: .55, dof: .8, ray: 1, rayC: '#FFD9A0' };
    return { name: 'day', hemi: ['#DDF0FF', '#B9D69A', 1.4], key: ['#FFEBCB', 2.35], dir: [sx * .8, 1.05, .8], env: .42, rim: ['#FFF0CC', .9], fog: [mix(sky, '#FFF6E2', .45), 2700, 13500], mist: .2, mistC: '#FFFFFF', dust: '#FFF6C8', grade: [1.02, 1, .98], vig: .26, bloom: .4, dof: .8, ray: .7, rayC: '#FFF2CF' };
  }
  function skyPlane(P, M) {
    var sky = P.sky, n = P.night > .5, sun = P.things.filter(function (t) { return t.kind === 'sun' || t.kind === 'moon' || t.kind === 'moonBig'; })[0];
    var tx = L.canvasTex(512, 512, function (x) {
      var g = x.createLinearGradient(0, 0, 0, 512), hz = M.fog[0];
      g.addColorStop(0, shade(sky, n ? -.3 : -.2)); g.addColorStop(.38, sky); g.addColorStop(.66, mix(sky, hz, .75)); g.addColorStop(.8, hz); g.addColorStop(1, hz);
      x.fillStyle = g; x.fillRect(0, 0, 512, 512);
      if (sun && !P.kinds.rain) { var sx = (sun.a[0] + 500) * .256, sy = (sun.a[1] + 300) * .512, q = x.createRadialGradient(sx, sy, 0, sx, sy, 210); q.addColorStop(0, n ? 'rgba(170,185,255,.5)' : 'rgba(255,240,196,.95)'); q.addColorStop(.4, n ? 'rgba(130,140,240,.2)' : 'rgba(255,240,205,.35)'); q.addColorStop(1, 'rgba(255,240,210,0)'); x.fillStyle = q; x.fillRect(0, 0, 512, 512); }
      if (n) { var r = L.rng(91); for (var i = 0; i < 260; i++) { x.fillStyle = 'rgba(255,244,214,' + (.15 + r() * .6) + ')'; x.fillRect(r() * 512, r() * 340, .6 + r(), .6 + r()); } }
    });
    var d = 9600, k = d / F, m = new T.Mesh(new T.PlaneGeometry(2000 * k, 1000 * k), new T.MeshBasicMaterial({ map: tx, fog: false })); m.material.userData.own = m.material.userData.ownMap = true;
    m.position.set(0, HH - (200 - HY) * k, -d); m.renderOrder = -5;
    return m;
  }
  function weather(P, M) {
    var out = [], S = new T.Group(), q = new T.Matrix4(), p = new V3(), e = new T.Euler(), qq = new T.Quaternion(), s = new V3(), r = L.rng(23);
    function many(n, geo, mat, fn) { var im = new T.InstancedMesh(geo, mat, n); im.frustumCulled = false; var ds = []; for (var i = 0; i < n; i++) ds.push(fn(i)); S.add(im); return [im, ds]; }
    function vol(i, n, near, far) { var d = near + (far - near) * Math.pow(i / n, 1.3), k = d / F; return { d: d, x: (-620 + r() * 1240) * k, y: r(), top: HH + 340 * k, bot: Math.max(0, HH - 370 * k), z: -d, ph: r() * 6.28, sp: .7 + r() * .6, r: r() }; }
    var w = P.weather;
    if (w.snowfall) { var a = many(340, L.sphere(), L.cloudMat('#FFFFFF'), function (i) { return vol(i, 340, 1150, 5200); }); out.push(function (t) { a[1].forEach(function (f, i) { var u = (f.y - t * .045 * f.sp) % 1; if (u < 0) u += 1; p.set(f.x + Math.sin(t * .7 * f.sp + f.ph) * 30, f.bot + u * (f.top - f.bot), f.z); var z = (2.4 + f.r * 3.8) * (.7 + f.d / 4000); s.set(z, z, z); q.compose(p, qq.identity(), s); a[0].setMatrixAt(i, q); }); a[0].instanceMatrix.needsUpdate = true; }); }
    if (w.rain) { var nr = Math.min(420, 160 + (w.rain[0] || 30) * 5), b = many(nr, new T.CapsuleGeometry(1, 16, 2, 5), L.faded('#E4F2FF', .34), function (i) { return vol(i, nr, 1150, 5000); }); out.push(function (t) { b[1].forEach(function (f, i) { var u = (f.y - t * 1.15 * f.sp) % 1; if (u < 0) u += 1; p.set(f.x - u * 70, f.bot + u * (f.top - f.bot), f.z); e.set(0, 0, -.12); s.setScalar(1 + f.d / 3600); s.y *= 1.7; q.compose(p, qq.setFromEuler(e), s); b[0].setMatrixAt(i, q); }); b[0].instanceMatrix.needsUpdate = true; }); }
    if (w.leaves) { var cs = ['#F0A040', '#E8742A', '#FFC93C', '#C8372D'], leaf = L.puff(L.outline('M-12 0 Q-4 -9 12 0 Q-4 9 -12 0Z', 2)[0].pts, 2.6, 1), c = many(46, leaf, (function () { var m = new T.MeshStandardMaterial({ roughness: .7, side: T.DoubleSide }); m.userData.own = true; return m; })(), function (i) { return vol(i, 46, 1250, 4600); }); c[1].forEach(function (f, i) { c[0].setColorAt(i, col(cs[i % 4])); }); out.push(function (t) { c[1].forEach(function (f, i) { var u = (f.y - t * .05 * f.sp) % 1; if (u < 0) u += 1; p.set(f.x + Math.sin(t * .8 + f.ph) * 70, f.bot + u * (f.top - f.bot), f.z); e.set(t * f.sp + f.ph, t * .7 * f.sp, f.ph + t * .5); s.setScalar(.9 + f.d / 4200); q.compose(p, qq.setFromEuler(e), s); c[0].setMatrixAt(i, q); }); c[0].instanceMatrix.needsUpdate = true; }); }
    (P.panes || []).forEach(function (pn) {
      var k = (WALLD - 24) / F, a0 = pn.a, snow = pn.kind === 'windowSnow', n2 = snow ? 26 : 34, o = many(n2, snow ? L.sphere() : new T.CapsuleGeometry(1, 9, 2, 5), snow ? L.cloudMat('#FFFFFF') : L.faded('#BFE2FF', .8), function () { return { x: r(), y: r(), sp: .7 + r() * .6, ph: r() * 6 }; });
      out.push(function (t) { o[1].forEach(function (f, i) { var u = (f.y + t * (snow ? .09 : .55) * f.sp) % 1, px = a0[0] + 12 + f.x * (a0[2] - 24) + (snow ? Math.sin(t + f.ph) * 6 : 0), py = a0[1] + 10 + u * (a0[3] - 20); p.copy(world(px, py, WALLD - 18)); s.setScalar((snow ? 3.6 + f.ph * .3 : 1.5) * k); q.compose(p, qq.identity(), s); o[0].setMatrixAt(i, q); }); o[0].instanceMatrix.needsUpdate = true; });
    });
    if (M.dust) {                                                          // dust in the light by day, fireflies by night
      var nd = M.fly ? 46 : 90, pos = new Float32Array(nd * 3), ds = [], gm = new T.BufferGeometry(); for (var i = 0; i < nd; i++) ds.push(vol(i, nd, 1150, M.fly ? 3600 : 2900));
      gm.setAttribute('position', new T.BufferAttribute(pos, 3));
      var pm = new T.PointsMaterial({ map: L.glowTex(), color: col(M.dust).multiplyScalar(M.fly ? 2.2 : .9), size: M.fly ? 30 : 11, transparent: true, opacity: M.fly ? .95 : .55, depthWrite: false, blending: T.AdditiveBlending, fog: false }); pm.userData.own = true;
      var pt = new T.Points(gm, pm); pt.frustumCulled = false; S.add(pt);
      out.push(function (t) { ds.forEach(function (f, i) { pos[i * 3] = f.x + Math.sin(t * .23 * f.sp + f.ph) * 60; pos[i * 3 + 1] = (M.fly ? 30 + f.y * 330 : f.bot + f.y * (f.top - f.bot) * .9) + Math.sin(t * .4 * f.sp + f.ph * 2) * 24; pos[i * 3 + 2] = f.z; }); gm.attributes.position.needsUpdate = true; pm.opacity = M.fly ? .75 + .2 * Math.sin(t * 2) : .55; });
    }
    return { obj: S, tick: out };
  }

  /* ================================================================== the lens: bloom, soft far distance, colour, vignette */
  var post = null;
  function Post() {
    var cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new T.Mesh(new T.PlaneGeometry(2, 2)), sc = new T.Scene(), sizes = {}, vs = 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 0., 1.); }';
    sc.add(quad); quad.frustumCulled = false;
    function mat(fs, u) { return new T.ShaderMaterial({ vertexShader: vs, fragmentShader: 'varying vec2 v;\n' + fs, uniforms: u, depthTest: false, depthWrite: false }); }
    var U = function (v) { return { value: v }; };
    var lin = 'uniform sampler2D tDepth; uniform float near, far; float dist(vec2 p){ float z = texture2D(tDepth, p).x; return near * far / (far - z * (far - near)); }\n float coc(float d){ return clamp(smoothstep(3200., 9600., d) * .4 + smoothstep(1150., 700., d) * .12, 0., 1.); }\n';
    var bright = mat('uniform sampler2D t; uniform vec2 px; void main(){ vec3 c = vec3(0.); for (int i = 0; i < 4; i++) { vec2 o = vec2(i < 2 ? -1. : 1., (i == 0 || i == 2) ? -1. : 1.) * px; vec3 q = min(texture2D(t, v + o).rgb, vec3(6.)); float l = max(q.r, max(q.g, q.b)); c += q * smoothstep(.92, 1.7, l) / (1. + l * .35); } gl_FragColor = vec4(c * .25, 1.); }', { t: U(null), px: U(new T.Vector2()) });
    var pre = mat(lin + 'uniform sampler2D t; void main(){ float a = coc(dist(v)); gl_FragColor = vec4(min(texture2D(t, v).rgb, vec3(4.)) * (a + .002), a + .002); }', { t: U(null), tDepth: U(null), near: U(1), far: U(2) });
    var blur = mat('uniform sampler2D t; uniform vec2 d; void main(){ vec4 c = texture2D(t, v) * .1964; c += (texture2D(t, v + d * 1.41) + texture2D(t, v - d * 1.41)) * .2969; c += (texture2D(t, v + d * 3.29) + texture2D(t, v - d * 3.29)) * .0945; c += (texture2D(t, v + d * 5.2) + texture2D(t, v - d * 5.2)) * .0104; gl_FragColor = c; }', { t: U(null), d: U(new T.Vector2()) });
    var fin = mat(lin + 'uniform sampler2D t, b0, b1, b2, soft; uniform float bloom, dof, vig, asp; uniform vec3 grade;\n' +
      'vec3 neutral(vec3 c){ float s = .8 - .04, ds = .15, x = min(c.r, min(c.g, c.b)), o = x < .08 ? x - 6.25 * x * x : .04; c -= o; float p = max(c.r, max(c.g, c.b)); if (p < s) return c; float d = 1. - s, np = 1. - d * d / (p + d - s); c *= np / p; float g = 1. - 1. / (ds * (p - np) + 1.); return mix(c, vec3(np), g); }\n' +
      'void main(){ vec3 c = texture2D(t, v).rgb; float a = coc(dist(v)) * dof; vec4 s = texture2D(soft, v); c = mix(c, s.rgb / max(s.a, .002), smoothstep(.03, .6, a));\n' +
      ' c += (texture2D(b0, v).rgb * .5 + texture2D(b1, v).rgb * .8 + texture2D(b2, v).rgb) * bloom; c *= grade;\n' +
      ' vec2 q = (v - .5) * vec2(1., .86); float r = dot(q, q) * 2.2; c *= 1. - vig * smoothstep(.12, 1.05, r);\n' +
      ' c = neutral(c); c = mix(c, c * c * (3. - 2. * c), .16); float l = dot(c, vec3(.3, .55, .15)); c = mix(vec3(l), c, 1.1);\n' +
      ' c = clamp(c, 0., 1.); c = mix(c * 12.92, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c)); gl_FragColor = vec4(c, 1.); }',
      { t: U(null), b0: U(null), b1: U(null), b2: U(null), soft: U(null), tDepth: U(null), near: U(1), far: U(2), bloom: U(.4), dof: U(1), vig: U(.3), asp: U(1), grade: U(new V3(1, 1, 1)) });
    function rt(w, h, o) { return new T.WebGLRenderTarget(Math.max(2, w | 0), Math.max(2, h | 0), Object.assign({ type: T.HalfFloatType, depthBuffer: false }, o || {})); }
    function kit(w, h) {
      var k = w + 'x' + h; if (sizes[k]) { sizes[k].used = Date.now(); return sizes[k]; }
      var ks = Object.keys(sizes); if (ks.length > 3) { ks.sort(function (a, b) { return sizes[a].used - sizes[b].used; }); sizes[ks[0]].all.forEach(function (r) { r.dispose(); }); delete sizes[ks[0]]; }
      var z = { used: Date.now(), all: [] }, add = function (r) { z.all.push(r); return r; };
      z.main = add(rt(w, h, { depthBuffer: true, samples: 4 })); z.main.depthTexture = new T.DepthTexture(w, h, T.UnsignedIntType);
      [2, 4, 8].forEach(function (d, i) { z['a' + i] = add(rt(w / d, h / d)); z['b' + i] = add(rt(w / d, h / d)); }); z.s0 = add(rt(w / 2, h / 2)); z.s1 = add(rt(w / 2, h / 2));
      return (sizes[k] = z);
    }
    function pass(r, m, target) { quad.material = m; r.setRenderTarget(target); r.render(sc, cam); }
    this.run = function (scene, camera, w, h, M) {
      var r = L.renderer(), z = kit(w, h), i;
      var tm = r.toneMapping; r.toneMapping = T.NoToneMapping;
      if (r.domElement.width !== w || r.domElement.height !== h) r.setSize(w, h, false);
      r.setRenderTarget(z.main); r.setClearColor(col(M.fog[0]), 1); r.clear(); r.render(scene, camera);
      r.setClearColor(0, 0);
      bright.uniforms.t.value = z.main.texture; bright.uniforms.px.value.set(1 / w, 1 / h); pass(r, bright, z.a0);
      for (i = 0; i < 3; i++) {
        if (i) { blur.uniforms.t.value = z['a' + (i - 1)].texture; blur.uniforms.d.value.set(0, 0); pass(r, blur, z['a' + i]); }
        for (var q = 0; q < 2; q++) { blur.uniforms.t.value = z['a' + i].texture; blur.uniforms.d.value.set(1.3 / z['a' + i].width, 0); pass(r, blur, z['b' + i]); blur.uniforms.t.value = z['b' + i].texture; blur.uniforms.d.value.set(0, 1.3 / z['a' + i].height); pass(r, blur, z['a' + i]); }
      }
      pre.uniforms.t.value = z.main.texture; pre.uniforms.tDepth.value = fin.uniforms.tDepth.value = z.main.depthTexture; pre.uniforms.near.value = fin.uniforms.near.value = camera.near; pre.uniforms.far.value = fin.uniforms.far.value = camera.far;
      pass(r, pre, z.s0); var sp = Math.max(.6, w / 1100);
      for (q = 0; q < 2; q++) { blur.uniforms.t.value = z.s0.texture; blur.uniforms.d.value.set(sp / z.s0.width, 0); pass(r, blur, z.s1); blur.uniforms.t.value = z.s1.texture; blur.uniforms.d.value.set(0, sp / z.s0.height); pass(r, blur, z.s0); }
      var u = fin.uniforms; u.t.value = z.main.texture; u.b0.value = z.a0.texture; u.b1.value = z.a1.texture; u.b2.value = z.a2.texture; u.soft.value = z.s0.texture;
      u.bloom.value = M.bloom; u.dof.value = M.dof; u.vig.value = M.vig; u.grade.value.fromArray(M.grade);
      pass(r, fin, null); r.toneMapping = tm;
      return r.domElement;
    };
    /* Make the shaders this scene needs without stopping the page (the first stage takes seconds otherwise). */
    this.warm = function (scene, camera, w, h) {
      var r = L.renderer(), z = kit(w, h), tm = r.toneMapping, p;
      r.toneMapping = T.NoToneMapping; r.setRenderTarget(z.main);
      try { p = r.compileAsync(scene, camera); } finally { r.setRenderTarget(null); r.toneMapping = tm; }
      return p;
    };
    this.drop = function () { Object.keys(sizes).forEach(function (k) { sizes[k].all.forEach(function (r) { r.dispose(); }); }); sizes = {}; };
  }

  /* ================================================================== the stage */
  /* svg: the bare tagged drawing (LH.sceneSvg(..., {raw: 1}) with LH.tag3d on). */
  L.stageOf = function (svg) {
    var t0 = performance.now(), P = Plan(read(svg)), S = new T.Scene(), ticks = [], i;
    WALLD = P.room ? flat(P.room.fy || 520) + 6 : 9000;
    groundDepths(P);
    var M = moodOf(P), G = P.layers.length ? groundTexture(P) : null;
    S.environment = L.envMap(); S.environmentIntensity = M.env; S.fog = new T.Fog(M.fog[0], M.fog[1], M.fog[2]);
    if (P.room) S.add(roomSet(P, G)); else S.add(skyPlane(P, M));
    P.layers.forEach(function (l) { S.add(layerMesh(P, l, G)); });
    P.water.forEach(function (w) { var q = waterMesh(P, w); S.add(q.obj); if (q.tick) ticks.push(q.tick); });
    if (G && !P.room) { var gr = grass(P, G); if (gr) { S.add(gr); ticks.push(function (t) { wind.value = t; }); } }
    if (P.bubbles) P.bubbles.forEach(function (b) { var d = P.at(b[0], b[1]); if (!d) return; var m = L.mesh(L.sphere(), '#FFF8E6', 'gloss'); m.position.copy(world(b[0], b[1], d)); m.scale.setScalar(b[2] * 1.25 * d / F); m.scale.y *= .75; S.add(m); });
    var items = place(P, P.things), lights = [], heroes = [];
    if (P.cloudFloor) cloudFloor(P, S, items);
    stageFix(P, items);
    items.forEach(function (q) {
      S.add(q.obj); if (q.tick) ticks.push(q.tick);
      q.obj.updateMatrixWorld(true);
      q.light.forEach(function (l) { var p = q.obj.localToWorld(new V3(l.x, l.y, l.z)); lights.push({ p: p, c: l.color, w: l.power || 1, r: (l.reach || 300) * q.k * Math.abs(q.S), q: q, l: l }); });
      if (q.smoke) { var st = L.set.steam([0, 0]); st.obj.position.copy(q.obj.localToWorld(new V3().fromArray(q.smoke))); st.obj.scale.setScalar(q.k * 1.1); S.add(st.obj); ticks.push(st.tick); }
      if (q.char && q.o.hero) heroes.push(q);
      if (q.how === 'ground' && q.half * q.S < 300 && q.Y <= 705 && !q.relief) shadowUnder(q, S);
      if (q.how === 'sky' || q.how === 'front') q.obj.traverse(function (n) { if (n.isMesh) n.castShadow = false; });
    });
    /* the lamps: always the same number, so the shaders are made once */
    lights.sort(function (a, b) { return b.w * b.r - a.w * a.r; });
    if (M.lamp && lights.length < 2) lights.push({ p: new V3((heroes[0] ? (heroes[0].X - 500) * .85 : 0) + 120, 420, -1180), c: '#FFCB8E', w: .5 - P.dim * .3, r: 1300, lamp: 1 });
    for (i = 0; i < 5; i++) { (function (l) { var pl = new T.PointLight(l ? l.c : '#FFFFFF', 0, 0, 1.25); if (l) { var I = Math.pow(l.w, .6) * Math.pow(l.r, 1.25) * (P.night > .4 ? .5 : .26) * (l.lamp ? M.name === 'evening' ? .8 : 1.6 : 1); pl.position.copy(l.p); pl.position.z += Math.min(240, l.r * .34); pl.intensity = I; ticks.push(function () { pl.intensity = I * (l.l && l.l.f || 1); }); } S.add(pl); })(lights[i]); }
    var hemi = new T.HemisphereLight(M.hemi[0], M.hemi[1], M.hemi[2]), key = new T.DirectionalLight(M.key[0], M.key[1]), rim = new T.DirectionalLight(M.rim[0], M.rim[1]), dir = new V3().fromArray(M.dir).normalize();
    key.position.copy(dir).multiplyScalar(3400).add(new V3(0, 120, -2250)); key.target.position.set(0, 120, -2250); key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 4.5; key.shadow.bias = -.0005; key.shadow.normalBias = 2.2; var sc = key.shadow.camera; sc.left = -1850; sc.right = 1850; sc.top = 1500; sc.bottom = -1500; sc.near = 200; sc.far = 7200;
    rim.position.set(-M.dir[0] * 1800, 1500, -5200); rim.target.position.set(0, 100, -1700);
    S.add(hemi, key, key.target, rim, rim.target);
    air(P, M, S, ticks);
    var we = weather(P, M); S.add(we.obj); ticks = ticks.concat(we.tick);
    var cam = new T.PerspectiveCamera(2 * Math.atan(370 / F) * 180 / Math.PI, 1000 / 740, 380, 14000);
    S.updateMatrixWorld(true);
    var stage = { scene: S, plan: P, items: items, lights: lights, heroes: heroes, mood: M, cam: cam, built: performance.now() - t0, t: 0 };
    stage.tick = function (t) { stage.t = t; for (var n = 0; n < ticks.length; n++) ticks[n](t); };
    /* view = the part of the picture to show {x, y, w, h} (picture units); sway {x, y, z} = how far the camera steps aside */
    stage.frame = function (w, h, view, sway) {
      view = view || { x: 0, y: 0, w: 1000, h: 700 };
      cam.position.set(0, HH, 0); cam.rotation.set(0, 0, 0);
      if (sway) { cam.position.set(sway.x || 0, HH + (sway.y || 0), sway.z || 0); cam.lookAt(0, HH, -(sway.focus || 1900)); }
      cam.setViewOffset(1000, 740, view.x, view.y + 40, view.w, view.h); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
      return (post = post || new Post()).run(S, cam, w, h, M);
    };
    stage.warm = function (w, h) { return (post = post || new Post()).warm(S, cam, w || 1000, h || 700); };
    stage.draw = function (canvas, w, h, view, sway) {
      var el = stage.frame(w, h, view, sway); if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      var x = canvas.getContext('2d'); x.drawImage(el, 0, 0, w, h); return canvas;
    };
    /* Move a character: picture position, lift off the ground, lean, size. Used by the cartoons. */
    stage.put = function (q, o) {
      if (!q.mine) { q.home = q.obj.position.clone(); q.mine = items.filter(function (n) { return n !== q && (n.host === q && (n.how === 'held' || n.how === 'with') || n.place === 'front' && !n.text && n.kind !== 'speech' && Math.abs(n.X - q.X) < 110 * q.S && n.Y > q.Y - 330 * q.S && n.Y < q.Y && n.half < 60); }).map(function (n) { return [n.obj, n.obj.position.clone()]; }); }
      var d = q.d, y = o.y == null ? q.Y : o.y, x = o.x == null ? q.X : o.x, gd = q.how === 'ground' && y <= 705 ? P.at(x, y) : null;
      if (gd != null) d = gd + (q.d - (P.at(q.X, q.Y) || q.d));
      var k = d / F, s = (o.s == null ? q.S : o.s) * k, hy = gd != null ? HH - (y - HY) * gd / F : HH - (y - HY) * k;
      if (q.how === 'on' || q.keepY) hy = q.obj.userData.y0 == null ? (q.obj.userData.y0 = q.obj.position.y) : q.obj.userData.y0;
      q.obj.position.set((x - 500) * k, hy + (o.lift || 0) * k, -d);
      q.obj.rotation.z = -(o.rot == null ? q.ang : o.rot) * Math.PI / 180; q.obj.rotation.y = (o.yaw || 0) * Math.PI / 180;
      q.obj.scale.set(((o.flip == null ? q.flipX : o.flip) ? -1 : 1) * s * (o.sx || 1), s * (o.sy || 1), s * (o.sx || 1));
      q.mine.forEach(function (m) { var fx = ((o.flip == null ? q.flipX : o.flip) ? -1 : 1) * (q.flipX ? -1 : 1), dx = m[1].x - q.home.x, dz = m[1].z - q.home.z, ya = (o.yaw || 0) * Math.PI / 180; dx *= fx; m[0].position.set(q.obj.position.x + dx * Math.cos(ya) + dz * Math.sin(ya), m[1].y + q.obj.position.y - q.home.y, q.obj.position.z + dz * Math.cos(ya) - dx * Math.sin(ya)); });
      if (q.under) { if (!q.underW) q.underW = q.under.scale.clone(); var up = Math.max(.35, 1 - (o.lift || 0) / 260); q.under.position.set(q.obj.position.x, hy + 3, q.obj.position.z); q.under.scale.copy(q.underW).multiplyScalar(up * s / (q.S * q.k)); }
    };
    /* How much of the child can be seen, 0..1 (tools/3d/hero-seen.mjs): the hero's pixels in the picture / the hero's pixels alone. */
    stage.seen = function (q) {
      var r = L.renderer(), w = 500, h = 350, t = new T.WebGLRenderTarget(w, h), pink = new T.MeshBasicMaterial({ color: '#FF00FF', fog: false }), dark = new T.MeshBasicMaterial({ color: '#000000', fog: false, side: T.DoubleSide }), was = [], bg = S.environment, px = new Uint8Array(w * h * 4), out = [], tm = r.toneMapping;
      S.traverse(function (n) { if (n.material && (n.isMesh || n.isSprite || n.isPoints)) { var mine = false; for (var p = n; p; p = p.parent) if (p === q.obj) mine = true; was.push([n, n.material, n.visible, mine]); if (n.isSprite || n.isPoints || n.material.transparent) { if (!mine || n.isSprite) n.visible = false; } n.material = mine ? pink : dark; } });
      cam.position.set(0, HH, 0); cam.rotation.set(0, 0, 0); cam.setViewOffset(1000, 740, 0, 40, 1000, 700); cam.updateProjectionMatrix(); r.toneMapping = T.NoToneMapping;
      for (var pass = 0; pass < 2; pass++) {
        if (pass) was.forEach(function (x) { if (!x[3]) x[0].visible = false; });
        r.setRenderTarget(t); r.setClearColor(0, 1); r.clear(); r.render(S, cam); r.readRenderTargetPixels(t, 0, 0, w, h, px);
        var n = 0; for (var i2 = 0; i2 < px.length; i2 += 4) if (px[i2] > 120 && px[i2 + 2] > 120) n++; out.push(n);
      }
      was.forEach(function (x) { x[0].material = x[1]; x[0].visible = x[2]; }); r.setRenderTarget(null); r.setClearColor(0, 0); r.toneMapping = tm; t.dispose();
      return out[1] ? out[0] / out[1] : 0;
    };
    stage.dispose = function () {
      items.forEach(function (q) { if (q.char && q.char.dispose) q.char.dispose(); });
      S.traverse(function (n) {
        if (n.geometry && !n.geometry.userData.keep && !n.geometry.userData.kit) n.geometry.dispose();
        if (n.isInstancedMesh) n.dispose();
        if (n.material && n.material.userData && n.material.userData.own) { if (n.material.userData.ownMap && n.material.map) n.material.map.dispose(); if (n.material.normalMap) n.material.normalMap.dispose(); n.material.dispose(); }
      });
      if (G) G.tex.dispose(); if (key.shadow.map) key.shadow.map.dispose(); S.clear();
    };
    stage.tick(0);
    return stage;
  };
  /* What one picture needs that the rules don't know. */
  function stageFix(P, items) {
    items.forEach(function (q) {
      if (q.kind === 'fireplace' && items.some(function (b) { return b.kind === 'figure' && Math.abs(b.X - q.X) < 40 && b.Y < q.Y + 12 && b.Y > q.Y - 60; })) q.light.forEach(function (l) { l.power *= .12; });   // somebody is in the chimney
    });
  }
  function shadowUnder(q, S) {  // a soft contact shadow, so nothing seems to hover
    var m = new T.Mesh(L._sq || (L._sq = (function () { var g = new T.PlaneGeometry(1, 1); g.rotateX(-Math.PI / 2); g.userData.keep = true; return g; })()), L._shm || (L._shm = new T.MeshBasicMaterial({ map: L.glowTex(), color: '#1C1238', transparent: true, opacity: .5, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8, toneMapped: false })));
    var w = Math.max(40, q.half * q.S * 2.5) * q.k, d = Math.max(34, (q.zf + q.zb) * 1.25) * q.k;
    m.scale.set(w, 1, d); m.position.copy(q.obj.position); m.position.y += 3; m.position.z += (q.zf - q.zb) * q.k * .5; m.renderOrder = 2; S.add(m); q.under = m;
  }
  function cloudFloor(P, S, items) {
    var r = L.rng(51), bits = [], feet = items.filter(function (q) { return q.how === 'ground' && q.Y <= 705; }); for (var i = 0; i < 90; i++) { var x = -150 + r() * 1300, t = P.topAt(Math.max(0, Math.min(1000, x))), y = t + Math.pow(r(), .8) * (745 - t), d = P.at(x, y); if (!d || feet.some(function (q) { return Math.abs(x - q.X) < q.half * q.S + 60 && y > q.Y - 60; })) continue; var rad = (26 + r() * 46) * d / F, p = world(x, y, d), g = new T.IcosahedronGeometry(rad, 3); g.deleteAttribute('uv'); g.scale(1.25, .5, 1); g.translate(p.x, p.y - rad * .2, p.z); bits.push(g); }
    var m = L.mesh(T.mergeGeometries(bits), '#FFFFFF', 'soft'); S.add(m);
  }
  function air(P, M, S, ticks) {  // mist between the depths and light shafts
    var mk = function (d, op, sp, h, lift) {
      var k = d / F, tx = L.mistTex().clone(); tx.repeat.set(1.4, 1); tx.needsUpdate = true;
      var m = new T.Mesh(new T.PlaneGeometry(1700 * k, h * k), new T.MeshBasicMaterial({ map: tx, color: M.mistC, transparent: true, opacity: op, depthWrite: false, fog: false })); m.material.userData.own = m.material.userData.ownMap = true;
      m.position.set(0, h * k * .5 - 60 * k + (lift || 0), -d); m.renderOrder = 3; S.add(m); ticks.push(function (t) { tx.offset.x = t * sp + d * .001; });
    };
    if (P.room) { if (P.night > .5) mk(2500, M.mist, .004, 260, 0); }
    else { mk(2450, M.mist * .55, .007, 190); mk(3900, M.mist * .6, -.005, 230, 20); mk(5900, M.mist * 1.3, .004, 330, 120); }
    if (M.ray) {
      var sun = P.things.filter(function (t) { return t.kind === 'sun' || t.kind === 'moon' || t.kind === 'moonBig'; })[0], n = P.room ? 1 : 2;
      for (var i = 0; i < n; i++) {
        var mt = new T.MeshBasicMaterial({ map: L.rayTex(), color: col(M.rayC || '#FFE7B8').multiplyScalar(.5), transparent: true, opacity: .34 * M.ray, depthWrite: false, blending: T.AdditiveBlending, fog: false, side: T.DoubleSide }); mt.userData.own = true;
        var d = P.room ? 2500 : 2300 + i * 1500, k = d / F, g = new T.PlaneGeometry(1, 1, 1, 1), p = g.attributes.position, sx, sy, w0, w1, len, lean;
        if (P.room) { var w = P.room.window; sx = w[0] + (w[2] || 170) / 2; sy = w[1] + 10; w0 = (w[2] || 170) * .8; w1 = w0 * 2.3; len = 620 - sy; lean = sx > 500 ? -260 : 260; }
        else { if (!sun) { mt.dispose(); continue; } sx = sun.a[0] + (i ? -90 : 40); sy = sun.a[1] - 40; w0 = 160; w1 = 620 + i * 160; len = 700 - sy; lean = (sx > 500 ? -1 : 1) * (200 + i * 130); }
        [[-w0 / 2, 0], [w0 / 2, 0], [-w1 / 2 + lean, len], [w1 / 2 + lean, len]].forEach(function (c, n2) { p.setXYZ(n2, (sx + c[0] - 500) * k, HH - (sy + c[1] - HY) * k, -d); });
        var me = new T.Mesh(g, mt); me.renderOrder = 4; S.add(me);
        (function (m2, o) { ticks.push(function (t) { m2.opacity = o * (.85 + .15 * Math.sin(t * .5 + o * 9)); }); })(mt, mt.opacity);
      }
    }
  }
  /* key, page, hero as in LH.sceneSvg. o.flat: the 2D function to use. */
  L.stage = function (key, page, hero) {
    var on = LH.tag3d, svg; LH.tag3d = true;
    try { svg = (LH.sceneSvg2d || LH.sceneSvg)(key, page, hero, { raw: 1 }); } finally { LH.tag3d = on; }
    return L.stageOf(svg);
  };
})();
