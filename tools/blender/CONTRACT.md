# The 3D kits: rules every model and script follows

**Axes and units** (Blender scripts through `kitlib.py`, GLB files, JavaScript): the drawings' own units. x right, y UP
(the SVG drawings' y is down: y3 = -y2), z TOWARD THE VIEWER. A model's origin is the drawing function's (x, y) anchor:
feet / base centre on the ground at 0,0,0. A drawing made at s = 1 has the same size as the model.

**Nodes**: one exported node per part, `kitlib.part(name, [(object(s), material), ...])`. World kit: `<kind>__<part>`
(`bear__body`, `bear__arm_wave`). Hero kit: `<option>__<value>[__<piece>]` (`hair__bob`, `hat__crown`, `eyes__cat__r`).

**Materials** by name only, the engine makes them (`L.named` in lh-3d.js): `c_RRGGBB` fixed colour, `s_<slot>` tinted at
run time; then flags `_gloss` (wet, enamel), `_metal`, `_glow` (lit), `_glass`, `_soft` (cloth, fur, felt), `_skin`,
`_two` (double sided). No flag = matte clay. No textures, no UVs.

**Look**: vinyl toy / clay storybook. Chunky, rounded, no thin or sharp bits, no ink outlines. Same palette and the same
recognisable shapes as the drawings (the drawing is the truth: an option must be recognisable as that option).

**Kits**: hero (characters), world (animals and creatures), things (trees, food, furniture, objects).

**Budget** (compressed): hero under 1.6 MB, world under 1.3 MB, things under 1.3 MB. Typical part 200-2500 triangles.

**Building**: `bash tools/blender/build.sh hero|world`; look with `node tools/3d/shot.mjs out.png "<js>"`.

**JavaScript**
- `lh-3d-hero.js`: `L.hero.build(look, {pose, mood, ghost})` -> character object (see the file's header).
- `lh-3d-world.js`, `lh-3d-things.js`: `L.world.<kind> = function (args) {...}`, args = the drawing function's own arguments. Returns
  `{obj, x, y, s, flip, place, r, h, light, tick}`: obj a THREE.Object3D in local units facing +z; x, y, s the drawing's
  anchor and scale (args[0..2] mostly), flip the drawing's flip; place 'ground' (default), 'air', 'wall' or 'front';
  r = half depth in local units; h = height (top surface for furniture); light = [{x, y, z, color, power, reach}] local;
  tick = function (t seconds) for small idle motion (optional).
