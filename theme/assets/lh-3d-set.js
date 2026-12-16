/* lh-3d-set.js: the 3D lab's scenery, built in code (2026-12-16): shapes from SVG paths, houses, rooms, furniture, bridges,
   sky, hearts and sparkles. The modelled things live in the Blender kits (lh-3d-world.js, lh-3d-things.js).
   Every builder gets the drawing function's own arguments and returns {obj, x, y, s?, r, h, half, light, tick, ...} in picture
   units: x right, y UP from the anchor, z toward the viewer. lh-3d-scene.js decides where it goes. */
(function () {
  'use strict';
  var LH = window.LH, L = LH.l3d, T = L.T, V3 = T.Vector3;
  var INK = LH.INK, C = LH.SC, set = L.set = {};
  var shade = LH.shade;
  function G() { return new T.Group(); }
  function rng(seed) { var s = Math.max(1, Math.round(Math.abs(seed)) % 2147483646 + 1); return function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }
  L.rng = rng;

  /* ------------------------------------------------------------------ shapes */
  var svgP = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  /* An SVG path -> [{pts: [[x, y], ...], closed}], one per subpath. */
  L.outline = function (d, step) {
    var out = [];
    String(d).split(/(?=M)/).forEach(function (sub) {
      if (!sub.trim()) return;
      svgP.setAttribute('d', sub);
      var len = 0, pts = [], closed = /z\s*$/i.test(sub);
      try { len = svgP.getTotalLength(); } catch (e) { return; }
      if (!len) return;
      var n = Math.max(6, Math.min(220, Math.round(len / (step || 5))));
      for (var i = 0; i <= n; i++) { var p = svgP.getPointAtLength(len * i / n); pts.push([p.x, p.y]); }
      if (closed || Math.hypot(pts[0][0] - pts[n][0], pts[0][1] - pts[n][1]) < .5) { pts.pop(); closed = true; }
      out.push({ pts: pts, closed: closed, len: len });
    });
    return out;
  };
  function smooth(geo) {
    geo.deleteAttribute('uv'); geo.deleteAttribute('normal');
    geo = T.mergeVertices(geo, .01); geo.computeVertexNormals();
    return geo;
  }
  /* A puffed-up flat shape: pts in picture units (y down), centred on z 0. */
  L.puff = function (pts, thick, round) {
    var sh = new T.Shape(pts.map(function (p) { return new T.Vector2(p[0], -p[1]); }));
    var b = Math.max(.5, Math.min(round == null ? thick * .45 : round, thick * .49));
    var g = new T.ExtrudeGeometry(sh, { depth: thick - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelOffset: -b, bevelSegments: 3, curveSegments: 6, steps: 1 });
    g.translate(0, 0, -(thick - 2 * b) / 2);
    return smooth(g);
  };
  L.tube3 = function (v, r, closed) {
    var cv = new T.CatmullRomCurve3(v, !!closed, 'centripetal');
    var g = new T.TubeGeometry(cv, Math.max(4, Math.min(160, v.length * 2)), r, r < 4 ? 6 : 10, !!closed);
    g.deleteAttribute('uv');
    if (closed) return g;
    var bits = [T.mergeVertices(g, .001)];
    [v[0], v[v.length - 1]].forEach(function (p) { var s = new T.SphereGeometry(r, 10, 7); s.deleteAttribute('uv'); s.translate(p.x, p.y, p.z); bits.push(T.mergeVertices(s, .001)); });
    return T.mergeGeometries(bits);
  };
  function thin(pts, max) { var st = Math.max(1, Math.ceil(pts.length / max)), o = []; for (var i = 0; i < pts.length; i += st) o.push(pts[i]); if (o[o.length - 1] !== pts[pts.length - 1]) o.push(pts[pts.length - 1]); return o; }
  var rb = {};
  function box(w, h, d, r) {
    r = Math.min(r == null ? 6 : r, w * .49, h * .49, d * .49);
    var k = [w, h, d, r].map(function (n) { return n.toFixed(1); }).join();
    if (!rb[k]) { rb[k] = new T.RoundedBoxGeometry(w, h, d, 3, r); rb[k].userData.keep = true; }
    return rb[k];
  }
  /* add a rounded box: centre x, bottom y, centre z */
  function bx(g, w, h, d, x, y, z, c, f, r) { var m = L.mesh(box(w, h, d, r), c, f); m.position.set(x, y + h / 2, z || 0); g.add(m); return m; }
  L.sphere = function () { if (!L._sph) { L._sph = new T.SphereGeometry(1, 28, 20); L._sph.userData.keep = true; } return L._sph; };
  function ball(g, r, x, y, z, c, f, sy, sz) { var m = L.mesh(L.sphere(), c, f); m.scale.set(r, r * (sy || 1), r * (sz || 1)); m.position.set(x, y, z || 0); g.add(m); return m; }
  function cyl(g, r0, r1, h, x, y, z, c, f) { var m = L.mesh(new T.CylinderGeometry(r1, r0, h, 20), c, f); m.position.set(x, y + h / 2, z || 0); g.add(m); return m; }
  function tube(g, pts, r, c, f) { var m = L.mesh(L.tube3(pts.map(function (p) { return new V3(p[0], p[1], p[2] || 0); }), r), c, f); g.add(m); return m; }
  L.kitbits = { G: G, bx: bx, ball: ball, cyl: cyl, tube: tube, box: box };
  var fades = {};
  L.faded = function (color, op, add) {
    var k = color + op + (add ? '+' : '');
    return fades[k] || (fades[k] = new T.MeshBasicMaterial({ color: new T.Color(color), transparent: true, opacity: op, depthWrite: false, side: T.DoubleSide, blending: add ? T.AdditiveBlending : T.NormalBlending }));
  };

  /* ------------------------------------------------------------------ soft textures */
  var tex = {};
  function canvasTex(w, h, draw, data) {
    var c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
    var t = new T.CanvasTexture(c); if (!data) t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8;
    return t;
  }
  L.canvasTex = canvasTex;
  L.glowTex = function () {
    return tex.glow || (tex.glow = canvasTex(128, 128, function (x) {
      var g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
      g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(.18, 'rgba(255,255,255,.62)'); g.addColorStop(.45, 'rgba(255,255,255,.2)'); g.addColorStop(.75, 'rgba(255,255,255,.05)'); g.addColorStop(1, 'rgba(255,255,255,0)');
      x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    }));
  };
  /* drifting mist: soft blobs that repeat sideways, fading at the top and the bottom */
  L.mistTex = function () {
    if (tex.mist) return tex.mist;
    var t = tex.mist = canvasTex(1024, 256, function (x, w, h) {
      var r = rng(77);
      for (var i = 0; i < 90; i++) {
        var px = r() * w, py = h * (.62 + (r() - .5) * .5), rad = 40 + r() * 110, a = .05 + r() * .08;
        [px - w, px, px + w].forEach(function (q) { var g = x.createRadialGradient(q, py, 0, q, py, rad); g.addColorStop(0, 'rgba(255,255,255,' + a + ')'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(q - rad, py - rad, rad * 2, rad * 2); });
      }
      x.globalCompositeOperation = 'destination-in';
      var v = x.createLinearGradient(0, 0, 0, h); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(.45, 'rgba(0,0,0,1)'); v.addColorStop(.72, 'rgba(0,0,0,1)'); v.addColorStop(1, 'rgba(0,0,0,0)');
      x.fillStyle = v; x.fillRect(0, 0, w, h);
    });
    t.wrapS = T.RepeatWrapping;
    return t;
  };
  L.rayTex = function () {
    return tex.ray || (tex.ray = canvasTex(128, 256, function (x, w, h) {
      var im = x.createImageData(w, h), r = rng(5), bands = [];
      for (var b = 0; b < 5; b++) bands.push([r(), .05 + r() * .12, .4 + r() * .6]);
      for (var j = 0; j < h; j++) for (var i = 0; i < w; i++) {
        var u = i / (w - 1), v = j / (h - 1), a = 0, e = Math.sin(Math.PI * u);
        bands.forEach(function (q) { a += q[2] * Math.exp(-Math.pow((u - q[0]) / q[1], 2)); });
        a = Math.min(1, .35 + a * .6) * Math.pow(e, 1.4) * Math.pow(1 - v, 1.1) * Math.min(1, v * 8);
        var o = (j * w + i) * 4; im.data[o] = im.data[o + 1] = im.data[o + 2] = 255; im.data[o + 3] = a * 255;
      }
      x.putImageData(im, 0, 0);
    }));
  };
  L.ripples = function () {
    if (tex.rip) return tex.rip;
    var t = tex.rip = canvasTex(256, 256, function (x, w, h) {
      var im = x.createImageData(w, h), ws = [[1, 2, .3, 1], [3, -1, 1.7, .6], [-2, 4, 2.4, .5], [5, 3, .9, .3], [2, 7, 4, .25]];
      for (var j = 0; j < h; j++) for (var i = 0; i < w; i++) {
        var dx = 0, dy = 0;
        ws.forEach(function (q) { var c = Math.cos((q[0] * i / w + q[1] * j / h) * 6.2832 + q[2]) * q[3]; dx += c * q[0]; dy += c * q[1]; });
        var n = new V3(-dx * .06, -dy * .06, 1).normalize(), o = (j * w + i) * 4;
        im.data[o] = (n.x * .5 + .5) * 255; im.data[o + 1] = (n.y * .5 + .5) * 255; im.data[o + 2] = (n.z * .5 + .5) * 255; im.data[o + 3] = 255;
      }
      x.putImageData(im, 0, 0);
    }, true);
    t.wrapS = t.wrapT = T.RepeatWrapping;
    return t;
  };
  L.glow = function (color, size, power) {
    var m = new T.Sprite(new T.SpriteMaterial({ map: L.glowTex(), color: new T.Color(color).multiplyScalar(power || 1), transparent: true, depthWrite: false, blending: T.AdditiveBlending, fog: false }));
    m.material.userData.own = true; m.scale.set(size, size, 1); m.raycast = function () {}; m.userData.fx = 1;
    return m;
  };

  /* ------------------------------------------------------------------ raw shapes -> relief (the fallback for anything not modelled) */
  function mul(m, x, y) { return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]; }
  function num(el, a) { return parseFloat(el.getAttribute(a)) || 0; }
  L.matMul = function (a, b) { return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3], a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]; };
  L.matOf = function (str) {
    var m = [1, 0, 0, 1, 0, 0], re = /(translate|scale|rotate|matrix)\(([^)]*)\)/g, q;
    while ((q = re.exec(str))) {
      var v = q[2].split(/[ ,]+/).filter(Boolean).map(Number), n;
      if (q[1] === 'translate') n = [1, 0, 0, 1, v[0], v[1] || 0];
      else if (q[1] === 'scale') n = [v[0], 0, 0, v.length > 1 ? v[1] : v[0], 0, 0];
      else if (q[1] === 'matrix') n = v;
      else { var a = v[0] * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); n = [c, s, -s, c, 0, 0]; if (v.length > 2) n = L.matMul(L.matMul([1, 0, 0, 1, v[1], v[2]], n), [1, 0, 0, 1, -v[1], -v[2]]); }
      m = L.matMul(m, n);
    }
    return m;
  };
  /* One SVG element (with the transform m) as points: {fill, stroke, sw, op, subs: [{pts, closed}], box: [x0, y0, x1, y1]} */
  L.rawShape = function (el, m, op) {
    var tag = el.tagName.toLowerCase(), subs, d;
    var t = el.getAttribute('transform'); if (t) m = L.matMul(m, L.matOf(t));
    if (tag === 'path') d = el.getAttribute('d');
    else if (tag === 'rect') {
      var x = num(el, 'x'), y = num(el, 'y'), w = num(el, 'width'), h = num(el, 'height'), r = Math.min(num(el, 'rx'), w / 2, h / 2);
      d = r ? 'M' + (x + r) + ' ' + y + ' L' + (x + w - r) + ' ' + y + ' A' + r + ' ' + r + ' 0 0 1 ' + (x + w) + ' ' + (y + r) + ' L' + (x + w) + ' ' + (y + h - r) + ' A' + r + ' ' + r + ' 0 0 1 ' + (x + w - r) + ' ' + (y + h) + ' L' + (x + r) + ' ' + (y + h) + ' A' + r + ' ' + r + ' 0 0 1 ' + x + ' ' + (y + h - r) + ' L' + x + ' ' + (y + r) + ' A' + r + ' ' + r + ' 0 0 1 ' + (x + r) + ' ' + y + 'Z'
        : 'M' + x + ' ' + y + ' h' + w + ' v' + h + ' h' + (-w) + 'Z';
    } else if (tag === 'circle' || tag === 'ellipse') {
      var cx = num(el, 'cx'), cy = num(el, 'cy'), rx = num(el, 'r') || num(el, 'rx'), ry = num(el, 'r') || num(el, 'ry');
      if (!(rx > 0) || !(ry > 0)) return null;
      d = 'M' + (cx - rx) + ' ' + cy + ' A' + rx + ' ' + ry + ' 0 1 1 ' + (cx + rx) + ' ' + cy + ' A' + rx + ' ' + ry + ' 0 1 1 ' + (cx - rx) + ' ' + cy + 'Z';
    } else return null;
    subs = L.outline(d);
    var b = [1e9, 1e9, -1e9, -1e9];
    subs.forEach(function (s) { s.pts = s.pts.map(function (p) { p = mul(m, p[0], p[1]); b[0] = Math.min(b[0], p[0]); b[1] = Math.min(b[1], p[1]); b[2] = Math.max(b[2], p[0]); b[3] = Math.max(b[3], p[1]); return p; }); });
    if (!subs.length) return null;
    var fill = el.getAttribute('fill') || INK, stroke = el.getAttribute('stroke'), o = el.getAttribute('opacity'), rgba = /^rgba\((\d+),(\d+),(\d+),([\d.]+)\)/.exec(fill.replace(/\s/g, ''));
    op = (op == null ? 1 : op) * (o == null ? 1 : +o);
    if (rgba) { fill = '#' + [1, 2, 3].map(function (i) { return ('0' + (+rgba[i]).toString(16)).slice(-2); }).join(''); op *= +rgba[4]; }
    return { tag: tag, d: d, m: m, fill: fill === 'none' ? null : fill, stroke: stroke && stroke !== 'none' ? stroke : null, sw: num(el, 'stroke-width') * Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2])), dash: el.getAttribute('stroke-dasharray'), op: op, subs: subs, box: b };
  };
  /* Several raw shapes -> one standing relief, anchored bottom-centre. o.thick scales the thickness. */
  L.relief = function (shapes, o) {
    o = o || {};
    var g = G(), B = [1e9, 1e9, -1e9, -1e9], fronts = [];
    shapes.forEach(function (s) { B[0] = Math.min(B[0], s.box[0]); B[1] = Math.min(B[1], s.box[1]); B[2] = Math.max(B[2], s.box[2]); B[3] = Math.max(B[3], s.box[3]); });
    var ax = (B[0] + B[2]) / 2, ay = B[3], maxz = 0;
    shapes.forEach(function (s) {
      var w = s.box[2] - s.box[0], h = s.box[3] - s.box[1], z = 0, hit = false;
      fronts.forEach(function (f) { if (s.box[0] < f[2] - 1 && s.box[2] > f[0] + 1 && s.box[1] < f[3] - 1 && s.box[3] > f[1] + 1) { z = Math.max(z, f[4]); hit = true; } });
      var flat = s.op < .97, color = s.fill;
      function addMesh(geo, col, flag, zz) {
        var me = new T.Mesh(geo, flat ? L.faded(col, s.op) : L.material(col, flag)); me.castShadow = !flat; me.receiveShadow = !flat; me.position.set(-ax, ay, zz); g.add(me);
      }
      if (color) {
        var t = flat ? 3 : Math.max(5, Math.min(46, Math.min(w, h) * .3)) * (o.thick || 1), zz = hit ? z + t * .18 : 0;
        s.subs.forEach(function (q) {
          if (q.pts.length < 3) return;
          if ((s.tag === 'circle' || s.tag === 'ellipse') && !flat && Math.abs(s.m[1]) < .01) {
            var m = L.mesh(L.sphere(), color, o.flag || ''); m.scale.set(w / 2, h / 2, Math.min(w, h) * .4); m.position.set((s.box[0] + s.box[2]) / 2 - ax, ay - (s.box[1] + s.box[3]) / 2, zz); g.add(m);
          } else addMesh(L.puff(q.pts, t), color, o.flag || '', zz);
        });
        fronts.push(s.box.concat([zz + t / 2])); maxz = Math.max(maxz, zz + t / 2);
      } else if (s.stroke && s.sw) {
        var r = Math.max(1.2, s.sw / 2), zr = hit ? z + r * .3 : 0, ds = s.dash ? s.dash.split(/[ ,]+/).map(Number) : null;
        s.subs.forEach(function (q) {
          var pts = q.pts, runs = [];
          if (ds) {
            var seg = q.len / pts.length, on = Math.max(1, Math.round(ds[0] / seg)), off = Math.max(1, Math.round((ds[1] || ds[0]) / seg));
            for (var i = 0; i < pts.length; i += on + off) runs.push(pts.slice(i, i + on + 1));
          } else runs.push(q.closed ? pts.concat([pts[0]]) : pts);
          runs.forEach(function (run) {
            run = thin(run, 40);
            if (run.length < 2) { var m = L.mesh(L.sphere(), s.stroke, ''); m.scale.setScalar(r); m.position.set(run[0][0] - ax, ay - run[0][1], zr); g.add(m); return; }
            addMesh(L.tube3(run.map(function (p) { return new V3(p[0], -p[1], 0); }), r), s.stroke, '', zr);
          });
        });
        fronts.push(s.box.concat([zr + r])); maxz = Math.max(maxz, zr + r);
      }
    });
    return { obj: g, x: ax, y: ay, r: Math.max(6, maxz), h: B[3] - B[1], half: (B[2] - B[0]) / 2, box: B, relief: 1 };
  };

  /* ------------------------------------------------------------------ buildings */
  function put(g, geo, c, f, x, y, z) { var m = L.mesh(geo, c, f); m.position.set(x || 0, y || 0, z || 0); g.add(m); return m; }
  function pane(g, w, h, x, y, z, lit) {
    bx(g, w + 12, h + 12, 12, x, y - 6, z, '#FFFFFF', '', 5);
    var p = L.mesh(box(w, h, 8, 3), lit ? '#FFD76A' : '#BDE5FF', lit ? 'glow' : 'gloss'); p.position.set(x, y + h / 2, z + 5); g.add(p);
    bx(g, 4, h, 6, x, y, z + 8, '#FFFFFF', '', 2); bx(g, w, 4, 6, x, y + h / 2 - 2, z + 8, '#FFFFFF', '', 2);
  }
  function arch(w, h) { var r = w / 2; return L.outline('M' + (-r) + ' 0 L' + (-r) + ' ' + (r - h) + ' A' + r + ' ' + r + ' 0 0 1 ' + r + ' ' + (r - h) + ' L' + r + ' 0Z', 4)[0].pts; }
  function gable(half, hh) { var q = [[-half, 0], [0, -hh], [half, 0]], z = []; for (var i = 0; i < 3; i++) for (var k = 0; k < 14; k++) z.push([q[i][0] + (q[(i + 1) % 3][0] - q[i][0]) * k / 14, q[i][1] + (q[(i + 1) % 3][1] - q[i][1]) * k / 14]); return z; }
  set.house = function (a) {
    var x = a[0], y = a[1], w = a[2], h = a[3], o = a[4] || {}, g = G(), D = w * .8, wall = o.wall || '#FFD9A8', roof = o.roof || C.red, i;
    bx(g, w, h, D, 0, 0, -D / 2, wall, '', 5);
    bx(g, w + 10, 14, D + 10, 0, 0, -D / 2, shade(wall, -.22), '', 5);
    var rh = h * .62;
    put(g, L.puff(gable(w / 2 + 18, rh), D + 34, 9), roof, '', 0, h - 4, -D / 2 + 4);
    for (i = 1; i < 4; i++) { var t = i / 4, ww = (w + 24) * (1 - t) - 26; if (ww > 12) bx(g, ww, 5, 6, 0, h - 4 + rh * t, 21, shade(roof, -.14), '', 2); }
    if (w > 130) { var at = L.mesh(new T.CylinderGeometry(w * .075, w * .075, 8, 24), o.lit ? '#FFD76A' : '#BDE5FF', o.lit ? 'glow' : 'gloss'); at.rotation.x = Math.PI / 2; at.position.set(0, h + rh * .3, 22); g.add(at); put(g, new T.TorusGeometry(w * .08, 4, 8, 28), '#FFFFFF', '', 0, h + rh * .3, 24); }
    if (o.chimney !== false) { bx(g, w * .14, h * .5, w * .14, w * .23, h + h * .06, -D * .3, '#B5654A', '', 4); bx(g, w * .18, 12, w * .18, w * .23, h + h * .54, -D * .3, '#9C5240', '', 4); }
    var dw = Math.min(64, w * .26), dh = Math.min(h * .62, 110), dc = o.doorC || C.red;
    if (o.door !== false) {
      put(g, L.puff(arch(dw + 14, dh + 8), 10), '#FFFFFF', '', 0, 0, 1);
      if (o.open) { put(g, L.puff(arch(dw, dh), 8), '#6B4630', '', 0, 0, 4); var leaf = put(g, L.puff(arch(dw, dh), 9), dc, '', 0, 0, 0); leaf.position.set(dw / 2 + dw * .32, 0, dw * .4); leaf.rotation.y = -1.05; }
      else { put(g, L.puff(arch(dw, dh), 12), dc, '', 0, 0, 5); ball(g, 4.5, dw / 4, dh * .45, 13, C.sun, 'metal'); }
      bx(g, dw + 34, 9, 34, 0, 0, 14, '#CFC6DC', '', 4);
    }
    var pw = Math.min(54, w * .2);
    [w * .2].concat(w > 180 ? [w * .8] : []).forEach(function (px) {
      pane(g, pw, pw, px - w / 2, h * .72 - pw, 0, o.lit); bx(g, pw + 18, 10, 16, px - w / 2, h * .72 - pw - 16, 8, '#A86B3A', '', 4);
      for (var f = -1; f < 2; f++) ball(g, 6, px - w / 2 + f * pw * .36, h * .72 - pw - 2, 12, [C.pink, C.sun, '#FFFFFF'][f + 1], 'soft');
    });
    var li = o.lit ? [{ x: 0, y: h * .55, z: 60, color: '#FFB658', power: .4, reach: w * 2.2 }] : o.open ? [{ x: 0, y: 50, z: 40, color: '#FFC978', power: .6, reach: 220 }] : [];
    return { obj: g, x: x + w / 2, y: y, r: 22, back: D, h: h + rh, half: w / 2, light: li, smoke: o.lit && o.chimney !== false ? [w * .23, h * 1.65, -D * .3] : null };
  };
  set.fence = function (a) {
    var y = a[0], x0 = a[1], x1 = a[2], c = a[3] || '#FFFFFF', g = G(), mid = (x0 + x1) / 2, p = L.puff([[0, 0], [0, -35], [0, -70], [5, -78], [11, -84], [17, -78], [22, -70], [22, -35], [22, 0]], 12, 4), n = 0, list = [];
    bx(g, x1 - x0, 12, 8, 0, 40, -8, shade(c, -.06), '', 4); bx(g, x1 - x0, 12, 8, 0, 16, -8, shade(c, -.06), '', 4);
    for (var x = x0 + 6; x < x1 - 10; x += 46) list.push(x - mid);
    var im = new T.InstancedMesh(p, L.material(c, ''), list.length), m = new T.Matrix4();
    list.forEach(function (q) { m.makeRotationZ(((n * 7) % 5 - 2) * .008); m.setPosition(q, 0, 0); im.setMatrixAt(n++, m); });
    im.castShadow = im.receiveShadow = true; g.add(im);
    return { obj: g, x: mid, y: y, r: 10, h: 84, half: (x1 - x0) / 2 };
  };
  set.bridge = function (a) {
    var x0 = a[0], x1 = a[1], y = a[2], w = x1 - x0, g = G(), D = 150, dy = function (t) { return 200 * t * (1 - t); }, i, t;
    for (i = 0; i < 14; i++) { t = (i + .5) / 14; var b = bx(g, w / 14 - 3, 18, D, (t - .5) * w, dy(t) - 20, 0, i % 2 ? C.wood : shade(C.wood, .08), '', 5); b.rotation.z = Math.atan(200 * (1 - 2 * t) / w); }
    [-1, 1].forEach(function (s) {
      var rail = [], beam = [], low = s > 0 ? 22 : 0;
      for (i = 0; i <= 14; i++) { t = i / 14; rail.push([(t - .5) * w, dy(t) + 58 - low, s * D * .46]); beam.push([(t - .5) * w, dy(t) - 26, s * D * .42]); }
      tube(g, rail, 7, C.wood, ''); tube(g, beam, 10, C.wood2, '');
      for (i = 0; i <= 6; i++) { t = .03 + i / 6 * .94; cyl(g, 7, 6, 62 - low, (t - .5) * w, dy(t) - 4, s * D * .46, C.wood2, ''); }
      [-.39, 0, .36].forEach(function (u) { cyl(g, 16, 13, 260, u * w, dy(u + .5) - 280, s * D * .36, C.wood2, ''); });
    });
    return { obj: g, x: (x0 + x1) / 2, y: y, foot: 178, r: D / 2, h: 0, half: w / 2, top: function (px) { var q = Math.max(0, Math.min(1, (px - x0) / w)); return y - dy(q); } };
  };

  /* ------------------------------------------------------------------ furniture */
  set.table = function (a) {
    var w = a[2], c = a[3] || C.wood, g = G(), D = Math.min(170, Math.max(110, w * .3)), dk = shade(c, -.15);
    bx(g, w, 24, D, 0, 94, 0, c, '', 9); bx(g, w - 34, 12, D - 24, 0, 84, 0, dk, '', 4);
    [[-1, 1], [1, 1], [-1, -1], [1, -1]].forEach(function (q) { cyl(g, 8, 11, 92, q[0] * (w / 2 - 26), 0, q[1] * (D / 2 - 18), dk, ''); });
    return { obj: g, x: a[0], y: a[1], r: D / 2, h: 118, half: w / 2, stand: 1 };
  };
  set.workbench = function (a) {
    var w = a[2], g = G(), D = 130;
    bx(g, w, 30, D, 0, 102, 0, C.wood, '', 8); bx(g, w - 60, 14, D - 40, 0, 46, 0, C.wood2, '', 5);
    [[-1, 1], [1, 1], [-1, -1], [1, -1]].forEach(function (q) { bx(g, 22, 104, 22, q[0] * (w / 2 - 26), 0, q[1] * (D / 2 - 20), C.wood2, '', 5); });
    return { obj: g, x: a[0], y: a[1], r: D / 2, h: 132, half: w / 2, stand: 1 };
  };
  var BEDD = 190;
  /* A patchwork quilt: a padded cloth over the bed (up = how high the sleeper's hump is), hanging down in front. */
  function quilt(g, w, h, c, up) {
    var x0 = -w / 2 + (up ? 122 : 68), x1 = w / 2 + 6, n = Math.max(3, Math.round((x1 - x0) / 48)), cw = (x1 - x0) / n, rows = 6, Z = BEDD / 2, hump = up || 10, lt = shade(c, .16), bits = [[], []], i, j;
    var line = new T.CatmullRomCurve3([[h * .34, Z + 17], [h * .7, Z + 19], [h + 6, Z + 15], [h + 24 + hump * .35, Z - 14], [h + 26 + hump, Z * .42], [h + 26 + hump * 1.05, 0], [h + 24 + hump * .8, -Z * .5], [h + 14, -Z + 4]].map(function (p) { return new V3(0, p[0], p[1]); }), false, 'centripetal');
    for (i = 0; i < n; i++) for (j = 0; j < rows; j++) {
      var q = new T.PlaneGeometry(1, 1, 9, 9), p = q.attributes.position;
      for (var k = 0; k < p.count; k++) {
        var u = p.getX(k) + .5, v = p.getY(k) + .5, tt = (j + v) / rows, at = line.getPointAt(tt), tg = line.getTangentAt(tt), pad = 7.5 * Math.pow(Math.sin(Math.PI * u) * Math.sin(Math.PI * v), .45), X = (i + u) / n, soft = up ? 1 - .5 * Math.pow(X, 3) : 1;
        p.setXYZ(k, x0 + X * (x1 - x0), (at.y > h + 10 ? h + 10 + (at.y - h - 10) * soft : at.y) + tg.z * -pad, at.z + tg.y * pad);
      }
      q.deleteAttribute('uv'); q.deleteAttribute('normal'); bits[(i + j) % 2].push(q);
    }
    bits.forEach(function (b, m) { var geo = T.mergeGeometries(b); geo.computeVertexNormals(); g.add(L.mesh(geo, m ? lt : c, 'soft_two')); });
    [x0, x1].forEach(function (x) { var v = []; for (i = 0; i <= 14; i++) { var a = line.getPointAt(i / 14); v.push([x, (a.y > h + 10 && x === x1 && up ? h + 10 + (a.y - h - 10) * .5 : a.y), a.z]); } tube(g, v, 5, shade(c, .42), 'soft'); });
    tube(g, [[x0, h * .34, Z + 17], [x1, h * .34, Z + 17]], 5.5, shade(c, .42), 'soft');
  }
  set.bed = function (a) {
    var w = a[2], h = a[3], c = a[4], o = a[6] || {}, g = G();
    bx(g, 26, h + 78, BEDD + 14, -w / 2 - 4, 0, 0, c, '', 12); bx(g, 26, h + 26, BEDD + 14, w / 2 + 4, 0, 0, c, '', 12);
    ball(g, 12, -w / 2 - 4, h + 84, BEDD / 2 - 4, shade(c, .12), ''); ball(g, 12, w / 2 + 4, h + 32, BEDD / 2 - 4, shade(c, .12), '');
    bx(g, w, h * .42, BEDD, 0, h * .14, 0, shade(c, -.12), '', 8); bx(g, w - 8, h * .52, BEDD - 6, 0, h * .48, 0, '#FFFDF6', 'soft', 16);
    bx(g, 92, 34, BEDD * .66, -w / 2 + 56, h - 6, 0, '#FFFFFF', 'soft', 17);
    if (!o.noQuilt) quilt(g, w, h, a[5]);
    return { obj: g, x: a[0], y: a[1], r: BEDD / 2, h: h, half: w / 2, stand: 1, bed: 1 };
  };
  set.quiltOf = function (a) { var g = G(); quilt(g, a[2], a[3], a[4], 46); return { obj: g, x: a[0], y: a[1], r: BEDD / 2, h: a[3] + 60, half: a[2] / 2, onbed: 1 }; };
  set.mattresses = function (a) {
    var w = a[2], n = a[3], h = a[4], cs = [C.red, C.sun, '#3DBE8B', C.sky3, C.plum, C.pink, '#FF9A3C', '#2FA39B'], g = G(), D = Math.min(210, w * .7);
    for (var i = 0; i < n; i++) {
      var off = ((i * 7) % 5 - 2) * 6, m = bx(g, w, h + 2, D, off, i * h - 1, 0, cs[i % cs.length], 'soft', h / 2.2); m.rotation.y = ((i * 5) % 7 - 3) * .012;
      if (i % 2) for (var q = 0; q < 7; q++) ball(g, 3.2, off + (q - 3) * w * .13, i * h + h / 2, D / 2 + 1, '#FFFFFF', '');
    }
    return { obj: g, x: a[0], y: a[1], r: D / 2, h: n * h, half: w / 2, stand: 1 };
  };
  set.shelf = function (a) {
    var g = G(), w = a[2], n = a[3];
    for (var r = 0; r < n; r++) { bx(g, w, 14, 64, 0, -r * 90 - 14, 30, C.wood, '', 5); bx(g, 12, 26, 40, -w * .36, -r * 90 - 38, 20, C.wood2, '', 5); bx(g, 12, 26, 40, w * .36, -r * 90 - 38, 20, C.wood2, '', 5); }
    return { obj: g, x: a[0] + w / 2, y: a[1], r: 62, h: 0, half: w / 2, place: 'wall', inner: 34 };
  };
  set.ladder = function (a) {
    var h = a[2], lean = a[3], g = G();
    [-25, 25].forEach(function (q) { tube(g, [[q, 0, 20], [q + lean / 2, h / 2, 0], [q + lean, h, -20]], 8, C.wood2, ''); });
    for (var i = 1; i < h / 44; i++) { var t = i * 44 / h; tube(g, [[-25 + lean * t, h * t, 20 - 40 * t], [25 + lean * t, h * t, 20 - 40 * t]], 5.5, C.wood, ''); }
    return { obj: g, x: a[0] + 25, y: a[1], r: 26, h: 0, half: 40 + Math.abs(lean) / 2 };
  };
  set.net = function (a) {
    var w = a[2] || 200, h = a[3] || 150, g = G(), n = 11, R = w / 2, D = R * .62, rope = '#D8B57A', i, j;
    function at(u, t) { var q = t * Math.PI / 2, c = Math.pow(Math.cos(q), .72); return [Math.cos(u) * R * c, Math.sin(q) * h, Math.sin(u) * D * c]; }
    var bits = [];
    for (j = 0; j < 2; j++) for (i = 0; i < n * 2; i++) { var v = []; for (var k = 0; k <= 12; k++) { var t = k / 12 * .97, p = at(i / (n * 2) * 6.2832 + (j ? 1 : -1) * t * 1.25, t); v.push(new V3(p[0], p[1], p[2])); } bits.push(L.tube3(v, 2.3)); }
    var rim = []; for (i = 0; i < 28; i++) { var e = at(i / 28 * 6.2832, .015); rim.push(new V3(e[0], e[1], e[2])); } bits.push(L.tube3(rim, 4.5, true));
    g.add(L.mesh(T.mergeGeometries(bits.map(function (b) { return b.index ? b.toNonIndexed() : b; })), rope, 'soft')); ball(g, 7, 0, h * .99, 0, rope, 'soft');
    return { obj: g, x: a[0], y: a[1], r: D, h: h, half: R, over: true };
  };
  function cloth(w, h, c, folds, amp, flare) {
    var geo = new T.PlaneGeometry(w, h, 48, 12), p = geo.attributes.position;
    for (var i = 0; i < p.count; i++) { var u = p.getX(i) / w, v = p.getY(i) / h + .5; p.setZ(i, Math.sin(u * folds * 6.283) * amp * (1.15 - v * .5) + Math.sin(u * 9 + v * 4) * amp * .25); p.setX(i, p.getX(i) * (1 + (flare || 0) * Math.pow(Math.abs(v - .45), 1.6))); }
    geo.translate(0, h / 2, 0); geo.computeVertexNormals();
    return L.mesh(geo, c, 'soft_two');
  }
  set.curtain = function (a, it) {
    var w = a[2], h = a[3], c = a[4] || '#8A6BD8', g = G(), see = it && it.node && /opacity="\.55"/.test(it.node.innerHTML);
    var m = cloth(w, h + 4, c, 5, 13, .22); if (see) { m.material = L.faded(c, .5); m.castShadow = false; } g.add(m);
    tube(g, [[-w / 2 - 14, h + 12, 0], [w / 2 + 14, h + 12, 0]], 8, C.wood2, ''); ball(g, 12, -w / 2 - 16, h + 12, 0, C.sun, 'metal'); ball(g, 12, w / 2 + 16, h + 12, 0, C.sun, 'metal');
    return { obj: g, x: a[0] + w / 2, y: a[1], r: 18, h: h, half: w / 2 };
  };
  /* A window on a wall: local origin = the window's top-left, z 0 = the wall. */
  L.windowOn = function (ww, wh, o) {
    var g = G(), n = !!o.night, sky = canvasTex(256, 256, function (x) {
      var q = x.createLinearGradient(0, 0, 0, 256), r = rng(ww * 3 + wh), i;
      if (n) { q.addColorStop(0, '#1D1B52'); q.addColorStop(1, '#4C4596'); } else { q.addColorStop(0, '#9AD4FF'); q.addColorStop(.75, '#E9F8FF'); q.addColorStop(1, '#FFF6DC'); }
      x.fillStyle = q; x.fillRect(0, 0, 256, 256);
      if (n) for (i = 0; i < 46; i++) { x.fillStyle = 'rgba(255,236,178,' + (.3 + r() * .7) + ')'; x.beginPath(); x.arc(r() * 256, r() * 210, .6 + r() * 1.9, 0, 7); x.fill(); }
      x.fillStyle = n ? '#2A2A5E' : '#A9DDA0'; x.beginPath(); x.moveTo(0, 256); x.lineTo(0, 218); x.quadraticCurveTo(70, 176, 140, 214); x.quadraticCurveTo(200, 236, 256, 196); x.lineTo(256, 256); x.fill();
      if (o.frost) { x.strokeStyle = 'rgba(255,255,255,.65)'; for (i = 0; i < 60; i++) { x.beginPath(); var fx = r() < .5 ? r() * 60 : 256 - r() * 60, fy = r() * 256; x.moveTo(fx, fy); x.lineTo(fx + (r() - .5) * 60, fy + (r() - .5) * 60); x.stroke(); } }
    });
    var glass = new T.Mesh(new T.PlaneGeometry(ww, wh), new T.MeshBasicMaterial({ map: sky, color: n ? new T.Color(1, 1, 1) : new T.Color(1.25, 1.25, 1.25), fog: false })); glass.material.userData.own = true; glass.material.userData.ownMap = true; glass.position.set(ww / 2, -wh / 2, 2); g.add(glass);
    if (n && o.moon !== false) { var mo = L.mesh(L.sphere(), '#FFE9A8', 'glow'); mo.scale.set(20, 20, 6); mo.position.set(ww * .68, -wh * .34, 5); g.add(mo); }
    if (!n) [[.2, .4, 15], [.3, .36, 20], [.42, .41, 14]].forEach(function (c) { var m = new T.Mesh(L.sphere(), L.faded('#FFFFFF', .9)); m.scale.set(c[2], c[2] * .8, 4); m.position.set(ww * c[0], -wh * c[1], 5); g.add(m); });
    var F = o.frame || '#FFF8EC';
    bx(g, ww + 26, 14, 26, ww / 2, -1, 8, F, '', 5); bx(g, ww + 40, 16, 52, ww / 2, -wh - 14, 18, F, '', 6); bx(g, 14, wh + 10, 24, -6, -wh - 4, 8, F, '', 5); bx(g, 14, wh + 10, 24, ww + 6, -wh - 4, 8, F, '', 5);
    bx(g, 7, wh, 12, ww / 2, -wh, 9, F, '', 3); bx(g, ww, 7, 12, ww / 2, -wh / 2 - 3, 9, F, '', 3);
    if (o.curtain) {
      [-1, 1].forEach(function (s) { var m = cloth(62, wh + 42, o.curtain, 2.5, 8, .35); m.position.set(ww / 2 + s * (ww / 2 + 18), -wh - 26, 34); g.add(m); });
      tube(g, [[-58, 18, 36], [ww + 58, 18, 36]], 6, C.wood2, ''); ball(g, 10, -60, 18, 36, C.sun, 'metal'); ball(g, 10, ww + 60, 18, 36, C.sun, 'metal');
    }
    return g;
  };
  set.beanstalk = function (a) {
    var x = a[0], y0 = a[1], y1 = a[2], w = a[3], g = G(), H = y0 - y1, v = [], v2 = [], i, yy;
    for (i = 0; i <= 60; i++) { yy = i / 60 * H; var an = yy / 120 * 6.283; v.push([Math.sin(an) * 20, yy, Math.cos(an) * 14]); v2.push([Math.sin(an + 3.1) * 26, yy, Math.cos(an + 3.1) * 26]); }
    tube(g, v, w / 2, '#4FB65A', 'soft'); tube(g, v2, w / 6, '#6CD07A', 'soft');
    var leaf = L.puff(L.outline('M0 0 Q40 -34 84 -10 Q50 18 0 0Z', 4)[0].pts, 9, 4);
    for (i = 0, yy = 50; yy < H; yy += 75, i++) { var s = i % 2 ? 1 : -1, m = L.mesh(leaf, i % 3 ? '#6CD07A' : '#5BC46A', 'soft'); m.position.set(0, yy, 10); m.rotation.set(.25, s > 0 ? -.35 : Math.PI + .35, .12); g.add(m); }
    return { obj: g, x: x, y: y0, r: w * .8, h: 0, half: 40 };
  };
  /* The snowy house seen from outside: a wall with a real window opening; someone can stand inside it. */
  set.roofTop = function (a) {
    var o = a[0] || {}, wx = o.wx || 120, wy = o.wy || 470, ww = o.ww || 200, wh = o.wh || 150, x0 = o.x0 == null ? -20 : o.x0, x1 = o.x1 || 460, g = G(), mid = (x0 + x1) / 2, B = 710, W = '#E9C79A', D = 300;
    function wall(ax, ay, bx2, by) { if (bx2 - ax > 2 && by - ay > 2) bx(g, bx2 - ax, by - ay, 40, (ax + bx2) / 2 - mid, B - by, -20, W, '', 3); }
    wall(x0, 420, x1, wy); wall(x0, wy + wh, x1, B); wall(x0, wy - 4, wx, wy + wh + 4); wall(wx + ww, wy - 4, x1, wy + wh + 4);
    put(g, new T.PlaneGeometry(x1 - x0 - 10, 280), '#F2B066', '', 0, B - 560, -D + 10);
    var rh = 170, half = (x1 - x0) / 2;
    put(g, L.puff(gable(half + 20, rh), D, 10), '#7A5A8C', '', 0, B - 424, -D / 2 + 16);
    [-1, 1].forEach(function (s) { var v = []; for (var i = 0; i <= 8; i++) v.push([s * (half + 30) * (1 - i / 8), B - 426 + (rh + 6) * i / 8 + Math.sin(i * 2.1) * 4, 8]); tube(g, v, 17, '#FFFFFF', 'soft'); tube(g, v.map(function (p) { return [p[0], p[1] + 2, -D * .5]; }), 20, '#FFFFFF', 'soft'); });
    bx(g, 62, 150, 62, x1 - 90 - mid, B - 372, -120, '#B5654A', '', 6); ball(g, 40, x1 - 90 - mid, B - 226, -120, '#FFFFFF', 'soft', .42);
    return { obj: g, x: mid, y: B, r: 24, h: B - 250, half: half, inside: [wx, wy, ww, wh], light: [{ x: wx + ww / 2 - mid, y: B - wy - wh * .2, z: -40, color: '#FFD9A0', power: 1.1, reach: 520 }], smoke: [x1 - 90 - mid, B - 205, -120] };
  };
  set.windowFront = function (a) {
    var wx = a[0], wy = a[1], ww = a[2], wh = a[3], g = G();
    bx(g, ww + 24, 14, 22, 0, wh, 6, '#FFFFFF', '', 5); bx(g, 14, wh + 8, 22, -ww / 2 - 5, -2, 6, '#FFFFFF', '', 5); bx(g, 14, wh + 8, 22, ww / 2 + 5, -2, 6, '#FFFFFF', '', 5);
    bx(g, ww + 34, 16, 40, 0, -15, 12, '#FFFFFF', '', 6); var s = ball(g, 1, 0, 3, 16, '#FFFFFF', 'soft'); s.scale.set(ww * .5, 8, 14);
    return { obj: g, x: wx + ww / 2, y: wy + wh, r: 26, h: wh, half: ww / 2, windowOf: 1 };
  };

  /* ------------------------------------------------------------------ sky things */
  function cloudGeo(cs, sq) {
    return T.mergeGeometries(cs.map(function (c, i) { var s = new T.IcosahedronGeometry(c[2], 4); s.deleteAttribute('uv'); s.scale(1, .92, sq || .8); s.translate(c[0], -c[1], ((i * 37) % 11 - 5) * c[2] * .03); return s; }));
  }
  set.blob = function (a) {
    var cs = a[0], c = a[1] || '#FFFFFF', b = [1e9, 1e9, -1e9, -1e9], g = G();
    cs.forEach(function (q) { b[0] = Math.min(b[0], q[0] - q[2]); b[1] = Math.min(b[1], q[1] - q[2]); b[2] = Math.max(b[2], q[0] + q[2]); b[3] = Math.max(b[3], q[1] + q[2]); });
    var ax = (b[0] + b[2]) / 2, ay = b[3];
    g.add(L.mesh(cloudGeo(cs.map(function (q) { return [q[0] - ax, q[1] - ay, q[2]]; })), c, 'soft'));
    return { obj: g, x: ax, y: ay, r: (b[3] - b[1]) * .35, h: b[3] - b[1], half: (b[2] - b[0]) / 2, box: b };
  };
  set.cloud = function (a) {
    var s = a[2] || 1, c = a[3] || '#FFFFFF', g = G(), r = rng(a[0] * 7 + a[1] * 13), cs = [[0, 0, 30], [38, -16, 40], [82, -2, 32], [44, 10, 32], [112, 8, 22], [-22, 10, 18], [62, -26, 26], [18, -24, 22]];
    for (var i = 0; i < 3; i++) cs.push([r() * 90, 10 + r() * 5, 18 + r() * 8]);
    var m = L.mesh(cloudGeo(cs.map(function (q) { return [q[0] - 45, q[1], q[2]]; }), 1), c, 'soft'); m.material = cloudMat(c); m.castShadow = false; m.receiveShadow = false; g.add(m);
    var ph = r() * 6;
    return { obj: g, x: a[0] + 45 * s, y: a[1], s: s, r: 40, h: 50, half: 70, place: 'sky', depth: 5000, tick: function (t) { m.position.x = Math.sin(t * .12 + ph) * 12; m.position.y = Math.sin(t * .3 + ph) * 2; } };
  };
  var cloudMats = {};
  function cloudMat(c) { if (!cloudMats[c]) { var m = cloudMats[c] = L.material(c, 'soft').clone(); m.emissive = new T.Color(c); m.emissiveIntensity = .34; m.roughness = 1; } return cloudMats[c]; }
  L.cloudMat = cloudMat;
  function noFog(m) { m.traverse(function (q) { if (q.isMesh) { q.material = q.material.clone(); q.material.fog = false; q.material.userData.own = true; q.castShadow = q.receiveShadow = false; } }); }
  set.sun = function (a) {
    var R = a[2], g = G(), rays = G(), face = G();
    for (var i = 0; i < 12; i++) { var q = i * Math.PI / 6, l = i % 2 ? 26 : 34; tube(rays, [[Math.cos(q) * (R + 13), Math.sin(q) * (R + 13)], [Math.cos(q) * (R + 13 + l), Math.sin(q) * (R + 13 + l)]], i % 2 ? 4.5 : 6, '#FFB020', 'glow'); }
    ball(face, R, 0, 0, 0, '#FFC52E', 'glow', 1, .6);
    [-1, 1].forEach(function (s) { tube(face, [[s * R * .3 - 7, 2, R * .6], [s * R * .3, 8, R * .6], [s * R * .3 + 7, 2, R * .6]], 2.4, '#7A4420', ''); ball(face, 7, s * 26, -10, R * .5, '#FF8F6B', '', 1, .4); });
    tube(face, [[-13, -11, R * .6], [-5, -18, R * .62], [5, -18, R * .62], [13, -11, R * .6]], 2.4, '#7A4420', '');
    g.add(rays, face); noFog(g); g.add(L.glow('#FFC66B', R * 8, .38));
    return { obj: g, x: a[0], y: a[1], r: R, h: 0, half: R, place: 'sky', depth: 4400, tick: function (t) { rays.rotation.z = t * .08; } };
  };
  set.moon = function (a) {
    var R = a[2], g = G(), d = 'M' + R * .3 + ' ' + (-R) + ' A' + R + ' ' + R + ' 0 1 0 ' + R * .3 + ' ' + R + ' A' + R * .78 + ' ' + R * .78 + ' 0 1 1 ' + R * .3 + ' ' + (-R) + 'Z';
    put(g, L.puff(L.outline(d, 3)[0].pts, R * .5, R * .22), '#FFE9A8', 'glow'); noFog(g); g.add(L.glow('#9FB2FF', R * 10, .5)); g.add(L.glow('#FFE9B8', R * 4.5, .45));
    return { obj: g, x: a[0], y: a[1], r: R * .3, h: 0, half: R, place: 'sky', depth: 7600 };
  };
  set.moonBig = function (a) {
    var R = a[2], g = G();
    ball(g, R, 0, 0, 0, '#FFF0BE', 'glow', 1, .7); [[-.3, .2, .16], [.25, -.3, .12], [.34, .3, .09], [-.1, -.5, .08]].forEach(function (c) { var z = Math.sqrt(1 - c[0] * c[0] - c[1] * c[1]) * .7; ball(g, R * c[2], c[0] * R, c[1] * R, z * R * .97, '#E8D392', 'glow', 1, .35); });
    noFog(g); g.add(L.glow('#AFC0FF', R * 8, .45)); g.add(L.glow('#FFEFC2', R * 4, .5));
    return { obj: g, x: a[0], y: a[1], r: R * .7, h: 0, half: R, place: 'sky', depth: 7600 };
  };
  var starGeo = null;
  function star5(r, t) { var p = []; for (var i = 0; i < 10; i++) { var a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r * .5 : r; p.push([q * Math.cos(a), q * Math.sin(a)]); } var d = 'M' + p.map(function (v) { return v[0].toFixed(2) + ' ' + v[1].toFixed(2); }).join(' L') + 'Z'; return L.puff(L.outline(d, r * .16)[0].pts, t || r * .5, r * .16); }
  L.star5 = function () { if (!starGeo) { starGeo = star5(10, 6); starGeo.userData.keep = true; } return starGeo; };
  /* many stars at once: list = [[x, y, r]] in picture units */
  set.starfield = function (list, color) {
    var m = L.material(color || '#FFE9A8', 'glow').clone(); m.fog = false; m.userData.own = true;
    var im = new T.InstancedMesh(L.star5(), m, list.length), q = new T.Matrix4(), e = new T.Euler(), p = new V3(), s = new V3(), qq = new T.Quaternion(), g = G();
    function pose(t) { list.forEach(function (c, i) { e.set(0, 0, i * 1.3); qq.setFromEuler(e); p.set(c[0] - 500, 350 - c[1], 0); var k = c[2] / 10 * (.86 + .22 * Math.sin(t * (1 + i % 5 * .22) + i * 2.1)); s.set(k, k, k); q.compose(p, qq, s); im.setMatrixAt(i, q); }); im.instanceMatrix.needsUpdate = true; }
    pose(0); im.frustumCulled = false; g.add(im);
    return { obj: g, x: 500, y: 350, r: 4, h: 0, half: 500, place: 'sky', depth: 8200, tick: pose };
  };
  /* Three snowy peaks, sculpted: the drawing's outline, with ridges that catch the light. */
  set.mountains = function () {
    var g = G(), mat = new T.MeshStandardMaterial({ vertexColors: true, roughness: .95 }), bits = []; mat.userData.own = true;
    [[170, 170, 190], [460, 120, 235], [800, 200, 215], [330, 285, 150], [655, 300, 150], [990, 330, 130], [10, 320, 140]].forEach(function (p, n) {
      var h = 450 - p[1], R = p[2], geo = new T.ConeGeometry(R, h, 56, 30); geo.deleteAttribute('uv'); geo = T.mergeVertices(geo, .01);
      var q = geo.attributes.position, cs = [], a = new T.Color('#A79FC9'), b = new T.Color('#8E86B8'), w = new T.Color('#FFFFFF'), c = new T.Color();
      for (var i = 0; i < q.count; i++) {
        var x = q.getX(i), y = q.getY(i) / h + .5, z = q.getZ(i), an = Math.atan2(z, x), f = Math.sin(an * 5 + n) * .5 + Math.sin(an * 9 + n * 2 + y * 5) * .3 + Math.sin(an * 17 + y * 11) * .14;
        var k = 1 + f * .16 * (1 - y * .6), rr = Math.hypot(x, z); if (y > .93) k *= 1 + (y - .93) * 3; q.setXYZ(i, x * k, q.getY(i) + (y > .96 ? -h * .012 : Math.sin(an * 7 + y * 9) * 3) * (rr > 1 ? 1 : 1.5), z * k);
        c.copy(a).lerp(b, Math.max(0, Math.min(1, .5 - f * .7))).lerp(new T.Color('#9DBF9A'), Math.max(0, .35 - y) * 1.2); var sn = y - (.66 + f * .1); if (sn > 0) c.lerp(w, Math.min(1, sn * 14)); cs.push(c.r, c.g, c.b);
      }
      geo.setAttribute('color', new T.Float32BufferAttribute(cs, 3)); geo.translate(p[0] - 500, h / 2, (n > 2 ? 90 : 0) - R * .2); geo.computeVertexNormals(); bits.push(geo);
    });
    var m = new T.Mesh(T.mergeGeometries(bits), mat); g.add(m);
    return { obj: g, x: 500, y: 450, r: 100, h: 0, half: 500, place: 'sky', depth: 6800 };
  };
  set.rainbow = function (a) {
    var r = a[2], g = G();
    ['#EF5A36', '#FF9A3C', '#FFC93C', '#6CC46A', '#4EA8F5', '#8A6BD8'].forEach(function (c, i) { var m = new T.Mesh(new T.TorusGeometry(r - i * 22, 11.5, 14, 80, Math.PI), L.material(c, 'soft')); g.add(m); });
    g.add(L.glow('#FFFFFF', r * 2.6, .12));
    return { obj: g, x: a[0], y: a[1], r: 12, h: 0, half: r, place: r > 200 ? 'sky' : 'ground', depth: 2350 };
  };
  set.bolt = function (a) {
    var g = G();
    put(g, L.puff(L.outline('M0 0 l-30 60 l24 0 l-20 56 l52 -76 l-24 0 l20 -40Z', 4)[0].pts, 16, 6), C.sun, 'glow'); noFog(g); g.add(L.glow('#FFE9A0', 420, .8));
    return { obj: g, x: a[0], y: a[1], s: a[2], r: 10, h: 0, half: 40, place: 'sky', depth: 4700 };
  };

  /* ------------------------------------------------------------------ feelings: hearts, sparkles, streaks, steam, words */
  set.hearts = function (a) {
    var n = a[2], g = G(), geo = L.puff(L.outline('M0 14 C-26 -6 -10 -24 0 -10 C10 -24 26 -6 0 14Z', 2.5)[0].pts, 13, 5.5), ms = [];
    for (var i = 0; i < n; i++) { var m = L.mesh(geo, C.pink, 'gloss'); m.scale.setScalar(1.25); m.position.set(i * 46 - (n - 1) * 23, (i % 2) * 24, 0); m.userData.y = m.position.y; g.add(m); ms.push(m); }
    return { obj: g, x: a[0], y: a[1], r: 8, h: 0, half: n * 23, place: 'front', tick: function (t) { ms.forEach(function (m, i) { m.position.y = m.userData.y + Math.sin(t * 1.6 + i) * 6; m.rotation.y = Math.sin(t * 1.1 + i * 2) * .5; m.scale.setScalar(1.25 + Math.sin(t * 3 + i) * .06); }); } };
  };
  set.sparkles = function (a) {
    var x = a[0], y = a[1], r = a[2], n = a[3], rn = rng(a[4] || 13), g = G(), ms = [];
    for (var i = 0; i < n; i++) { var an = rn() * 6.283, d = r * (.4 + rn() * .6), m = L.mesh(L.star5(), i % 2 ? '#FFFFFF' : C.sun, 'glow'), k = (7 + rn() * 9) / 10; m.castShadow = false; m.position.set(Math.cos(an) * d, -Math.sin(an) * d, (rn() - .5) * 60); m.userData.k = k; m.scale.setScalar(k); g.add(m); ms.push(m); if (i % 2 === 0) { var gl = L.glow('#FFD98A', 60 * k, .5); gl.position.copy(m.position); g.add(gl); } }
    return { obj: g, x: x, y: y, r: 30, h: 0, half: r, place: 'front', tick: function (t) { ms.forEach(function (m, i) { m.scale.setScalar(m.userData.k * (.75 + .35 * Math.sin(t * (1.7 + i % 4 * .5) + i * 1.9))); m.rotation.z = t * .4 + i; }); } };
  };
  set.streak = function (a) {
    var g = G(), n = 14, mx = (a[0] + a[2]) / 2, my = (a[1] + a[3]) / 2;
    for (var i = 0; i < n; i++) { var t = i / (n - 1), q = 1 - t, px = q * q * a[0] + 2 * q * t * mx + t * t * a[2], py = q * q * a[1] + 2 * q * t * (a[1] - 30) + t * t * a[3], m = L.mesh(L.star5(), '#FFF3B0', 'glow'); m.castShadow = false; m.scale.setScalar(.25 + t * .6); m.position.set(px - mx, my - py, 0); m.rotation.z = i; g.add(m); var gl = L.glow('#FFE7A0', 20 + t * 50, .5); gl.position.copy(m.position); g.add(gl); }
    return { obj: g, x: mx, y: my, r: 6, h: 0, half: Math.abs(a[2] - a[0]) / 2, place: 'front' };
  };
  set.steam = function (a) {
    var g = G(), ps = [], i;
    for (i = 0; i < 7; i++) { var s = new T.Sprite(new T.SpriteMaterial({ map: L.glowTex(), color: '#FFFFFF', transparent: true, depthWrite: false, opacity: .4 })); s.material.userData.own = true; s.userData.fx = 1; g.add(s); ps.push(s); }
    function tick(t) { ps.forEach(function (s, i) { var u = ((t * .22 + i / 7) % 1); s.position.set(11 + Math.sin(u * 7 + i) * 9, u * 92, 0); var k = 22 + u * 46; s.scale.set(k, k, 1); s.material.opacity = .5 * Math.sin(Math.PI * Math.min(1, u * 1.08)); }); }
    tick(0);
    return { obj: g, x: a[0], y: a[1], r: 10, h: 0, half: 20, tick: tick };
  };
  /* A drawn wisp (steam, a good smell): soft puffs travelling along its line. */
  set.wisp = function (a) {
    var g = G(), ps = [], lines = a[0].map(function (l) { return new T.CatmullRomCurve3(l.filter(function (p, i) { return i % 3 === 0 || i === l.length - 1; }).map(function (p) { return new V3(p[0], -p[1], 0); })); }), b = new T.Box3(), n = 0;
    a[0].forEach(function (l) { l.forEach(function (p) { b.expandByPoint(new V3(p[0], -p[1], 0)); }); });
    var m = b.getCenter(new V3()), v = new V3();
    lines.forEach(function (c) { var k = Math.max(7, Math.min(16, Math.round(c.getLength() / 9))); for (var i = 0; i < k; i++) { var s = new T.Sprite(new T.SpriteMaterial({ map: L.glowTex(), color: '#FFFFFF', transparent: true, depthWrite: false, opacity: .4 })); s.material.userData.own = true; s.userData.fx = 1; s.userData.c = c; s.userData.u = i / k; g.add(s); ps.push(s); } });
    function tick(t) { ps.forEach(function (s, i) { var u = (t * .12 + s.userData.u) % 1; s.userData.c.getPoint(u, v); s.position.set(v.x - m.x, v.y - m.y, 0); var k = 30 + u * 30; s.scale.set(k, k, 1); s.material.opacity = .5 * Math.sin(Math.PI * Math.min(1, u * 1.06)); }); }
    tick(0);
    return { obj: g, x: m.x, y: -m.y, r: 10, h: 0, half: (b.max.x - b.min.x) / 2, place: 'front', tick: tick };
  };
  set.thought = function (a) {
    var g = G(); g.add(L.mesh(cloudGeo([[-70, 0, 50], [0, -24, 62], [70, 0, 50], [0, 26, 50]], .35), '#FFFFFF', 'soft')); ball(g, 14, -100, -80, 0, '#FFFFFF', 'soft', 1, .6); ball(g, 9, -122, -116, 0, '#FFFFFF', 'soft', 1, .6);
    return { obj: g, x: a[0], y: a[1], r: 24, h: 0, half: 120, place: 'front', inner: 46, innerRaw: 1 };
  };
  set.speech = function (a, it) {
    var re = L.relief(it.shapes().slice(0, 1), { thick: .5 });
    if (L.text) { var t = L.text(a[4], 40, C.red); t.position.set(a[0] - re.x, re.y - (a[1] + 14), re.r + 5); re.obj.add(t); }
    re.place = 'front'; return re;
  };
  set.txt = function (a) {
    if (!L.text) return null;
    var g = G(), t = L.text(a[3], a[2] * 1.2, a[4] || '#FFC93C'), ph = a[0]; t.rotation.z = -(a[5] || 0) * Math.PI / 180; g.add(t);
    return { obj: g, x: a[0], y: a[1], r: 14, h: 0, half: a[2] * String(a[3]).length * .34, place: 'front', text: 1, tick: function (q) { t.position.y = Math.sin(q * 1.4 + ph) * 2.5; t.rotation.y = Math.sin(q * .8 + ph) * .07; } };
  };
})();
