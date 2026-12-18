/* lh-3d.js: the 3D lab's core (2026-12-16; for everyone since 2026-12-18): materials, the Blender kits, model parts, the studio light.
   Loaded on demand by lh-3d-boot.js after three-lh.js. Its friends: lh-3d-hero.js (characters), lh-3d-world.js (animals
   and things), lh-3d-scene.js (story pictures: placing, light, fog, the living page, cartoons).
   Units and axes: the drawings' own units; x right, y UP, z toward the viewer; feet at 0,0,0. */
(function () {
  'use strict';
  var LH = window.LH, T = window.LH_THREE;
  var L = LH.l3d = LH.l3d || {};
  L.T = T;
  L.world = L.world || {};
  T.ColorManagement.enabled = true;

  /* ------------------------------------------------------------------ materials, by name (see tools/blender/CONTRACT.md) */
  var mats = {};
  function hex(c) { return String(c || '#FFFFFF'); }
  /* Warm light makes skin redder and stronger than it was chosen: give it a little less of both beforehand. */
  function skinTone(c) { var g = c.r * .2126 + c.g * .7152 + c.b * .0722, k = .84; return new T.Color((g + (c.r - g) * k) * .985, g + (c.g - g) * k, g + (c.b - g) * k); }
  L.material = function (color, flags) {
    flags = flags || '';
    var key = hex(color).toUpperCase() + '|' + flags, m = mats[key];
    if (m) return m;
    var has = function (f) { return flags.indexOf(f) >= 0; }, c = new T.Color(hex(color));
    if (has('gloss')) m = new T.MeshPhysicalMaterial({ color: c, roughness: .22, clearcoat: .9, clearcoatRoughness: .12 });
    else if (has('metal')) m = new T.MeshStandardMaterial({ color: c, roughness: .28, metalness: .75 });
    else if (has('glass')) m = new T.MeshPhysicalMaterial({ color: c, roughness: .08, transparent: true, opacity: .32, clearcoat: 1, depthWrite: false });
    else if (has('soft')) m = new T.MeshPhysicalMaterial({ color: c, roughness: .92, sheen: .7, sheenRoughness: .5, sheenColor: c.clone().lerp(new T.Color('#FFFFFF'), .45) });
    else if (has('skin')) m = new T.MeshPhysicalMaterial({ color: skinTone(c), roughness: .52, sheen: .2, sheenRoughness: .5, sheenColor: new T.Color('#FFE3D6'), emissive: c.clone().multiply(new T.Color('#FFE9D8')), emissiveIntensity: .06 + .16 * Math.max(0, Math.min(1, (c.getHSL({}).l - .6) * 3)) });   // the child's own colour, fair skin a little brighter
    else m = new T.MeshStandardMaterial({ color: c, roughness: .64 });
    if (has('glow')) { m.emissive = c.clone(); m.emissiveIntensity = 1.6; }
    if (has('two')) m.side = T.DoubleSide;
    m.name = key;
    return (mats[key] = m);
  };
  /* 'c_FF8FB8_gloss' or 's_fur_soft' + tints {fur: '#8A5A3B'} -> material. An unknown slot shows up in loud magenta. */
  L.named = function (name, tints) {
    var bits = String(name).replace(/\.\d+$/, '').split('_'), flags = bits.slice(2).join('_');
    if (bits[0] === 'c') return L.material('#' + bits[1], flags);
    if (bits[0] === 's') return L.material((tints && tints[bits[1]]) || '#FF00FF', flags);
    return L.material('#FF00FF', '');
  };

  /* ------------------------------------------------------------------ the kits (GLB files made in Blender) */
  var kits = L.kits = {};
  L.loadKit = function (name, url) {
    if (kits[name]) return Promise.resolve(kits[name]);
    var loader = new T.GLTFLoader();
    loader.setMeshoptDecoder(T.MeshoptDecoder);
    return loader.loadAsync(url).then(function (g) {
      var k = {};
      g.scene.updateMatrixWorld(true);
      g.scene.children.slice().forEach(function (n) { k[n.name] = n; });
      return (kits[name] = k);
    });
  };
  L.has = function (kit, name) { return !!(kits[kit] && kits[kit][name]); };
  /* One modelled part, coloured: a Group (shared geometry). Missing parts give an empty group and a console warning. */
  L.part = function (kit, name, tints) {
    var g = new T.Group(), src = kits[kit] && kits[kit][name];
    g.name = name;
    if (!src) { console.warn('3D part missing: ' + kit + ' ' + name); return g; }
    var c = src.clone(true);
    c.traverse(function (o) {
      if (!o.isMesh) return;
      o.material = L.named(o.material.name, tints);
      o.castShadow = !o.material.transparent; o.receiveShadow = true;
    });
    g.add(c);
    return g;
  };
  /* Several parts of one kit in one group: L.parts('world', ['bear__body', 'bear__arm_down'], tints). */
  L.parts = function (kit, names, tints) {
    var g = new T.Group();
    names.forEach(function (n) { if (n) g.add(L.part(kit, n, tints)); });
    return g;
  };
  L.mesh = function (geo, color, flags) {
    var m = new T.Mesh(geo, L.material(color, flags));
    m.castShadow = !m.material.transparent; m.receiveShadow = true;
    return m;
  };

  /* ------------------------------------------------------------------ the one renderer (every picture is drawn by it,
     then copied onto ordinary canvases, so a page never runs out of WebGL contexts) */
  L.renderer = function () {
    if (L._r) return L._r;
    var r = L._r = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    r.setPixelRatio(1);
    r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap;
    r.toneMapping = T.NeutralToneMapping; r.toneMappingExposure = 1;
    r.domElement.addEventListener('webglcontextlost', function (e) { e.preventDefault(); if (L.onLost) L.onLost(); });
    return r;
  };
  /* A soft studio surround for reflections: warm floor, bright ceiling, two window-like panels. */
  L.envMap = function () {
    if (L._env) return L._env;
    var s = new T.Scene(), p = new T.PMREMGenerator(L.renderer());
    s.add(new T.Mesh(new T.SphereGeometry(50, 32, 16), new T.ShaderMaterial({ side: T.BackSide,
      vertexShader: 'varying vec3 p; void main(){ p = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: 'varying vec3 p; void main(){ float t = p.y*.5+.5; vec3 c = mix(vec3(.50,.40,.36), vec3(.80,.86,1.), smoothstep(.25,.95,t)); gl_FragColor = vec4(c*.9, 1.); }' })));
    [[-26, 22, 22, 16, 5], [28, 14, 18, 10, 3], [0, 40, 0, 20, 3]].forEach(function (b) {
      var m = new T.Mesh(new T.PlaneGeometry(b[3], b[3]), new T.MeshBasicMaterial({ color: new T.Color(b[4], b[4] * .97, b[4] * .9), side: T.DoubleSide }));
      m.position.set(b[0], b[1], b[2]); m.lookAt(0, 0, 0); s.add(m);
    });
    L._env = p.fromScene(s, .04).texture;
    p.dispose();
    return L._env;
  };
  /* Portrait light: a warm key from the upper left with shadows, a cool rim from behind. */
  L.studioLights = function (size) {
    var g = new T.Group(), key = new T.DirectionalLight('#FFF1DC', 2.5), rim = new T.DirectionalLight('#BFD4FF', 1.5), fill = new T.HemisphereLight('#FFFFFF', '#E9C9A8', .75);
    key.position.set(-.55 * size, 1.25 * size, 1.1 * size); rim.position.set(.8 * size, .9 * size, -1.1 * size);
    key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.radius = 5; key.shadow.normalBias = 1.2; key.shadow.bias = -.0004;
    var c = key.shadow.camera; c.left = c.bottom = -size * .75; c.right = c.top = size * .75; c.near = size * .2; c.far = size * 3.2;
    key.target.position.set(0, 0, 0);
    g.add(key, key.target, rim, fill);
    return g;
  };
  /* Draw one object on its own onto a new canvas. view: {x, y, w, h} the window in model units (centre x, y), yaw in
     degrees, bg colour or null for transparent. */
  L.shoot = function (obj, view, pw, ph) {
    var r = L.renderer(), s = new T.Scene(), turn = new T.Group(), size = Math.max(view.w, view.h);
    s.environment = L.envMap(); s.environmentIntensity = .55;
    if (view.bg) s.background = new T.Color(view.bg);
    turn.rotation.y = (view.yaw || 0) * Math.PI / 180; turn.add(obj); s.add(turn);
    var li = L.studioLights(size); li.position.set(view.x || 0, view.y, 0); s.add(li);
    var dist = size * 3.4, cam = new T.PerspectiveCamera(2 * Math.atan(view.h / 2 / dist) * 180 / Math.PI, pw / ph, size * .2, size * 12);
    cam.position.set(view.x || 0, view.y + size * .16, dist); cam.lookAt(view.x || 0, view.y, 0);
    r.setRenderTarget(null); r.setSize(pw, ph, false); r.setClearColor(0, 0);
    r.render(s, cam);
    var c = document.createElement('canvas'); c.width = pw; c.height = ph;
    c.getContext('2d').drawImage(r.domElement, 0, 0);
    turn.remove(obj);
    return c;
  };
  /* A character that stays alive on its own canvas (the studio's turntable, The End page). look and opts as LH.avatarSvg.
     -> {draw(canvas, w, h, yaw, seconds), dispose()} */
  L.portrait = function (look, o) {
    o = o || {};
    var c = L.hero.build(look, o), vb = L.hero.window(look, o), s = new T.Scene(), turn = new T.Group(), size = Math.max(vb[2], vb[3]), mid = -(vb[1] + vb[3] / 2);
    s.environment = L.envMap(); s.environmentIntensity = .55;
    if (o.bg) s.background = new T.Color(o.bg);
    turn.add(c.obj); s.add(turn);
    var li = L.studioLights(size); li.position.set(0, mid, 0); s.add(li);
    var dist = size * 3.4, cam = new T.PerspectiveCamera(10, 1, size * .2, size * 12);
    return {
      char: c,
      draw: function (canvas, w, h, yaw, t) {
        var r = L.renderer(), vh = Math.max(vb[3], vb[2] * h / w);
        cam.fov = 2 * Math.atan(vh / 2 / dist) * 180 / Math.PI; cam.aspect = w / h; cam.updateProjectionMatrix();
        cam.position.set(0, mid + size * .16, dist); cam.lookAt(0, mid, 0);
        turn.rotation.y = (yaw || 0) * Math.PI / 180; c.idle(t || 0);
        r.setRenderTarget(null); if (r.domElement.width !== w || r.domElement.height !== h) r.setSize(w, h, false);
        r.setClearColor(0, 0); r.clear(); r.render(s, cam);
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        var x = canvas.getContext('2d'); x.clearRect(0, 0, w, h); x.drawImage(r.domElement, 0, 0);
      },
      dispose: function () { c.dispose(); li.traverse(function (n) { if (n.shadow && n.shadow.map) n.shadow.map.dispose(); }); s.clear(); }
    };
  };
  /* For building and checking: many objects in a grid on the page. items = [[label, object, view?], ...]. */
  L.sheet = function (items, o) {
    o = o || {};
    var cell = o.cell || 200, box = document.createElement('div');
    box.style.cssText = 'display:grid;grid-template-columns:repeat(' + (o.cols || 6) + ',' + cell + 'px);gap:6px;background:' + (o.bg || '#FFF4DC') + ';padding:8px;font:600 12px Nunito,Arial;color:#2B2350;text-align:center';
    items.forEach(function (it) {
      var obj = it[1], v = it[2] || o.view, b;
      if (!v) { b = new T.Box3().setFromObject(obj); var q = b.getSize(new T.Vector3()), m = b.getCenter(new T.Vector3()), w = Math.max(q.x, q.y, 1) * 1.15; v = { x: m.x, y: m.y, w: w, h: w }; }
      v = Object.assign({ yaw: o.yaw || 0 }, v);
      var d = document.createElement('div'), c = L.shoot(obj, v, cell, cell);
      c.style.cssText = 'display:block;border-radius:10px;background:' + (o.tile || '#E9F3FF');
      d.appendChild(c); d.appendChild(document.createTextNode(it[0])); box.appendChild(d);
    });
    document.body.innerHTML = ''; document.body.appendChild(box);
    return items.length;
  };
})();
