/* lh-toon.js: Cartoons (2026-12-11). Every book plays as an animated cartoon, "rigged" from the book itself. No AI.

   How a page becomes a scene: LH.sceneSvg draws the page's picture with a hero hook (lh-scenes.js `o.heroHook`), so
   the hero is lifted out of the picture and a marker is left where they were drawn. The picture is cut at the marker
   into layers (what is behind the hero, what is in front: a bed quilt, a window sill, an animal the hero rides), each
   layer is drawn once onto a canvas, and every frame puts the layers back together with the hero in between, animated.
   So layering stays exactly as in the book, and the hero can walk, hop, wave, blink and talk inside their own picture.

   The automatic direction reads the book: the hero's pose in the picture picks the action (walk -> walks, cheer ->
   hops, wave -> waves, sleep -> breathes with zzz, speech in quotes -> talks), the words pick an effect (snow, rain,
   hearts, confetti, leaves, bubbles, stars, sparkles), and the camera and transitions take turns. The owner can
   override any of it per scene (Cartoons.py saves the direction), add a speech bubble, and record a path by holding
   and dragging the hero while the scene plays (ToonyLoony's hold-to-record).

   Sound: the book's music bed (the shared R2 tracks, decoded into Web Audio so a video can record it), the parent's
   recorded voice where the book has one, otherwise the device's reading voice (watching only: a browser can't record
   that voice into a video), and small made-up sound effects (boing, whoosh, pop, chime).
   Video: canvas.captureStream + MediaRecorder, MP4 where the browser can, else WebM; Wide 16:9, Reel 9:16, Square 1:1.

   LH.toon.player(el, book, opts) -> controller. book = {story (with text), hero, voice, voiceBase}; opts: direction
   (object or JSON), shape, onShot(k), onPath(k, json), onEnd(). Plain JavaScript on purpose (client_code/lh.py). */
