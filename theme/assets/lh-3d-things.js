/* lh-3d-things.js: trees, food, objects and letters for the 3D lab (L.world.<kind>, models: tools/blender/things.py ->
   lh3d-things.glb). Every function takes the same arguments as the drawing of that name in lh-scenes.js and returns
   {obj, x, y, s, flip, place, r, h, light, tick} (see tools/blender/CONTRACT.md). centre: true = the model hangs round its
   anchor (berries, medal, bell) instead of standing on it.
   L.text('CRACK!', 58, '#FFC93C') -> a THREE.Group of 3D letters, centred on x, baseline at y 0. */
(function () {
  'use strict';
  var LH = window.LH, L = LH.l3d, T = L.T, W = L.world = L.world || {}, K = 'things', sh = LH.shade, RAD = Math.PI / 180;

  /* ------------------------------------------------------------------ letters (Baloo 2 ExtraBold; widths at size 100) */
  var ADV = {65:62.7,66:61.9,67:57.1,68:66.6,69:54.8,70:53.1,71:66.4,72:67.2,73:30.5,74:41.2,75:61.5,76:51.3,77:79.7,78:67.9,79:70.3,80:58.1,81:70.5,82:60.9,83:55.1,84:55.6,85:66.4,86:63.4,87:86.3,88:60.1,89:57.4,90:56,
    97:54.4,98:59,99:48.9,100:58.6,101:54.9,102:43,103:56.5,104:58.5,105:28.2,106:28.7,107:55.5,108:28.4,109:84.7,110:58.3,111:58.6,112:58.5,113:58.7,114:41.1,115:49.2,116:39.7,117:58.2,118:54.5,119:79.1,120:52.3,121:55.1,122:48.1,
    48:60.6,49:39.3,50:52.2,51:51.8,52:60.2,53:52.2,54:55.8,55:48.2,56:56,57:55.8,33:29.8,63:49.8,44:24.3,46:23.8,36:56.5,8217:22.2,8230:71,45:35.4,233:54.9,32:20,9834:52,9835:76};
  var SAME = { 39: 8217, 8216: 8217, 96: 8217, 8211: 45, 8212: 45 };
  function code(ch) {
    var c = ch.codePointAt(0);
    c = SAME[c] || c;
    if (ADV[c]) return c;
    c = ch.normalize ? ch.normalize('NFD').codePointAt(0) : c;  // an accent we have no model for: the plain letter
    return ADV[c] ? c : 0;
  }
  L.textWidth = function (str, size) {
    return Array.from(String(str)).reduce(function (w, ch) { return w + (ADV[code(ch)] || 0); }, 0) * (size || 100) / 100;
  };
  L.text = function (str, size, fill) {
    var g = new T.Group(), k = (size || 40) / 100, x = -L.textWidth(str, 100) / 2;
    Array.from(String(str)).forEach(function (ch) {
      var c = code(ch), o;
      if (!c) return;
      if (c !== 32) { o = L.part(K, 'letter__' + c, { fill: fill || '#FFFFFF' }); o.position.x = x; g.add(o); }
      x += ADV[c];
    });
    g.scale.setScalar(k);
    g.name = 'text';
    return g;
  };

  /* ------------------------------------------------------------------ small helpers */
  function P(names, tints) { return L.parts(K, names, tints); }
  function at(o, x, y, z, s) { o.position.set(x, y, z || 0); if (s) o.scale.setScalar(s); return o; }
  function out(obj, x, y, s, r, h, more) {
    return Object.assign({ obj: obj, x: x, y: y, s: s || 1, flip: false, place: 'ground', r: r, h: h }, more || {});
  }
  /* A kind with one fixed model. */
  function plain(kind, part, r, h, more) {
    W[kind] = function (x, y, s) { return out(P([part]), x, y, s, r, h, more); };
  }
  function flick(t, k) { return 1 + .07 * Math.sin(t * 9.1 + k) + .05 * Math.sin(t * 14.7 + k * 2.3); }
  function steam(x, y, z, s) {
    var st = L.set.steam([0, 0]), g = at(st.obj, x, y - 6, z, (s || 1) * 1.15); g.tick = st.tick;
    return g;
  }
  /* Put steam on g when asked; gives the tick. */
  function withSteam(g, on, x, y, z, s) {
    if (!on) return undefined;
    var st = steam(x, y, z, s); g.add(st); return st.tick;
  }
  function leaf(c) { return { leaf: c, leaflt: sh(c, .05) }; }
  /* Real leaves on a crown: a few hundred small ones, lighter where the sun is, lying along the modelled shape. */
  var leafGeo = null, leafSpots = {};
  function leafy(g, key, c, n, size) {
    if (!leafGeo) { leafGeo = new T.BufferGeometry(); leafGeo.setAttribute('position', new T.Float32BufferAttribute([0, -1, 0, -.55, 0, .16, 0, 0, -.06, .55, 0, .16, 0, 1.1, .1], 3)); leafGeo.setIndex([0, 2, 1, 0, 3, 2, 1, 2, 4, 2, 3, 4]); leafGeo.computeVertexNormals(); leafGeo.userData.keep = true; }
    var spots = leafSpots[key];
    if (!spots) {
      var tris = [], total = 0, r = L.rng(29), v = [0, 1, 2].map(function () { return new T.Vector3(); });
      g.updateMatrixWorld(true);
      g.traverse(function (m) {
        if (!m.isMesh || !/_soft/.test('_' + m.material.name.replace('|', '_')) || m.material.name.indexOf('|soft') < 0) return;
        var p = m.geometry.attributes.position, ix = m.geometry.index, k = ix ? ix.count : p.count;
        for (var i = 0; i < k; i += 3) { v.forEach(function (q, j) { q.fromBufferAttribute(p, ix ? ix.getX(i + j) : i + j).applyMatrix4(m.matrixWorld); }); var a = v[1].clone().sub(v[0]), b = v[2].clone().sub(v[0]), nn = a.cross(b), ar = nn.length(); if (ar < .01) continue; total += ar; tris.push([total, v[0].clone(), v[1].clone(), v[2].clone(), nn.divideScalar(ar)]); }
      });
      if (!tris.length) return;
      spots = leafSpots[key] = [];
      for (var i = 0; i < n; i++) {
        var w = r() * total, lo = 0, hi = tris.length - 1; while (lo < hi) { var mid = (lo + hi) >> 1; if (tris[mid][0] < w) lo = mid + 1; else hi = mid; }
        var t = tris[lo], a1 = r(), b1 = r(); if (a1 + b1 > 1) { a1 = 1 - a1; b1 = 1 - b1; }
        var at2 = t[1].clone().multiplyScalar(1 - a1 - b1).addScaledVector(t[2], a1).addScaledVector(t[3], b1), up = new T.Vector3(r() - .5, -.35 - r() * .8, r() - .5), z = t[4].clone().multiplyScalar(.75).add(new T.Vector3((r() - .5) * .9, .25 + r() * .3, (r() - .5) * .9)).normalize();
        var x = up.cross(z).normalize(), y = new T.Vector3().crossVectors(z, x), q = new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(x, y, z)), k2 = size * (.7 + r() * .6);
        spots.push([new T.Matrix4().compose(at2.addScaledVector(t[4], size * .12), q, new T.Vector3(k2, k2, k2)), (r() - .5) * .22 + t[4].y * .1]);
      }
    }
    var mt = new T.MeshStandardMaterial({ roughness: .8, side: T.DoubleSide }); mt.userData.own = true;
    var im = new T.InstancedMesh(leafGeo, mt, spots.length), cc = new T.Color();
    spots.forEach(function (s, i) { im.setMatrixAt(i, s[0]); im.setColorAt(i, cc.set(sh(c, s[1]))); });
    im.castShadow = false; im.receiveShadow = true; im.userData.fx = 1; g.add(im);
  }
  function pick(x, n) { return Math.abs(Math.round(+x || 0) * 7 % 31) % n + 1; }

  /* ------------------------------------------------------------------ nature */
  W.tree = function (x, y, s, o) {
    o = o || {};
    var n = pick(x, 3), g = P(['tree__' + n, o.apples && 'tree__apples' + n], leaf(o.c || '#4FB65A'));
    leafy(g, 'tree' + n, o.c || '#4FB65A', 620, 9);
    g.rotation.y = ((Math.round(+x || 0) * 13) % 40 - 20) * RAD * (o.apples ? .4 : 1);
    return out(g, x, y, s, 60, 285);
  };
  W.oak = function (x, y, s, o) {
    o = o || {};
    var g = P(['oak__body', o.lit ? 'oak__lit' : 'oak__dark'], leaf(o.c || '#5DAE52')); leafy(g, 'oak', o.c || '#5DAE52', 900, 12);
    return out(g, x, y, s, 70, 454, o.lit ? { light: [{ x: 0, y: 26, z: 70, color: '#FFB84A', power: 1.2, reach: 220 }] } : null);
  };
  plain('acacia', 'acacia__body', 60, 270);
  W.xtree = function (x, y, s, o) {
    var lit = !!(o && o.lit);
    return out(P(['xtree__body', lit && 'xtree__lit']), x, y, s, 170, 480, lit ? { light: [{ x: 0, y: 200, z: 200, color: '#FFD98A', power: 1.6, reach: 520 }, { x: 0, y: 446, z: 50, color: '#FFE9A0', power: .8, reach: 260 }] } : null);
  };
  W.bush = function (x, y, s, c) { var g = P(['bush__' + pick(x, 2)], leaf(c || '#59B45E')); leafy(g, 'bush' + pick(x, 2), c || '#59B45E', 240, 7); return out(g, x, y, s, 34, 74); };
  W.flower = function (x, y, c, s) { return out(P(['flower__body'], { petal: c || '#FF8FB8' }), x, y, s, 8, 50); };
  W.daisy = function (x, y, r) { return out(P(['daisy__body']), x, y, (r || 40) / 60, 12, 60, { centre: true }); };
  plain('reeds', 'reeds__body', 20, 190); plain('wheat', 'wheat__body', 8, 172); plain('mushroom', 'mushroom__body', 60, 113);
  plain('rocks', 'rocks__body', 36, 58); plain('hay', 'hay__body', 62, 130);
  W.stone = function (x, y, s) { s = s || 1; return out(P(['stone__body']), x, y + 17 * s, s, 20, 35); };  // drawn round its middle: stand it on the ground
  W.turnip = function (x, y, s, o) { return out(P(['turnip__body', o && o.buried && 'turnip__mound']), x, y, s, 130, 285); };
  plain('berries', 'berries__body', 14, 24, { centre: true });
  W.carrot = function (x, y, s, rot) { return turned(P(['carrot__body']), x, y, s, rot, 15, 38); };
  plain('onion', 'onion__body', 30, 58); plain('potato', 'potato__body', 21, 37); plain('cabbage', 'cabbage__body', 32, 66);

  /* ------------------------------------------------------------------ food and kitchen */
  function turned(m, x, y, s, rot, r, h, more) {  // the drawing's own rotation (clockwise degrees), round its anchor
    var g = new T.Group();
    m.rotation.z = -(rot || 0) * RAD; g.add(m);
    return out(g, x, y, s, r, h, Object.assign({ centre: true }, more || {}));
  }
  W.bowl = function (x, y, s, c, o) {
    o = o || {}; c = c || '#4EA8F5';
    var g = P(['bowl__body', o.full !== false && 'bowl__full', o.spoon && 'bowl__spoon'], { c: c, lip: sh(c, .25) });
    return out(g, x, y, s, 54, o.full === false ? 37 : 46, { tick: withSteam(g, o.steam, -10, 50, 4, .8) });
  };
  W.seedBowl = function (x, y, s) { return out(P(['bowl__body', 'seedBowl__seeds'], { c: '#E9C77A', lip: '#F3DDA6' }), x, y, s, 54, 40); };
  W.pot = function (x, y, s, o) {
    o = o || {};
    var g = P(['pot__body', o.full && 'pot__full', o.over && 'pot__over', o.soup && 'pot__soup'], { soup: typeof o.soup === 'string' ? o.soup : '#E9A23B' }), ticks = [], light;
    ticks.push(withSteam(g, o.steam, -12, 100, 0, 1));
    if (o.magic) {
      var stars = new T.Group(), shape = starGeo();
      for (var i = 0; i < 7; i++) {
        var a = i / 7 * Math.PI * 2, m = L.mesh(shape, ['#B89A30', '#B8841A', '#B8A868'][i % 3], 'glow');
        m.position.set(Math.cos(a) * (84 + 18 * (i % 2)), 112 + 30 * Math.sin(a * 2 + 1), Math.sin(a) * 60 + 10);
        m.scale.setScalar(.7 + .3 * (i % 3)); m.castShadow = false; stars.add(m);
      }
      g.add(stars);
      ticks.push(function (t) { stars.children.forEach(function (m, i) { m.rotation.z = t * .8 + i; m.scale.setScalar((.7 + .3 * (i % 3)) * (1 + .25 * Math.sin(t * 3 + i * 1.7))); }); });
      light = [{ x: 0, y: 110, z: 60, color: '#FFE07A', power: 1, reach: 260 }];
    }
    ticks = ticks.filter(Boolean);
    return out(g, x, y, s, 64, 77, { light: light, tick: ticks.length ? function (t) { ticks.forEach(function (f) { f(t); }); } : undefined });
  };
  W.soupPot = function (x, y, s, o) { o = o || {}; return W.pot(x, y, s, { steam: o.steam, soup: o.soup }); };
  W.loaf = function (x, y, s) { var g = P(['loaf__body']); return out(g, x, y, s, 38, 74, { tick: withSteam(g, true, -10, 80, 0, .7) }); };
  W.mug = function (x, y, s) { var g = P(['mug__body']); return out(g, x, y, s, 25, 50, { tick: withSteam(g, true, -8, 54, 0, .5) }); };
  plain('cake', 'cake__body', 70, 113); plain('cheese', 'cheese__body', 23, 50); plain('jelly', 'jelly__body', 54, 91); plain('teapot', 'teapot__body', 51, 100);
  W.milkCookies = function (x, y, s, o) { return out(P(['milkCookies__plate', !(o && o.empty) && 'milkCookies__more']), x, y, s, 44, 62); };
  W.rollingPin = function (x, y) { var g = new T.Group(); g.add(at(L.part(K, 'rollingPin__body'), 0, 10.5, 0)); return out(g, x, y + 10.5, 1, 11, 21); };
  W.basket = function (x, y, s, inner) {
    var g = P(['basket__body']);
    if (inner) [[-22, 24, 6, .62], [20, 25, -4, .66], [0, 34, 10, .6]].forEach(function (p) { g.add(at(L.part(K, 'potato__body'), p[0], p[1], p[2], p[3])); });
    return out(g, x, y, s, 45, 38);
  };
  plain('picnic', 'picnic__body', 36, 52);
  W.marshmallow = function (x, y, rot) { return turned(P(['marshmallow__body']), x, y, 1, rot, 17, 17); };
  W.pea = function (x, y, r) { return out(P(['pea__body']), x, y, (r || 10) / 10, 10, 10, { centre: true }); };

  /* ------------------------------------------------------------------ objects */
  function starGeo() {
    if (starGeo.g) return starGeo.g;
    var sp = new T.Shape();
    for (var i = 0; i < 10; i++) { var a = Math.PI * i / 5, r = i % 2 ? 5 : 11; sp[i ? 'lineTo' : 'moveTo'](Math.sin(a) * r, Math.cos(a) * r); }
    sp.closePath();
    return (starGeo.g = new T.ExtrudeGeometry(sp, { depth: 3, bevelSize: 1.5, bevelThickness: 1.5, bevelSegments: 2 }));
  }
  plain('wateringCan', 'wateringCan__body', 34, 62); plain('loom', 'loom__body', 39, 230); plain('mirror', 'mirror__body', 36, 290);
  W.goldBag = function (x, y, s) { var g = P(['goldBag__body', 'goldBag__coins']); g.add(at(L.text('$', 34, '#FFE9A8'), 0, 12, 34)); return out(g, x, y, s, 34, 78); };
  W.trumpet = function (x, y, s, flip) {
    var g = P(['trumpet__body']), n = L.text('♪', 30, '#FFFFFF'), d = n;
    n.position.set(60, 40, 0); if (flip) n.scale.x *= -1;  // the note still reads right when the trumpet is turned round
    g.add(n);
    return out(g, x, y, s, 28, 28, { flip: !!flip, centre: true, tick: function (t) { d.position.y = 40 + 4 * Math.sin(t * 2.4); d.rotation.z = .12 * Math.sin(t * 1.9); } });
  };
  plain('medal', 'medal__body', 5, 60, { centre: true }); plain('beans', 'beans__body', 12, 21, { centre: true });
  W.oven = function (x, y, s, o) {
    var lit = !!(o && o.lit), g = P(['oven__body']), f = L.part(K, lit ? 'oven__fire' : 'oven__dark');
    g.add(f);
    return out(g, x, y, s, 104, 226, lit ? fire([[f, 1, .06]], [{ x: 0, y: 50, z: 110, color: '#FF9A45', power: 2.4, reach: 480 }]) : null);
  };
  /* Fire: parts that flicker + lights whose power the scene may multiply by light.f (set here every tick). */
  function fire(parts, light) {
    return { light: light, tick: function (t) {
      parts.forEach(function (p, i) { var k = flick(t, i * 1.9), b = p[1]; p[0].scale.set(b * (1 + p[2] * .4 * Math.sin(t * 11 + i)), b * (1 + (k - 1) * p[2] / .06), b); });
      light.forEach(function (l, i) { l.f = flick(t, i * 2.7 + 1); });
    } };
  }
  W.windmill = function (x, y, s) {
    var g = P(['windmill__body']), a = at(L.part(K, 'windmill__sails'), 0, 260, 62);
    g.add(a);
    return out(g, x, y, s, 73, 318, { tick: function (t) { a.rotation.z = -t * .5; } });
  };
  W.cart = function (x, y, s) { var g = P(['cart__body']); g.add(at(L.text('FLOUR', 24, '#FFF1DE'), 0, 94, 53)); return out(g, x, y, s, 63, 160); };
  W.shoes = function (x, y, s, c) { c = c || '#C8372D'; return out(P(['shoes__pair'], { c: c, lt: sh(c, .25) }), x, y, s, 18, 50); };
  plain('boots', 'boots__pair', 17, 64); plain('raincoat', 'raincoat__body', 34, 184); plain('leather', 'leather__body', 18, 12);
  W.shears = function (x, y) { return out(P(['shears__body']), x, y, 1, 8, 74, { centre: true }); };
  W.candle = function (x, y, s) {
    var g = P(['candle__body']), f = at(L.part(K, 'candle__flame'), 0, 77, 0);
    g.add(f);
    return out(g, x, y, s, 35, 72, fire([[f, 1, .1]], [{ x: 0, y: 96, z: 14, color: '#FFC46B', power: 1, reach: 300 }]));
  };
  W.fireplace = function (x, y, s) {
    var g = P(['fireplace__body']), f = L.part(K, 'fireplace__fire');
    g.add(f);
    return out(g, x, y, s, 62, 251, fire([[f, 1, .05]], [{ x: 0, y: 120, z: 150, color: '#FFAA5E', power: 2, reach: 640 }]));
  };
  W.flame = function (x, y, s) {
    var f = L.part(K, 'flame__body'), g = new T.Group(); g.add(f);
    return out(g, x, y, s, 30, 90, fire([[f, 1, .08]], [{ x: 0, y: 46, z: 30, color: '#FFA04A', power: 2, reach: 420 }]));
  };
  W.tinyClothes = function (x, y) { return out(P(['tinyClothes__body']), x, y, 1, 18, 48); };
  W.pedestal = function (x, y) {
    var g = P(['pedestal__body', 'pedestal__glass']);
    g.add(at(L.part(K, 'pea__body'), 0, 244, 0, 1.6), at(L.text('THE PEA', 24, '#4EA8F5'), 0, 107, 69));
    return out(g, x, y, 1, 75, 220);
  };
  plain('openBook', 'openBook__body', 12, 68);
  W.hammer = function (x, y, s, rot) { return turned(P(['hammer__body']), x, y, s, rot, 14, 27); };
  W.kite = function (x, y, s, rot, o) {
    o = o || {}; var c = o.c || '#EF5A36', g = P(['kite__body'], { c: c, lt: sh(c, .3) });
    if (o.star) {
      var st = W.starFriend ? W.starFriend(0, 0, 34, { mood: 'happy' }) : null, m = st && st.obj ? st.obj : L.mesh(starGeo(), '#B8861C', 'glow');
      m.scale.multiplyScalar(st && st.obj ? st.s || 1 : 3); m.position.set(0, -290, 0); g.add(m);
    }
    return turned(g, x, y, s, rot, 20, 90, { place: 'air' });
  };
  W.umbrella = function (x, y, s, c, rot) { c = c || '#EF5A36'; return turned(P(['umbrella__body'], { c: c, dk: sh(c, -.2) }), x, y, s, rot, 110, 121); };
  plain('bench', 'bench__body', 46, 82); plain('bucket', 'bucket__body', 40, 62);
  W.giftBox = function (x, y, w, h, c, rib) {
    var d = Math.min(w, h * 1.15), g = new T.Group(), b = function (bw, bh, bd, col, by) { var m = L.mesh(new T.RoundedBoxGeometry(bw, bh, bd, 4, Math.min(5, bh * .3)), col, 'gloss'); m.position.y = by; g.add(m); };
    b(w, h, d, c, h / 2); b(16, h + 3, d + 3, rib, h / 2); b(w + 3, h + 3, 14, rib, h / 2); b(w + 2, 12, d + 2, rib, h * .55);
    g.add(at(L.part(K, 'giftBox__bow', { rib: rib }), 0, h + 5, 0, Math.max(.75, Math.min(1.3, w / 80))));
    return out(g, x, y, 1, d / 2, h);
  };
  plain('sack', 'sack__body', 54, 150);
  W.stocking = function (x, y, s, c, o) { return out(P(['stocking__body', o && o.full && 'stocking__full'], { c: c || '#D8433A' }), x, y, s, 20, 12, { place: 'wall', centre: true }); };
  W.armchair = function (x, y, s, c) { c = c || '#8A6BD8'; return out(P(['armchair__body'], { c: c, dk: sh(c, -.1), lt: sh(c, .12) }), x, y, s, 75, 87); };
  plain('bell', 'bell__body', 54, 64, { centre: true });
  W.sugarplums = function (x, y) { return out(P(['sugarplums__a', 'sugarplums__b']), x, y, 1, 30, 35, { centre: true }); };
  W.scarf = function (x, y) { return out(P(['scarf__body']), x, y, 1, 50, 11, { centre: true }); };
  plain('well', 'well__body', 60, 96);
  W.torch = function (x, y, rot) {
    var g = P(['torch__body']);
    if (!W.torch.mat) W.torch.mat = new T.ShaderMaterial({ transparent: true, depthWrite: false, blending: T.AdditiveBlending, side: T.DoubleSide,
      vertexShader: 'varying float a; varying vec3 n, v; void main(){ a = uv.y; n = normalMatrix * normal; vec4 p = modelViewMatrix * vec4(position, 1.); v = -p.xyz; gl_Position = projectionMatrix * p; }',
      fragmentShader: 'varying float a; varying vec3 n, v; void main(){ float e = abs(dot(normalize(n), normalize(v))); gl_FragColor = vec4(1., .88, .52, pow(a, 1.3) * smoothstep(.0, .85, e) * .42); }' });
    var geo = new T.CylinderGeometry(12, 90, 320, 40, 1, true), cone = new T.Mesh(geo, W.torch.mat);
    cone.rotation.z = Math.PI / 2; cone.position.x = 176; cone.name = 'beam'; cone.renderOrder = 5; cone.userData.fx = 1; g.add(cone);
    return turned(g, x, y, 1, rot, 15, 15, { beam: cone, light: [{ x: 120, y: 0, z: 40, color: '#FFE9A8', power: 1.2, reach: 340 }] });
  };
  W.crownIcon = function (x, y) { return out(P(['crownIcon__body']), x, y, 1, 10, 68, { place: 'wall' }); };
  W.chair = function (x, y, s, c, broken) {
    c = c || '#C98B4E';
    var g = P([broken ? 'chair__broken' : 'chair__body'], { c: c, lt: sh(c, .12) }), w;
    if (broken) { w = L.text('CRACK!', 58, '#FFC93C'); w.position.set(0, 110, 20); w.rotation.z = 8 * RAD; g.add(w); }
    return out(g, x, y, s, 46, broken ? 30 : 84);
  };
  W.castle = function (x, y, s, o) {
    o = o || {}; var c = o.c || '#C9C3D9', gt = o.gate || '#8A5A3B';
    return out(P(['castle__body', o.lit ? 'castle__lit' : 'castle__dark'], { st: c, stlt: sh(c, .22), roof: o.roof || '#EF5A36', gate: gt, gatedk: sh(gt, -.25) }), x, y, s, 62, 422,
      o.lit ? { light: [{ x: 0, y: 260, z: 110, color: '#FFD07A', power: 1.2, reach: 380 }, { x: -185, y: 190, z: 100, color: '#FFD07A', power: .8, reach: 260 }, { x: 185, y: 190, z: 100, color: '#FFD07A', power: .8, reach: 260 }] } : null);
  };
  /* Stretched to size: the model sits inside a group, so obj itself keeps scale 1. */
  function stretched(part, sx, sy, sz) { var g = new T.Group(), m = L.part(K, part); m.scale.set(sx, sy, sz); g.add(m); return g; }
  W.cave = function (x, y, w, h) { w = w || 220; h = h || 190; return out(stretched('cave__body', w / 220, h / 190, (w / 220 + h / 190) / 2), x, y, 1, 120, h + 76); };
  W.net = function (x, y, w, h) { w = w || 200; h = h || 150; return out(stretched('net__body', w / 200, h / 150, w / 200), x, y, 1, w * .31, h, { over: true }); };
  W.ropeBits = function (x, y) { return out(P(['ropeBits__body']), x, y, 1, 24, 10); };
  plain('mouseHole', 'mouseHole__body', 6, 70, { place: 'wall' });
})();
