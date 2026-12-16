// node tools/3d/bundle.mjs : three.js + the loaders -> theme/assets/three-lh.js (run only when three-entry.js changes)
import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
const here = path.dirname(fileURLToPath(import.meta.url));
await build({ entryPoints: [path.join(here, 'three-entry.js')], bundle: true, minify: true, format: 'iife', globalName: 'LH_THREE', target: 'es2019',
  outfile: path.join(here, '../../theme/assets/three-lh.js'), legalComments: 'none',
  banner: { js: '/* three.js r171 + GLTFLoader + MeshoptDecoder (MIT, (c) three.js authors, Arseny Kapoulkine). Built by tools/3d/bundle.mjs. */' },
  footer: { js: 'window.LH_THREE=LH_THREE;' } });
