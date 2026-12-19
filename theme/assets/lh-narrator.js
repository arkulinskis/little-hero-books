/* lh-narrator.js: the storyteller voice (2026-12-18). The library stories were read by an expressive AI voice
   (IndexTTS-2.5, tools/narrate/narrate.py) once per pronoun, with the child's name cut out; the names were recorded
   on their own. Here a page's pieces and the hero's name clip are downloaded from Cloudflare R2 (LH.NARRATION in
   lh-narration.js says where), joined with short crossfades into one WAV and handed to the reader as steps:
     [{url: 'blob:...'}]                                   the whole page in the storyteller's voice
     [{url}, {speak: 'Anaïs'}, {url}]                      a name with no recording: the device voice says it
     [{url}, {speak: 'your own dedication'}]               words people wrote themselves
   LH.narrator.steps(book, page) -> Promise(steps) or null (no recording: stories people wrote, edited text).
   Pages that are the same are built once per visit (cache).
   Languages (2026-12-19): English is LH.NARRATION (lh-narration.js, IndexTTS-2.5); French, Spanish, Italian and Russian
   are LH.NARRATION_L (narration-<lang>.js, Chatterbox Multilingual), which lh-i18n.js loads only in that language.
   A language with no recording (Latvian for now) keeps the device voice. */
