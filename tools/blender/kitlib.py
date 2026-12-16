"""Modelling helpers for the 3D kits (Blender 5.3, headless). Everything here takes MODEL coordinates, the same as the
app's drawings and the JavaScript engine: x right, y UP (the drawings' y is down: y3 = -y2), z TOWARD THE VIEWER, in
drawing units, with the drawing's anchor (the feet) at 0,0,0. Conversion to Blender's axes happens inside.

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P tools/blender/hero.py
"""
import math
import sys
import pathlib

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)


def V(x, y, z):
    return Vector((x, -z, y))


def unV(v):
    return (v.x, v.z, -v.y)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _obj(me, name="tmp"):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _bm(bm, name="tmp"):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return _obj(me, name)


def from_pydata(verts, faces):
    """verts in model coordinates."""
    bm = bmesh.new()
    vs = [bm.verts.new(V(*v)) for v in verts]
    for f in faces:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    return _bm(bm)


# ---------------------------------------------------------------- primitives (all closed, so they can be fused)
def ell(c, r, rot=(0, 0, 0), seg=28):
    """Ellipsoid. c centre, r (rx, ry, rz) or a number, rot degrees about model x, y, z."""
    if not hasattr(r, "__len__"):
        r = (r, r, r)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(8, seg * 2 // 3), radius=1)
    R = Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X")
    for v in bm.verts:
        p = R @ Vector((v.co.x * r[0], v.co.z * r[1], -v.co.y * r[2]))
        v.co = V(p.x + c[0], p.y + c[1], p.z + c[2])
    return _bm(bm)


def capsule(p0, p1, r0, r1=None, seg=16):
    """A tapered limb between two points with round ends."""
    r1 = r0 if r1 is None else r1
    bm = bmesh.new()
    for p, r in ((p0, r0), (p1, r1)):
        g = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg * 2 // 3, radius=r)
        bmesh.ops.translate(bm, verts=g["verts"], vec=V(*p))
    h = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[e for e in h["geom_interior"] if isinstance(e, bmesh.types.BMVert)], context="VERTS")
    return _bm(bm)


def spline(pts, n=24):
    """Catmull-Rom through model points (any tuple length): n points."""
    P = [tuple(p) for p in pts]
    if len(P) == 2:
        return [tuple(a + (b - a) * i / (n - 1) for a, b in zip(*P)) for i in range(n)]
    P = [tuple(2 * a - b for a, b in zip(P[0], P[1]))] + P + [tuple(2 * a - b for a, b in zip(P[-1], P[-2]))]
    out, m = [], len(P) - 3
    for i in range(n):
        u = i / (n - 1) * m
        k = min(int(u), m - 1)
        t = u - k
        a, b, c, d = P[k:k + 4]
        out.append(tuple(.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    return out


def tube(pts, r, n=24, seg=12, flat=1.0, smooth=True):
    """A round-ended tube along points; r = a number or a list of radii (interpolated along the curve). flat < 1
    squashes it toward the viewer axis (ribbons)."""
    path = [Vector(p) for p in (spline(pts, n) if smooth else pts)]
    rs = r if hasattr(r, "__len__") else [r]
    def rad(t):
        if len(rs) == 1:
            return rs[0]
        u = t * (len(rs) - 1)
        k = min(int(u), len(rs) - 2)
        return rs[k] + (rs[k + 1] - rs[k]) * (u - k)
    rings, up, m = [], None, len(path)
    cum = [0]
    for i in range(1, m):
        cum.append(cum[-1] + (path[i] - path[i - 1]).length)
    L = cum[-1] or 1
    def frame(i, up):
        d = (path[min(i + 1, m - 1)] - path[max(i - 1, 0)]).normalized()
        if up is None:
            up = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0))
        s = d.cross(up).normalized()
        return d, s, s.cross(d).normalized()
    def ring(c, s, u, q):
        return [c + s * (math.cos(a) * q) + u * (math.sin(a) * q * flat) for a in (2 * math.pi * k / seg for k in range(seg))]
    for i in range(m):
        d, s, up = frame(i, up)
        q = max(.01, rad(cum[i] / L))
        if i == 0:
            for a in (80, 55, 28):
                rings.append(ring(path[0] - d * q * math.sin(math.radians(a)), s, up, q * math.cos(math.radians(a))))
        rings.append(ring(path[i], s, up, q))
        if i == m - 1:
            for a in (28, 55, 80):
                rings.append(ring(path[i] + d * q * math.sin(math.radians(a)), s, up, q * math.cos(math.radians(a))))
    verts = [tuple(v) for rg in rings for v in rg]
    faces = [(a * seg + k, a * seg + (k + 1) % seg, (a + 1) * seg + (k + 1) % seg, (a + 1) * seg + k) for a in range(len(rings) - 1) for k in range(seg)]
    faces += [tuple(range(seg)), tuple(range((len(rings) - 1) * seg, len(rings) * seg))]
    return from_pydata(verts, faces)


