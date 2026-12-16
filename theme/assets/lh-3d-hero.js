/* lh-3d-hero.js: the people of the 3D lab: every look of lh-avatar.js as a vinyl-toy child (parts: lh3d-hero.glb, made by
   tools/blender/hero.py). Same proportions (LH.BODY), same colours (LH.COL), same options.

   L.hero.build(look, {pose, mood, ghost}) -> c
     c.obj            THREE.Group, feet at 0,0,0, facing +z, in drawing units
     c.head           group that turns at the neck;  c.headY  height of the head's centre;  c.B  the LH.BODY numbers
     c.hands          [left, right of the picture]: groups at the wrists (fingers along +y): hang things on them
     c.setPose(p, k)  k 0..1 eases from where the limbs are now (leave k out: at once)
     c.setMood(m)     happy, laugh, wow, sleep, oops, sad
     c.walk(phase, amount)   legs and arms swing forward and back (phase in radians); amount 0 stops
     c.look(yaw, pitch)      degrees: the head turns a little
     c.idle(t)        seconds: breathing, a tiny sway, blinking (keeps pose, walk and look). Call it last, once per frame
     c.dispose()      frees the limbs (everything else is shared)
   L.hero.avatar(look, opts, pw, ph) -> canvas, framed like LH.avatarSvg. */
