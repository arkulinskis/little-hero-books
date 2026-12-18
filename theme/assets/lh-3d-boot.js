/* lh-3d-boot.js: the 3D pictures' switch and plumbing (2026-12-16 for admins; since 2026-12-18 for everyone and on by
   default, the user's call). Always loaded (small); the
   engine, the Blender models and the story stages (about 6 MB, 4 MB over the wire) load the first time a 3D picture is needed.

   While the switch is on, LH.avatarSvg and LH.sceneSvg answer with the same <svg> (same classes, same viewBox) holding
   the flat drawing plus data-l3="<recipe>". This file sees those land on the page, draws them in 3D and puts the
   render on top, so every Form, the reader, the PDF, the gift card and the painting studio work unchanged. The flat
   drawing stays the truth: it decides who is where, and it is what shows if 3D can't run.

     LH.lab3d.allow(v)           kept for old callers: everyone may use 3D now (no WebGL 2 = the drawings)
     LH.lab3d.on()               is the app drawing in 3D now
     LH.lab3d.set(true|false)    the switch, remembered in this browser (UI.store "lh3d"; not set = on)
     LH.lab3d.ready()            Promise: engine + models loaded
     LH.lab3d.resolve(svg)       Promise of the svg text with its 3D pictures inside as PNG data (canvas, PDF, painting)
     LH.lab3d.prefetch(story, page, hero)   build the next page's stage ahead of time
     LH.lab3d.cartoon(story, page|'cover'|'end', hero)   Promise of a stage for the cartoon player (LH.toon)
     LH.lab3d.gallery(el, hero)  Admin -> 3D lab: every picture of a story in 3D next to its drawing
     LH.lab3d.stats()            for the tests and the admin page
   Colour me in and the colouring book stay flat: there is nothing to colour on a render. */