def box(c, size, r=4, seg=3, rot=(0, 0, 0)):
    """Rounded box, centre c, size (w, h, d)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[2], v.co.z * size[1]))
    r = min(r, min(size) * .49)
    if r > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=seg, profile=.5, affect="EDGES")
    R = Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X")
    for v in bm.verts:
        p = R @ Vector(unV(v.co))
        v.co = V(p.x + c[0], p.y + c[1], p.z + c[2])
    return _bm(bm)


def lathe(profile, c=(0, 0, 0), seg=40, sx=1.0, sz=1.0, tilt=0):
    """Turn a profile [(radius, y), ...] (bottom to top or top to bottom) round the y axis; ends are closed."""
    verts, faces, n = [], [], len(profile)
    for r, y in profile:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            x, yy, z = max(r, .02) * math.cos(a) * sx, y, max(r, .02) * math.sin(a) * sz
            if tilt:
                t = math.radians(tilt)
                x, yy = x * math.cos(t) - yy * math.sin(t), x * math.sin(t) + yy * math.cos(t)
            verts.append((x + c[0], yy + c[1], z + c[2]))
    for i in range(n - 1):
        faces += [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for k in range(seg)]
    faces += [tuple(range(seg)), tuple(range((n - 1) * seg, n * seg))]
    return from_pydata(verts, faces)


def svg_path(d, n=10):
    """SVG path text (M L H V C Q T S A Z, absolute or relative) -> list of (points [(x, y2d)], closed)."""
    import re
    tok = re.findall(r"[MLHVCQTSAZmlhvcqtsaz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    i, cur, start, subs, pts, last, cmd = 0, (0., 0.), (0., 0.), [], [], None, None
    def num():
        nonlocal i
        i += 1
        return float(tok[i - 1])
    while i < len(tok):
        if tok[i].isalpha():
            cmd = tok[i]
            i += 1
            if cmd in "Zz":
                subs.append((pts, True)); pts = []; cur = start; last = None
                continue
        rel, C = cmd.islower(), cmd.upper()
        ox, oy = cur if rel else (0, 0)
        if C == "M":
            if pts:
                subs.append((pts, False))
            cur = start = (num() + ox, num() + oy); pts = [cur]; cmd = "l" if rel else "L"; last = None
            continue
        if not pts:
            pts = [cur]
        if C == "L":
            cur = (num() + ox, num() + oy); pts.append(cur); last = None
        elif C == "H":
            cur = (num() + ox, cur[1]); pts.append(cur); last = None
        elif C == "V":
            cur = (cur[0], num() + oy); pts.append(cur); last = None
        elif C in "CS":
            p0 = cur
            c1 = (num() + ox, num() + oy) if C == "C" else ((2 * cur[0] - last[0], 2 * cur[1] - last[1]) if last else cur)
            c2 = (num() + ox, num() + oy); p = (num() + ox, num() + oy)
            for k in range(1, n + 1):
                t = k / n; a = 1 - t
                pts.append(tuple(a ** 3 * p0[j] + 3 * a * a * t * c1[j] + 3 * a * t * t * c2[j] + t ** 3 * p[j] for j in (0, 1)))
            cur, last = p, c2
        elif C in "QT":
            p0 = cur
            c1 = (num() + ox, num() + oy) if C == "Q" else ((2 * cur[0] - last[0], 2 * cur[1] - last[1]) if last else cur)
            p = (num() + ox, num() + oy)
            for k in range(1, n + 1):
                t = k / n; a = 1 - t
                pts.append(tuple(a * a * p0[j] + 2 * a * t * c1[j] + t * t * p[j] for j in (0, 1)))
            cur, last = p, c1
        elif C == "A":
            rx, ry, phi, fa, fs = num(), num(), num(), num(), num()
            p0, p = cur, (num() + ox, num() + oy)
            dx, dy = (p0[0] - p[0]) / 2, (p0[1] - p[1]) / 2
            lam = (dx / rx) ** 2 + (dy / ry) ** 2
            if lam > 1:
                rx *= math.sqrt(lam); ry *= math.sqrt(lam)
            q = max(0, (rx * ry) ** 2 - (rx * dy) ** 2 - (ry * dx) ** 2) / max(1e-9, (rx * dy) ** 2 + (ry * dx) ** 2)
            s = math.sqrt(q) * (-1 if fa == fs else 1)
            cx_, cy_ = s * rx * dy / ry, -s * ry * dx / rx
            cx, cy = cx_ + (p0[0] + p[0]) / 2, cy_ + (p0[1] + p[1]) / 2
            a0, a1 = math.atan2((dy - cy_) / ry, (dx - cx_) / rx), math.atan2((-dy - cy_) / ry, (-dx - cx_) / rx)
            da = a1 - a0
            if fs and da < 0: da += 2 * math.pi
            if not fs and da > 0: da -= 2 * math.pi
            for k in range(1, 2 * n + 1):
                a = a0 + da * k / (2 * n)
                pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
            cur, last = p, None
    if pts:
        subs.append((pts, False))
    return subs


def outline(d, n=10):
    """The first closed shape of an SVG path as model points [(x, y up)], without repeated points."""
    pts = [(x, -y) for x, y in svg_path(d, n)[0][0]]
    out = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, out[-1]) > .05:
            out.append(p)
    if math.dist(out[0], out[-1]) < .05:
        out.pop()
    return out


def plate(pts, depth=8, z=0, bevel=2, seg=3, holes=()):
    """A flat shape (model x, y points) with thickness `depth` centred on z and soft edges. holes = more point lists."""
    cu = bpy.data.curves.new("tmp", "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    bevel = min(bevel, depth * .49)
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = depth / 2 - bevel, bevel, seg, -bevel
    for ps in [pts] + list(holes):
        sp = cu.splines.new("POLY")
        sp.points.add(len(ps) - 1)
        for p, q in zip(sp.points, ps):
            p.co = (q[0], q[1], 0, 1)
        sp.use_cyclic_u = True
    ob = _obj(cu)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.01)
    for v in bm.verts:  # curve plane (x, y) + thickness -> model
        v.co = V(v.co.x, v.co.y, v.co.z + z)
    return _bm(bm)


def puff(pts, h, z=0, back=0.0, rings=7):
    """A cushion: the outline domes toward the viewer by h (and backward by `back`). For star-shaped outlines."""
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    n, verts, faces = len(pts), [], []
    hs = [(math.cos(t * math.pi / 2), h * math.sin(t * math.pi / 2)) for t in (i / rings for i in range(rings))]
    bk = [(math.cos(t * math.pi / 2), -back * math.sin(t * math.pi / 2)) for t in (i / rings for i in range(rings - 1, 0, -1))] if back else []
    for k, dz in bk + hs:
        verts += [(cx + (p[0] - cx) * k, cy + (p[1] - cy) * k, z + dz) for p in pts]
    m = len(bk) + len(hs)
    for i in range(m - 1):
        faces += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
    verts.append((cx, cy, z + h)); top = len(verts) - 1
    faces += [((m - 1) * n + j, (m - 1) * n + (j + 1) % n, top) for j in range(n)]
    if back:
        verts.append((cx, cy, z - back)); b = len(verts) - 1
        faces += [((j + 1) % n, j, b) for j in range(n)]
    else:
        faces.append(tuple(reversed(range(n))))
    return from_pydata(verts, faces)


def star_pts(r, inner=.45, n=5, c=(0, 0)):
    return [(c[0] + (r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / n), c[1] + (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / n)) for i in range(2 * n)]


def torus(c, R, r, rot=(0, 0, 0), seg=40, rs=12, sy=1.0):
    """A ring facing the viewer (rot degrees about x, y, z); sy squashes it vertically."""
    M = Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X")
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for k in range(rs):
            b = 2 * math.pi * k / rs
            q = R + r * math.cos(b)
            p = M @ Vector((q * math.cos(a), q * math.sin(a) * sy, r * math.sin(b)))
            verts.append((p.x + c[0], p.y + c[1], p.z + c[2]))
    faces = [(i * rs + k, i * rs + (k + 1) % rs, ((i + 1) % seg) * rs + (k + 1) % rs, ((i + 1) % seg) * rs + k) for i in range(seg) for k in range(rs)]
    return from_pydata(verts, faces)


# ---------------------------------------------------------------- operations
def _select(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def join(objs):
    objs = [o for o in objs if o]
    if len(objs) > 1:
        _select(objs)
        bpy.ops.object.join()
    return objs[0]


def apply(ob, kind, **props):
    m = ob.modifiers.new("m", kind)
    for k, v in props.items():
        setattr(m, k, v)
    _select([ob])
    bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def fuse(objs, voxel=2.0, smooth=6, tris=3000, factor=.5):
    """Melt closed shapes into one soft clay surface: voxel remesh, smooth, simplify to about `tris` triangles."""
    ob = join(objs) if isinstance(objs, (list, tuple)) else objs
    apply(ob, "REMESH", mode="VOXEL", voxel_size=voxel)
    if smooth:
        apply(ob, "SMOOTH", factor=factor, iterations=smooth)
    return simplify(ob, tris)


def simplify(ob, tris):
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if tris and n > tris:
        apply(ob, "DECIMATE", ratio=tris / n)
    return ob


def cut(ob, cutter, op="DIFFERENCE"):
    """Boolean with one closed object (the cutter is deleted)."""
    apply(ob, "BOOLEAN", operation=op, object=cutter, solver="EXACT")
    bpy.data.objects.remove(cutter)
    return ob


def displace(ob, fn):
    """Move every vertex along its normal by fn(x, y, z) (model coordinates): grooves, folds, wool."""
    me = ob.data
    ns = [v.normal.copy() for v in me.vertices]
    for v, n in zip(me.vertices, ns):
        v.co += n * fn(*unV(v.co))
    return ob


def warp(ob, fn):
    """fn(x, y, z) -> (x, y, z) for every vertex (model coordinates)."""
    for v in ob.data.vertices:
        v.co = V(*fn(*unV(v.co)))
    return ob


def mirror(ob, keep=True):
    """A copy mirrored left-right (x -> -x). Returns [ob, copy], or just the copy with keep=False."""
    c = ob.copy()
    c.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(c)
    for v in c.data.vertices:
        v.co.x *= -1
    c.data.flip_normals()
    if not keep:
        bpy.data.objects.remove(ob)
        return c
    return [ob, c]


# ---------------------------------------------------------------- parts and export
def mat(name):
    """Material by NAME (the engine makes the real one): c_RRGGBB or s_slot, + _gloss _metal _glow _glass _soft _skin."""
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        if name.startswith("c_"):
            h = name[2:8]
            m.diffuse_color = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)] + [1]
    return m


def part(name, pieces):
    """One exported node. pieces = [(object or [objects], material name), ...]. name: 'bear__body'."""
    obs = []
    for obj, m in pieces:
        o = join(obj) if isinstance(obj, (list, tuple)) else obj
        o.data.materials.clear()
        o.data.materials.append(mat(m))
        for p in o.data.polygons:
            p.material_index = 0
            p.use_smooth = True
        obs.append(o)
    ob = join(obs)
    ob.name = ob.data.name = name
    ob["keep"] = 1
    return ob


def export(name):
    for o in list(bpy.data.objects):
        if not o.get("keep"):
            bpy.data.objects.remove(o)
    n = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects)
    f = str(OUT / (name + ".glb"))
    bpy.ops.export_scene.gltf(filepath=f, export_format="GLB", export_yup=True, export_apply=True, export_animations=False,
                              export_texcoords=False, export_extras=False, export_materials="EXPORT")
    print("KIT %s: %d parts, %d triangles -> %s" % (name, len(bpy.data.objects), n, f))
