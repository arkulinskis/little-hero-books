// Look at the 3D kits: run some JavaScript in tools/3d/preview.html with a real GPU and save a full-page screenshot.
//   node tools/3d/shot.mjs out.png "LH.l3d.sheet([['bear', LH.l3d.parts('world', ['bear__body'])]])" [width]
//   the script may also be a file: node tools/3d/shot.mjs out.png @my-sheet.js
// In the script: LH.l3d (L.part, L.parts, L.sheet, L.hero.build, L.world.<kind>), T = LH.l3d.T. It may return a Promise.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
import { spawn } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
let [out, js, width] = process.argv.slice(2);
if (js.startsWith('@')) js = fs.readFileSync(js.slice(1), 'utf8');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.glb': 'model/gltf-binary', '.svg': 'image/svg+xml' };
const srv = http.createServer((q, s) => {
  const f = path.join(root, decodeURIComponent(q.url.split('?')[0]));
  if (!f.startsWith(root) || !fs.existsSync(f)) { s.writeHead(404); s.end(); return; }
  s.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-store' }); fs.createReadStream(f).pipe(s);
});
await new Promise(r => srv.listen(0, '127.0.0.1', r));
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lh3d-'));
fs.writeFileSync(path.join(dir, 's.json'), JSON.stringify([{ waitFor: 'window.READY3D', timeout: 60000 },
  { eval: `(async()=>{const L=LH.l3d,T=L.T;${/^\s*(return|const|let|var|for|if|\/\/|\/\*)/.test(js) ? js : 'return ' + js}})()` }, { wait: 150 }, { shot: 'shot', full: true }]));
const p = spawn('node', [path.join(root, 'tools/live/drive.mjs'), `http://127.0.0.1:${srv.address().port}/tools/3d/preview.html`, path.join(dir, 's.json'), dir],
  { env: { ...process.env, GL: '1', WINDOW: (width || '1260') + ',900' }, stdio: ['ignore', 'inherit', 'inherit'] });
p.on('exit', () => { srv.close(); const f = path.join(dir, 'shot.png'); if (fs.existsSync(f)) { fs.copyFileSync(f, out); console.log('saved', out); } process.exit(0); });