(function () {
  window.LH = window.LH || {};
  var ctx = null, decoded = {}, built = {}, builtOrder = [], FADE = 0.008;

  function data() {
    var lang = LH.lang || 'en', N = lang === 'en' ? LH.NARRATION : LH.NARRATION_L;
    return N && N.stories && (N.lang || 'en') === lang ? N : null;
  }
  function audioCtx() {
    if (!ctx) { var C = window.AudioContext || window.webkitAudioContext; if (!C) return null; ctx = new C(); }
    return ctx;
  }
  function decode(buf) {
    var c = audioCtx();
    return new Promise(function (ok, bad) {
      var p = c.decodeAudioData(buf, ok, bad);  // Safari: callbacks only
      if (p && p.then) p.then(ok, bad);
    });
  }
  /* mono Float32Array of one mp3, downloaded and decoded once per visit */
  function load(url) {
    if (!decoded[url]) {
      decoded[url] = fetch(url, { mode: 'cors' }).then(function (r) {
        if (!r.ok) throw new Error('narration ' + r.status);
        return r.arrayBuffer();
      }).then(decode).then(function (ab) {
        var a = ab.getChannelData(0);
        if (ab.numberOfChannels > 1) {
          var b = ab.getChannelData(1), m = new Float32Array(a.length);
          for (var i = 0; i < a.length; i++) m[i] = (a[i] + b[i]) / 2;
          a = m;
        }
        return { rate: ab.sampleRate, pcm: a };
      });
      decoded[url].catch(function () { delete decoded[url]; });
    }
    return decoded[url];
  }

  /* The same key as tools/narrate/narrate.py name_key(): sha1('lhb:' + NFC, trimmed, single-spaced, lower-cased). */
  var keys = {};
  function nameKey(name) {
    var n = String(name || '').normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase();
    if (keys[n]) return keys[n];
    if (!window.crypto || !crypto.subtle) return Promise.resolve('');
    keys[n] = crypto.subtle.digest('SHA-1', new TextEncoder().encode('lhb:' + n)).then(function (h) {
      return Array.prototype.map.call(new Uint8Array(h), function (b) { return ('0' + b.toString(16)).slice(-2); }).join('').slice(0, 16);
    }, function () { return ''; });
    return keys[n];
  }

  function pron(book) { var p = (book.hero || LH.GENERIC || {}).pronoun; return p === 'she' || p === 'he' ? p : 'they'; }

  /* What a page is made of: piece hashes, 'm' / 'p' / 'f' (the name's clips) and {speak: text}. null = no recording. */
  function plan(book, page) {
    var N = data(), st = book && book.story;
    if (!N || !st || st.custom || !page) return null;
    var rec = N.stories[st.key], L = N.lines || {}, pr = pron(book);
    if (page.kind === 'cover') return rec ? rec.title[pr] : null;
    if (page.kind === 'story') {
      if (!rec || !rec.pages[page.i]) return null;
      if (rec.lens && rec.lens[page.i] != null && st.text && st.text[page.i] != null && st.text[page.i].length !== rec.lens[page.i]) return null;  // text changed since recording
      return rec.pages[page.i][pr];
    }
    if (page.kind === 'end') return L.end || null;
    if (page.kind === 'goodnight') return L.goodnight || null;
    if (page.kind === 'dedication') {
      if (!L.belongs) return null;
      var own = (book.dedication || '').trim();
      if (own) return L.belongs.concat([{ speak: own }]);
      var d = book.hero ? L.dedication : L.dedication_generic;
      return d ? L.belongs.concat(d) : null;
    }
    return null;
  }

  function join(parts, rate) {
    var f = Math.round(FADE * rate), len = 0, i, j;
    parts.forEach(function (p) { len += p.length; });
    var out = new Float32Array(len), pos = 0;
    parts.forEach(function (p, k) {
      var o = k ? Math.min(f, p.length, pos) : 0, start = pos - o;
      for (i = 0; i < o; i++) { var t = i / o; out[start + i] = out[start + i] * (1 - t) + p[i] * t; }
      for (j = o; j < p.length; j++) out[start + j] = p[j];
      pos = start + p.length;
    });
    return out.subarray(0, pos);
  }
  function wav(pcm, rate) {
    var b = new ArrayBuffer(44 + pcm.length * 2), v = new DataView(b), s = function (o, t) { for (var i = 0; i < t.length; i++) v.setUint8(o + i, t.charCodeAt(i)); };
    s(0, 'RIFF'); v.setUint32(4, 36 + pcm.length * 2, true); s(8, 'WAVE'); s(12, 'fmt ');
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
    v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); s(36, 'data'); v.setUint32(40, pcm.length * 2, true);
    for (var i = 0, o = 44; i < pcm.length; i++, o += 2) { var x = Math.max(-1, Math.min(1, pcm[i])); v.setInt16(o, x < 0 ? x * 0x8000 : x * 0x7fff, true); }
    return new Blob([b], { type: 'audio/wav' });
  }

  function build(items, name) {
    var N = data();
    var needName = items.some(function (x) { return x === 'm' || x === 'p' || x === 'f'; });
    var nameP = needName ? nameKey(name).then(function (k) {
      var off = k && N.names && N.names[k];
      if (!off) return null;
      return load(N.names_base + k + '.mp3').then(function (a) {
        var cut = function (s, e) { return a.pcm.subarray(Math.round(s * a.rate), Math.round(e * a.rate)); };
        return { m: cut(off[0], off[1]), p: cut(off[2], off[3]), f: cut(off[4], off[5]) };
      }, function () { return null; });
    }) : Promise.resolve(null);
    var pieceP = Promise.all(items.map(function (x) { return typeof x === 'string' && x.length > 1 ? load(N.base + x + '.mp3') : null; }));
    return Promise.all([nameP, pieceP]).then(function (r) {
      var clips = r[0], got = r[1], steps = [], run = [], rate = 24000;
      var flush = function () { if (run.length) { steps.push({ url: URL.createObjectURL(wav(join(run, rate), rate)) }); run = []; } };
      items.forEach(function (x, i) {
        if (got[i]) { rate = got[i].rate; run.push(got[i].pcm); }
        else if (x === 'm' || x === 'p' || x === 'f') {
          if (clips) run.push(clips[x]);
          else { flush(); steps.push({ speak: x === 'p' ? name + '’s' : name }); }
        } else if (x && x.speak) { flush(); steps.push({ speak: x.speak }); }
      });
      flush();
      return steps;
    });
  }

  LH.narrator = {
    has: function (book) { var N = data(); return !!(N && book && book.story && !book.story.custom && N.stories[book.story.key]); },
    can: function (book, page) { return !!plan(book, page); },
    steps: function (book, page) {
      var items = plan(book, page);
      if (!items) return null;
      var name = (book.hero || LH.GENERIC || { name: 'Little Hero' }).name;
      var k = name + '|' + JSON.stringify(items);
      if (!built[k]) {
        built[k] = build(items, name);
        built[k].catch(function () { delete built[k]; });
        builtOrder.push(k);
        if (builtOrder.length > 40) {  // keep memory small on phones: forget the oldest pages
          var old = builtOrder.shift(), p = built[old];
          delete built[old];
          if (p) p.then(function (s) { s.forEach(function (x) { if (x.url) URL.revokeObjectURL(x.url); }); }, function () {});
        }
      }
      return built[k];
    },
    nameKey: nameKey,
    hasName: function (name) { var N = data(); return nameKey(name).then(function (k) { return !!(k && N && N.names && N.names[k]); }); }
  };
})();
