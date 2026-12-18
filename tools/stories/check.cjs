// Draw every page of the recipe stories (tools/stories/new) in node and report problems: a kit part that doesn't exist,
// a drawing error, no hero. Run python tools/stories/build.py first.   node tools/stories/check.cjs [key ...]
global.window = global;
global.document = { createElement: () => ({ getContext: () => null, style: {} }), addEventListener() {}, querySelectorAll: () => [], documentElement: { style: {}, removeAttribute() {}, setAttribute() {} } };
global.localStorage = { getItem: () => null, setItem() {} }; global.navigator = { userAgent: 'node' };
const fs = require('fs'), vm = require('vm'), path = require('path'), dir = path.join(__dirname, '../../theme/assets/');
const warns = []; console.warn = m => warns.push(String(m)); const errs = []; const ce = console.error; console.error = (...a) => errs.push(a.join(' '));
for (const f of ['lh-kit.js', 'lh-avatar.js', 'lh-scenes.js', 'lh-stories-more.js']) { try { vm.runInThisContext(fs.readFileSync(dir + f, 'utf8'), { filename: f }); } catch (e) { if (f !== 'lh-kit.js') ce('load', f, e.message); } }
const src = path.join(__dirname, 'new'), only = process.argv.slice(2);
let bad = 0, n = 0;
for (const f of fs.readdirSync(src).filter(f => f.endsWith('.json'))) {
  const s = JSON.parse(fs.readFileSync(path.join(src, f), 'utf8'));
  if (only.length && !only.includes(s.key)) continue;
  const hero = { name: 'Mila', pronoun: 'she', look: Object.assign({}, LH.PEOPLE.v3) };
  for (const p of ['cover'].concat(s.pages.map((_, i) => i))) {
    warns.length = 0; errs.length = 0; n++;
    let heroes = 0; const hook = (o, look) => { heroes++; return LH.figure(look, o); };
    const svg = LH.sceneSvg(s.key, p, hero, { heroHook: hook });
    const why = [];
    if (!svg || svg.length < 2000) why.push('empty picture');
    if (heroes !== 1) why.push(heroes + ' heroes');
    why.push(...warns, ...errs);
    if (why.length) { bad++; console.log(s.key + ':' + (p === 'cover' ? 'cover' : p + 1) + '  ' + why.join(' | ')); }
  }
}
console.log(n + ' pictures, ' + bad + ' with problems');
process.exit(bad ? 1 : 0);