(function () {
  'use strict';
  function tr(s) { return window.LH && LH.t ? LH.t(s) : s; }  // words drawn on canvases, in the visitor's language
  var LH = window.LH = window.LH || {};
  var UI = window.UI;
  var T = LH.toon = {};
  var SW = 1000, SH = 700, TR = 0.5, INK = '#2B2350', PAPER = '#FFF8EC';
  T.SHAPES = { wide: [1280, 720], reel: [720, 1280], square: [1080, 1080] };
  T.MUSIC_BASE = function () { return (window.ARK_MEDIA_BASE || 'https://arkvital-media.addanapp.workers.dev/') + 'music/'; };
  T.MUSIC = ['small-and-grand-wonder', 'toulouse', 'bright-road', 'a-boy-and-his-friends', 'coming-home', 'a-moment'];

  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function lerp(a, b, p) { return a + (b - a) * p; }
  function ease(p) { p = clamp(p, 0, 1); return p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2; }
  function hash(i, k) { var x = Math.sin(i * 12.9898 + (k || 0) * 78.233) * 43758.5453; return x - Math.floor(x); }
  function clock(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function parseDir(d) {
    if (!d) return {};
    if (typeof d === 'string') { try { return JSON.parse(d) || {}; } catch (e) { return {}; } }
    return JSON.parse(JSON.stringify(d));
  }

  /* ------------------------------------------------------------------ cutting a picture at the hero */
  function mul(m, n) {
    return [m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
      m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5]];
  }
  function parseTf(s) {
    var m = [1, 0, 0, 1, 0, 0], re = /(matrix|translate|scale|rotate)\s*\(([^)]*)\)/g, x;
    while ((x = re.exec(s))) {
      var a = x[2].trim().split(/[\s,]+/).map(Number), n;
      if (x[1] === 'translate') n = [1, 0, 0, 1, a[0] || 0, a[1] || 0];
      else if (x[1] === 'scale') n = [a[0], 0, 0, a.length > 1 ? a[1] : a[0], 0, 0];
      else if (x[1] === 'rotate') {
        var r = a[0] * Math.PI / 180, c = Math.cos(r), sn = Math.sin(r);
        n = [c, sn, -sn, c, 0, 0];
        if (a.length > 2) n = mul(mul([1, 0, 0, 1, a[1], a[2]], n), [1, 0, 0, 1, -a[1], -a[2]]);
      } else n = a.slice(0, 6);
      m = mul(m, n);
    }
    return m;
  }
  var TAG = /<!--[\s\S]*?-->|<(\/?)([a-zA-Z][\w:.-]*)((?:[^>"']|"[^"]*"|'[^']*')*?)(\/?)>|\u0007H(\d+)\u0007/g;
  var DEFS = /<(clipPath|linearGradient|radialGradient|filter|pattern|mask)\b[^>]*>[\s\S]*?<\/\1>/g;
  /* svg with markers -> {layers: [svg ...], order: [slot index under each cut], slots (with .m = the transform)}.
     A layer is the text between two markers, with the tags still open at its start reopened and the ones still open
     at its end closed, so each layer is a whole SVG drawn exactly where it was. Later layers get every gradient and
     clip path again, because they are separate pictures. */
  T.split = function (svg, slots) {
    var stack = [], start = [], layers = [], order = [], last = 0, m;
    var defs = (svg.match(DEFS) || []).join('');
    TAG.lastIndex = 0;
    function piece(end, open) {
      var head = open.map(function (t) { return t.full; }).join('');
      if (layers.length && defs) head = head.replace(/^(<svg\b[^>]*>)/, '$1<defs>' + defs + '</defs>');
      return head + svg.slice(last, end) + stack.slice().reverse().map(function (t) { return '</' + t.name + '>'; }).join('');
    }
    while ((m = TAG.exec(svg))) {
      if (m[5] != null) {
        layers.push(piece(m.index, start));
        var tf = [1, 0, 0, 1, 0, 0];
        stack.forEach(function (t) { var a = /\btransform="([^"]*)"/.exec(t.attrs); if (a) tf = mul(tf, parseTf(a[1])); });
        var k = +m[5];
        if (slots[k]) slots[k].m = tf;
        order.push(k);
        start = stack.slice(); last = TAG.lastIndex;
      } else if (m[0].charAt(1) === '!') continue;
      else if (m[1]) stack.pop();
      else if (!m[4]) stack.push({ name: m[2], attrs: m[3], full: m[0] });
    }
    layers.push(piece(svg.length, start));
    return { layers: layers, order: order, slots: slots };
  };
  function geo(sl) {
    var o = sl.o, m = sl.m || [1, 0, 0, 1, 0, 0], x = o.x || 0, y = o.y || 0;
    var det = m[0] * m[3] - m[1] * m[2];
    return { x: m[0] * x + m[2] * y + m[4], y: m[1] * x + m[3] * y + m[5], s: (o.s || 1) * (Math.sqrt(Math.abs(det)) || 1),
      rot: o.rot || 0, flip: !!o.flip !== (det < 0), pose: o.pose || 'stand', mood: o.mood || 'happy', look: sl.look };
  }
  /* One picture with the hero lifted out. */
  T.capture = function (story, page, hero) {
    var slots = [];
    var svg = LH.sceneSvg(story, page, hero, { clip: LH.uid('tn'), heroHook: function (o, look) {
      slots.push({ o: o, look: look });
      return '\u0007H' + (slots.length - 1) + '\u0007';
    } });
    var cut = T.split(svg, slots);
    cut.slots = slots.map(geo);
    return cut;
  };
  /* The End scene: a sunny meadow with the hero waving in the middle. */
  function endCut(hero) {
    var C = LH.SC, s = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 700"><rect width="1000" height="700" fill="' + C.sky + '"/>' +
      '<ellipse cx="500" cy="720" rx="760" ry="330" fill="' + C.sky2 + '" opacity=".8"/><circle cx="500" cy="300" r="250" fill="#FFF3C4" opacity=".55"/>' +
      '<path d="M-10 520 Q260 430 520 500 T1010 480 L1010 710 L-10 710Z" fill="' + C.grass2 + '" stroke="' + LH.SOFT_INK + '" stroke-width="4"/>' +
      '<path d="M-10 590 Q300 530 600 575 T1010 560 L1010 710 L-10 710Z" fill="' + C.grass + '" stroke="' + LH.SOFT_INK + '" stroke-width="4"/>\u0007H0\u0007</svg>';
    var slots = [{ o: { x: 500, y: 650, s: 1.05, pose: 'wave', mood: 'laugh' }, look: hero.look }];
    var cut = T.split(s, slots);
    cut.slots = slots.map(geo);
    return cut;
  }

  /* ------------------------------------------------------------------ the automatic direction, read from the book */
  var QUOTE = /[“"]/;
  var FX_WORDS = [
    [/snow|frost|winter|christmas|sleigh|reindeer|chimney|stocking/i, 'snow'],
    [/\brain|puddle|storm|splash|umbrella|drip/i, 'rain'],
    [/\blove|\bhug|kiss|heart|friends/i, 'hearts'],
    [/hooray|hurray|cheer|party|celebrat|danc|clap|\bwon\b|\bwins?\b|feast|birthday/i, 'confetti'],
    [/\bleaf|leaves|autumn|forest|\bwoods?\b/i, 'leaves'],
    [/bubble|\bpond|river|\bsea\b|\blake|\bbath|swim|water/i, 'bubbles'],
    [/night|\bmoon|\bstars?\b|dream|twinkl/i, 'stars'],
    [/magic|wish|sparkl|fairy|\bgold|shin|treasure|giant/i, 'sparkle']
  ];
  T.autoFx = function (text, act) {
    if (act === 'sleep') return 'zzz';
    for (var i = 0; i < FX_WORDS.length; i++) if (FX_WORDS[i][0].test(text)) return FX_WORDS[i][1];
    return 'none';
  };
  T.autoAct = function (g, text) {
    if (!g) return 'still';
    var p = g.pose, m = g.mood;
    if (p === 'sleep' || m === 'sleep') return 'sleep';
    if (g.rot) return 'bob';
    if (p === 'walk') return 'walk';
    if (p === 'run') return 'run';
    if (p === 'cheer') return 'hop';
    if (p === 'wave') return 'wave';
    if (QUOTE.test(text) || p === 'hips' || p === 'shrug' || p === 'point') return 'talk';
    return 'bob';
  };
  var CAMS = ['in', 'right', 'out', 'left'];
  T.autoCam = function (i, act, g) {
    if (!g) return i % 2 ? 'left' : 'right';
    if (act === 'walk' || act === 'run') return 'follow';
    return CAMS[i % 4];
  };
  T.autoTr = function (i) { return i === 0 ? 'fade' : (i % 3 === 2 ? 'wipe' : 'iris'); };

  /* The shots: the title (cover), one per story page, The End. Durations follow the words (or the recording). */
  T.plan = function (book, dir) {
    dir = dir || {};
    var st = book.story, hero = book.hero, user = dir.shots || {}, voice = book.voice || {}, shots = [], t = 0;
    var narr = dir.narrator || 'mine';
    function add(s) { s.start = t; t += s.dur; s.k = shots.length; shots.push(s); return s; }
    var title = LH.title(st, hero), rec0 = narr === 'mine' && voice['0'], recEnd = narr === 'mine' && voice[String(st.text.length + 2)];
    add({ kind: 'title', text: title, speech: title, cut: T.capture(st, 'cover', hero), dur: rec0 && rec0.seconds ? clamp(rec0.seconds + 1.2, 4.6, 20) : 4.6,
      act: 'wave', cam: 'in', fx: 'sparkle', tr: 'cut', rec: rec0 || null });
    for (var i = 0; i < st.text.length; i++) {
      var text = LH.fill(st.text[i], hero), cut = T.capture(st, i, hero), g = cut.slots[0] || null;
      var words = text.split(/\s+/).length, rec = narr === 'mine' && voice[String(i + 2)];
      var dur = clamp(1.8 + words / 2.7, 4.5, 18);
      if (rec && rec.seconds) dur = clamp(rec.seconds + 1.4, 3.5, 60);
      var act = T.autoAct(g, text);
      var auto = { act: act, cam: T.autoCam(i, act, g), fx: T.autoFx(text, act), tr: T.autoTr(i) };
      var u = user[String(i)] || {}, s = { kind: 'page', i: i, text: text, speech: LH.speakable(text), cut: cut, dur: dur, auto: auto,
        quote: QUOTE.test(text), say: u.say || '', path: u.path && u.path.length ? u.path : null, rec: rec || null, user: !!user[String(i)] };
      ['act', 'cam', 'fx', 'tr'].forEach(function (k) { s[k] = u[k] && u[k] !== 'auto' ? u[k] : auto[k]; });
      if (!g) s.act = 'still';
      if (s.act === 'sleep' && s.fx === 'none') s.fx = 'zzz';
      add(s);
    }
    add({ kind: 'end', text: tr('The End'), speech: tr('The End.'), cut: endCut(hero || { look: null }), dur: recEnd && recEnd.seconds ? clamp(recEnd.seconds + 1.5, 5.2, 20) : 5.2,
      act: 'wave', cam: 'out', fx: 'confetti', tr: 'iris', rec: recEnd || null });
    // sound effects at fixed moments, so watching and the video sound the same
    shots.forEach(function (s) {
      s.events = [];
      if (s.kind !== 'page') s.events.push([0.25, 'chime']);
      if (s.act === 'hop' && !s.path) for (var e = 0.2; e < s.dur - TR; e += 1.1) s.events.push([e, 'boing']);
      if (s.say) s.events.push([0.6, 'pop']);
      var nx = shots[s.k + 1];
      if (nx && (nx.tr === 'iris' || nx.tr === 'wipe')) s.events.push([s.dur - TR, 'whoosh']);
    });
    return { shots: shots, total: t };
  };

  /* ------------------------------------------------------------------ pictures onto canvases */
  /* A picture loaded as an image must be strict XML: an attribute written twice (fine inside a page) breaks it. */
  function xmlSafe(svg) {
    return svg.replace(/<([a-zA-Z][\w:.-]*)((?:\s+[\w:.-]+="[^"]*")+)(\s*\/?)>/g, function (all, tag, attrs, end) {
      var seen = {}, out = attrs.replace(/\s+([\w:.-]+)="[^"]*"/g, function (a, name) { if (seen[name]) return ''; seen[name] = 1; return a; });
      return out === attrs ? all : '<' + tag + out + end + '>';
    });
  }
  T.xmlSafe = xmlSafe;
  function raster(svg, w, h) {
    svg = xmlSafe(svg);
    return new Promise(function (res, rej) {
      var img = new Image(), url = URL.createObjectURL(new Blob([svg.replace(/^<svg\b/, '<svg width="' + w + '" height="' + h + '"')], { type: 'image/svg+xml' }));
      img.onload = function () {
        var c = document.createElement('canvas');
        c.width = w; c.height = h;
        c.getContext('2d').drawImage(img, 0, 0, w, h);
        URL.revokeObjectURL(url);
        res(c);
      };
      img.onerror = function () { URL.revokeObjectURL(url); rej(new Error('picture')); };
      img.src = url;
    });
  }
  function figSvg(look, pose, mood) {
    var top = LH.headY(look) - 200, vb = [-230, top, 460, 50 - top];
    return { vb: vb, svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + vb.join(' ') + '">' + LH.soften(LH.figure(look, { pose: pose, mood: mood })) + '</svg>' };
  }

  /* ------------------------------------------------------------------ the hero's moves */
  function tri(dist, amp) {
    var ph = ((dist % (4 * amp)) + 4 * amp) % (4 * amp);
    if (ph < amp) return { v: ph, dir: 1 };
    if (ph < 3 * amp) return { v: 2 * amp - ph, dir: -1 };
    return { v: ph - 4 * amp, dir: 1 };
  }
  function along(path, u) {
    if (u <= path[0][0]) return { x: path[0][1], y: path[0][2], vx: 0, v: 0 };
    for (var i = 1; i < path.length; i++) {
      if (path[i][0] >= u) {
        var a = path[i - 1], b = path[i], d = Math.max(.001, b[0] - a[0]), p = (u - a[0]) / d;
        var vx = (b[1] - a[1]) / d, vy = (b[2] - a[2]) / d;
        return { x: lerp(a[1], b[1], p), y: lerp(a[2], b[2], p), vx: vx, v: Math.sqrt(vx * vx + vy * vy) };
      }
    }
    var l = path[path.length - 1];
    return { x: l[1], y: l[2], vx: 0, v: 0 };
  }
  var DANCE = ['cheer', 'hips', 'wave', 'shrug'];
  /* Where and how the hero is at time u of a shot (ua = the animation clock, which keeps running while a voice
     finishes). Returns {x, y, lift, sc, sx, sy, rot, face, pose, mood, talk}. */
  T.heroAt = function (shot, g, u, ua, main, drag) {
    var act = main ? shot.act : 'bob', s = g.s, x = g.x, y = g.y, lift = 0, rot = 0, sx = 1, sy = 1, face = 1, pose = g.pose, mood = g.mood, moving = 0, sc = s;
    var path = main ? (drag || shot.path) : null;
    if (path && path.length) {
      var q = along(path, u);
      x = q.x; y = q.y; moving = q.v;
      if (Math.abs(q.vx) > 12) face = q.vx < 0 ? -1 : 1;
      sc = s * clamp(1 + (y - g.y) / SH * .9, .55, 1.6);  // nearer the bottom = nearer the camera
    }
    if (act === 'walk' || act === 'run') {
      if (!path) {
        var sp = act === 'run' ? 150 : 70, d = tri(ua * sp, act === 'run' ? 200 : 120);
        x = clamp(x + d.v, 60, 940); face = d.dir; moving = sp;
      }
    } else if (act === 'bob' || act === 'talk') {
      lift = Math.abs(Math.sin(ua * 2.4)) * 5 * s; rot = Math.sin(ua * 1.7) * (act === 'talk' ? 3 : 2);
    } else if (act === 'hop') {
      var hp = ((ua - .2) % 1.1 + 1.1) % 1.1;
      if (ua >= .2 && hp < .6) { lift = Math.sin(hp / .6 * Math.PI) * 95 * s; pose = 'cheer'; }
      else if (ua >= .2 && hp < .72) { sy = .9; sx = 1.08; }
    } else if (act === 'wave') {
      pose = Math.floor(ua / .3) % 2 ? 'point' : 'wave';
      if (g.pose === 'cheer') pose = Math.floor(ua / .3) % 2 ? 'wave' : 'cheer';
      lift = Math.abs(Math.sin(ua * 2)) * 3 * s;
    } else if (act === 'cheer') {
      pose = 'cheer'; lift = Math.abs(Math.sin(ua * Math.PI / .6)) * 30 * s;
    } else if (act === 'dance') {
      var b = Math.floor(ua / .4);
      pose = DANCE[b % 4]; rot = (b % 2 ? 8 : -8); lift = Math.abs(Math.sin(ua * Math.PI / .4)) * 16 * s; face = b % 4 < 2 ? 1 : -1;
    } else if (act === 'spin') {
      var c = Math.cos(ua * 4.2);
      sx = Math.max(.12, Math.abs(c)); face = c < 0 ? -1 : 1; pose = 'cheer'; lift = 10 * s * Math.abs(Math.sin(ua * 4.2));
    } else if (act === 'sleep') {
      mood = 'sleep'; sy = 1 + Math.sin(ua * 1.6) * .025;
    }
    if (moving > 15 && act !== 'hop' && act !== 'spin' && act !== 'dance' && act !== 'sleep') {
      var step = act === 'run' || moving > 160 ? .15 : .24;
      pose = Math.floor(ua / step) % 2 ? 'walk' : 'stand';
      lift += Math.abs(Math.sin(ua * Math.PI / step)) * 7 * s;
      if (act === 'run' || moving > 160) rot += 5 * face;
    }
    var bubble = main && shot.say && u > .6 && u < shot.dur - .5;
    var talk = main && mood !== 'sleep' && (act === 'talk' || bubble || (shot.quote && u > shot.dur * .2 && u < shot.dur * .8));
    if (mood !== 'sleep') {
      if (talk && Math.floor(ua / .14) % 2) mood = g.mood === 'wow' ? 'happy' : 'wow';
      else if (ua % 3.1 > 2.97) mood = 'sleep';  // a blink
    }
    return { x: x, y: y, lift: lift, sc: sc, sx: sx, sy: sy, rot: rot, face: face, pose: pose, mood: mood, talk: talk, bubble: bubble, moving: moving };
  };

  /* ------------------------------------------------------------------ effects (worked out from the time alone, so
     scrubbing and the video look the same as watching) */
  function heart(c, x, y, r) {
    c.beginPath(); c.moveTo(x, y + r * .9);
    c.bezierCurveTo(x - r * 1.6, y - r * .2, x - r * .7, y - r * 1.4, x, y - r * .5);
    c.bezierCurveTo(x + r * .7, y - r * 1.4, x + r * 1.6, y - r * .2, x, y + r * .9); c.fill();
  }
  function sparkle(c, x, y, r) {
    c.beginPath(); c.moveTo(x, y - r); c.quadraticCurveTo(x, y, x + r, y); c.quadraticCurveTo(x, y, x, y + r);
    c.quadraticCurveTo(x, y, x - r, y); c.quadraticCurveTo(x, y, x, y - r); c.fill();
  }
  var CONF = ['#EF5A36', '#FFC93C', '#4EA8F5', '#3DBE8B', '#FF8FB8', '#8A6BD8'];
  T.drawFx = function (c, kind, u, W, H, head) {
    var k = Math.min(W, H) / 720, i, n;
    c.save();
    if (kind === 'snow') {
      c.fillStyle = '#FFFFFF';
      for (i = 0; i < 80; i++) {
        var sp = 30 + hash(i, 2) * 50, x = hash(i, 1) * W + Math.sin(u * .9 + i) * 18 * k, y = ((hash(i, 3) * (H + 40) + u * sp * k) % (H + 40)) - 20;
        c.globalAlpha = .55 + hash(i, 4) * .45; c.beginPath(); c.arc(x, y, (2 + hash(i, 5) * 3.5) * k, 0, 7); c.fill();
      }
    } else if (kind === 'rain') {
      c.strokeStyle = '#7FC8F8'; c.lineWidth = 2.4 * k; c.lineCap = 'round';
      for (i = 0; i < 90; i++) {
        var rx = (hash(i, 1) * (W + 200) + u * 160 * k) % (W + 200) - 100, ry = ((hash(i, 2) * (H + 60) + u * (520 + hash(i, 3) * 200) * k) % (H + 60)) - 30;
        c.globalAlpha = .45 + hash(i, 4) * .35; c.beginPath(); c.moveTo(rx, ry); c.lineTo(rx - 6 * k, ry - 22 * k); c.stroke();
      }
    } else if (kind === 'leaves') {
      for (i = 0; i < 18; i++) {
        var lx = hash(i, 1) * W + Math.sin(u * 1.3 + i * 2) * 40 * k, ly = ((hash(i, 2) * (H + 60) + u * (40 + hash(i, 3) * 40) * k) % (H + 60)) - 30;
        c.save(); c.translate(lx, ly); c.rotate(u * 1.6 + i); c.fillStyle = ['#FF9A3C', '#EF5A36', '#FFC93C', '#8ED37A'][i % 4];
        c.beginPath(); c.ellipse(0, 0, 11 * k, 5 * k, 0, 0, 7); c.fill(); c.restore();
      }
    } else if (kind === 'sparkle' || kind === 'stars') {
      n = kind === 'stars' ? 34 : 22;
      for (i = 0; i < n; i++) {
        var tw = .5 + .5 * Math.sin(u * (2 + hash(i, 3) * 2.5) + i * 1.7);
        var sxp = hash(i, 1) * W, syp = (kind === 'stars' ? hash(i, 2) * .55 : hash(i, 2) * .9) * H;
        c.globalAlpha = .25 + tw * .75; c.fillStyle = i % 3 ? '#FFE9A8' : '#FFFFFF';
        sparkle(c, sxp, syp, (kind === 'stars' ? 5 : 8) * k * (.5 + tw));
      }
    } else if (kind === 'hearts' && head) {
      for (i = 0; i < 9; i++) {
        var hp = ((u + i * .37) % 3.3) / 3.3, hx = head[0] + Math.sin(hp * 6 + i) * 40 * k + (hash(i, 1) - .5) * 120 * k, hy = head[1] - hp * H * .45;
        c.globalAlpha = Math.sin(hp * Math.PI); c.fillStyle = i % 2 ? '#FF8FB8' : '#EF5A36'; heart(c, hx, hy, (9 + hash(i, 2) * 8) * k);
      }
    } else if (kind === 'confetti') {
      for (i = 0; i < 90; i++) {
        var cx = hash(i, 1) * W + Math.sin(u * 2 + i) * 20 * k, cy = ((hash(i, 2) * H * .6 - H * .65 + u * (120 + hash(i, 3) * 120) * k) % (H + 60) + H + 60) % (H + 60) - 30;
        c.save(); c.translate(cx, cy); c.rotate(u * 3 + i); c.scale(1, Math.cos(u * 5 + i)); c.fillStyle = CONF[i % CONF.length];
        c.fillRect(-6 * k, -3.5 * k, 12 * k, 7 * k); c.restore();
      }
    } else if (kind === 'bubbles') {
      c.strokeStyle = '#FFFFFF'; c.lineWidth = 2.5 * k;
      for (i = 0; i < 22; i++) {
        var bx = hash(i, 1) * W + Math.sin(u * 1.5 + i) * 16 * k, by = H + 30 - ((hash(i, 2) * (H + 60) + u * (50 + hash(i, 3) * 50) * k) % (H + 60));
        var br = (6 + hash(i, 4) * 12) * k;
        c.globalAlpha = .7; c.fillStyle = 'rgba(191,229,255,.35)'; c.beginPath(); c.arc(bx, by, br, 0, 7); c.fill(); c.stroke();
        c.beginPath(); c.arc(bx - br * .35, by - br * .35, br * .22, 0, 7); c.fillStyle = '#FFFFFF'; c.fill();
      }
    } else if (kind === 'zzz' && head) {
      c.fillStyle = '#FFFFFF'; c.strokeStyle = INK; c.lineWidth = 5 * k; c.lineJoin = 'round';
      for (i = 0; i < 3; i++) {
        var zp = ((u + i * .9) % 2.7) / 2.7;
        c.globalAlpha = Math.sin(zp * Math.PI); c.font = '800 ' + Math.round((26 + i * 6) * k) + 'px "Baloo 2", Nunito, sans-serif';
        var zx = head[0] + 30 * k + zp * 70 * k, zy = head[1] - 20 * k - zp * 110 * k;
        c.strokeText('z', zx, zy); c.fillText('z', zx, zy);
      }
    }
    c.restore();
  };

  /* ------------------------------------------------------------------ words on the canvas */
  function wrap(c, text, maxW) {
    var words = String(text).split(/\s+/), lines = [], line = '';
    words.forEach(function (w) {
      var test = line ? line + ' ' + w : w;
      if (c.measureText(test).width > maxW && line) { lines.push(line); line = w; } else line = test;
    });
    if (line) lines.push(line);
    return lines;
  }
  function round(c, x, y, w, h, r) {
    c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
  }
  /* Captions: the page's words at the bottom, a few lines at a time, the words already read in bright white. */
  function captions(c, text, p, W, H) {
    var k = Math.min(W, H) / 720, size = Math.round((W > H ? 27 : 30) * k), pad = 16 * k, maxW = W * (W > H ? .78 : .86);
    c.save();
    c.font = '700 ' + size + 'px Nunito, sans-serif';
    var lines = wrap(c, text.replace(/\s*\n\s*/g, ' '), maxW), per = 3, pages = Math.ceil(lines.length / per);
    var pg = Math.min(pages - 1, Math.floor(p * pages)), show = lines.slice(pg * per, pg * per + per);
    var total = text.split(/\s+/).length, said = Math.floor(p * total * 1.08), before = 0;
    for (var j = 0; j < pg * per; j++) before += lines[j].split(/\s+/).length;
    var lh = size * 1.32, boxH = show.length * lh + pad * 2, boxW = 0;
    show.forEach(function (l) { boxW = Math.max(boxW, c.measureText(l).width); });
    boxW += pad * 2.4;
    var bx = (W - boxW) / 2, by = H - boxH - (W > H ? 26 : 90) * k;
    c.globalAlpha = .82; c.fillStyle = INK; round(c, bx, by, boxW, boxH, 18 * k); c.fill();
    c.globalAlpha = 1; c.textBaseline = 'middle'; c.textAlign = 'left';
    show.forEach(function (l, li) {
      var ws = l.split(' '), x = (W - c.measureText(l).width) / 2, yy = by + pad + lh * (li + .5);
      ws.forEach(function (w, wi) {
        c.fillStyle = before < said ? '#FFFFFF' : 'rgba(255,255,255,.58)';
        c.fillText(w, x, yy); x += c.measureText(w + ' ').width; before++;
      });
    });
    c.restore();
  }
  function bubble(c, text, hx, hy, u, W, H) {
    var k = Math.min(W, H) / 720, size = Math.round(28 * k), pad = 16 * k;
    c.save();
    c.font = '700 ' + size + 'px "Baloo 2", Nunito, sans-serif';
    var lines = wrap(c, text, W * .4), lh = size * 1.18, w = 0;
    lines.forEach(function (l) { w = Math.max(w, c.measureText(l).width); });
    w += pad * 2; var h = lines.length * lh + pad * 1.4;
    var bx = clamp(hx - w / 2 + 40 * k, 10 * k, W - w - 10 * k), by = clamp(hy - h - 50 * k, 10 * k, H - h - 10 * k);
    var pop = clamp((u - .6) / .18, 0, 1), sc = pop < 1 ? .6 + .5 * Math.sin(pop * Math.PI * .75) : 1;
    c.translate(bx + w / 2, by + h); c.scale(sc, sc); c.translate(-(bx + w / 2), -(by + h));
    c.fillStyle = '#FFFFFF'; c.strokeStyle = INK; c.lineWidth = 4 * k; c.lineJoin = 'round';
    round(c, bx, by, w, h, 20 * k); c.fill(); c.stroke();
    var tx = clamp(hx, bx + 24 * k, bx + w - 24 * k);
    c.beginPath(); c.moveTo(tx - 14 * k, by + h - 2 * k); c.lineTo(clamp(hx, tx - 40 * k, tx + 40 * k), hy - 8 * k); c.lineTo(tx + 14 * k, by + h - 2 * k);
    c.fill(); c.stroke();
    c.fillRect(tx - 12 * k, by + h - 7 * k, 24 * k, 8 * k);
    c.fillStyle = INK; c.textAlign = 'center'; c.textBaseline = 'middle';
    lines.forEach(function (l, i) { c.fillText(l, bx + w / 2, by + pad * .7 + lh * (i + .5)); });
    c.restore();
  }
  function bigText(c, text, x, y, size, maxW, u, fill) {
    c.save();
    c.font = '800 ' + size + 'px "Baloo 2", Nunito, sans-serif';
    var lines = wrap(c, text, maxW);
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    lines.forEach(function (l, li) {
      var p = clamp((u - .2 - li * .18) / .45, 0, 1), drop = (1 - ease(p)) * -size * 1.4, yy = y + (li - (lines.length - 1) / 2) * size * 1.08 + drop;
      c.globalAlpha = p;
      c.lineWidth = size * .22; c.strokeStyle = INK; c.strokeText(l, x, yy);
      c.fillStyle = fill || '#FFC93C'; c.fillText(l, x, yy);
    });
    c.restore();
  }

  /* ------------------------------------------------------------------ sound */
  var A = { ac: null, master: null, bufs: {}, live: [], music: null, musicGain: null, dest: null, muted: false };
  function ac() {
    if (A.ac) return A.ac;
    var C = window.AudioContext || window.webkitAudioContext;
    if (!C) return null;
    try { A.ac = new C(); A.master = A.ac.createGain(); A.master.connect(A.ac.destination); } catch (e) { A.ac = null; }
    return A.ac;
  }
  function decode(buf) {
    return new Promise(function (res, rej) { try { ac().decodeAudioData(buf, res, rej); } catch (e) { rej(e); } });
  }
  function loadBuf(url) {
    if (!A.bufs[url]) A.bufs[url] = fetch(url).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); }).then(decode);
    A.bufs[url].catch(function () { delete A.bufs[url]; });
    return A.bufs[url];
  }
  function stopLive() {
    A.live.forEach(function (n) { try { n.stop(); } catch (e) {} });
    A.live = []; A.music = null;
  }
  function tone(type, f0, f1, dur, vol, delay) {
    var c = ac(); if (!c) return;
    var t0 = c.currentTime + (delay || 0), o = c.createOscillator(), g = c.createGain();
    o.type = type; o.frequency.setValueAtTime(f0, t0); o.frequency.exponentialRampToValueAtTime(f1, t0 + dur);
    g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(vol, t0 + .02); g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g); g.connect(A.master); o.start(t0); o.stop(t0 + dur + .05);
  }
  function noise(dur, f0, f1, vol) {
    var c = ac(); if (!c) return;
    var n = Math.floor(c.sampleRate * dur), b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0);
    for (var i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.sin(i / n * Math.PI);
    var s = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain();
    s.buffer = b; f.type = 'bandpass'; f.Q.value = 1.2;
    f.frequency.setValueAtTime(f0, c.currentTime); f.frequency.exponentialRampToValueAtTime(f1, c.currentTime + dur);
    g.gain.value = vol; s.connect(f); f.connect(g); g.connect(A.master); s.start();
  }
  T.sfx = function (kind) {
    if (!ac()) return;
    if (kind === 'boing') tone('sine', 180, 520, .28, .22);
    else if (kind === 'pop') tone('triangle', 900, 300, .09, .25);
    else if (kind === 'whoosh') noise(.45, 400, 2400, .35);
    else if (kind === 'chime') { tone('sine', 880, 880, .7, .12); tone('sine', 1320, 1320, .8, .09, .12); tone('sine', 1760, 1760, .9, .06, .24); }
  };

  /* ------------------------------------------------------------------ the player */
  var PLAY = '<path d="M7.5 5.5v13l11-6.5z"/>', PAUSE = '<rect x="6.5" y="5.5" width="3.6" height="13" rx="1.2"/><rect x="13.9" y="5.5" width="3.6" height="13" rx="1.2"/>';
  function svgIcon(body) { return '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true">' + body + '</svg>'; }
  T.videoType = function () {
    if (!window.MediaRecorder) return '';
    var types = ['video/mp4;codecs=avc1.42E01F,mp4a.40.2', 'video/mp4;codecs=avc1,mp4a.40.2', 'video/mp4', 'video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];
    for (var i = 0; i < types.length; i++) { try { if (MediaRecorder.isTypeSupported(types[i])) return types[i]; } catch (e) {} }
    return '';
  };
  T.canExport = function () {
    var c = document.createElement('canvas');
    return !!(T.videoType() && c.captureStream);
  };

  T.player = function (el, book, opts) {
    opts = opts || {};
    var dir = parseDir(opts.direction), shape = T.SHAPES[opts.shape || dir.shape] ? (opts.shape || dir.shape) : 'wide';
    var hero = book.hero || LH.GENERIC, plan, W, H, t = 0, playing = false, raf = 0, lastWall = 0, cur = -1, hold = 0;
    var assets = {}, figs = {}, R = 1.6, ready = {}, rec = null, exporting = null, holdSpeech = false, speakingShot = -1, destroyed = false;
    var muted = UI && UI.store ? UI.store.get('toonMuted', false) === true : false;
    var armed = -1, drag = null;

    el.innerHTML = '<div class="tn" tabindex="-1"><div class="tn-stage"><canvas class="tn-canvas" role="img" aria-label="' + UI.esc(LH.title(book.story, hero)) + ', a cartoon"></canvas>' +
      '<button type="button" class="tn-big" data-tn="toggle" aria-label="Play the cartoon">' + svgIcon(PLAY) + '</button>' +
      '<div class="tn-hint" hidden></div>' +
      '<button type="button" class="tn-exit ui-btn sm" data-tn="full">' + UI.icon('shrink') + '<span>Exit full screen</span></button>' +
      '<div class="tn-cap" aria-hidden="true"></div></div>' +
      '<div class="tn-bar"><button type="button" class="ui-btn sm icon tn-play" data-tn="toggle" aria-label="Play">' + svgIcon(PLAY) + '</button>' +
      '<span class="tn-time">0:00</span><input class="tn-scrub" type="range" min="0" max="1000" value="0" aria-label="Where in the cartoon">' +
      '<button type="button" class="ui-btn sm icon tn-sound" data-tn="sound" aria-label="Sound" aria-pressed="' + !muted + '">' + UI.icon('volume') + '</button>' +
      '<button type="button" class="ui-btn sm icon" data-tn="full" aria-label="Full screen">' + UI.icon('expand') + '</button></div>' +
      '<div class="tn-strip" role="list" aria-label="Scenes"></div></div>';
    var root = el.querySelector('.tn'), canvas = el.querySelector('canvas'), ctx = canvas.getContext('2d');
    var scrub = el.querySelector('.tn-scrub'), timeEl = el.querySelector('.tn-time'), hint = el.querySelector('.tn-hint'), strip = el.querySelector('.tn-strip');
    var capEl = el.querySelector('.tn-cap'), capShot = -1, capSaid = -1, shownPlaying = null;
    /* Captions on screen (2026-12-18, the user's ask): the page's words sit in a band under the picture, never on top of
       the action; the words already read turn bright. Only a downloaded video has them drawn into the picture. */
    function setCap(k, s, p) {
      capEl.hidden = dir.captions === false;
      var on = dir.captions !== false && armed < 0 && s.kind === 'page';
      if (!on) { if (capShot !== -2) { capEl.innerHTML = ''; capShot = -2; capSaid = -1; } return; }
      if (capShot !== k) {
        capEl.innerHTML = '<p>' + s.text.replace(/\s*\n\s*/g, ' ').split(/\s+/).map(function (w) { return '<span>' + UI.esc(w) + '</span>'; }).join(' ') + '</p>';
        capShot = k; capSaid = -1;
      }
      var ws = capEl.firstChild.children, said = Math.min(ws.length, Math.floor(p * ws.length * 1.08));
      if (said === capSaid) return;
      for (var i = 0; i < ws.length; i++) ws[i].classList.toggle('said', i < said);
      capSaid = said;
    }

    function setShape(s) {
      shape = T.SHAPES[s] ? s : 'wide';
      W = T.SHAPES[shape][0]; H = T.SHAPES[shape][1];
      canvas.width = W; canvas.height = H;
      root.setAttribute('data-shape', shape);
      var a = W / H, bw = Math.min(SW, SH * a);
      var r = clamp(W / bw * 1.3, 1.2, 2.2);
      if (Math.abs(r - R) > .05) { R = r; drop(-99); figs = {}; }
    }
    function drop(keep) {
      Object.keys(assets).forEach(function (k) {
        if (Math.abs(+k - keep) > 1) { if (assets[k].stage) assets[k].stage.dispose(); assets[k].gone = true; (assets[k].layers || []).forEach(function (c) { c.width = 0; }); delete assets[k]; delete ready[k]; }
      });
    }
    function build() {
      plan = T.plan({ story: book.story, hero: hero, voice: book.voice }, dir);
      assets = {}; ready = {};
      strip.innerHTML = plan.shots.map(function (s) {
        var flat = !!(LH.bookFlat && LH.bookFlat(book));
        var pic = s.kind === 'end' ? LH.avatarSvg(hero.look, { pose: 'wave', mood: 'laugh', flat: flat }) :
          LH.sceneSvg(book.story, s.kind === 'title' ? 'cover' : s.i, hero, { clip: LH.uid('tt'), flat: flat });
        var label = s.kind === 'title' ? tr('Title') : s.kind === 'end' ? tr('The End') : tr('Scene ') + (s.i + 1);
        return '<button type="button" class="tn-shot' + (s.user ? ' directed' : '') + '" role="listitem" data-tn-shot="' + s.k + '" aria-label="' + label + '">' +
          '<span class="tn-thumb">' + pic + '</span><span class="tn-lab">' + (s.kind === 'page' ? (s.i + 1) : label) + '</span></button>';
      }).join('');
      t = clamp(t, 0, plan.total - .01);
      capShot = -1;
      prep(shotAt(t));
    }
    function shotAt(tt) {
      for (var i = plan.shots.length - 1; i >= 0; i--) if (tt >= plan.shots[i].start) return i;
      return 0;
    }
    /* Draw a shot's layers and its hero's moves onto canvases (once; the nearest shots are kept). */
    function prep(k) {
      if (k < 0 || k >= plan.shots.length) return Promise.resolve();
      if (assets[k]) return assets[k].p;
      var s = plan.shots[k], w = Math.round(SW * R), h = Math.round(SH * R), a = assets[k] = { layers: [] };
      if (LH.lab3d && LH.lab3d.on() && !(LH.bookFlat && LH.bookFlat(book))) {  // 3D: the scene itself, lit and alive, instead of flat layers
        a.p = LH.lab3d.cartoon(book.story, s.kind === 'end' ? 'end' : s.kind === 'title' ? 'cover' : s.i, hero).then(function (st) {
          if (a.gone || destroyed) { st.dispose(); return; }
          a.stage = st; a.memo = []; ready[k] = true; drop(k);
        }, function (e) { console.error('cartoon scene', k, e); ready[k] = true; });
        return a.p;
      }
      a.p = Promise.all(s.cut.layers.map(function (svg) { return raster(svg, w, h); })).then(function (cs) {
        a.layers = cs;
        var need = [];
        s.cut.slots.forEach(function (g, j) {
          var poses = [g.pose, 'stand', 'walk'];
          if (j === 0) poses = poses.concat({ hop: ['cheer'], wave: ['wave', 'point', 'cheer'], cheer: ['cheer'], dance: DANCE, spin: ['cheer'] }[s.act] || []);
          poses.filter(function (p, i) { return poses.indexOf(p) === i; }).forEach(function (p) {
            [g.mood, 'sleep', g.mood === 'wow' ? 'happy' : 'wow'].forEach(function (m) { need.push(fig(g, p, m, true)); });
          });
        });
        return Promise.all(need);
      }).then(function () { ready[k] = true; drop(k); }, function (e) { console.error('cartoon scene', k, e); ready[k] = true; });
      return a.p;
    }
    function fig(g, pose, mood, wait) {
      var key = JSON.stringify(g.look) + '|' + g.s.toFixed(2) + '|' + pose + '|' + mood, f = figs[key];
      if (f && f.c) return wait ? Promise.resolve(f) : f;
      if (!f) {
        var d = figSvg(g.look, pose, mood), k = g.s * R * 1.25;
        f = figs[key] = { vb: d.vb, c: null };
        f.p = raster(d.svg, Math.max(8, Math.round(d.vb[2] * k)), Math.max(8, Math.round(d.vb[3] * k))).then(function (c) { f.c = c; return f; }, function () { return f; });
      }
      return wait ? f.p : null;
    }
    function headOf(a, g) { return [a.x, a.y - a.lift + (LH.headY(g.look) - 20) * a.sc]; }

    /* ---- the camera: a window onto the 1000 x 700 picture in the movie's shape */
    function camera(s, u, anchor) {
      var a = W / H, bw = Math.min(SW, SH * a), bh = bw / a, p = ease(u / s.dur), z = 1, cx = SW / 2, cy = SH / 2;
      var hx = anchor ? anchor[0] : SW / 2, hy = anchor ? anchor[1] : SH / 2, narrow = bw < SW * .9, cam = armed >= 0 ? 'still' : s.cam;
      if (narrow) cx = hx;  // tall and square movies keep the hero in the picture
      if (cam === 'in') { z = lerp(1, 1.3, p); cx = lerp(cx, hx, p); cy = lerp(cy, hy, p); }
      else if (cam === 'out') { z = lerp(1.3, 1, p); cx = lerp(hx, cx, p); cy = lerp(hy, cy, p); }
      else if (cam === 'left' || cam === 'right') {
        z = 1.16; var vw0 = bw / z, from = vw0 / 2, to = SW - vw0 / 2;
        if (cam === 'left') { var sw = from; from = to; to = sw; }
        cx = lerp(from, to, p); if (narrow) cx = lerp(cx, hx, .35);
      } else if (cam === 'follow') { z = 1.22; cx = hx; cy = hy; }
      var vw = bw / z, vh = bh / z;
      cx = clamp(cx, vw / 2, SW - vw / 2); cy = clamp(cy, vh / 2, SH - vh / 2);
      return { x: cx - vw / 2, y: cy - vh / 2, w: vw, h: vh, k: W / vw };
    }

    /* ---- one frame */
    function draw() {
      var k = shotAt(t), s = plan.shots[k], u = t - s.start, ua = u + hold;
      if (k !== cur) enter(k, u);
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      if (!ready[k]) {
        ctx.save(); ctx.fillStyle = PAPER; ctx.fillRect(0, 0, W, H);
        ctx.fillStyle = INK; ctx.font = '700 ' + Math.round(Math.min(W, H) / 24) + 'px Nunito, sans-serif'; ctx.textAlign = 'center';
        ctx.fillText('Getting the scene ready…', W / 2, H / 2); ctx.restore();
        prep(k);
        return false;
      }
      var a = assets[k], slots = s.cut.slots, moves = slots.map(function (g, j) { return T.heroAt(s, g, u, ua, j === 0, j === 0 && drag ? drag.path : null); });
      var m0 = moves[0], g0 = slots[0];
      var cam = camera(s, Math.min(u, s.dur), m0 ? [m0.x, m0.y - (s.kind === 'end' ? 210 : 150) * g0.s] : null);
      ctx.fillStyle = PAPER; ctx.fillRect(0, 0, W, H);
      if (a.stage) stage3d(a, s, slots, moves, cam, ua);
      ctx.setTransform(cam.k, 0, 0, cam.k, -cam.x * cam.k, -cam.y * cam.k);
      a.layers.forEach(function (layer, li) {
        ctx.drawImage(layer, 0, 0, SW, SH);
        var j = s.cut.order[li];
        if (j == null || !slots[j]) return;
        var g = slots[j], mv = moves[j], f = fig(g, mv.pose, mv.mood) || fig(g, g.pose, g.mood);
        if (!g.rot && mv.lift > 3) {
          ctx.save(); ctx.globalAlpha = .16 * clamp(1 - mv.lift / (140 * g.s), .2, 1); ctx.fillStyle = INK;
          ctx.beginPath(); ctx.ellipse(mv.x, mv.y - 2, 46 * mv.sc, 9 * mv.sc, 0, 0, 7); ctx.fill(); ctx.restore();
        }
        if (!f) return;
        ctx.save();
        ctx.translate(mv.x, mv.y - mv.lift);
        ctx.rotate((g.rot + mv.rot) * Math.PI / 180);
        var flip = (g.flip ? -1 : 1) * mv.face;
        ctx.scale(mv.sc * mv.sx * flip, mv.sc * mv.sy);
        ctx.drawImage(f.c, f.vb[0], f.vb[1], f.vb[2], f.vb[3]);
        ctx.restore();
      });
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      var head = null;
      if (m0) { var hw = headOf(m0, g0); head = [(hw[0] - cam.x) * cam.k, (hw[1] - cam.y) * cam.k]; }
      if (armed < 0 && s.fx && s.fx !== 'none') T.drawFx(ctx, s.fx, ua, W, H, head);
      if (s.kind === 'title') {
        var y0 = H * (W > H ? .06 : .08), bh = H * (W > H ? .36 : .27), gr = ctx.createLinearGradient(0, y0, 0, y0 + bh);
        gr.addColorStop(0, 'rgba(43,35,80,0)'); gr.addColorStop(.5, 'rgba(43,35,80,.32)'); gr.addColorStop(1, 'rgba(43,35,80,0)');
        ctx.save(); ctx.globalAlpha = clamp(u / .6, 0, 1); ctx.fillStyle = gr; ctx.fillRect(0, y0, W, bh); ctx.restore();
        bigText(ctx, s.text, W / 2, H * (W > H ? .23 : .21), Math.round(Math.min(W, H) * (W > H ? .085 : .1)), W * .86, u);
        bigText(ctx, tr('A Little Hero cartoon'), W / 2, H * (W > H ? .345 : .3), Math.round(Math.min(W, H) * .038), W * .8, u - .6, '#FFFFFF');
      } else if (s.kind === 'end') {
        bigText(ctx, tr('The End'), W / 2, H * .2, Math.round(Math.min(W, H) * .13), W * .9, u);
        bigText(ctx, book.story.source || '', W / 2, H * .33, Math.round(Math.min(W, H) * .03), W * .84, u - .7, '#FFFFFF');
        bigText(ctx, tr('Made with Little Hero App · littleheroapp.com'), W / 2, H - Math.min(W, H) * .05, Math.round(Math.min(W, H) * .026), W * .9, u - 1.2, '#FFFFFF');
      } else if (dir.captions !== false && armed < 0 && exporting) {
        captions(ctx, s.text, clamp((u - .3) / Math.max(1, s.dur - 1.2), 0, 1), W, H);  // a video carries its words
      }
      setCap(k, s, clamp((u - .3) / Math.max(1, s.dur - 1.2), 0, 1));
      if (m0 && m0.bubble && head) bubble(ctx, s.say, head[0], head[1] - 30 * Math.min(W, H) / 720, u, W, H);
      if (armed >= 0) recordOverlay(u, s);
      else transition(k, u, head);
      return true;
    }
    /* 3D: the same moves, acted by the model (it turns instead of flipping, and really walks). */
    function stage3d(a, s, slots, moves, cam, ua) {
      a.stage.tick(1.2 + ua);
      slots.forEach(function (g, j) {
        var q = a.stage.heroes[j], mv = moves[j], m = a.memo[j] || (a.memo[j] = { pose: null, at: 0, yaw: 0 });
        if (!q) return;
        var walks = mv.moving > 15 && s.act !== 'hop' && s.act !== 'spin' && s.act !== 'dance', pose = walks ? (q.o.pose === 'hold' ? 'hold' : 'stand') : mv.pose, fast = s.act === 'run' || mv.moving > 160;
        if (m.pose !== pose) { m.pose = pose; m.at = ua; }
        var d = Math.abs(ua - m.at), yaw = s.act === 'spin' ? ua * 240 : walks ? mv.face * 46 : s.act === 'dance' ? mv.face * 22 : 0;
        m.yaw = s.act === 'spin' ? yaw : m.yaw + (yaw - m.yaw) * .18;
        q.char.setPose(pose, d < .22 ? d / .22 : 1); q.char.setMood(mv.mood);
        q.char.walk(ua * (fast ? 15 : 9), walks ? 1 : 0);
        q.char.look(mv.talk ? Math.sin(ua * 2.1) * 10 : 0, mv.talk ? Math.sin(ua * 3.3) * 4 : 0);
        a.stage.put(q, { x: mv.x, y: mv.y, lift: walks ? 0 : mv.lift, rot: g.rot + (walks ? 0 : mv.rot), s: mv.sc, flip: g.flip, yaw: m.yaw, sx: s.act === 'spin' ? 1 : mv.sx, sy: mv.sy });
        q.char.idle(ua);
      });
      ctx.drawImage(a.stage.frame(W, H, { x: cam.x, y: cam.y, w: cam.w, h: cam.h }), 0, 0, W, H);
    }
    function recordOverlay(u, s) {
      var p = clamp(u / s.dur, 0, 1), k = Math.min(W, H) / 720;
      ctx.save(); ctx.fillStyle = 'rgba(239,90,54,.9)'; ctx.fillRect(0, 0, W * p, 8 * k);
      if (drag) { ctx.fillStyle = '#EF5A36'; ctx.beginPath(); ctx.arc(W - 26 * k, 30 * k, 10 * k * (1 + .2 * Math.sin(u * 8)), 0, 7); ctx.fill(); }
      ctx.restore();
    }
    /* iris (a closing circle on the hero), fade, wipe or cut between scenes */
    function transition(k, u, head) {
      var s = plan.shots[k], nx = plan.shots[k + 1], p = -1, kind = null, opening = false;
      if (u < TR && k > 0 && s.tr !== 'cut') { kind = s.tr; p = u / TR; opening = true; }
      else if (nx && u > s.dur - TR && nx.tr !== 'cut') { kind = nx.tr; p = (s.dur - u) / TR; }
      if (!kind) return;
      p = clamp(p, 0, 1);  // 0 = closed, 1 = open
      ctx.save();
      if (kind === 'iris') {
        var cx = head ? head[0] : W / 2, cy = head ? head[1] : H / 2, r = ease(p) * Math.hypot(Math.max(cx, W - cx), Math.max(cy, H - cy)) * 1.05;
        ctx.fillStyle = INK; ctx.beginPath(); ctx.rect(0, 0, W, H); ctx.arc(cx, cy, Math.max(0, r), 0, Math.PI * 2, true); ctx.fill('evenodd');
      } else if (kind === 'fade') {
        ctx.globalAlpha = 1 - ease(p); ctx.fillStyle = PAPER; ctx.fillRect(0, 0, W, H);
      } else if (kind === 'wipe') {
        var cover = (1 - ease(p)) * (W + H * .4), x0 = opening ? W - cover : 0;
        ctx.fillStyle = '#FFC93C'; ctx.beginPath();
        if (opening) { ctx.moveTo(W, 0); ctx.lineTo(x0, 0); ctx.lineTo(x0 - H * .4, H); ctx.lineTo(W, H); }
        else { ctx.moveTo(0, 0); ctx.lineTo(cover, 0); ctx.lineTo(cover - H * .4, H); ctx.lineTo(0, H); }
        ctx.closePath(); ctx.fill();
      }
      ctx.restore();
    }

    /* ---- sound + voice for a scene */
    function voiceUrl(s) { return s.rec && book.voiceBase ? book.voiceBase + s.rec.key : ''; }
    function enter(k, u) {
      var was = cur;
      cur = k; hold = 0; holdSpeech = false;
      strip.querySelectorAll('.tn-shot').forEach(function (b) { var on = +b.getAttribute('data-tn-shot') === k; b.classList.toggle('on', on); b.setAttribute('aria-current', on ? 'true' : 'false'); });
      var b = strip.querySelector('.tn-shot.on');
      if (b && b.scrollIntoView && was !== -1) try { b.parentNode.scrollLeft = b.offsetLeft - b.parentNode.clientWidth / 2 + b.clientWidth / 2; } catch (e) {}
      prep(k + 1); prep(k - 1);
      if (opts.onShot) try { opts.onShot(k); } catch (e) {}
      if (playing) narrate(k, u);
    }
    function narrate(k, u) {
      var s = plan.shots[k], narr = dir.narrator || 'mine';
      try { speechSynthesis.cancel(); } catch (e) {}
      speakingShot = -1;
      if (narr === 'off' || muted || armed >= 0) return;
      var url = voiceUrl(s), c = ac();
      if (url && c) {
        var mine = k;
        (LH.media ? LH.media.load(url) : Promise.resolve(url)).then(loadBuf).then(function (buf) {
          if (!playing || cur !== mine) return;
          var off = Math.max(0, t - s.start - .35), n = c.createBufferSource(), g = c.createGain();
          if (off >= buf.duration) return;
          n.buffer = buf; g.gain.value = 1; n.connect(g); g.connect(A.master);
          n.start(c.currentTime + Math.max(0, .35 - (t - s.start)), off); A.live.push(n);
          duck(true); n.onended = function () { duck(false); };
        }).catch(function () {});
        return;
      }
      if (exporting || u > .6 || !('speechSynthesis' in window)) return;
      try {
        var ut = new SpeechSynthesisUtterance(s.speech || s.text);
        ut.rate = .95; ut.pitch = 1.08; if (LH.speechLang) ut.lang = LH.speechLang();
        ut.onend = ut.onerror = function () { if (speakingShot === k) speakingShot = -1; duck(false); };
        speakingShot = k; duck(true);
        LH.lastToonSpeech = ut.text;  // for the UI tests
        speechSynthesis.speak(ut);
      } catch (e) { speakingShot = -1; }
    }
    function duck(on) {
      if (A.musicGain && A.ac) A.musicGain.gain.setTargetAtTime(on ? .08 : .22, A.ac.currentTime, .25);
    }
    function music() {
      var slug = dir.music === 'off' ? '' : (T.MUSIC.indexOf(dir.music) >= 0 ? dir.music : T.MUSIC[0]), c = ac();
      if (!slug || !c || muted) return;
      loadBuf(T.MUSIC_BASE() + slug + '.mp3').then(function (buf) {
        if (!playing || A.music) return;
        var n = c.createBufferSource(), g = c.createGain();
        n.buffer = buf; n.loop = true; g.gain.value = .22;
        n.connect(g); g.connect(A.master); n.start(0, t % buf.duration);
        A.music = n; A.musicGain = g; A.live.push(n);
      }).catch(function () {});
    }
    function events(from, to) {
      if (muted || dir.sfx === false || armed >= 0) return;
      plan.shots.forEach(function (s) {
        s.events.forEach(function (e) { var at = s.start + e[0]; if (at > from && at <= to) T.sfx(e[1]); });
      });
    }

    /* ---- the clock */
    function frame(now) {
      raf = 0;
      if (destroyed) return;
      var dt = lastWall ? Math.min(.1, (now - lastWall) / 1000) : 0;
      lastWall = now;
      var k = shotAt(t), s = plan.shots[k];
      if (playing && ready[k]) {
        var before = t, room = s.start + s.dur - TR - .001;
        // the device voice is still reading: hold the scene (the hero keeps moving) until it finishes
        holdSpeech = speakingShot === k && t >= room && s.kind === 'page' && !exporting;
        if (holdSpeech) hold += dt;
        else t += dt;
        if (armed >= 0 && t >= s.start + s.dur - .02) { t = s.start + s.dur - .02; stopRecording(); }
        if (t >= plan.total) { t = plan.total - .001; finish(); }
        else if (armed < 0) events(before, t);
        if (drag) drag.add();
        if (exporting && exporting.until && t >= exporting.until) finish();
      } else if (playing && exporting && exporting.rec && exporting.rec.state === 'recording') {
        exporting.rec.pause();  // waiting for a scene to be drawn: the video waits too
      }
      if (exporting && exporting.rec && exporting.rec.state === 'paused' && ready[k]) exporting.rec.resume();
      draw();
      ui();
      if (playing || !ready[shotAt(t)]) raf = requestAnimationFrame(frame);
    }
    function kick() { if (!raf) { lastWall = 0; raf = requestAnimationFrame(frame); } }
    function ui() {
      var p = plan.total ? t / plan.total : 0;
      scrub.value = String(Math.round(p * 1000));
      timeEl.textContent = clock(t) + ' / ' + clock(plan.total);
      if (shownPlaying === playing) return;  // rebuilding the icons every frame swallowed clicks on the pause button
      shownPlaying = playing;
      var lab = playing ? 'Pause' : 'Play';
      el.querySelectorAll('[data-tn=toggle]').forEach(function (b) { b.innerHTML = svgIcon(playing ? PAUSE : PLAY); b.setAttribute('aria-label', lab + ' the cartoon'); });
      root.classList.toggle('playing', playing);
    }
    function play() {
      if (destroyed || playing) return;
      if (t >= plan.total - .05) t = 0;
      var c = ac();
      if (c && c.state === 'suspended') c.resume();
      if (A.master) A.master.gain.value = muted ? 0 : 1;
      playing = true; cur = -1;
      music();
      kick();
    }
    function pause() {
      playing = false; stopLive();
      try { speechSynthesis.cancel(); } catch (e) {}
      speakingShot = -1;
      ui();
    }
    function seek(tt) {
      var was = playing;
      if (was) pause();
      t = clamp(tt, 0, plan.total - .001); hold = 0; cur = -1;
      draw(); ui();
      if (was) play(); else kick();
    }
    function finish() {
      var ex = exporting;
      pause();
      if (ex) { ex.done(); return; }
      if (opts.onEnd) try { opts.onEnd(); } catch (e) {}
    }

    /* ---- hold-to-record: press and drag the hero while the scene plays; let go to stop */
    function toWorld(ev) {
      var r = canvas.getBoundingClientRect(), s = plan.shots[cur], g = s.cut.slots[0];
      var cam = camera(s, 0, g ? [g.x, g.y - 150 * g.s] : null);
      return [cam.x + (ev.clientX - r.left) / r.width * W / cam.k, cam.y + (ev.clientY - r.top) / r.height * H / cam.k];
    }
    function recordPath(k) {
      var s = plan.shots[k];
      if (!s || s.kind !== 'page' || !s.cut.slots.length) return false;
      pause();
      armed = k; t = s.start; hold = 0; cur = -1;
      hint.hidden = false;
      hint.textContent = 'Press and drag ' + hero.name + ' to make a path. The scene plays while you hold; let go to stop.';
      root.classList.add('recording');
      prep(k).then(function () { draw(); ui(); });
      return true;
    }
    function cancelRecord() {
      armed = -1; drag = null; hint.hidden = true; root.classList.remove('recording'); pause(); draw();
    }
    function stopRecording() {
      if (!drag) return;
      var k = armed, pts = drag.path;
      drag = null; armed = -1; hint.hidden = true; root.classList.remove('recording');
      pause();
      if (opts.onPath && pts.length > 1) try { opts.onPath(k, JSON.stringify(pts)); } catch (e) {}
    }
    canvas.addEventListener('pointerdown', function (ev) {
      if (armed < 0) { toggle(); return; }
      var s = plan.shots[armed], g = s.cut.slots[0], w = toWorld(ev);
      if (!ready[armed] || !g) return;
      ev.preventDefault();
      try { canvas.setPointerCapture(ev.pointerId); } catch (e) {}
      var last = [w[0], w[1]], u0 = 0;
      hint.hidden = true;
      drag = { path: [[0, g.x, g.y]], start: w, last: last,
        add: function () {
          var u = Math.round((t - s.start) * 100) / 100;
          if (u - u0 < 1 / 30) return;
          u0 = u;
          var x = clamp(g.x + drag.last[0] - drag.start[0], 20, SW - 20), y = clamp(g.y + drag.last[1] - drag.start[1], g.y - 260, SH + 40);
          drag.path.push([u, Math.round(x), Math.round(y)]);
          if (drag.path.length > 390) stopRecording();
        } };
      t = s.start; playing = true; kick();
    });
    canvas.addEventListener('pointermove', function (ev) { if (drag) drag.last = toWorld(ev); });
    function up() { if (drag) stopRecording(); }
    canvas.addEventListener('pointerup', up);
    canvas.addEventListener('pointercancel', up);

    /* ---- buttons */
    function toggle() { if (playing) pause(); else play(); }
    function setFull(on) {
      root.classList.toggle('tn-full', on);
      try {
        if (on && root.requestFullscreen && !document.fullscreenElement) root.requestFullscreen().catch(function () {});
        if (!on && document.fullscreenElement) document.exitFullscreen().catch(function () {});
      } catch (e) {}
    }
    function onFs() { if (!document.fullscreenElement && root.classList.contains('tn-full')) root.classList.remove('tn-full'); }
    document.addEventListener('fullscreenchange', onFs);
    function onKey(ev) {
      if (!root.classList.contains('tn-full') && !root.contains(document.activeElement)) return;
      if (ev.key === ' ' && ev.target.tagName !== 'INPUT') { ev.preventDefault(); toggle(); }
      else if (ev.key === 'Escape' && root.classList.contains('tn-full')) setFull(false);
      else if (ev.key === 'ArrowRight' && ev.target.tagName !== 'INPUT') go(Math.min(plan.shots.length - 1, shotAt(t) + 1));
      else if (ev.key === 'ArrowLeft' && ev.target.tagName !== 'INPUT') go(Math.max(0, shotAt(t) - 1));
    }
    document.addEventListener('keydown', onKey);
    root.addEventListener('click', function (ev) {
      var b = ev.target.closest('[data-tn],[data-tn-shot]');
      if (!b || !root.contains(b)) return;
      if (b.hasAttribute('data-tn-shot')) { if (armed >= 0) cancelRecord(); go(+b.getAttribute('data-tn-shot')); return; }
      var a = b.getAttribute('data-tn');
      if (a === 'toggle') { if (armed >= 0) cancelRecord(); toggle(); }
      else if (a === 'full') setFull(!root.classList.contains('tn-full'));
      else if (a === 'sound') {
        muted = !muted; b.setAttribute('aria-pressed', String(!muted)); b.classList.toggle('off', muted);
        if (UI.store) UI.store.set('toonMuted', muted);
        if (A.master) A.master.gain.value = muted ? 0 : 1;
        if (muted) { try { speechSynthesis.cancel(); } catch (e) {} speakingShot = -1; }
        else if (playing) { pause(); play(); }
      }
    });
    scrub.addEventListener('input', function () { if (armed >= 0) cancelRecord(); seek(+scrub.value / 1000 * plan.total); });
    el.querySelector('[data-tn=sound]').classList.toggle('off', muted);
    function go(k) { var s = plan.shots[clamp(k, 0, plan.shots.length - 1)]; seek(s.start + (s.kind === 'page' && k > 0 ? .02 : 0)); }

    /* ---- the video: the canvas and the sound recorded in real time */
    function exportVideo(o) {
      o = o || {};
      return new Promise(function (resolve, reject) {
        var type = T.videoType(), c = ac();
        if (!type || !canvas.captureStream) { reject(new Error('This browser can’t make videos. Try Chrome, Edge or Safari on a computer.')); return; }
        if (armed >= 0) cancelRecord();
        pause();
        var stream = canvas.captureStream(30), chunks = [];
        if (c) {
          if (!A.dest) { A.dest = c.createMediaStreamDestination(); A.master.connect(A.dest); }
          var tr = A.dest.stream.getAudioTracks()[0];
          if (tr) stream.addTrack(tr);
          if (c.state === 'suspended') c.resume();
        }
        var r;
        try { r = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 6000000 }); }
        catch (e) { reject(e); return; }
        r.ondataavailable = function (ev) { if (ev.data && ev.data.size) chunks.push(ev.data); };
        exporting = { rec: r, until: o.until || 0, done: function () {
          exporting = null;
          if (r.state !== 'inactive') r.stop();
          stream.getVideoTracks().forEach(function (v) { v.stop(); });
        } };
        r.onstop = function () {
          exporting = null;
          if (cancelledFlag.v) { cancelledFlag.v = false; reject(new Error('cancelled')); return; }
          if (o.onProgress) try { o.onProgress(1); } catch (e) {}
          resolve(new Blob(chunks, { type: type.split(';')[0] }));
        };
        t = 0; cur = -1; hold = 0;
        prep(0).then(function () {
          r.start(500);
          play();
        });
        var tick = setInterval(function () {
          if (!exporting && r.state === 'inactive') { clearInterval(tick); return; }
          if (o.onProgress) try { o.onProgress(Math.min(.99, t / (o.until || plan.total))); } catch (e) {}
        }, 400);
      });
    }
    var cancelledFlag = { v: false };
    function cancelExport() {
      if (!exporting) return;
      cancelledFlag.v = true;
      finish();
    }

    setShape(shape);
    build();
    draw(); ui(); kick();
    // the words on the canvas use the app's fonts: draw again once they are loaded
    if (document.fonts && document.fonts.load) Promise.all([document.fonts.load('800 40px "Baloo 2"'), document.fonts.load('700 20px Nunito')])
      .then(function () { if (!destroyed && !playing) { draw(); } }, function () {});

    var ctl = {
      play: play, pause: pause, toggle: toggle, seek: seek, go: go,
      recordPath: recordPath, cancelRecord: cancelRecord,
      exportVideo: exportVideo, cancelExport: cancelExport,
      setFull: setFull, full: function () { return root.classList.contains('tn-full'); },
      shape: function () { return shape; },
      setShape: function (s) { var was = playing; pause(); dir.shape = s; setShape(s); cur = -1; draw(); ui(); if (was) play(); else kick(); },
      setDirection: function (d) {
        var was = playing, keep = t; pause();
        dir = parseDir(d);
        if (dir.shape && dir.shape !== shape) setShape(dir.shape);
        drop(-99);
        build(); t = clamp(keep, 0, plan.total - .01); cur = shotAt(t); hold = 0; draw(); ui();  // same scene: no onShot, no new narration
        if (was) play(); else kick();
      },
      /* the scenes for the director panel, as JSON */
      shots: function () {
        return JSON.stringify(plan.shots.map(function (s) {
          return { k: s.k, kind: s.kind, i: s.i == null ? null : s.i, start: s.start, dur: s.dur, act: s.act, cam: s.cam, fx: s.fx, tr: s.tr,
            auto: s.auto || null, say: s.say || '', path: !!s.path, text: s.text, hero: !!s.cut.slots.length, voice: !!s.rec };
        }));
      },
      total: function () { return plan.total; },
      current: function () { return shotAt(t); },
      /* for the UI tests */
      state: function () {
        var k = shotAt(t), s = plan.shots[k], g = s.cut.slots[0], a = g ? T.heroAt(s, g, t - s.start, t - s.start + hold, true, drag ? drag.path : null) : null;
        return { t: t, total: plan.total, playing: playing, shot: k, kind: s.kind, ready: !!ready[k], shape: shape, w: W, h: H, act: s.act, cam: s.cam,
          fx: s.fx, tr: s.tr, layers: s.cut.layers.length, slots: s.cut.slots.length, hero: a ? [Math.round(a.x), Math.round(a.y), a.pose, a.mood] : null,
          armed: armed, dragging: !!drag, exporting: !!exporting, muted: muted, shots: plan.shots.length };
      },
      destroy: function () {
        destroyed = true; pause();
        if (raf) cancelAnimationFrame(raf);
        document.removeEventListener('keydown', onKey);
        document.removeEventListener('fullscreenchange', onFs);
        if (root.classList.contains('tn-full')) setFull(false);
        drop(-99);
        el.innerHTML = '';
      }
    };
    el.lhToon = ctl;
    return ctl;
  };
})();
