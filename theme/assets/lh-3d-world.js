/* lh-3d-world.js: the animals of the story pictures in 3D (kit lh3d-world.glb, made by tools/blender/world.py).
   L.world.<kind>(args) takes the arguments of the drawing function in lh-scenes.js and gives {obj, x, y, s, flip, place,
   r, h, light, tick} (see tools/blender/CONTRACT.md). The models face the viewer; animals the drawings show from the side
   are turned to the right here, about 30 degrees short of a profile, and their heads a little more toward the reader.
   Extra for the engine: sleigh gives `seat` (where St Nicholas sits: the drawing calls LH.figure for him inside). */
(function () {
  'use strict';
  var LH = window.LH, L = LH.l3d, T = L.T, W = L.world, D = Math.PI / 180;
  function shade(c, f) { return LH.shade(c, f); }

  /* A toy: root (what the engine places) > turn (yaw) > parts. */
  function Toy(kind, a, yaw, tints) {
    var t = { kind: kind, a: a, o: (a[3] && typeof a[3] === 'object') ? a[3] : {}, tints: tints || {}, root: new T.Group(), body: new T.Group(), moves: [] };
    t.root.add(t.body); t.body.rotation.y = (yaw || 0) * D;
    t.seed = Math.abs(Math.sin((+a[0] || 0) * 12.9 + (+a[1] || 0) * 4.1)) * 10;
    /* a part (or several) on the body, or on `to`; pos = [x, y, z], rot = [x, y, z] degrees, s = scale or [x, y, z] */
    t.add = function (names, pos, rot, s, to) {
      var g = new T.Group();
      [].concat(names).forEach(function (n) { if (n) g.add(L.part('world', kind + '__' + n, t.tints)); });
      if (pos) g.position.set(pos[0], pos[1], pos[2]);
      if (rot) g.rotation.set(rot[0] * D, rot[1] * D, rot[2] * D);
      if (s) { if (s.length) g.scale.set(s[0], s[1], s[2]); else g.scale.setScalar(s); }
      (to || t.body).add(g);
      return g;
    };
    /* open eyes that blink now and then (the shut ones are the sleeping ones) */
    t.blink = function (head, open, closed) {
      var a1 = t.add(open, null, null, null, head), b1 = t.add(closed, null, null, null, head);
      b1.visible = false;
      t.moves.push(function (s) { var c = (s + t.seed) % 4.6 < .13 && s > 0; a1.visible = !c; b1.visible = c; });
    };
    t.breathe = function (g, amt, speed) { g = g || t.body; var y0 = g.scale.y; t.moves.push(function (s) { g.scale.y = y0 * (1 + (amt || .012) * Math.sin(s * (speed || 2.1) + t.seed)); }); };
    /* swing a part about one axis: g.rotation[axis] = base + amt * sin */
    t.swing = function (g, axis, amt, speed, off) { var b0 = g.rotation[axis]; t.moves.push(function (s) { g.rotation[axis] = b0 + amt * D * Math.sin(s * speed + t.seed + (off || 0)); }); };
    t.done = function (more) {
      var mv = t.moves;
      return Object.assign({ obj: t.root, x: a[0], y: a[1], s: a[2] == null ? 1 : a[2], flip: !!t.o.flip, place: 'ground',
        tick: mv.length ? function (s) { for (var i = 0; i < mv.length; i++) mv[i](s); } : null }, more);
    };
    return t;
  }

  /* ------------------------------------------------------------------ drawn from the front */
  W.bear = function (a) {
    var o = a[3] || {}, f = o.fur || '#8A5A3B', t = Toy('bear', a, 0, { fur: f, furlt: shade(f, .35), tie: o.tie, apron: o.apron });
    t.add('body');
    var h = t.add('head', [0, 232, 6]);
    if (o.mood === 'sleep') t.add('eyes_sleep', null, null, null, h); else t.blink(h, 'eyes', 'eyes_sleep');
    t.add(o.mood === 'wow' ? 'mouth_wow' : o.mood === 'sad' ? 'mouth_sad' : 'mouth', null, null, null, h);
    if (o.hold) t.add('arms_hold');
    else {
      var l = t.add(o.wave ? 'armL_wave' : 'armL', o.wave ? [-58, 162, 4] : null);
      if (o.wave) { l.children[0].position.set(58, -162, -4); t.swing(l, 'z', 7, 5); }
      t.add('armR', o.walk ? [-58 * .02, 0, 0] : null, o.walk ? [-9, 0, 4] : null);
    }
    if (o.tie) t.add('tie');
    if (o.apron) t.add('apron');
    if (o.hat) t.add('hat', [0, 4, 0], null, null, h);
    if (o.flower) t.add('flower', [46, 62, 22], [-14, 20, 0], null, h);
    t.breathe(); t.swing(h, 'z', 1.6, 1.3);
    return t.done({ r: 70, h: o.hat ? 380 : 314 });
  };
  W.dog = function (a) {
    var o = a[3] || {}, t = Toy('dog', a, 14, { c: o.c || '#D09A5C' });
    if (!o.swim) t.add('legs');
    var b = t.add('body'), h = t.add('head', [0, 136, 16]), tail = t.add('tail', [26, 34, -26]);
    if (o.mood === 'sleep') t.add('eyes_sleep', null, null, null, h); else t.blink(h, 'eyes', 'eyes_sleep');
    if (o.tongue !== false) t.add('tongue', null, null, null, h);
    t.swing(tail, 'z', o.mood === 'sleep' ? 2 : 13, o.mood === 'sleep' ? 1 : 9); t.swing(h, 'z', 2.5, 1.2); t.breathe(b);
    return t.done({ r: 46, h: 182 });
  };
  W.cat = function (a) {
    var o = a[3] || {}, f = o.c || '#F0A04B', t = Toy('cat', a, 10, { c: f, cdk: shade(f, -.25) });
    var b = t.add('body'), h = t.add('head', [0, 126, 10]), tail = t.add('tail', [24, 16, -18]);
    if (o.mood === 'sleep') t.add('eyes_sleep', null, null, null, h); else t.blink(h, 'eyes', 'eyes_sleep');
    t.swing(tail, 'z', 6, 1.7); t.swing(h, 'z', 2, 1.1); t.breathe(b);
    return t.done({ r: 42, h: 180 });
  };
  W.mouse = function (a) {
    var o = a[3] || {}, t = Toy('mouse', a, 8);
    var b = t.add('body'), h = t.add('head', [0, 60, 6]), tail = t.add('tail', [16, 12, -14]);
    t.add('eyes', null, null, null, h);
    if (o.bow) t.add('bow', null, null, null, h);
    if (o.spoon) t.add('spoon');
    if (o.tie) t.add('tie');
    t.swing(tail, 'z', 7, 2.2); t.swing(h, 'z', 2.5, 1.6); t.breathe(b, .018, 3);
    return t.done({ r: 24, h: 94 });
  };
  W.townMouse = function (a) { return W.mouse([a[0], a[1], a[2], { flip: a[3], tie: 1 }]); };
  W.owl = function (a) {
    var o = a[3] || {}, t = Toy('owl', a, 0);
    var b = t.add('body');
    t.add('eyeR', [-34, 0, 0], null, null, b);
    t.add(o.wink ? 'wink' : 'eyeR', null, null, null, b);
    t.swing(b, 'z', 1.8, 1.1); t.breathe(b, .014);
    return t.done({ r: 38, h: 150 });
  };
  W.frog = function (a) {
    var o = a[3] || {}, t = Toy('frog', a, 0);
    t.add(['body', 'eyes', o.drum ? 'drum' : null]);
    t.breathe(t.body, .022, 3.2);
    return t.done({ s: a[2] * 1.3, r: 44, h: 100 });
  };
  W.gingerbread = function (a) {
    var o = a[3] || {}, t = Toy('gingerbread', a, 0, { c: o.raw ? '#F3D7A8' : o.c || '#C9803F' }), p = o.run || o.pose === 'run' ? 'run' : o.cheer || o.pose === 'cheer' ? 'cheer' : 'stand';
    t.add(p);
    if (!o.raw) {
      t.add('icing');
      var cuffs = { stand: [[-64, 101, 13], [64, 101, -13], [-18, 24, 10], [18, 24, -10]], cheer: [[-60, 148, 140], [60, 148, -140], [-18, 24, 10], [18, 24, -10]], run: [[-62, 130, -70], [64, 97, 70], [-40, 26, -46], [39, 24, 20]] }[p];
      cuffs.forEach(function (c, i) { t.add('cuff', [c[0], c[1], 13], [0, 0, i < 2 && p !== 'cheer' ? (i ? 70 : -70) : c[2]], .9); });
    }
    t.add('face');
    t.add(o.mood === 'wow' ? 'mouth_wow' : o.mood === 'oops' ? 'mouth_oops' : 'mouth');
    if (p === 'run') t.swing(t.body, 'z', 4, 9); else t.swing(t.body, 'z', 2, 2.4);
    return t.done({ r: 18, h: 201 });
  };
  W.troll = function (a) {
    var o = a[3] || {}, t = Toy('troll', a, 0), m = o.mood || 'grumpy', happy = m === 'happy' || m === 'laugh';
    var b = t.add('body'), h = t.add('head', [0, 270, 14]), ar = t.add('arms_' + (o.arms === 'up' || o.arms === 'hold' ? o.arms : 'down'));
    t.add(m === 'laugh' ? 'eyes_laugh' : 'eyes', null, null, null, h);
    t.add('brow_' + (m === 'sad' ? 'sad' : happy ? 'happy' : 'grumpy'), null, null, null, h);
    t.add('mouth_' + (m === 'sad' ? 'sad' : happy ? 'happy' : 'grumpy'), null, null, null, h);
    t.swing(h, 'z', m === 'laugh' ? 4 : 2, m === 'laugh' ? 8 : 1.1); t.breathe(b); t.breathe(ar);
    return t.done({ r: 78, h: 390 });
  };

  /* ------------------------------------------------------------------ drawn from the side */
  function bird2(kind, a, tints, hp, yaw, headYaw) {
    var t = Toy(kind, a, yaw == null ? 58 : yaw, tints);
    t.b = t.add('body'); t.h = t.add('head', hp, [0, headYaw == null ? -18 : headYaw, 0]);
    t.swing(t.h, 'x', 4, 2.3); t.breathe(t.b, .016);
    return t;
  }
  W.hen = function (a) {
    var o = a[3] || {}, c = o.c || '#D9462B', t = bird2('hen', a, { c: c, cdk: shade(c, -.18) }, [0, 112, 38]);
    if (o.apron) t.add('apron');
    if (o.egg) { var e = new T.Group(); t.root.add(e); t.add('egg', [-62, 0, 18], [0, 0, 8], null, e); }
    return t.done({ r: 46, h: 146, light: o.egg ? [{ x: -62, y: 30, z: 40, color: '#FFD34A', power: .5, reach: 160 }] : null });
  };
  W.chick = function (a) {
    var t = Toy('chick', a, 50);
    t.add('body'); t.swing(t.body, 'x', 5, 4.2); t.breathe(t.body, .025, 4);
    return t.done({ flip: !!a[3], r: 24, h: 74 });
  };
  W.duck = function (a) {
    var o = a[3] || {}, c = o.c || '#FFFFFF', t = bird2('duck', a, { c: c, cdk: shade(c, -.08) }, [0, 100, 38]);
    if (!o.sit) t.add('legs');
    t.add(o.mood === 'wow' ? 'bill_wow' : 'bill', null, null, null, t.h);
    if (o.mood === 'sleep') t.add('eyes_sleep', null, null, null, t.h); else t.blink(t.h, 'eyes', 'eyes_sleep');
    return t.done({ r: 46, h: 126 });
  };
  W.cow = function (a) {
    var t = Toy('cow', a, 62), b = t.add('body'), h = t.add('head', [0, 194, 152], [4, -36, 0]), tail = t.add('tail', [0, 172, -132]);
    t.add('bell', [0, 108, 158], [0, -20, 0]);
    t.swing(tail, 'z', 12, 1.8); t.swing(h, 'x', 3, 1.2); t.breathe(b);
    return t.done({ r: 110, h: 280 });
  };
  W.sheep = function (a) {
    var t = Toy('sheep', a, 52), b = t.add('body'), h = t.add('head', [0, 80, 46], [0, -20, 0]);
    t.swing(h, 'x', 4, 1.5); t.breathe(b, .016);
    return t.done({ r: 44, h: 108 });
  };
  W.horse = function (a) {
    var o = a[3] || {}, t = Toy('horse', a, 62), b = t.add('body'), h = t.add('head', [0, 292, 150], [6, -26, 0]);
    t.add(o.run ? 'legs_run' : 'legs');
    t.swing(h, 'x', o.run ? 6 : 3, o.run ? 7 : 1.3); t.breathe(b);
    if (o.run) { t.body.rotation.order = 'YXZ'; t.swing(t.body, 'x', 2.5, 7); }
    return t.done({ r: 110, h: 360 });
  };
  W.swan = function (a) {
    var o = a[3] || {}, c = o.c || '#FFFFFF', ugly = !!o.ugly;
    var t = Toy('swan', a, 60, { c: c, cdk: shade(c, -.1), beak: ugly ? '#7D7890' : '#FF9A3C' }), b = t.add('body');
    t.add(o.sad ? 'neck_sad' : ugly ? 'neck_ugly' : 'neck');
    var h = t.add('head', o.sad ? [0, 44, 86] : ugly ? [0, 126, 46] : [0, 202, 54], [o.sad ? 24 : 0, -22, 0], ugly ? 1.2 : 1);
    if (!o.swim) t.add('legs');
    if (o.flap) t.swing(t.add('wings_up', null, null, [1, .92, 1]), 'x', 8, 5); else t.add('wings', null, null, null, b);
    t.add(ugly ? 'tuft' : 'knob', null, null, null, h);
    t.add(o.sad ? 'eyes_sad' : 'eyes', null, null, null, h);
    t.breathe(b, .016); t.swing(h, 'z', 3, 1.4);
    if (o.swim) t.moves.push(function (s) { t.body.position.y = 1.6 * Math.sin(s * 1.5 + t.seed); });
    return t.done({ r: 46, h: o.sad ? 90 : ugly ? 152 : 220, swim: !!o.swim });
  };
  function wings(t, name, pos, rest, amt, speed, s) {
    var r = t.add(name, pos, null, s || 1), l = t.add(name, [-pos[0], pos[1], pos[2]], null, [-(s || 1), s || 1, s || 1]);
    t.moves.push(function (q) { var v = (rest + amt * Math.sin(q * speed + t.seed)) * D; r.rotation.z = v; l.rotation.z = -v; });
    t.moves[t.moves.length - 1](0);
    return [l, r];
  }
  W.flyer = function (a) {
    var t = Toy('flyer', a, 56);
    t.add('body'); wings(t, 'wing', [6, 5, 6], 42, 26, 5);
    return t.done({ place: 'air', flip: false, r: 60, h: 90 });
  };
  W.bird = function (a) {
    var t = Toy('bird', a, 38, { c: a[3] || '#2B2350' });
    t.add('body'); wings(t, 'wing', [3, 2, 0], 24, 22, 6);
    return t.done({ place: 'air', flip: false, r: 20, h: 22 });
  };
  W.bee = function (a) {
    var t = Toy('bee', a, 50);
    t.add('body'); wings(t, 'wing', [1, 6, -2], 8, 24, 42);
    t.moves.push(function (s) { t.body.position.y = 4 * Math.sin(s * 3 + t.seed); });
    return t.done({ place: 'air', flip: false, r: 16, h: 24 });
  };
  W.turkey = function (a) {
    return bird2('turkey', a, {}, [0, 156, 46], 36, -10).done({ r: 52, h: 226 });
  };
  W.goat = function (a) {
    var o = a[3] || {}, c = o.c || '#FFFFFF', t = Toy('goat', a, 60, { c: c, cdk: shade(c, -.1) });
    var b = t.add('body', null, null, o.round ? [1.22, 1, 1] : 1), h = t.add('head', [0, 138, 56], [o.down ? 46 : 0, -22, 0]);
    h.rotation.order = 'YXZ';
    if (o.horns !== false) t.add(o.horns === 'curly' ? 'horns_curly' : o.horns === 'mid' ? 'horns_mid' : 'horns', null, null, null, h);
    t.add(o.mood === 'happy' ? 'eyes_happy' : o.mood === 'wow' ? 'eyes_wow' : 'eyes', null, null, null, h);
    t.swing(h, 'x', 3, o.down ? 2.6 : 1.4); t.breathe(b);
    return t.done({ r: 60, h: 226 });
  };
  W.tortoise = function (a) {
    var o = a[3] || {}, t = Toy('tortoise', a, 56), b = t.add('body'), h = t.add('head', [0, 92, 108], [0, -24, 0]);
    t.add(o.step ? 'legs_step' : 'legs');
    t.add(o.mood === 'happy' ? 'eyes_happy' : 'eyes', null, null, null, h);
    if (o.medal) t.add('medal', [0, 44, 104], [0, -14, 0]);
    t.swing(h, 'x', 4, 1.2); t.breathe(b, .01, 1.4);
    return t.done({ r: 76, h: 132 });
  };
  W.hare = function (a) {
    var o = a[3] || {}, c = o.c || '#C9A483', pose = o.pose === 'run' || o.pose === 'sleep' ? o.pose : 'stand', stand = pose === 'stand';
    var t = Toy('hare', a, stand ? 32 : 60, { c: c }), b = t.add(pose);
    var h = t.add('head', stand ? [0, 156, 12] : pose === 'run' ? [0, 106, 86] : [0, 58, 74], [0, stand ? -12 : -26, 0], stand ? 1 : .88);
    var lay = stand ? -4 : -74;
    [-1, 1].forEach(function (s) { t.swing(t.add('ear', [s * 14, stand ? 28 : 24, stand ? -4 : -16], [lay, 0, -s * (stand ? 9 : 12)], null, h), 'x', 4, 2, s); });
    if (stand) t.add(o.hips ? 'arms_hips' : 'arms');
    if (pose === 'run') { t.add('whoosh'); t.body.rotation.order = 'YXZ'; t.swing(t.body, 'x', 4, 10); }
    if (o.mood === 'sleep') t.add('eyes_sleep', null, null, null, h); else t.blink(h, o.mood === 'wow' ? 'eyes_wow' : 'eyes', 'eyes_sleep');
    if (o.blush || o.mood === 'wow') t.add('blush', null, null, null, h);
    t.breathe(b, .016, o.mood === 'sleep' ? 1.3 : 2.4);
    return t.done({ r: stand ? 40 : 80, h: stand ? 258 : pose === 'run' ? 150 : 100 });
  };
  W.hedgehog = function (a) {
    var t = Toy('hedgehog', a, 56);
    t.add(['body', 'face']); t.breathe(t.body, .02, 2.6);
    return t.done({ flip: !!a[3], r: 34, h: 66 });
  };
  W.lion = function (a) {
    var o = a[3] || {}, m = o.mood, t = Toy('lion', a, 58), dy = o.lie ? 70 : 0, b = t.add('body', [0, -dy, 0]);
    t.add(o.lie ? 'legs_lie' : 'legs');
    var tail = t.add('tail', [0, 112 - dy, -146]), h = t.add('head', [0, (o.lie ? 130 : 205) - (o.bow ? 40 : 0), o.bow ? 128 : 112], [o.bow ? 16 : 0, -42, 0]);
    h.rotation.order = 'YXZ';
    if (m === 'sleep') t.add('eyes_sleep', null, null, null, h); else t.blink(h, 'eyes', 'eyes_sleep');
    if (m === 'sad') t.add('brow_sad', null, null, null, h);
    t.add(m === 'roar' ? 'mouth_roar' : m === 'laugh' ? 'mouth_laugh' : m === 'sad' ? 'mouth_sad' : 'mouth', null, null, null, h);
    t.swing(tail, 'z', 10, 1.5); t.swing(h, 'z', m === 'laugh' ? 4 : 1.8, m === 'laugh' ? 8 : 1.2); t.breathe(b, .012, m === 'sleep' ? 1.2 : 1.9);
    return t.done({ s: a[2] * 1.22, r: 100, h: o.lie ? 235 : 310 });
  };
  W.fox = function (a) {
    var o = a[3] || {}, m = o.mood === 'wow' || o.mood === 'sad' ? o.mood : '', t = Toy('fox', a, 60), b = t.add('body');
    var h = t.add('head', [0, 140, 68], [m === 'sad' ? 10 : 0, -20, 0]), tail = t.add('tail', [0, 82, -56]);
    t.add(m ? 'eyes_' + m : 'eyes', null, null, null, h); t.add(m ? 'mouth_' + m : 'mouth', null, null, null, h);
    t.swing(tail, 'y', 9, 1.8); t.swing(h, 'z', 2.5, 1.3); t.breathe(b);
    return t.done({ r: 60, h: 212 });
  };
  W.dragon = function (a) {
    var o = a[3] || {}, m = o.mood || '', f = o.c || '#59B45E', t = Toy('dragon', a, 22, { c: f, cdk: shade(f, -.28), clt: shade(f, .22) });
    var b = t.add('body'), h = t.add('head', [6, 210, 20], [0, 14, 0]), tail = t.add('tail', [-30, 46, -30]);
    if (!o.fly) t.add('feet');
    wings(t, 'wing', [o.fly ? 36 : 40, o.fly ? 140 : 128, -34], o.fly ? 8 : -6, o.fly ? 20 : 3, o.fly ? 5 : 1.6, o.fly ? 1.9 : 1.2);
    if (m === 'calm' || m === 'sleep') t.add('eyes_shut', null, null, null, h); else t.blink(h, 'eyes', 'eyes_shut');
    if (m === 'puff') t.add('mouth_puff', null, null, null, h);
    else t.add(m === 'hic' ? 'mouth_hic' : m === 'sad' ? 'mouth_sad' : m === 'laugh' ? 'mouth_laugh' : 'mouth', null, null, null, h);
    if (m !== 'puff') t.add('blush', null, null, null, h);
    t.swing(tail, 'y', 6, 1.4); t.swing(h, 'z', m === 'laugh' ? 4 : 2, m === 'laugh' ? 8 : 1.2); t.breathe(b, .014);
    return t.done({ s: a[2] * 1.18, r: 90, h: 300, place: o.fly ? 'air' : 'ground' });
  };
  W.reindeer = function (a) {
    var o = a[3] || {}, f = o.c || o.fur || '#A8714A', t = Toy('reindeer', a, 62, { fur: f, nose: o.nose || '#3A2438' });
    var b = t.add('body'), h = t.add('head', [0, 198, 88], [0, -26, 0]);
    t.add(o.fly ? 'legs_fly' : 'legs');
    t.swing(h, 'x', 3, 1.6); t.breathe(b);
    if (o.fly) { t.body.rotation.order = 'YXZ'; t.swing(t.body, 'x', 3, 3.4); }
    return t.done({ r: 60, h: 276, place: o.fly ? 'air' : 'ground' });
  };
  W.sleigh = function (a) {
    var o = a[3] || {}, t = Toy('sleigh', a, 68);
    t.add('body');
    if (o.sack) t.add('sack', [0, 72, -76], [0, -50, 0], 1.05);
    /* St Nicholas sits here (root space, so outside the turn): LH.figure(LH.PEOPLE.stnick, {s: .62, pose, mood}) */
    var c = Math.cos(68 * D), s = Math.sin(68 * D), z = 26;
    return t.done({ r: 110, h: 178, seat: o.nick ? { x: s * z, y: 40, z: c * z, s: .62, yaw: 30, pose: o.pose || 'wave', mood: o.mood || 'laugh' } : null });
  };
  /* glows a little, and keeps its colour (the _glow flag burns out to white) */
  function lit(m) { m = m.clone(); m.emissive = m.color.clone(); m.emissiveIntensity = .5; return m; }
  W.starFriend = function (a) {
    var o = a[3] || {}, m = o.mood, t = Toy('starFriend', a, 0);
    t.add('body'); t.add('mouth' + (m === 'wow' || m === 'sad' ? '_' + m : ''));
    if (m === 'sleep') t.add('eyes_sleep'); else t.blink(t.body, 'eyes', 'eyes_sleep');
    t.body.traverse(function (n) { if (n.isMesh && n.material.name.indexOf('#FFD84E') === 0) n.material = W.starFriend.m || (W.starFriend.m = lit(n.material)); });
    t.swing(t.body, 'z', 5, 1.6);
    return t.done({ s: (a[2] || 60) / 100, flip: false, place: 'air', r: 36, h: 100, light: [{ x: 0, y: 0, z: 60, color: '#FFE9A0', power: 1.4, reach: 520 }] });
  };
  W.nest = function (a) {
    var o = a[3] || {}, t = Toy('nest', a, 0);
    t.add('body');
    if (o.egg) t.swing(t.add('egg'), 'z', 2.2, 3);
    if (o.shells) t.add('shells');
    return t.done({ flip: false, r: 66, h: o.egg ? 84 : 34 });
  };
})();
