// Look at story pictures in 3D next to their drawings, by the names of Admin -> 3D lab.
//   node tools/3d/pics.mjs out.png goats:3 star:cover lion [--w=600] [--cols=2] [--only3d] [--look={"hat":"crown"}] [--dump: where everything stands]
// A bare story name means all its pictures. Prints what broke.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), [out, ...args] = process.argv.slice(2);
const opt = k => { const a = args.find(x => x.startsWith('--' + k + '=')); return a ? a.slice(k.length + 3) : null; };
const names = args.filter(a => !a.startsWith('--')), W = +(opt('w') || 400), one = args.includes('--only3d'), dump = args.includes('--dump'), cols = +(opt('cols') || (one ? 4 : 2)), look = opt('look') || 'null';
const js = `const W=${W},one=${one},dump=${dump},look=${look};document.body.innerHTML='';document.body.style.cssText='margin:0;background:#222;color:#fff;font:700 14px Arial';
const g=document.createElement('div');g.style.cssText='display:grid;grid-template-columns:repeat(${cols * (one ? 1 : 2)},'+W+'px);gap:6px';document.body.appendChild(g);
const list=[];for(const n of ${JSON.stringify(names)}){const [k,p]=n.split(':');if(p)list.push([k,p==='cover'?p:p-1]);else{list.push([k,'cover']);for(let i=0;i<LH.pageCount(k);i++)list.push([k,i]);}}
const bad=[];for(const [K,p] of list){const hero={name:'Juniper',pronoun:'she',look:Object.assign({},LH.PEOPLE.v3,look)};const c=document.createElement('canvas');let err='';
try{L.still=true;const st=L.stage(K,p,hero);L.still=false;await st.warm(W,W*.7);st.tick(1.2);st.draw(c,W*2,Math.round(W*1.4));if(dump)bad.push('\\n'+K+':'+p+' '+st.mood.name+' '+st.items.map(q=>q.kind+'['+q.how+(q.host?'>'+q.host.kind:'')+' d'+Math.round(q.d)+' Y'+Math.round(q.Y)+']').join(' '));st.dispose();}catch(e){err=String(e);bad.push(K+':'+p+' '+err);}
c.style.cssText='width:'+W+'px;display:block';const a=document.createElement('div');a.append(K+':'+(p==='cover'?p:p+1)+' '+err,c);g.append(a);
if(!one){const b=document.createElement('div');b.append('drawing');b.insertAdjacentHTML('beforeend','<div style="width:'+W+'px">'+(LH.sceneSvg2d||LH.sceneSvg)(K,p,hero,{clip:'x'+K+p})+'</div>');g.append(b);}}
return list.length+' pictures, broken: '+(bad.join(' | ')||'none')`;
const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'lhpics-')), 'p.js'); fs.writeFileSync(f, js.replace(/^/, '/**/'));
const r = spawnSync('node', [path.join(here, 'shot.mjs'), out, '@' + f, String(cols * (one ? 1 : 2) * (W + 6))], { encoding: 'utf8' });
console.log(((r.stdout || '') + (r.stderr || '')).slice(-6000));
