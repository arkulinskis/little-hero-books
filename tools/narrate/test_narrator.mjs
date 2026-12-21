// Browser test of the storyteller (lh-narrator.js + the reader's Read to me), against the LOCAL narration folder
// (no R2 needed): node tools/narrate/test_narrator.mjs [story] [name] [lang]
// Uses the Playwright copy in ../redline-jira (PW env var to override). Prints one line per check, exits 1 on a failure.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const out = process.env.LHB_NARRATION || path.resolve(root, '../little-hero-books-narration');
const story = process.argv[2] || 'bears', name = process.argv[3] || 'Mila', lang = process.argv[4] || 'en';
const require = createRequire(process.env.PW || path.resolve(root, '../redline-jira/package.json'));
const { chromium } = require('playwright');
const stories = execFileSync('python', ['-c', `import sys,json; sys.path.insert(0, r'${path.join(root, 'tools/narrate')}'); import narrate; narrate.stories(); T = {} if '${lang}' == 'en' else __import__('StoryText_${lang}').TEXT; print(json.dumps({s['key']: T.get(s['key'], s)['pages'] for s in narrate.stories()}))`]).toString();
const types = { '.js': 'text/javascript', '.html': 'text/html', '.mp3': 'audio/mpeg', '.json': 'application/json', '.css': 'text/css' };
const srv = http.createServer((q, s) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/') { s.writeHead(200, { 'content-type': 'text/html' }); return s.end(PAGE); }
  if (u === '/stories.json') { s.writeHead(200, { 'content-type': 'application/json' }); return s.end(stories); }
  const f = u.startsWith('/narr/') ? path.join(out, u.slice(6)) : path.join(root, u);
  fs.readFile(f, (e, b) => { if (e) { s.writeHead(404); return s.end(); } s.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' }); s.end(b); });
});
const PAGE = `<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/theme/assets/app.css"><body><div id="r"></div>
<script>window.UI_PREVIEW = 1;</script>
<script src="/theme/assets/lh-kit.js"></script><script src="/theme/assets/lh-avatar.js"></script><script src="/theme/assets/lh-scenes.js"></script>
<script src="/theme/assets/lh-book.js"></script><script src="/theme/assets/lh-narration.js"></script>
${lang === 'en' ? '' : `<script src="/theme/assets/narration-${lang}.js"></script>`}
<script>LH.lang = '${lang}'; (function (N) { N.base = '/narr/pieces/'; N.names_base = '/narr/names${lang === 'en' ? '' : '-' + lang}/'; })(LH.lang === 'en' ? LH.NARRATION : LH.NARRATION_L);</script>
<script src="/theme/assets/lh-narrator.js"></script>`;
await new Promise(r => srv.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({ executablePath: process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', args: ['--autoplay-policy=no-user-gesture-required'] });
const page = await browser.newPage();
const errors = []; page.on('pageerror', e => errors.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
let bad = 0; const check = (ok, msg) => { console.log((ok ? 'ok   ' : 'FAIL ') + msg); if (!ok) bad++; };
const res = await page.evaluate(async ({ story, name }) => {
  const all = await (await fetch('/stories.json')).json();
  const book = { story: { key: story, text: all[story], title: '{name}' }, hero: { name, pronoun: 'she' }, dedication: '' };
  const dur = async url => { const b = await (await fetch(url)).arrayBuffer(); const c = new AudioContext(); return (await c.decodeAudioData(b)).duration; };
  const out = {};
  // every library story: each page has a recording that fits today's text
  out.gaps = [];
  for (const k of Object.keys(all)) for (let i = 0; i < all[k].length; i++) for (const pronoun of ['she', 'he', 'they'])
    if (!LH.narrator.can({ story: { key: k, text: all[k] }, hero: { name, pronoun } }, { kind: 'story', i })) out.gaps.push(k + ' ' + i + ' ' + pronoun);
  out.stories = Object.keys(all).length;
  for (const [label, pg] of [['cover', { kind: 'cover' }], ['dedication', { kind: 'dedication' }], ['page1', { kind: 'story', i: 1 }], ['page3', { kind: 'story', i: 3 }], ['end', { kind: 'end' }]]) {
    const st = await LH.narrator.steps(book, pg);
    if (!st) { out[label] = { n: 0, urls: 0, speak: [], secs: 0 }; continue; }
    out[label] = { n: st.length, urls: st.filter(s => s.url).length, speak: st.filter(s => s.speak).map(s => s.speak), secs: st[0].url ? await dur(st[0].url) : 0 };
  }
  const odd = { ...book, hero: { name: 'Zxqvyn', pronoun: 'he' } };
  const st2 = await LH.narrator.steps(odd, { kind: 'story', i: 3 });
  out.unknown = { n: st2.length, speak: st2.filter(s => s.speak).map(s => s.speak) };
  const mine = { ...book, dedication: 'Love from Grandma' };
  const st3 = await LH.narrator.steps(mine, { kind: 'dedication' });
  out.own = (st3 || []).map(s => s.speak || 'audio');
  const edited = { ...book, story: { ...book.story, text: book.story.text.map((t, i) => i === 2 ? t + ' More.' : t) } };
  out.edited = LH.narrator.steps(edited, { kind: 'story', i: 2 }) === null;
  out.custom = LH.narrator.steps({ ...book, story: { ...book.story, custom: true } }, { kind: 'story', i: 0 }) === null;
  // the reader: Read to me plays the storyteller's clip
  const el = document.getElementById('r');
  const rd = LH.reader(el, book, { start: 2, noAsk: true, colour: false });
  el.querySelector('[data-rd=speak]').click();
  await new Promise(r => setTimeout(r, 2500));
  const a = rd.audio();
  out.reader = { src: a && a.src.slice(0, 5), paused: a ? a.paused : null, t: a ? a.currentTime : 0 };
  return out;
}, { story, name });
console.log(JSON.stringify(res));
check(!res.gaps.length, `all ${res.stories} stories have every page ${res.gaps.slice(0, 5)}`);
check(res.cover.n === 1 && res.cover.urls === 1 && res.cover.secs > 1, `cover is one clip (${res.cover.secs.toFixed(1)} s)`);
check(res.dedication.n === 1 && res.dedication.secs > 3, `dedication is one clip (${res.dedication.secs.toFixed(1)} s)`);
check(res.page1.n === 1 && res.page1.secs > 8, `page 2 is one clip with ${name} in it (${res.page1.secs.toFixed(1)} s)`);
check(res.page3.n === 1 && res.page3.secs > 8, `page 4 is one clip (${res.page3.secs.toFixed(1)} s)`);
check(res.end.n === 1, 'The End is one clip');
check(res.unknown.speak.length >= 1 && res.unknown.speak.every(s => s.startsWith('Zxqvyn')), `an unrecorded name goes to the device voice (${res.unknown.speak.length}x)`);
check(res.own.join(',') === 'audio,Love from Grandma', 'a dedication people wrote is read by the device voice after "This book belongs to"');
check(res.edited, 'an edited page falls back to the device voice');
check(res.custom, 'stories people write use the device voice');
check(res.reader.src === 'blob:' && res.reader.paused === false && res.reader.t > 0.5, `Read to me plays the storyteller (t=${res.reader.t.toFixed(1)} s)`);
check(!errors.length, 'no page errors ' + errors.join(' | '));
await browser.close(); srv.close();
process.exit(bad ? 1 : 0);