(function () {
  'use strict';
  var LH = window.LH, UI = window.UI;
  if (!LH || !LH.sceneSvg || !LH.avatarSvg) return;
  var B = LH.lab3d = {}, allowed = true, wanted = UI.store.get('lh3d', true) !== false, failed = '', NS = 'http://www.w3.org/2000/svg';
  var flatScene = LH.sceneSvg2d = LH.sceneSvg, flatAvatar = LH.avatarSvg2d = LH.avatarSvg;
  var SCENE_W = [480, 800, 1200, 1700], AVATAR_W = [160, 320, 640, 1000], STILL_T = 1.2;
  var count = { stills: 0, live: 0, stages: 0, reused: 0, ms: 0, frames: 0, errors: 0 };

  /* ------------------------------------------------------------------ the switch */
  var gl = null;
  function supported() {
    if (gl == null) {
      try { var c = document.createElement('canvas'), x = c.getContext('webgl2'); gl = !!x; if (x && x.getExtension('WEBGL_lose_context')) x.getExtension('WEBGL_lose_context').loseContext(); } catch (e) { gl = false; }
    }
    return gl;
  }
  B.allow = function () { allowed = true; wanted = UI.store.get('lh3d', true) !== false; };
  B.allowed = function () { return allowed; };
  B.on = function () { return allowed && wanted && !failed && supported(); };
  B.set = function (v) { UI.store.set('lh3d', !!v); wanted = !!v; };
  B.problem = function () { return failed || (supported() ? '' : 'This browser has no WebGL 2, which the 3D pictures need.'); };

  /* ------------------------------------------------------------------ loading, once */
  var loading = null, F = window.LH3D_FILES || {};
  function url(name) { return F[name] || '_/theme/' + name; }
  function script(name) {
    return new Promise(function (ok, no) {
      var s = document.createElement('script');
      s.src = url(name); s.onload = ok; s.onerror = function () { no(new Error(name + ' did not load')); };
      document.head.appendChild(s);
    });
  }
  B.ready = function () {
    if (loading) return loading;
    var done = 0, total = 10, pill = null, slow = setTimeout(function () {
      pill = document.createElement('div'); pill.className = 'l3-pill'; pill.setAttribute('role', 'status');
      pill.innerHTML = '<span>Unpacking the 3D world…</span><i></i>'; document.body.appendChild(pill); step(0);
    }, 350);
    function step(n) { done += n; if (pill) pill.lastChild.style.transform = 'scaleX(' + Math.max(.04, done / total) + ')'; }
    function tick(p) { return p.then(function (v) { step(1); return v; }); }
    var chain = Promise.resolve();
    if (!window.LH_THREE) chain = chain.then(function () { return tick(script('three-lh.js')); });
    if (!LH.l3d || !LH.l3d.stage) chain = chain.then(function () { return tick(script('lh-3d.js')); }).then(function () {
      return Promise.all(['lh-3d-hero.js', 'lh-3d-world.js', 'lh-3d-things.js', 'lh-3d-set.js'].map(function (n) { return tick(script(n)); }));
    }).then(function () { return tick(script('lh-3d-scene.js')); });
    loading = chain.then(function () {
      return Promise.all(['hero', 'world', 'things'].map(function (k) { return tick(LH.l3d.loadKit(k, url('lh3d-' + k + '.glb'))); }));
    }).then(function () { clearTimeout(slow); if (pill) pill.remove(); return LH.l3d; }, function (e) {
      clearTimeout(slow); failed = 'The 3D pictures couldn’t load (' + e.message + '). Showing the drawings instead.';
      document.documentElement.classList.add('l3-off');
      console.error('3D lab', e); count.errors++;
      if (!pill) { pill = document.createElement('div'); pill.className = 'l3-pill'; document.body.appendChild(pill); }
      pill.classList.add('bad'); pill.textContent = failed; setTimeout(function () { pill.remove(); }, 9000);
      throw e;
    });
    return loading;
  };
  function lost() { var L = LH.l3d; return L && L._r && L._r.getContext().isContextLost(); }

  /* ------------------------------------------------------------------ recipes: what a picture shows, by number */
  var ids = {}, recipes = [];
  function skinNow(look) {  // the skin check swaps the colour table while it asks for a picture: remember what it was then
    if (!look) return null;
    var k = LH.normal(look).skin; return [k, LH.COL.skin[k]];
  }
  function recipe(r) {
    var key = JSON.stringify(r);
    if (!(key in ids)) { ids[key] = recipes.length; r = JSON.parse(key); r.id = recipes.length; recipes.push(r); }
    return recipes[ids[key]];
  }
  function heroOf(h) { return h && h.look ? { name: h.name, pronoun: h.pronoun, look: h.look } : h ? { name: h.name, pronoun: h.pronoun, look: null } : null; }
  function sceneRecipe(key, page, hero) {
    var ref = LH.picRef(key, page);
    return recipe({ t: 's', key: ref[0], page: ref[1], hero: heroOf(hero), skin: skinNow(hero && hero.look) });
  }
  function avatarRecipe(look, o) {
    return recipe({ t: 'a', look: look || null, o: { pose: o.pose || '', mood: o.mood || '', crop: o.crop || '', fit: o.fit || '', bg: o.bg || '', ghost: !!o.ghost || !look }, skin: skinNow(look) });
  }
  function dress(svg, rec) {  // the flat svg, marked; a render we already have goes straight in
    var m = /^<svg ([^>]*)>([\s\S]*)<\/svg>$/.exec(svg);
    if (!m) return svg;
    var got = best(rec.id);
    // until the render is in, a soft paper placeholder stands in (2026-12-18: no flash of the drawing first); the drawing
    // underneath shows only if 3D fails (html.l3-off, or this picture's data-l3-error)
    var bx = box(m[1]);
    return '<svg ' + m[1] + ' data-l3="' + rec.id + '">' + (got ? imageText(m[1], got.url, got.w) : '<g class="l3-flat">' + m[2] + '</g>' +
      (rec.t === 's' ? '<rect class="l3-wait" x="' + bx[0] + '" y="' + bx[1] + '" width="' + bx[2] + '" height="' + bx[3] + '"/>' : '')) + '</svg>';
  }
  function box(attrs) { var m = /viewBox="([^"]+)"/.exec(attrs); return (m ? m[1] : '0 0 1000 700').split(' ').map(Number); }
  function imageText(attrs, href, w) {
    var b = box(attrs);
    return '<image class="l3-img" data-w="' + (w || 0) + '" x="' + b[0] + '" y="' + b[1] + '" width="' + b[2] + '" height="' + b[3] + '" preserveAspectRatio="none" href="' + href + '"/>';
  }
  LH.sceneSvg = function (key, page, hero, o) {
    var svg = flatScene(key, page, hero, o);
    if (!svg || !B.on() || LH.tag3d || o && (o.outline || o.heroHook || o.raw || o.flat)) return svg;
    return dress(svg, sceneRecipe(key, page, hero));
  };
  LH.avatarSvg = function (look, o) {
    o = o || {};
    var svg = flatAvatar(look, o);
    if (!B.on() || LH.tag3d || o.outline || o.flat) return svg;
    return dress(svg, avatarRecipe(look, o));
  };

  /* ------------------------------------------------------------------ drawing one picture */
  function wearing(rec, fn) {  // the skin colour as it was when the picture was asked for
    if (!rec.skin) return fn();
    var k = rec.skin[0], was = LH.COL.skin[k]; LH.COL.skin[k] = rec.skin[1];
    try { return fn(); } finally { LH.COL.skin[k] = was; }
  }
  function buildStage(rec, still) {
    var L = LH.l3d;
    count.stages++;
    L.still = !!still;
    try { return wearing(rec, function () { return L.stage(rec.key, rec.page, rec.hero); }); } finally { L.still = false; }
  }
  function ratio(rec) {
    if (rec.t === 's') return .7;
    if (rec.o.crop) return 1;
    var B0 = LH.BODY, b = rec.o.fit === 'tallest' ? B0.a12 : B0[LH.normal(rec.look).size] || B0.kid;
    return (-b.head + 170) / 350;
  }
  /* -> Promise of a canvas, w pixels wide */
  function render(rec, w) {
    return B.ready().then(function (L) {
      var t0 = performance.now(), h = Math.round(w * ratio(rec));
      if (lost()) throw new Error('the graphics card is busy');
      if (rec.t === 'a') {
        L.still = true;
        var cv;
        try { cv = wearing(rec, function () { return L.hero.avatar(rec.look, rec.o, w, h); }); } finally { L.still = false; }
        count.stills++; count.ms += performance.now() - t0;
        return cv;
      }
      var st = buildStage(rec, true);
      return st.warm(w, h).then(function () {
        var c = document.createElement('canvas');
        st.tick(STILL_T); st.draw(c, w, h); st.dispose();
        count.stills++; count.ms += performance.now() - t0;
        return c;
      }, function (e) { st.dispose(); throw e; });
    });
  }
  function blobOf(c, type, q) {
    return new Promise(function (ok, no) { c.toBlob(function (b) { if (b) ok(b); else no(new Error('The 3D picture could not be saved.')); }, type, q); });
  }

  /* finished renders, kept for the visit as blob: addresses (about 400 pictures, then the longest-unused go) */
  var kept = {}, order = [];
  function keep(id, w, href) {
    var k = id + '@' + w; kept[k] = { url: href, w: w, id: id }; order.push(k);
    for (var i = 0; order.length > 400 && i < order.length; i++) {
      var e = kept[order[i]];
      if (document.querySelector('image[href="' + e.url + '"]')) continue;
      URL.revokeObjectURL(e.url); delete kept[order[i]]; order.splice(i, 1); i--;
    }
  }
  function best(id) {
    var got = null;
    SCENE_W.concat(AVATAR_W).forEach(function (w) { var e = kept[id + '@' + w]; if (e && (!got || e.w > got.w)) got = e; });
    if (got) { var k = id + '@' + got.w, i = order.indexOf(k); if (i >= 0) { order.splice(i, 1); order.push(k); } }
    return got;
  }
  function bucket(rec, css) {
    var px = css * Math.min(2, window.devicePixelRatio || 1), list = rec.t === 's' ? SCENE_W : AVATAR_W;
    for (var i = 0; i < list.length; i++) if (list[i] >= px * .92) return list[i];
    return list[list.length - 1];
  }

  /* ------------------------------------------------------------------ pictures on the page */
  var queue = [], busy = false, seen = null;
  function recOf(el) { return recipes[+el.getAttribute('data-l3')]; }
  function shown(el) { var im = el.querySelector('image.l3-img'); return im ? +im.getAttribute('data-w') : 0; }
  function cssWidth(el) {  // a "slice" scene can be wider than its box
    var r = el.getBoundingClientRect(), rec = recOf(el);
    return rec.t === 's' ? Math.max(r.width, r.height / .7) : Math.max(r.width, r.height / ratio(rec));
  }
  function want(el) {
    if (el._l3q) return;
    var w = cssWidth(el);
    if (w < 4 || shown(el) >= bucket(recOf(el), w)) return;
    el._l3q = true; queue.push(el); pump();
  }
  function pump() {
    if (busy || !queue.length) return;
    busy = true;
    B.ready().then(work, function () { queue = []; busy = false; });
  }
  function near(el) { var r = el.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight ? 0 : 1; }
  function work() {
    var t0 = performance.now();
    (function next() {
      queue = queue.filter(function (el) { if (!el.isConnected) el._l3q = false; return el.isConnected; });
      if (!queue.length) { busy = false; return; }
      // what's on screen first, people before stages (a portrait takes 5 ms, a stage 150)
      var at = 0, low = 9;
      queue.forEach(function (el, i) { var s = near(el) * 2 + (recOf(el).t === 's' ? 1 : 0); if (s < low) { low = s; at = i; } });
      var el = queue.splice(at, 1)[0], rec = recOf(el), w = bucket(rec, cssWidth(el)), have = kept[rec.id + '@' + w];
      el._l3q = false;
      var p = have ? Promise.resolve(have.url) : render(rec, w).then(function (c) { if (rec.t === 'a' && w <= 420) return { data: c.toDataURL('image/png') }; return blobOf(c, rec.t === 's' ? 'image/webp' : 'image/png', .92); })
        .then(function (b) { var u = b.data || URL.createObjectURL(b); keep(rec.id, w, u); return u; });
      if (have) count.reused++;
      p.then(function (u) { put(el, u, w); }, function (e) {
        count.errors++; el.setAttribute('data-l3-error', e.message); console.error('3D picture', rec.key || 'avatar', rec.page, e);
        var w8 = el.querySelector('.l3-wait'); if (w8) w8.remove();
      }).then(function () {
        if (performance.now() - t0 > 24) { t0 = performance.now(); requestAnimationFrame(function () { t0 = performance.now(); next(); }); } else next();
      });
    })();
  }
  /* The new render fades in over whatever is there (the drawing, or the previous render), which then goes. */
  function put(el, href, w) {
    var b = box('viewBox="' + el.getAttribute('viewBox') + '"'), im = document.createElementNS(NS, 'image'), old = Array.prototype.slice.call(el.childNodes), flat = !!el.querySelector('.l3-flat');
    im.setAttribute('class', 'l3-img' + (flat ? ' l3-in' : '')); im.setAttribute('data-w', w); im.setAttribute('preserveAspectRatio', 'none');
    ['x', 'y', 'width', 'height'].forEach(function (a, i) { im.setAttribute(a, b[i]); });
    var gone = false, clear = function () { if (gone) return; gone = true; old.forEach(function (n) { if (n.parentNode === el) el.removeChild(n); }); };
    im.addEventListener('load', function () { if (flat) setTimeout(clear, 320); else clear(); });
    im.setAttribute('href', href); el.appendChild(im);
  }
  /* A part redrawn in place (a studio tile after a click): show its last render until the new one is there, no blink. */
  function carry(target, removed, svg) {
    if (svg.querySelector('image')) return;
    for (var i = 0; i < removed.length; i++) {
      var o = removed[i], im = o.nodeType === 1 && o.matches && o.matches('svg[data-l3]') && o.querySelector('image.l3-img');
      if (im && recOf(o).t === recOf(svg).t) {
        var c = im.cloneNode(), b = box('viewBox="' + svg.getAttribute('viewBox') + '"');
        c.setAttribute('class', 'l3-img'); c.setAttribute('data-w', 0);
        ['x', 'y', 'width', 'height'].forEach(function (a, n) { c.setAttribute(a, b[n]); });
        svg.textContent = ''; svg.appendChild(c);
        return;
      }
    }
  }
  function arrived(el) {
    if (el._l3) return; el._l3 = true;
    if (!recOf(el)) return;
    if (moving() && alive(el)) return;
    seen.observe(el);
  }
  function start() {
    seen = new IntersectionObserver(function (list) { list.forEach(function (e) { if (e.isIntersecting) want(e.target); }); }, { rootMargin: '300px' });
    new MutationObserver(function (muts) {
      muts.forEach(function (m) {
        for (var i = 0; i < m.addedNodes.length; i++) {
          var n = m.addedNodes[i];
          if (n.nodeType !== 1) continue;
          if (n.matches('svg[data-l3]')) { carry(m.target, m.removedNodes, n); arrived(n); }
          else if (n.firstElementChild) { var all = n.querySelectorAll('svg[data-l3]'); for (var j = 0; j < all.length; j++) arrived(all[j]); }
        }
      });
    }).observe(document.documentElement, { childList: true, subtree: true });
    var again = 0;
    window.addEventListener('resize', function () {
      clearTimeout(again);
      again = setTimeout(function () { document.querySelectorAll('svg[data-l3]').forEach(function (el) { if (el._l3 && !near(el)) want(el); }); acts.forEach(function (a) { a.place(); }); }, 250);
    });
  }

  /* ------------------------------------------------------------------ living pictures: the page open in the reader
     (a slow camera, wind, fire, blinking, the view leans toward the pointer) and the studio's turntable */
  var acts = [], raf = 0, stages = [], still = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  function moving() { return !still.matches && UI.store.get('lh3d-still', false) !== true; }
  function alive(el) {
    var rec = recOf(el);
    if (rec.t === 's') return el.closest('.rd-pic') ? (new Living(el, rec), true) : false;
    if (el.closest('.st-hero')) { new Turntable(el, rec, true); return true; }
    if (el.closest('.rd-end .fig, .rd-ded .frame')) { new Turntable(el, rec, false); return true; }
    return false;
  }
  function canvasOver(el, cls) {
    var host = el.parentNode, cv = document.createElement('canvas');
    cv.className = 'l3-live ' + (cls || ''); cv.setAttribute('aria-hidden', 'true');
    host.classList.add('l3-host'); host.appendChild(cv);
    return cv;
  }
  /* Put the canvas exactly over the svg (measured without any page-turn transform). */
  function over(el, cv) {
    var host = el.parentNode; if (!host) return null;
    // the size comes from the layout, so a page that is still turning (rotated, squeezed) is measured as it will lie
    var a = el.getBoundingClientRect(), b = host.getBoundingClientRect(), kx = b.width ? host.offsetWidth / b.width : 1, ky = b.height ? host.offsetHeight / b.height : 1;
    var r = { x: (a.left - b.left) * kx - host.clientLeft, y: (a.top - b.top) * ky - host.clientTop, w: el.clientWidth || a.width * kx, h: el.clientHeight || a.height * ky };
    if (Math.abs(r.w - host.clientWidth) < 2) r.x = 0;
    if (Math.abs(r.h - host.clientHeight) < 2) r.y = 0;
    cv.style.left = r.x + 'px'; cv.style.top = r.y + 'px'; cv.style.width = r.w + 'px'; cv.style.height = r.h + 'px';
    return r;
  }
  function run() { if (!raf) raf = requestAnimationFrame(loop); }
  function loop(now) {
    raf = 0;
    if (document.hidden) { setTimeout(run, 400); return; }
    acts = acts.filter(function (a) { if (a.el.isConnected) return true; a.end(); return false; });
    if (!lost()) acts.forEach(function (a) { if (a.ok && a.inView()) { pace(a, now); if (!a.frozen) { try { a.frame(now / 1000); count.frames++; } catch (e) { a.frozen = true; count.errors++; console.error('3D frame', e); } } } });
    if (acts.length) run();
  }
  /* Too slow for this computer: smaller pictures first, then a still one. */
  function pace(a, now) {
    var d = now - (a.last || now); a.last = now;
    if (d <= 0 || d > 400) return;
    a.ema = a.ema ? a.ema * .95 + d * .05 : 17; a.n = (a.n || 0) + 1;
    if (a.n < 50 || a.ema < 34) return;
    if (a.q > .56) { a.q *= .8; a.n = 0; a.ema = 0; } else if (a.ema > 95) { a.frozen = true; console.warn('3D lab: this picture stays still, the computer draws a frame in ' + Math.round(a.ema) + ' ms'); }
  }
  function common(a, el, rec) {
    a.el = el; a.rec = rec; a.q = 1; a.ok = false; a.t0 = performance.now() / 1000;
    a.inView = function () { var r = el.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight && r.width > 2; };
    a.px = function () { return Math.min(2, window.devicePixelRatio || 1) * a.q; };
    acts.push(a); count.live++;
  }
  /* A stage ready in memory (the last pages read and the next one), or null. */
  function stageOf(rec) {
    for (var i = 0; i < stages.length; i++) if (stages[i].id === rec.id) { var s = stages.splice(i, 1)[0]; stages.push(s); return s.st; }
    return null;
  }
  function makeStage(rec) {
    var st = stageOf(rec);
    if (st) return st;
    st = buildStage(rec, false); stages.push({ id: rec.id, st: st });
    while (stages.length > 4) {
      var i = 0; while (i < stages.length - 1 && acts.some(function (a) { return a.st === stages[i].st; })) i++;
      stages.splice(i, 1)[0].st.dispose();
    }
    return st;
  }
  function Living(el, rec) {
    var a = this, cv = null, r = null, lean = [0, 0], aim = [0, 0], host = el.parentNode;
    common(a, el, rec);
    a.place = function () { if (cv) r = over(el, cv); };
    function open(st) {
      if (!el.isConnected) return;
      a.st = st; cv = canvasOver(el, 'l3-in'); a.place(); a.ok = true; a.t0 = performance.now() / 1000;
      a.frame(a.t0); run();
      setTimeout(a.place, 700);
    }
    a.frame = function (now) {
      if (!r || !r.w) { a.place(); if (!r || !r.w) return; }
      var t = now - a.t0, k = Math.min(1, t / 2.5); k = k * k * (3 - 2 * k);
      var w = Math.min(1700, Math.round(r.w * a.px() / 8) * 8), h = Math.round(w * r.h / r.w), v = { x: 0, y: 0, w: 1000, h: 1000 * r.h / r.w };
      if (v.h > 700) { v = { x: 0, y: 0, w: 700 * r.w / r.h, h: 700 }; v.x = (1000 - v.w) / 2; } else v.y = (700 - v.h) / 2;
      lean[0] += (aim[0] - lean[0]) * .05; lean[1] += (aim[1] - lean[1]) * .05;
      a.st.tick(STILL_T + t);
      a.st.draw(cv, w, h, v, { x: (Math.sin(t * .25) * 34 + lean[0] * 60) * k, y: (Math.sin(t * .33) * 9 + lean[1] * 20) * k, focus: 1900 });   // sideways only: the whole picture stays in view
    };
    a.end = function () { host.removeEventListener('pointermove', move); host.removeEventListener('pointerleave', leave); };
    function move(e) { var b = host.getBoundingClientRect(); aim = [(e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2]; }
    function leave() { aim = [0, 0]; }
    host.addEventListener('pointermove', move); host.addEventListener('pointerleave', leave);
    var have = LH.l3d && stageOf(rec);
    if (have) { open(have); return; }   // prepared earlier: there before the page is even shown
    run();
    B.ready().then(function () {
      if (!el.isConnected) return;
      var st = makeStage(rec);
      return st.warm(1000, 700).then(function () { open(st); });
    }).catch(function (e) { count.errors++; el.setAttribute('data-l3-error', e.message); console.error('3D page', rec.key, rec.page, e); });
  }
  B.prefetch = function (story, page, hero) {
    if (!B.on() || !moving() || !LH.l3d || !LH.l3d.stage || page == null) return;
    var rec = sceneRecipe(story, page, hero);
    clearTimeout(B._pf);
    B._pf = setTimeout(function () {
      if (stageOf(rec)) return;
      B.ready().then(function () { return makeStage(rec).warm(1000, 700); }).catch(function (e) { count.errors++; console.error('3D next page', e); });
    }, 900);
  };

  /* The hero on a turntable: drag to turn. Between looks the angle stays. */
  var turn = { yaw: -14, spin: 0, held: false, touched: 0 };
  function Turntable(el, rec, drag) {
    var a = this, cv = null, r = null, m = null, host = el.parentNode, hint = null;
    common(a, el, rec);
    a.px = function () { return Math.max(1.7, Math.min(2, window.devicePixelRatio || 1)) * a.q; };   // drawn bigger, shown smaller: smooth edges on an ordinary screen too
    a.place = function () { if (cv) r = over(el, cv); };
    function open() {
      if (!el.isConnected) return;
      m = wearing(rec, function () { return LH.l3d.portrait(rec.look, rec.o); });
      var old = host.querySelector('canvas.l3-live'); if (old) old.remove();
      cv = canvasOver(el, drag ? 'l3-turn' : 'l3-in'); a.place(); a.ok = true; a.t0 = performance.now() / 1000;
      el.style.opacity = 0;   // a portrait has no background: the drawing would show through
      if (drag) {
        cv.addEventListener('pointerdown', function (e) { turn.held = true; turn.x = e.clientX; turn.spin = 0; turn.touched = 1; if (hint) hint.remove(); try { cv.setPointerCapture(e.pointerId); } catch (x) {} });
        cv.addEventListener('pointermove', function (e) { if (!turn.held) return; var d = (e.clientX - turn.x) * .8; turn.x = e.clientX; turn.yaw += d; turn.spin = d; });
        ['pointerup', 'pointercancel'].forEach(function (n) { cv.addEventListener(n, function () { turn.held = false; }); });
        if (!turn.touched && !host.querySelector('.l3-hint')) { hint = document.createElement('span'); hint.className = 'l3-hint'; hint.textContent = 'Drag to turn'; host.appendChild(hint); }
      }
      a.frame(a.t0); run();
    }
    a.frame = function (now) {
      if (!r || !r.w) { a.place(); if (!r || !r.w) return; }
      var yaw;
      if (drag) {
        if (!turn.held) { turn.yaw += turn.spin; turn.spin *= .94; if (Math.abs(turn.spin) < .02) turn.spin = 0; }
        yaw = turn.yaw + (turn.touched ? 0 : Math.sin(now * .6) * 16);
      } else yaw = -8 + Math.sin(now * .5) * 14;
      var w = Math.round(r.w * a.px()), h = Math.round(r.h * a.px());
      m.draw(cv, w, h, yaw, now);
    };
    a.end = function () { if (m) m.dispose(); };
    if (LH.l3d && LH.l3d.portrait && B.loaded) open(); else { run(); B.ready().then(open).catch(function (e) { count.errors++; console.error('3D portrait', e); }); }
  }

  /* ------------------------------------------------------------------ pictures for a canvas: PDF, painting, gift card */
  B.resolve = function (svg) {
    svg = String(svg);
    var re = /<svg ([^>]*?)data-l3="(\d+)"([^>]*)>[\s\S]*?<\/svg>/g, found = [], m;
    while ((m = re.exec(svg))) found.push({ all: m[0], attrs: m[1] + m[3], rec: recipes[+m[2]] });
    if (!found.length) return Promise.resolve(svg);
    var chain = Promise.resolve();
    found.forEach(function (f) {
      chain = chain.then(function () {
        var wm = /\bwidth="([\d.]+)"/.exec(f.attrs), w = wm ? +wm[1] : 1340;
        if (f.all !== svg) w *= 2;   // a small picture inside a bigger drawing (the gift card's face)
        w = Math.max(64, Math.min(2400, Math.round(w)));
        return render(f.rec, w).then(function (c) {
          svg = svg.replace(f.all, function () { return '<svg ' + f.attrs + '>' + imageText(f.attrs, c.toDataURL('image/png')) + '</svg>'; });
        });
      });
    });
    return chain.then(function () { return svg; });
  };

  /* ------------------------------------------------------------------ the cartoon player's stages */
  B.cartoon = function (story, page, hero) {
    return B.ready().then(function () {
      var st = buildStage(page === 'end' ? recipe({ t: 's', key: 'theend', page: 0, hero: heroOf(hero), skin: skinNow(hero && hero.look) }) : sceneRecipe(story, page, hero), false);
      return st.warm(1280, 720).then(function () { return st; });
    });
  };

  /* ------------------------------------------------------------------ Admin -> 3D lab */
  B.gallery = function (el, hero, stories) {
    var at = 0, flat = false;
    function draw() {
      var s = stories[at], list = ['cover'], i;
      for (i = 0; i < s.pages; i++) list.push(i);
      el.innerHTML = '<div class="l3-chips" role="group" aria-label="Story">' + stories.map(function (x, n) { return '<button type="button" class="ui-btn sm' + (n === at ? ' on' : '') + '" data-l3-story="' + n + '" aria-pressed="' + (n === at) + '">' + UI.esc(x.name) + '</button>'; }).join('') + '</div>' +
        '<div class="l3-grid">' + list.map(function (p) {
          return '<figure><button type="button" class="l3-both" data-l3-flip aria-label="Show the drawing of this picture">' + LH.sceneSvg(s.key, p, hero, { clip: LH.uid('lg') }) + '</button><figcaption>' + UI.esc(s.key + ':' + (p === 'cover' ? 'cover' : p + 1)) + '</figcaption></figure>';
        }).join('') + '</div>';
    }
    el.onclick = function (e) {
      var b = e.target.closest('[data-l3-story]'), f = e.target.closest('[data-l3-flip]');
      if (b) { at = +b.getAttribute('data-l3-story'); draw(); }
      if (f) {   // a tap swaps the render and the drawing it was made from
        flat = f.classList.toggle('flat');
        var old = f.querySelector('.l3-was');
        if (flat && !old) { var n = [].indexOf.call(el.querySelectorAll('[data-l3-flip]'), f); f.insertAdjacentHTML('beforeend', '<span class="l3-was">' + flatScene(stories[at].key, n ? n - 1 : 'cover', hero, { clip: LH.uid('lg') }) + '</span>'); }
      }
    };
    draw();
  };
  B.stats = function () {
    var L = LH.l3d, info = L && L._r ? L._r.info : null, card = '';
    if (L && L._r) { var g = L._r.getContext(), x = g.getExtension('WEBGL_debug_renderer_info'); card = x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : ''; }
    return { on: B.on(), allowed: allowed, loaded: !!B.loaded, problem: B.problem(), queue: queue.length + (busy ? 1 : 0), stills: count.stills, live: acts.filter(function (a) { return a.ok; }).length,
      frames: count.frames, stages: count.stages, reused: count.reused, errors: count.errors, average: count.stills ? Math.round(count.ms / count.stills) : 0, kept: order.length,
      slow: acts.map(function (a) { return [Math.round(a.ema || 0), a.q, !!a.frozen]; }), textures: info ? info.memory.textures : 0, geometries: info ? info.memory.geometries : 0, card: card };
  };
  B.idle = function () { return !queue.length && !busy && acts.every(function (a) { return a.ok; }); };
  var ready0 = B.ready;
  B.ready = function () { return ready0().then(function (L) { B.loaded = true; return L; }); };
  start();
})();