(function () {
  'use strict';
  var LH = window.LH, L = LH && LH.l3d;
  if (!L || !L.T) return;
  var T = L.T, H = L.hero = {}, RAD = Math.PI / 180, PW = 2.2;
  var shade = LH.shade;
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function mix(a, b, t) {
    var p = parseInt(a.slice(1), 16), q = parseInt(b.slice(1), 16), o = 0;
    [16, 8, 0].forEach(function (s) { o |= Math.round(((p >> s) & 255) * (1 - t) + ((q >> s) & 255) * t) << s; });
    return '#' + ((1 << 24) + o).toString(16).slice(1);
  }

  /* ------------------------------------------------------------------ the 16 heads, from the 2D outlines */
  var OVALS = { round: [0, 74, 76], oval: [0, 66, 81], chubby: [4, 80, 72], long: [4, 62, 84], wide: [6, 82, 70], moon: [2, 80, 80], small: [8, 64, 68] };
  function flat(d) {  // M L Q C (absolute) -> points, y up
    var k = d.match(/[MLQCZ]|-?\d*\.?\d+/g), i = 0, out = [], c = 'M', cur = [0, 0];
    function n() { return parseFloat(k[i++]); }
    while (i < k.length) {
      if (/[A-Z]/.test(k[i])) c = k[i++];
      if (c === 'Z') break;
      var p0 = cur, a = null, b = null;
      if (c === 'C') { a = [n(), n()]; b = [n(), n()]; } else if (c === 'Q') a = [n(), n()];
      cur = [n(), n()];
      var m = a ? 24 : 1;
      for (var j = 1; j <= m; j++) {
        var t = j / m, u = 1 - t;
        out.push([0, 1].map(function (q) {
          return b ? u * u * u * p0[q] + 3 * u * u * t * a[q] + 3 * u * t * t * b[q] + t * t * t * cur[q] : a ? u * u * p0[q] + 2 * u * t * a[q] + t * t * cur[q] : cur[q];
        }));
      }
    }
    return out.map(function (p) { return [p[0], -p[1]]; });
  }
  var surfs = {};
  /* The head of a face shape as a formula: w(y) half width, z(x, y) the front of the face, at(x, y, h) a point h above the skin. */
  function surf(face) {
    if (surfs[face]) return surfs[face];
    var S = surfs[face] = {}, o = OVALS[face], lo, hi, tab = [], N = 240, i, y;
    if (!o && !LH.FACE_DATA.FACES[face]) o = OVALS.round;
    if (o) { lo = -o[0] - o[2]; hi = -o[0] + o[2]; }
    var pts = o ? null : flat(LH.FACE_DATA.FACES[face]);
    if (pts) { lo = Math.min.apply(null, pts.map(function (p) { return p[1]; })); hi = Math.max.apply(null, pts.map(function (p) { return p[1]; })); }
    for (i = 0; i <= N; i++) {
      y = lo + (hi - lo) * i / N;
      if (o) tab.push(o[1] * Math.sqrt(Math.max(0, 1 - Math.pow((y + o[0]) / o[2], 2))));
      else {
        var best = 0;
        for (var j = 0; j < pts.length; j++) {
          var a = pts[j], b = pts[(j + 1) % pts.length];
          if ((a[1] - y) * (b[1] - y) <= 0 && a[1] !== b[1]) best = Math.max(best, Math.abs(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])));
        }
        tab.push(best);
      }
    }
    S.lo = lo; S.hi = hi; S.cy = (lo + hi) / 2; S.hh = (hi - lo) / 2; S.hw = Math.max.apply(null, tab);
    S.df = 64 + (S.hw - 74) * .5; S.db = 70 + (S.hw - 74) * .5;
    S.w = function (y) { var u = clamp((y - lo) / (hi - lo), 0, 1) * N, k = Math.min(N - 1, Math.floor(u)); return tab[k] + (tab[k + 1] - tab[k]) * (u - k); };
    S.g = function (y) { var t = Math.min(.9985, Math.abs((y - S.cy) / S.hh)); return Math.pow(1 - Math.pow(t, 2.6), 1 / 2.2); };
    S.cheek = function (x, y, s) { return 5 * Math.exp(-Math.pow((Math.abs(x) - 40) / 20, 2) - Math.pow((y + 26) / 18, 2)) * Math.min(1, s * 3); };
    S.z = function (x, y) {
      var q = 1 - Math.pow(Math.min(.97, Math.abs(x) / Math.max(1, S.w(y))), PW);
      return S.df * S.g(y) * Math.pow(q, 1 / PW) + S.cheek(x, y, Math.sqrt(q));
    };
    S.at = function (x, y, h, out) {
      var e = 1.5, z = S.z(x, y), nx = -(S.z(x + e, y) - S.z(x - e, y)) / (2 * e), ny = -(S.z(x, y + e) - S.z(x, y - e)) / (2 * e), l = 1 / Math.sqrt(nx * nx + ny * ny + 1);
      out.set(x + nx * l * h, y + ny * l * h, z + l * h);
      out.nx = nx * l; out.ny = ny * l; out.nz = l;
      return out;
    };
    return S;
  }
  H.surf = surf;
  function geometry(pos, idx) {
    var g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
    return g;
  }
  var geos = {};
  function cached(key, make) { return geos[key] || (geos[key] = make()); }
  function headGeo(face) {
    return cached('head ' + face, function () {
      var S = surf(face), M = 34, N = 52, pos = new Float32Array((M + 1) * N * 3), idx = [], n = 0;
      for (var i = 0; i <= M; i++) {
        var y = S.cy + S.hh * Math.sin(-Math.PI / 2 + Math.PI * i / M) * .9985, w = S.w(y), g = S.g(y);
        for (var k = 0; k < N; k++) {
          var a = 2 * Math.PI * k / N, c = Math.cos(a), s = Math.sin(a), x = w * Math.sign(c) * Math.pow(Math.abs(c), 2 / PW);
          var z = (s > 0 ? S.df : S.db) * g * Math.sign(s) * Math.pow(Math.abs(s), 2 / PW);
          if (s > 0) z += S.cheek(x, y, s);
          pos[n++] = x; pos[n++] = y; pos[n++] = z;
          if (i < M) { var A = i * N + k, B = i * N + (k + 1) % N; idx.push(A, A + N, B, B, A + N, B + N); }
        }
      }
      for (k = 1; k < N - 1; k++) { idx.push(0, k, k + 1); idx.push(M * N, M * N + k + 1, M * N + k); }
      return geometry(pos, idx);
    });
  }

  /* ------------------------------------------------------------------ kit parts, bent to fit */
  var raws = {};
  function raw(name) {  // [{pos, idx, mat}] in model units
    if (raws[name]) return raws[name];
    var src = L.kits.hero && L.kits.hero[name], out = [];
    if (!src) { console.warn('3D hero part missing: ' + name); return []; }
    src.updateWorldMatrix(true, true);
    src.traverse(function (o) {
      if (!o.isMesh) return;
      var a = o.geometry.attributes.position, pos = new Float32Array(a.count * 3), v = new T.Vector3(), ix = o.geometry.index, idx = [];
      for (var i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld); pos[i * 3] = v.x; pos[i * 3 + 1] = v.y; pos[i * 3 + 2] = v.z; }
      for (i = 0; i < ix.count; i++) idx.push(ix.getX(i));
      out.push({ pos: pos, idx: idx, mat: o.material.name });
    });
    return (raws[name] = out);
  }
  function mesh(geo, mat) { var m = new T.Mesh(geo, mat); m.castShadow = !mat.transparent; m.receiveShadow = true; return m; }
  /* A part with every vertex moved by fn(x, y, z, out); flip = mirrored left-right first. key names the shape for the cache. */
  function fitted(name, key, tints, fn, flip) {
    var g = new T.Group(), tmp = new T.Vector3();
    g.name = name;
    raw(name).forEach(function (p, j) {
      var geo = cached(name + ' ' + key + (flip ? ' flip ' : ' ') + j, function () {
        var pos = new Float32Array(p.pos.length), idx = p.idx;
        for (var i = 0; i < pos.length; i += 3) {
          fn(flip ? -p.pos[i] : p.pos[i], p.pos[i + 1], p.pos[i + 2], tmp);
          pos[i] = tmp.x; pos[i + 1] = tmp.y; pos[i + 2] = tmp.z;
        }
        if (flip) { idx = idx.slice(); for (i = 0; i < idx.length; i += 3) { var t = idx[i]; idx[i] = idx[i + 1]; idx[i + 1] = t; } }
        return geometry(pos, idx);
      });
      g.add(mesh(geo, L.named(p.mat, tints)));
    });
    return g;
  }
  function has(name) { return L.has('hero', name); }

  /* ------------------------------------------------------------------ the head's pieces */
  var KEEP_WOW = { sparkle: 1, big: 1, bright: 1, lashes: 1, starry: 1, hearts: 1 }, SIDED = { lashes: 1, cat: 1, droopy: 1 };
  function onFace(S, ox, oy, lift) {  // flat feature -> bent onto the skin
    return function (x, y, z, out) { S.at(x + ox, y + oy, z + lift, out); };
  }
  function moodGroup(l, mood, S, F, tints) {
    var g = new T.Group(), ex = F.e[0], ey = F.e[1], face = l.face, shape = l.eyes, right = null, b = l.brows, m = l.mouth;
    // eyes (the same rules as eyes() in lh-avatar.js)
    if (mood === 'sleep') shape = 'sleep';
    else if (mood === 'laugh' || (shape === 'smiley' && mood !== 'wow')) shape = 'closed';
    else {
      if (mood === 'wow' && !KEEP_WOW[shape]) shape = 'round';
      if (shape === 'wink') { right = 'closed'; shape = 'round'; }
    }
    var eyes = g.eyes = new T.Group();
    eyes.add(fitted('eyes__' + shape, face + ' L', tints, onFace(S, -ex, -ey, .2), SIDED[shape]), fitted('eyes__' + (right || shape), face + ' R', tints, onFace(S, ex, -ey, .2)));
    g.eyeY = -ey; g.blinks = !right && shape !== 'sleep' && shape !== 'closed';
    g.add(eyes);
    if (b !== 'none') {
      var by = -(ey - 26 - (mood === 'wow' ? 7 : 0) + (b === 'high' ? -8 : 0));
      if ((mood === 'oops' || mood === 'sad') && b !== 'dots' && b !== 'tapered') b = 'worried';
      var bn = has('brows__' + b) ? b : 'soft';
      g.add(fitted('brows__' + bn, face + by + ' L', tints, onFace(S, -ex, by, .4)), fitted('brows__' + bn, face + by + ' R', tints, onFace(S, ex, by, .4), true));
    }
    if (mood === 'wow') m = 'ooh'; else if (mood === 'laugh') m = 'giggle'; else if (mood === 'sleep' || mood === 'oops' || mood === 'sad') m = mood;
    var beard = l.facial === 'beard' ? 14 : 0;
    g.add(fitted('mouth__' + m, face + beard, tints, onFace(S, 0, 0, .3 + beard)));
    return g;
  }
  var blushMat;
  /* Soft pink cheeks and freckles: little discs lying on the skin. */
  function discs(S, key, list, r, n, rim) {
    return cached(key, function () {
      var pos = [], col = [], idx = [], v = new T.Vector3(), rings = rim == null ? 1 : 5;
      list.forEach(function (c) {
        var base = pos.length / 3;
        S.at(c[0], c[1], .7, v); pos.push(v.x, v.y, v.z); col.push(1, 1, 1, 1);
        for (var q = 1; q <= rings; q++) for (var k = 0; k < n; k++) {
          var a = 2 * Math.PI * k / n, f = q / rings;
          S.at(c[0] + r * f * Math.cos(a), c[1] + r * f * Math.sin(a), .7, v); pos.push(v.x, v.y, v.z); col.push(1, 1, 1, rim == null ? 1 : Math.pow(1 - f, 1.3));
          var A = base + 1 + (q - 1) * n + k, B = base + 1 + (q - 1) * n + (k + 1) % n;
          if (q === 1) idx.push(base, A, B); else idx.push(A - n, A, B, A - n, B, B - n);
        }
      });
      var g = geometry(new Float32Array(pos), idx);
      g.setAttribute('color', new T.BufferAttribute(new Float32Array(col), 4));
      return g;
    });
  }
  function wider(S, x, y) { var r = surf('round').w(y); return (S.w(y) - r) * clamp(x / r, -1, 1); }
  /* Hair made for the round head -> this head. */
  function hairFit(S) {
    var up = S.hi - 76, zf = S.df / 64;
    return function (x, y, z, out) { 
      out.set(x + wider(S, x, clamp(y, -42, 60)), y + up * clamp(y / 76, 0, 1), z * zf);
      // the outside of the hair always stays outside the head
      if (out.y > -30 && out.y < S.hi - 1 && x * x / 6724 + (y - 2) * (y - 2) / 7569 + (z + 4) * (z + 4) / 6400 > .84) {
        var q = Math.pow(Math.pow(Math.abs(out.x) / S.w(out.y), PW) + Math.pow(Math.abs(out.z) / ((out.z > 0 ? S.df : S.db) * S.g(out.y)), PW), 1 / PW);
        if (q < 1.09) { out.x *= 1.09 / q; out.z *= 1.09 / q; }
      }
    };
  }
  function hatFit(S, dy, grow) {
    var up = S.hi - 76, f = Math.max(S.hw / 74, (S.w(46) + 13) / (surf('round').w(46) + 13)) * (grow || 1), zf = S.df / 64 * (grow || 1);
    return function (x, y, z, out) { out.set(x * f, (y > 0 && grow ? y * grow : y) + up * clamp(y / 76, 0, 1) + (dy || 0), z * zf); };
  }
  /* Hats that cover the crown: the height of their rim. Hair above it is pressed into the hat. */
  var RIM = { cap: 26, beanie: 22, sunhat: 46, beret: 48, helmet: 20, cowboy: 48, wizard: 48, pirate: 48, elfhat: 30, nickhat: 32, feather: 50, kerchief: -60, kippah: 62 };
  var CROWNED = { swoop: 1, quiff: 1, crop: 1, sidepart: 1, pixie: 1, spiky: 1 };
  var EARLESS = { bob: 1, long: 1, longbangs: 1, wavy: 1, mop: 1, bowl: 1, afro: 1, curlylong: 1, locs: 1 }, BULKY = { afro: 1.2, curly: 1.07, curlylong: 1.07, mop: 1.03 }, EARS = { cat: 1, bunny: 1 }, PINNED = { bow: 1, flower: 1, clips: 1, headband: 1, bunny: 1, cat: 1 };
  function tucked(fit, rim, hatf, wide) {
    var h = new T.Vector3(), W = wide || 16;   // how far below the rim the hair starts to go in
    return function (x, y, z, out) {
      var b = clamp((y - rim + W) / W, 0, 1); b = b * b * (3 - 2 * b);
      if (y > rim - W) {
        var d = Math.sqrt(x * x / 6889 + (y - 2) * (y - 2) / 7921 + (z + 4) * (z + 4) / 6724), max = y > rim ? .985 : .985 + (1 - b) * .5;
        if (d > max) { var k = max / d; x *= k; y = 2 + (y - 2) * k; z = -4 + (z + 4) * k; }
      }
      fit(x, y, z, out);
      if (b) { hatf(x, y, z, h); out.lerp(h, b); }
    };
  }
  /* [half width of a lens, colour or slot, thickness of bridge and arms, bridge height] */
  var lensMat = null, CLEAR = { round: 1, square: .86, oval: .78, big: 1, tiny: 1, bright: 1, cateye: .74, browline: .84 };
  var FRAME = { round: [20, '#3A3160', 2.3], square: [21.5, '#3A3160', 2.3], oval: [21.5, '#3A3160', 2.3], big: [25.5, '#3A3160', 3], tiny: [13, '#3A3160', 1.9], bright: [20.5, 'cloth', 3],
                cateye: [19, '#3A3160', 2.5], browline: [21, '#3A3160', 2.4, 9], aviator: [21, '#D9A93A metal', 1.8, 6], star: [17, '#EF5A36', 2.5], heart: [17, '#E8457A', 2.4],
                sun: [22, '#3A3160', 2.6], swim: [21, 'cloth', 3], threed: [20, '#F7F3EA', 2.8] };
  function bar(pts, r, color, flags, seg) {
    var g = new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(function (p) { return new T.Vector3(p[0], p[1], p[2]); }), seg === 'ring'), seg === 'ring' ? 60 : 18, r, 8, seg === 'ring');
    return mesh(g, L.material(color, flags));
  }
  function glasses(l, S, F, tints) {
    var g = new T.Group(), k = l.glasses, ex = F.e[0], y = -F.e[1], v = new T.Vector3();
    if (k === 'none') return g;
    var earX = S.w(-2) + 1, f = FRAME[k] || [44, '#3A3160', 2.4], col = f[1].split(' '), color = col[0] === 'cloth' ? tints.cloth : col[0], flags = col[1] || 'gloss';
    if (k === 'visor') {
      var sx = (ex + 26) / 54;
      g.add(fitted('glasses__visor', l.face, tints, function (x, yy, z, out) { S.at(clamp(x * sx, -.9 * S.w(y), .9 * S.w(y)), y, 12 + z, out); out.y = y + yy + 1; }));
      [-1, 1].forEach(function (s) { S.at(s * Math.min(.88 * S.w(y), 52 * sx), y, 12, v); g.add(bar([[v.x, y + 5, v.z], [s * (earX + 3), y + 5, 14], [s * (earX + 2), y + 2, -8]], 2.4, color, flags)); });
      return g;
    }
    var far = Math.min(ex + f[0], 400), by = y + (f[3] == null ? 3 : f[3]), z0 = S.z(0, y) + 8;
    var zc = Math.max(S.z(ex, y) + 8, S.z(ex - f[0] * .7, y) + 5), turn = Math.atan2(S.z(ex - 14, y) - S.z(ex + 14, y), 28) * .62;
    [-1, 1].forEach(function (s) {
      var lens = L.part('hero', 'glasses__' + (k === 'threed' && s < 0 ? 'threedred' : k), tints);
      if (CLEAR[k]) {
        var cg = cached('lens ' + k, function () { var q = new T.SphereGeometry(1, 28, 10, 0, 6.2832, 0, 1.2); q.rotateX(Math.PI / 2); q.translate(0, 0, -Math.cos(1.2)); q.scale((f[0] - 1.2) / Math.sin(1.2), (f[0] - 1.2) * CLEAR[k] / Math.sin(1.2), 5); return q; });
        lensMat = lensMat || new T.MeshPhysicalMaterial({ color: '#EAF6FF', roughness: .04, transparent: true, opacity: .16, clearcoat: 1, envMapIntensity: 2.2, depthWrite: false });
        var gm = new T.Mesh(cg, lensMat); gm.castShadow = false; gm.renderOrder = 3; lens.add(gm);
      }
      lens.position.set(s * ex, y, zc); lens.rotation.y = s * turn; if (s < 0) lens.scale.x = -1;
      g.add(lens);
      var ox = s * (ex + (f[0] - 1) * Math.cos(turn)), oz = zc - (f[0] - 1) * Math.sin(turn);
      if (k !== 'swim') g.add(bar([[ox, by, oz], [s * Math.max(Math.abs(ox) + 3, earX + 2), by, oz - 20], [s * (earX + 3), by - 1, 6], [s * (earX + 2), by - 4, -12]], f[2] * .9, color, flags));
      else {
        var ring = [[ox, y, oz]];
        for (var a = 60; a >= -90; a -= 15) ring.push([s * (S.w(y) + 4) * Math.cos(a * RAD) * (a > 30 ? 1.02 : 1), y, (a > 0 ? S.df : S.db) * 1.07 * Math.sin(a * RAD)]);
        g.add(bar(ring, 4, color, 'soft'));
      }
    });
    var ix = ex - (f[0] - 1) * Math.cos(turn), iz = zc + (f[0] - 1) * Math.sin(turn);
    if (ix > 1) g.add(bar([[-ix, by, iz], [0, by + 3, Math.max(iz, z0) + 1], [ix, by, iz]], f[2], color, flags));
    return g;
  }
  var PAIRS = { dimples: 1, whiskers: 1, tiger: 1 };
  function buildHead(l, o, tints, B) {
    var g = new T.Group(), S = surf(l.face), F = LH.FACE_DATA.FACE[l.face] || LH.FACE_DATA.FACE.round, ex = F.e[0], ey = F.e[1], skin = tints.skin;
    g.add(mesh(headGeo(l.face), L.material(skin, 'skin')));
    if (o.ghost || (l.hat !== 'hijab' && (!EARLESS[l.hair] || LH.COVERS[l.hat]))) [-1, 1].forEach(function (s) { var e = L.part('hero', 'ear', tints); e.position.set(s * (S.w(-10) - 5), -10, -3); e.scale.setScalar(1.06); if (s < 0) e.scale.x *= -1; g.add(e); });
    if (o.ghost) { g.add(fitted('ghost__q', l.face, tints, onFace(S, 0, -4, 1))); return g; }
    if (l.cheeks) {
      blushMat = blushMat || new T.MeshStandardMaterial({ color: '#FF5E92', roughness: .8, transparent: true, opacity: .62, vertexColors: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1 });
      var cm = new T.Mesh(discs(S, 'blush ' + l.face, [[-ex - 19, -ey - 26], [ex + 19, -ey - 26]], 17, 20, 0), blushMat); cm.receiveShadow = true; g.add(cm);
    }
    if (l.freckles) g.add(mesh(discs(S, 'freckles ' + l.face, [[-46, 20], [-38, 26], [-50, 28], [46, 20], [38, 26], [50, 28]].map(function (f) { return [f[0], -(f[1] + ey - 4)]; }), 2.3, 10), L.material(shade(skin, -.3))));
    if (l.mark !== 'none') {
      var mx = ex + 20, my = -(ey + 26);
      if (l.mark === 'birthmark') g.add(fitted('mark__birthmark', l.face, tints, onFace(S, -mx + 11, -(ey + 12), .3)));
      else {
        if (l.mark === 'dimples') mx -= 2;
        g.add(fitted('mark__' + l.mark, l.face, tints, onFace(S, mx, my, .3)));
        if (PAIRS[l.mark]) g.add(fitted('mark__' + l.mark, l.face + ' L', tints, onFace(S, -mx, my, .3), true));
      }
    }
    if (l.nose !== 'none') g.add(fitted('nose__' + l.nose, l.face, tints, onFace(S, 0, 0, 0)));
    var hf = hairFit(S);
    if (l.facial === 'moustache') g.add(fitted('facial__moustache', l.face, tints, onFace(S, 0, 0, 0)));
    if (l.facial === 'beard') g.add(fitted('facial__beard', l.face, tints, function (x, y, z, out) { hf(x, y, z, out); out.y = y * (S.lo / -76); }));
    var top = l.hat, big = l.hair === 'afro' && RIM[top] > 0 && top !== 'kippah';   // a hat sits on top of an afro, the hair stays big under it
    if (l.hair !== 'none' && l.hair !== 'bald' && !LH.COVERS[l.hat]) {
      var rim = top === 'crown' && CROWNED[l.hair] ? 72 : RIM[top];
      g.add(fitted('hair__' + l.hair, l.face + (rim == null ? '' : ' in ' + top + (big ? ' up' : '')), tints, rim == null ? hf : tucked(hf, rim, big ? hatFit(S, 12, 1.17) : hatFit(S), big ? 12 : 16)));
    } else if (l.hat === 'turban' && l.hair !== 'none' && l.hair !== 'bald') g.add(fitted('hair__buzz', l.face + ' in turban', tints, tucked(hf, 12, hatFit(S))));
    g.add(glasses(l, S, F, tints));
    if (l.hat !== 'none') { var bare = l.hair === 'none' || l.hair === 'bald' || l.hair === 'fuzz' || l.hair === 'tufts', grow = (big && 1.17) || (l.hair === 'afro' && (l.hat === 'headband' || EARS[l.hat]) && 1.29) || (PINNED[l.hat] && BULKY[l.hair]) || (bare && !LH.COVERS[l.hat] ? (l.hat === 'kippah' ? .9 : l.hat === 'headband' ? .925 : .95) : 0); g.add(fitted('hat__' + l.hat, l.face + (grow || '') + (big ? ' up' : ''), tints, hatFit(S, big ? 12 : l.hair === 'afro' && (EARS[l.hat] || l.hat === 'headband') ? -10 : 0, grow))); }
    if (l.topHat && l.topHat !== l.hat) { var dy = l.hat === 'turban' ? 34 : l.hat === 'none' ? 0 : 22; g.add(fitted('hat__' + l.topHat, l.face + ' on ' + dy, tints, hatFit(S, dy))); }
    if (l.outfit === 'dino') g.add(fitted('dino__spikes', l.face, tints, hf));
    return g;
  }

  /* ------------------------------------------------------------------ limbs: soft tubes along a bend, rewritten in place */
  var RN = 12, SG = 12, tubeIdx;
  function limbGeo() {
    var rings = RN + 6, g = new T.BufferGeometry();
    if (!tubeIdx) {
      tubeIdx = [];
      for (var i = 0; i < rings - 1; i++) for (var k = 0; k < SG; k++) { var A = i * SG + k, B = i * SG + (k + 1) % SG; tubeIdx.push(A, A + SG, B, B, A + SG, B + SG); }
    }
    g.setIndex(tubeIdx);
    g.setAttribute('position', new T.BufferAttribute(new Float32Array(rings * SG * 3), 3).setUsage(T.DynamicDrawUsage));
    g.setAttribute('normal', new T.BufferAttribute(new Float32Array(rings * SG * 3), 3).setUsage(T.DynamicDrawUsage));
    return g;
  }
  /* p0 -> p1 (bend) -> p2, from t0 to t1, radius r0 -> r1 (rm in the middle), end caps of length c0, c1 (1 = round). */
  function writeLimb(g, p0, p1, p2, q) {
    var P = g.attributes.position.array, M = g.attributes.normal.array, n = 0, ux = 0, uy = 0, uz = 1, rings = RN + 6;
    for (var i = 0; i < rings; i++) {
      var j = clamp(i - 3, 0, RN - 1), f = j / (RN - 1), t = q.t0 + (q.t1 - q.t0) * f, u = 1 - t, r = f < .5 ? q.r0 + (q.rm - q.r0) * f * 2 : q.rm + (q.r1 - q.rm) * (f * 2 - 1);
      var a = u * u, b = 2 * u * t, c = t * t, x = a * p0.x + b * p1.x + c * p2.x, y = a * p0.y + b * p1.y + c * p2.y, z = a * p0.z + b * p1.z + c * p2.z;
      var dx = u * (p1.x - p0.x) + t * (p2.x - p1.x), dy = u * (p1.y - p0.y) + t * (p2.y - p1.y), dz = u * (p1.z - p0.z) + t * (p2.z - p1.z), l = 1 / (Math.sqrt(dx * dx + dy * dy + dz * dz) || 1);
      dx *= l; dy *= l; dz *= l;
      if (i === 0 && Math.abs(dz) > .9) { uz = 0; ux = 1; }
      var sx = dy * uz - dz * uy, sy = dz * ux - dx * uz, sz = dx * uy - dy * ux; l = 1 / (Math.sqrt(sx * sx + sy * sy + sz * sz) || 1); sx *= l; sy *= l; sz *= l;
      ux = sy * dz - sz * dy; uy = sz * dx - sx * dz; uz = sx * dy - sy * dx;
      var along = 0, rr = r, e = i < 3 ? 2 - i : i - RN - 3;
      if (e >= 0) { along = [.5, .84, 1][e] * (i < 3 ? -1 : 1); rr = r * [.866, .54, .02][e]; }
      var len = along * r * (along < 0 ? q.c0 : q.c1);
      x += dx * len + sx * (q.off || 0); y += dy * len + sy * (q.off || 0); z += dz * len + sz * (q.off || 0);
      for (var k = 0; k < SG; k++) {
        var C = COS[k], D = SIN[k], nx = sx * C + ux * D, ny = sy * C + uy * D, nz = sz * C + uz * D, w = Math.abs(along), v = Math.sqrt(1 - w * w * .98);
        P[n] = x + nx * rr; P[n + 1] = y + ny * rr; P[n + 2] = z + nz * rr;
        M[n] = nx * v + dx * along; M[n + 1] = ny * v + dy * along; M[n + 2] = nz * v + dz * along;
        n += 3;
      }
    }
    g.attributes.position.needsUpdate = g.attributes.normal.needsUpdate = true;
  }
  var COS = [], SIN = [];
  for (var ci = 0; ci < SG; ci++) { COS.push(Math.cos(2 * Math.PI * ci / SG)); SIN.push(Math.sin(2 * Math.PI * ci / SG)); }

  /* ------------------------------------------------------------------ what each outfit does to arms and legs (as body() in 2D) */
  function dress(l, ghost, t) {
    var oc = t.cloth, out = l.outfit, d = { top: oc, leg: '#3C5A99', shoe: l.shoes || '#3B3268', sleeve: oc, frac: .42, shorts: null, cuff: null, wide: 0, boot: false, legs: true, skirt: 0 };
    var full = { hoodie: 1, pyjamas: 1, robe: 1, apron: 1, suit: 1, jumper: 1, cardigan: 1, raincoat: 1, tracksuit: 1, uniform: 1, dino: 1, astro: 1 };
    if (full[out]) { d.frac = 1; d.cuff = shade(oc, -.16); }
    if (out === 'dress' || out === 'undies' || out === 'shorts' || out === 'jersey' || out === 'skirt') d.leg = t.skin;
    if (out === 'overalls' || out === 'pyjamas' || out === 'tracksuit' || out === 'dino') d.leg = oc;
    if (out === 'cape') { d.top = d.sleeve = t.second; d.leg = '#3C4F8F'; }
    if (out === 'overalls' || out === 'skirt' || out === 'sailor') d.top = d.sleeve = '#F7F3EA';
    if (out === 'sailor') d.leg = '#3C4F8F';
    if (out === 'undies') { d.top = t.skin; d.sleeve = null; }
    if (out === 'apron') d.leg = '#5A4A3A';
    if (out === 'tunic') { d.leg = '#3C4F8F'; d.frac = .7; }
    if (out === 'suit') { d.leg = shade(oc, -.25); d.cuff = '#F7F3EA'; }
    if (out === 'uniform') { d.leg = '#6E6A7A'; d.cuff = '#F7F3EA'; }
    if (out === 'shorts') d.shorts = '#3C5A99';
    if (out === 'jersey') d.shorts = shade(oc, -.3);
    if (out === 'tutu') { d.leg = '#FFE1EC'; d.sleeve = null; }
    if (out === 'astro') { d.top = d.sleeve = d.leg = '#F7F3EA'; d.shoe = '#A9A6B5'; d.cuff = '#A9A6B5'; d.boot = true; }
    if (out === 'raincoat') d.boot = true;
    if (out === 'gown') d.frac = .3;
    if (out === 'robe') { d.cuff = '#F7F3EA'; d.wide = 1; }
    if (out === 'robe' || out === 'gown') d.legs = false;
    d.skirt = { dress: 9, skirt: 7, tutu: 16, gown: 12, robe: 10, raincoat: 5, tunic: 4, undies: 2, dino: 2 }[out] || 0;
    if (ghost) { d.leg = d.top = d.sleeve = d.shoe = t.skin; d.shorts = d.cuff = null; }
    return d;
  }

  /* ------------------------------------------------------------------ the whole child */
  function vec(x, y, z) { return new T.Vector3(x, y, z); }
  function limbTargets(pose, B, d, face) {
    var A = B.arm, w = B.bw / 2, sh = -B.sh, hip = -B.hip, spec = LH.ARMS[pose] || LH.ARMS.stand, sy = sh - 16, deep = w * .7, sit = pose === 'sit';
    var arms = [-1, 1].map(function (s, i) {
      var q = spec[i], sx = s * (w - 8), a = { p0: vec(sx, sy, 0), p1: vec(sx + s * q[2] * A, sy - q[3] * A, 4), p2: vec(sx + s * q[0] * A, sy - q[1] * A, 6) };
      if (pose === 'hold') { a.p1.set(s * (w + 12), sy - .62 * A, 12); a.p2.set(s * 11, sy - .56 * A, deep + 15); }
      else if (pose === 'reach') {
        a.p2.set(w + q[0] * A * .7 - (s < 0 ? 30 : 0), sy - q[1] * A, s < 0 ? deep + 12 : 14); a.p1.set(w + q[2] * A * .5 - (s < 0 ? 34 : 0), sy - q[3] * A, s < 0 ? deep + 20 : 10);
      } else if (pose === 'hips') { a.p1.set(s * (w + .5 * A), sy - .42 * A, -2); a.p2.set(s * (w + 4), hip + 10, 14); } else if (q[1] > .5) {  // hanging: clear of the body and the skirt
        var low = clamp((q[1] - .5) * 2, 0, 1);
        a.p2.x = s * Math.max(Math.abs(a.p2.x), w + B.aw * .5 + 1 + d.skirt * low); a.p1.x = s * Math.max(Math.abs(a.p1.x), w + B.aw * .5 + 5 + d.skirt * .4); a.p2.z = 9;
      } else if (q[1] < -.5) {  // raised: beside the head, not in it
        var out = surf(face).hw * B.hs + B.aw * .62;
        a.p2.x = s * Math.max(Math.abs(a.p2.x), out + 11); a.p1.x = s * Math.max(Math.abs(a.p1.x), out + 5); a.p1.y -= 4; a.p1.z = 6; a.p2.z = 14;
      } else if (q[1] < 0) { a.p1.z = 9; a.p2.z = 12; }
      return a;
    });
    var legs = [-1, 1].map(function (s) {
      var top = hip + 6, foot = pose === 'walk' ? vec(s < 0 ? -30 : 28, 12, s < 0 ? -4 : 8) : vec(s * (B.legx + 2), 12, 0);
      if (sit) return { p0: vec(s * B.legx, hip - 4, 0), p1: vec(s * (B.legx + 2), hip + 4, hip * .62), p2: vec(s * (B.legx + 3), Math.max(12, hip * .24), hip * .56) };
      return { p0: vec(s * B.legx, top, 0), p1: vec((foot.x + s * B.legx) / 2 + s * 2, (top + 12) / 2, 5), p2: foot };
    });
    return { arms: arms, legs: legs, sit: sit };
  }
  H.build = function (look, o) {
    o = o || {};
    var ghost = !!o.ghost, l = ghost ? LH.normal({ size: (look && look.size) || 'kid', hair: 'none', outfit: 'tee', skin: 's1' }) : LH.normal(look);
    var B = LH.BODY[l.size] || LH.BODY.kid, oc = LH.COL.cloth[l.outfitColor], hc = LH.COL.hair[l.hairColor], skin = ghost ? '#F6F2FF' : LH.COL.skin[l.skin], ec = LH.COL.eye[l.eyeColor];
    var second = { tomato: '#4EA8F5', sky: '#FFC93C', sun: '#4EA8F5', grass: '#FFC93C', plum: '#FFC93C', pink: '#4EA8F5', orange: '#2FA39B', teal: '#FFC93C', navy: '#FFC93C', white: '#EF5A36' }[l.outfitColor] || '#4EA8F5';
    if (ghost) oc = skin;
    var t = { skin: skin, skinmid: shade(skin, -.1), skindk: shade(skin, -.42), skinhk: shade(skin, -.22), hair: hc, hairlt: mix(skin, hc, .62), eye: ec, eyedk: shade(ec, -.6),
              brow: (l.hair === 'none' || l.hair === 'bald' || l.hair === 'fuzz') ? shade(skin, -.4) : shade(hc, -.3), acc: LH.COL.cloth[l.outfitColor === 'sun' ? 'tomato' : 'sun'],
              cloth: oc, clothdk: shade(oc, ghost ? -.04 : -.18), clothlt: shade(oc, .35), clothpale: shade(oc, .6), clothbelly: shade(oc, .45), clothpuff: shade(oc, .2), wizard: shade(oc, -.3),
              second: second, bowc: (l.outfitColor === 'tomato' || l.outfitColor === 'red') ? '#FFC93C' : '#EF5A36', sole: ghost ? '#E9E2FA' : '#F7F3EA' };
    var d = dress(l, ghost, t);
    t.top = d.top; t.leg = d.shorts || d.leg; t.shoe = d.shoe;

    var c = { obj: new T.Group(), head: new T.Group(), look_: [0, 0], B: B, size: l.size, headY: -B.head, hands: [], look3: l }, body = new T.Group(), headIn = new T.Group(), limbs = [];
    var sx = B.bw / 84, sy = (B.hip - B.sh) / 82, hip = -B.hip, leg = hip / 70, short = Math.min(leg, 1.35);
    function wear(name) {
      var down = /__long$/.test(name) ? leg : short;
      return fitted(name, l.size, t, function (x, y, z, out) { out.set(x * sx, hip + (y > 0 ? y * sy : y * down), z * sx); });
    }
    body.add(wear('torso'), wear('pelvis'));
    if (!ghost) { if (has('outfit__' + l.outfit)) body.add(wear('outfit__' + l.outfit)); if (has('outfit__' + l.outfit + '__long')) body.add(wear('outfit__' + l.outfit + '__long')); }
    else body.add(wear('outfit__tee'));
    c.obj.add(body, c.head);

    // the head, on a pivot at the neck
    var neck = 66 * B.hs;
    c.head.position.y = c.headY - neck; headIn.position.y = neck; headIn.scale.setScalar(B.hs);
    c.head.add(headIn); headIn.add(buildHead(l, o, t, B));
    c.headIn = headIn;
    var moods = {}, mood = null;
    c.setMood = function (m) {
      m = m || 'happy';
      if (ghost || m === mood) return c;
      if (!moods[m]) { moods[m] = moodGroup(l, m, surf(l.face), LH.FACE_DATA.FACE[l.face] || LH.FACE_DATA.FACE.round, t); headIn.add(moods[m]); }
      if (moods[mood]) moods[mood].visible = false;
      moods[m].visible = true; mood = c.mood = m;
      return c;
    };

    // arms and legs: each a list of tubes (skin, sleeve, cuff...)
    function layer(color, flags, q) {
      q.rm = q.rm == null ? (q.r0 + q.r1) / 2 : q.rm; q.c0 = q.c0 == null ? 1 : q.c0; q.c1 = q.c1 == null ? 1 : q.c1;
      var m = mesh(limbGeo(), L.material(color, flags)); m.frustumCulled = false; c.obj.add(m); limbs.push(m.geometry);
      return { g: m.geometry, q: q };
    }
    var ar = B.aw * .5 + 1.2, lr = B.lw * .5 + 1.6, cloth = 'soft';
    var arms = [0, 1].map(function () {
      var a = [];
      if (d.sleeve && d.frac >= 1) {
        a.push(layer(d.sleeve, cloth, { t0: 0, t1: .9, r0: ar + 2.2, rm: ar + (d.wide ? 3 : 1.4), r1: ar + (d.wide ? 7 : .8), c1: .3 }));
        a.push(layer(d.cuff || d.sleeve, cloth, { t0: d.wide ? .86 : .88, t1: d.wide ? .93 : .955, r0: ar + (d.wide ? 8.5 : 2), r1: ar + (d.wide ? 8.5 : 2), c0: .3, c1: .3 }));
      } else {
        a.push(layer(skin, 'skin', { t0: 0, t1: 1, r0: ar + .6, r1: ar - 1.6 }));
        if (d.sleeve) a.push(layer(d.sleeve, cloth, { t0: 0, t1: d.frac, r0: ar + 3, r1: ar + 3.6, c1: .22 }));
      }
      return a;
    });
    var legs = [-1, 1].map(function (s) {
      var a = [];
      if (!d.legs) { a.push(layer(d.leg, '', { t0: .55, t1: 1, r0: lr - 2, r1: lr - 3 })); return a; }
      a.push(layer(d.leg, d.leg === skin ? 'skin' : cloth, { t0: 0, t1: d.leg === skin ? 1 : .97, r0: lr + .8, rm: lr, r1: d.leg === skin ? lr - 2.4 : lr - .4, c1: .35 }));
      if (d.shorts) a.push(layer(d.shorts, cloth, { t0: 0, t1: .5, r0: lr + 2.2, r1: lr + 4, c1: .2 }));
      if (l.outfit === 'tunic') a.push(layer('#FFC93C', '', { t0: .56, t1: .62, r0: lr + 1.6, r1: lr + 1.6, c0: .3, c1: .3 }));
      if (l.outfit === 'tracksuit') a.push(layer('#FFFFFF', '', { t0: .05, t1: .95, r0: 2.2, r1: 2.2, off: s * (lr - .6) }));
      if (d.leg === skin && l.outfit !== 'undies') a.push(layer('#F7F3EA', cloth, { t0: .84, t1: 1, r0: lr + .2, r1: lr, c0: .25 }));
      return a;
    });
    var hands = c.hands = [-1, 1].map(function () {
      var g = new T.Group(), m = L.part('hero', 'hand', l.outfit === 'astro' && !ghost ? { skin: '#F7F3EA' } : t), k = B.aw / 19 * 1.02; m.scale.setScalar(k); g.add(m); c.obj.add(g); return g;
    });
    var feet = [-1, 1].map(function (s) {
      var g = new T.Group(), m = L.part('hero', d.boot ? 'boot' : 'shoe', t), k = B.lw / 24; m.scale.setScalar(k); m.rotation.y = s * 8 * RAD; m.position.set(0, -12, 0); g.add(m); g.visible = l.outfit !== 'robe'; c.obj.add(g); return g;
    });

    var dots = l.outfit === 'pyjamas' && !ghost ? legs.map(function () { return [[.2, .5], [.38, -.6], [.56, .55], [.74, -.5], [.9, .4]].map(function (p) { var m = mesh(cached('pj dot', function () { return new T.SphereGeometry(2.7, 10, 8); }), L.material('#FFFFFF', 'soft')); m.castShadow = false; m.scale.z = .5; c.obj.add(m); return [m, p[0], p[1]]; }); }) : null;
    var cur = null, from = null, goal = null, poseName = null, wk = { p: 0, a: 0 }, idleT = null, P0 = vec(0, 0, 0), P1 = vec(0, 0, 0), P2 = vec(0, 0, 0), X = vec(0, 0, 0), Y = vec(0, 0, 0), Z = vec(0, 0, 0), M4 = new T.Matrix4();
    function copy(p) { function q(a) { return { p0: a.p0.clone(), p1: a.p1.clone(), p2: a.p2.clone() }; } return { arms: p.arms.map(q), legs: p.legs.map(q), sit: p.sit }; }
    c.setPose = function (p, k) {
      p = p || 'stand';
      if (p !== poseName) { from = cur ? copy(cur) : null; goal = limbTargets(p, B, d, l.face); poseName = c.pose = p; if (!cur) cur = copy(goal); }
      k = k == null || !from ? 1 : clamp(k, 0, 1); k = k * k * (3 - 2 * k);
      ['arms', 'legs'].forEach(function (w) { for (var i = 0; i < 2; i++) ['p0', 'p1', 'p2'].forEach(function (n) { if (k >= 1) cur[w][i][n].copy(goal[w][i][n]); else cur[w][i][n].lerpVectors(from[w][i][n], goal[w][i][n], k); }); });
      cur.sit = goal.sit;
      draw();
      return c;
    };
    /* Writes the tubes for the pose + walking + breathing. */
    function draw() {
      var s = Math.sin(wk.p), bob = wk.a * Math.abs(Math.cos(wk.p)) * 3.5 * leg, br = idleT == null ? 0 : Math.sin(idleT * 1.9);
      body.position.y = bob; c.head.position.y = c.headY - neck + bob + br * .9;
      for (var i = 0; i < 2; i++) {
        var sd = i ? 1 : -1, sw = s * sd * wk.a, a = cur.arms[i], g = cur.legs[i];
        P0.copy(a.p0); P1.copy(a.p1); P2.copy(a.p2);
        P0.y += bob + br * .5; P1.y += bob + br * .4; P2.y += bob + br * .3;
        if (wk.a && a.p2.y < a.p0.y - B.arm * .5) { P1.z += -sw * 10; P2.z += -sw * B.arm * .42 + wk.a * 4; P2.y += Math.abs(sw) * B.arm * .1; }
        else if (idleT != null) { P2.z += Math.sin(idleT * 1.3 + i * 1.7) * 1.2; P2.x += Math.sin(idleT * 1.1 + i) * .8; }
        arms[i].forEach(function (y) { writeLimb(y.g, P0, P1, P2, y.q); });
        // the hand carries on along the forearm; thumb forward when it hangs, up when it points, inward when it is raised
        Y.copy(P2).sub(P1).normalize();
        X.set(-sd * Math.max(0, Y.y), 1 - Math.abs(Y.y), Math.max(0, -Y.y)); X.addScaledVector(Y, -X.dot(Y)); if (X.lengthSq() < .01) X.set(0, 0, 1); X.normalize();
        Z.crossVectors(X, Y); M4.makeBasis(X, Y, Z); hands[i].quaternion.setFromRotationMatrix(M4); hands[i].position.copy(P2).addScaledVector(Y, 1);
        // legs: swing at the hip, the knee bends while the foot comes forward
        P0.copy(g.p0); P1.copy(g.p1); P2.copy(g.p2); P0.y += bob;
        var lift = wk.a * Math.max(0, Math.cos(wk.p) * sd) * 13 * leg;
        if (wk.a) { P2.x += (sd * (B.legx + 1) - P2.x) * wk.a; P1.x += (sd * (B.legx + 1) - P1.x) * wk.a; P2.z = g.p2.z * (1 - wk.a) + sw * hip * .42; P2.y += lift; P1.z += sw * hip * .16 + lift * 1.2; }
        legs[i].forEach(function (y) { writeLimb(y.g, P0, P1, P2, y.q); });
        if (dots) dots[i].forEach(function (q) { var t = q[1], u = 1 - t, dy = P2.y - P0.y, dz = P2.z - P0.z, ln = Math.sqrt(dy * dy + dz * dz) || 1, r = lr + .5, sn = Math.sin(q[2]), cs = Math.cos(q[2]); q[0].position.set(u * u * P0.x + 2 * u * t * P1.x + t * t * P2.x + r * sn, u * u * P0.y + 2 * u * t * P1.y + t * t * P2.y + r * cs * dz / ln, u * u * P0.z + 2 * u * t * P1.z + t * t * P2.z - r * cs * dy / ln); q[0].rotation.y = q[2]; });
        feet[i].position.copy(P2); feet[i].rotation.x = cur.sit ? -.25 : wk.a ? -sw * .3 + lift * .02 : 0;
      }
      c.head.rotation.set(-c.look_[1] * RAD + (br ? br * .012 : 0), c.look_[0] * RAD + (idleT == null ? 0 : Math.sin(idleT * .6) * .035), idleT == null ? 0 : Math.sin(idleT * .8 + 1) * .022);
    }
    c.walk = function (phase, amount) { wk.p = phase || 0; wk.a = amount == null ? 1 : clamp(amount, 0, 1); draw(); return c; };
    c.look = function (yaw, pitch) { c.look_ = [clamp(yaw || 0, -60, 60), clamp(pitch || 0, -30, 30)]; draw(); return c; };
    var seed = L.still ? 1 : Math.random() * 10;   // a still picture comes out the same every time
    c.idle = function (time) {
      idleT = time + seed;
      var b = 1 + Math.sin(idleT * 1.9) * .008, g = moods[mood], u = idleT % 3.7, k = g && g.blinks && u < .16 ? Math.max(.08, Math.abs(u - .08) / .08) : 1;
      body.scale.set(b, 1, b);
      if (g) { g.eyes.scale.y = k; g.eyes.position.y = g.eyeY * (1 - k); }
      draw();
      return c;
    };
    c.dispose = function () { limbs.forEach(function (g) { g.dispose(); }); if (c.obj.parent) c.obj.parent.remove(c.obj); };
    c.setMood(o.mood); c.setPose(o.pose || 'stand');
    return c;
  };

  /* The studio portrait: the same window as LH.avatarSvg. opts: crop 'head' | 'hat', fit 'tallest', bg, ghost, pose, mood, yaw. */
  H.window = function (look, o) {   // the viewBox LH.avatarSvg uses: [x, y, w, h], y down
    var l = LH.normal(look), B = LH.BODY[l.size] || LH.BODY.kid, cy = B.head + (l.size === 'toddler' ? 6 : 4);
    if (o.crop === 'head') return [-128, cy - 132, 256, 256];
    if (o.crop === 'hat') return [-150, cy - 176, 300, 300];
    var top = (o.fit === 'tallest' ? LH.BODY.a12 : B).head;
    return [-175, top - 150, 350, -top + 170];
  };
  H.avatar = function (look, o, pw, ph) {
    o = o || {};
    var vb = H.window(look, o), c = H.build(look, o);
    pw = pw || 300; ph = ph || Math.round(pw * vb[3] / vb[2]);
    var h = Math.max(vb[3], vb[2] * ph / pw), cv = L.shoot(c.obj, { x: 0, y: -(vb[1] + vb[3] / 2), w: h * pw / ph, h: h, yaw: o.yaw == null ? -14 : o.yaw, bg: o.bg || null }, pw, ph);
    c.dispose();
    return cv;
  };
})();
