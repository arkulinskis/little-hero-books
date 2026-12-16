// Is the child in front on every picture? Prints how much of the hero is visible, the worst first.
//   node tools/3d/hero-seen.mjs [story ...]     fails (exit 1) when a hero is less than 60 % visible, beds and windows apart
import { spawnSync } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), only = process.argv.slice(2), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lhseen-'));
const TUCKED = /^(star:9|christmas:(1|2|4|8)|goodnight:.*|bears:(6|7)|mice:3)$/;   // in bed, at a window, in the flour cart
fs.writeFileSync(path.join(dir, 'p.js'), `/**/const only=${JSON.stringify(only)},out=[];for(const k of Object.keys(LH.SCENES)){if(only.length&&!only.includes(k))continue;
const ps=['cover'];for(let i=0;i<LH.pageCount(k);i++)ps.push(i);for(const p of ps){const st=L.stage(k,p,{name:'J',pronoun:'she',look:LH.PEOPLE.v3});st.tick(1.2);
for(const h of st.heroes)out.push([k+':'+(p==='cover'?p:p+1),Math.round(st.seen(h)*100)]);st.dispose();}}
return 'SEEN'+JSON.stringify(out)+'SEEN'`);
const r = spawnSync('node', [path.join(here, 'shot.mjs'), path.join(dir, 'x.png'), '@' + path.join(dir, 'p.js')], { encoding: 'utf8', maxBuffer: 1e8 });
const m = /SEEN(.*)SEEN/.exec(r.stdout); if (!m) { console.log(r.stdout, r.stderr); process.exit(2); }
const list = JSON.parse(m[1].replace(/\\"/g, '"')).sort((a, b) => a[1] - b[1]), bad = list.filter(x => x[1] < 60 && !TUCKED.test(x[0]));
console.log(list.length + ' heroes. Least visible: ' + list.slice(0, 40).map(x => x.join(' ') + '%').join(', '));
console.log(bad.length ? 'HIDDEN: ' + bad.map(x => x.join(' ') + '%').join(', ') : 'HERO IN FRONT EVERYWHERE'); process.exit(bad.length ? 1 : 0);
