"""The things kit: trees and plants, food, furniture, objects and the 3D letters. -> out/things.glb
    bash tools/blender/build.sh things      (rules: CONTRACT.md; the matching JavaScript: theme/assets/lh-3d-things.js)"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kitlib import *  # noqa: E402,F403
from mathutils.bvhtree import BVHTree  # noqa: E402

reset()
WOOD, WOOD2, RED, SUN, GRN, SKY = "C98B4E", "A86B3A", "EF5A36", "FFC93C", "3DBE8B", "4EA8F5"
PINK, PLUM, WHITE, CREAM, STEEL, DARK = "FF8FB8", "8A6BD8", "FFFFFF", "FFF1DE", "C9C3D9", "3A2C40"
INK, LEAF, BARK = "4A3F6B", "3E8E4E", "8A5A3B"
TAU = 2 * math.pi
sin, cos, atan2, sqrt = math.sin, math.cos, math.atan2, math.sqrt


def capsule(p0, p1, r0, r1=None, seg=16):
    """kitlib's capsule as a plain tube: no doubled faces, half the triangles."""
    return tube([p0, p1], [r0, r0 if r1 is None else r1], seg=seg, smooth=False)


def c(h, flags=""):
    return "c_" + h + ("_" + flags if flags else "")


def sh(h, f):
    """LH.shade: darker for f < 0, lighter for f > 0."""
    v = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "%02X%02X%02X" % tuple(max(0, min(255, round(q * (1 + f) if f < 0 else q + (255 - q) * f))) for q in v)


def surf(ob, x, y, default=0.0):
    """z of the front surface of a model at (x, y)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    hit = BVHTree.FromBMesh(bm).ray_cast(V(x, y, 2000), Vector((0, 1, 0)))
    bm.free()
    return -hit[0].y if hit[0] is not None else default


def mv(ob, dx=0, dy=0, dz=0, s=1.0, rz=0):
    """Turn about z (degrees), scale, then move."""
    a = math.radians(rz)
    return warp(ob, lambda x, y, z: ((x * cos(a) - y * sin(a)) * s + dx, (x * sin(a) + y * cos(a)) * s + dy, z * s + dz))


def lump(x, y, z, a=2.2, f=.09):
    return a * (sin(x * f) * cos(y * f * 1.1 + z * f) + .6 * sin(z * f * 1.7 + x * f * .6))


def leafy(cs, voxel, tris, amp=3.2, f=.11):
    """Melted balls with a lumpy surface. cs = (x, y, z, r) or (x, y, z, rx, ry, rz)."""
    ob = fuse([ell(p[:3], p[3] if len(p) < 5 else p[3:], seg=20) for p in cs], voxel, 4, 0)
    displace(ob, lambda x, y, z: lump(x, y, z, amp * .6, f))
    return simplify(ob, tris)


def tops(cs, k=5):
    """Lighter clumps on the sunny side of the first k balls."""
    return [(p[0] - p[3] * .3, p[1] + p[3] * .5, p[2] + p[3] * .42, p[3] * .52, p[3] * .42, p[3] * .5) for p in cs[:k]]


# ================================================================= nature
def trunk(r, h, flare=1.5, seed=0):
    ob = lathe([(r * flare * 1.15, 0), (r * flare * 1.05, 4), (r * 1.18, h * .12), (r * .98, h * .3), (r * .9, h * .62), (r * .95, h)], seg=18)
    return displace(ob, lambda x, y, z: r * .055 * sin(6 * atan2(z, x) + seed))


CROWNS = {
    1: [(0, 190, 0, 70), (-60, 150, 0, 50), (60, 150, -4, 52), (-34, 238, -6, 46), (36, 232, 0, 48), (0, 155, 42, 44), (0, 160, -44, 48)],
    2: [(0, 180, 0, 76), (-52, 140, 14, 46), (54, 138, 6, 46), (0, 244, 0, 54), (-30, 205, 30, 44), (34, 200, 22, 42), (4, 150, -46, 46)],
    3: [(-12, 170, 0, 66), (-70, 158, -6, 46), (48, 178, 8, 58), (-40, 220, 8, 50), (20, 236, -6, 54), (76, 140, -8, 36), (-6, 142, 40, 44), (6, 165, -42, 46)],
}
for n, cs in CROWNS.items():
    crown = leafy(cs, 5, 1700)
    top = leafy(tops(cs), 5, 500, 2.5)
    ap, stalk = [], []
    for x, y in ((-34, 172), (28, 200), (50, 152), (-62, 146), (2, 244)):
        z = max(surf(crown, x, y, 30), surf(top, x, y, 0))
        ap.append(ell((x, y, z + 3), 10, seg=12))
        stalk.append(capsule((x, y + 8, z + 3), (x + 3, y + 15, z + 4), 1.8, 1.4, 6))
    part("tree__%d" % n, [(trunk(16, 130, seed=n), c(WOOD2)), (crown, "s_leaf_soft"), (top, "s_leaflt_soft")])
    part("tree__apples%d" % n, [(ap, c("E5432F", "gloss")), (stalk, c(WOOD2))])

ocs = [tuple(q * 1.6 for q in p) for p in CROWNS[1]]
roots = [capsule((sx * 22, 24, 10), (sx * 62, 3, 22), 13, 7) for sx in (-1, 1)] + [capsule((10, 20, -16), (30, 3, -44), 12, 6), capsule((-10, 20, -16), (-34, 3, -40), 12, 6)]
otr = fuse([trunk(34, 205, 1.35)] + roots, 3.5, 4, 1300)
doorz = surf(otr, 0, 22, 36)
ARCH = "M-18 0 L-18 -26 A18 18 0 0 1 18 -26 L18 0Z"
part("oak__body", [(otr, c(WOOD2)), (leafy(ocs, 8, 2200, 5, .07), "s_leaf_soft"), (leafy(tops(ocs), 8, 600, 4, .07), "s_leaflt_soft"),
                   (tube([(-22, 2, doorz + 2), (-22, 26, doorz + 2), (-15, 42, doorz + 1), (0, 49, doorz), (15, 42, doorz + 1), (22, 26, doorz + 2), (22, 2, doorz + 2)], 4.5, 18, 8), c(sh(WOOD2, -.25)))])
part("oak__dark", [(plate(outline(ARCH), 8, doorz - 1, 2), c(DARK))])
part("oak__lit", [(plate(outline(ARCH), 8, doorz - 1, 2), c("B87C20", "glow"))])

part("acacia__body", [(fuse([tube([(0, 0, 0), (2, 60, 4), (-4, 150, 0)], [15, 10, 10], 14), tube([(-4, 130, 0), (-28, 175, 6), (-58, 222, 0)], [9, 7, 6], 12),
                             tube([(-4, 140, 0), (20, 185, -8), (46, 224, 0)], [9, 7, 6], 12), tube([(-4, 140, 0), (0, 190, 18), (0, 226, 22)], [8, 7, 5], 12)], 3, 3, 900), c(WOOD2)),
                      (leafy([(-70, 226, 0, 48, 24, 40), (-10, 246, 4, 64, 28, 56), (58, 230, -4, 52, 25, 44), (-126, 214, 0, 34, 17, 30), (112, 217, 0, 34, 17, 30), (0, 230, 40, 46, 20, 34)], 4.5, 1500, 2.6, .14), c("7DBB55", "soft"))])


def tier(y0, r, y1, col):
    """One scalloped skirt of the Christmas tree."""
    ob = lathe([(r * .9, y0 - 6), (r, y0), (r * .95, y0 + 10), (r * .6, y0 + (y1 - y0) * .42), (r * .28, y0 + (y1 - y0) * .78), (r * .05, y1)], seg=60)

    def f(x, y, z):
        k = max(0, 1 - (y - y0) / (y1 - y0))
        w = abs(sin(atan2(z, x) * 6))
        d = 1 + .07 * k * w
        return (x * d, y - 20 * k * k * w, z * d)
    return (warp(ob, f), c(col, "soft"))


def xr(y):
    """Radius of the Christmas tree's surface at height y."""
    for y0, r, y1 in ((286, 96, 436), (180, 136, 360), (70, 170, 270)):
        if y >= y0 - 4:
            t = max(0, min(1, (y - y0) / (y1 - y0)))
            ks = ((0, 1), (.08, .95), (.42, .6), (.78, .28), (1, .05))
            for (a, p), (b, q) in zip(ks, ks[1:]):
                if t <= b:
                    return max(10, r * (p + (q - p) * (t - a) / (b - a)))
    return 170


def on(x, y, r):
    R = xr(y) + r * .4
    x = max(-R * .93, min(R * .93, x))
    return (x, y, sqrt(R * R - x * x))


balls, caps = {}, []
for x, y, col in [(-110, 96, "D8433A"), (70, 104, SKY), (-34, 126, SUN), (104, 200, PINK), (-84, 212, SKY), (20, 246, "D8433A"), (-40, 320, SUN), (46, 306, PINK), (120, 84, SUN)]:
    p = on(x, y, 14)
    balls.setdefault(col, []).append(ell(p, 14, seg=16))
    caps.append(ell((p[0], p[1] + 14, p[2]), 4, seg=8))
for y0, y1 in ((128, 108), (236, 218), (334, 316)):
    for i in range(17):
        a = math.radians(15 + i * 150 / 16)
        y = y0 + (y1 - y0) * i / 16 - 8 * sin(math.radians(i * 11))
        R = xr(y) + 3
        caps.append(ell((-R * cos(a), y, R * sin(a)), 4.6, seg=8))
part("xtree__body", [(lathe([(40, 0), (44, 4), (50, 42), (57, 45), (57, 54), (47, 54), (44, 46), (2, 46)], seg=28), c("D8433A", "gloss")), (lathe([(20, 40), (20, 90)], seg=16), c(WOOD2)),
                     tier(70, 170, 270, "2F7F4C"), tier(180, 136, 360, "3E9E5E"), tier(286, 96, 436, "4DB06B")] + [(v, c(k, "gloss")) for k, v in balls.items()] +
     [(caps, c("FFD25E", "gloss")), (puff(star_pts(34, .5, 5, (0, 446)), 13, 0, 13), c("B8861C", "glow"))])
part("xtree__lit", [([ell(on(x, y, 8), 9, seg=10) for x, y in ((-60, 120), (40, 150), (-100, 170), (90, 160), (-20, 270), (60, 270), (0, 380), (-50, 260), (-130, 76), (10, 80), (-10, 205))], c("B88C24", "glow"))])

for n, cs in {1: [(-34, 24, 0, 28), (0, 40, 2, 36), (36, 24, 0, 28), (0, 20, 22, 24)], 2: [(-30, 26, 4, 31), (12, 42, 0, 33), (42, 20, 4, 24), (-4, 18, 24, 24)]}.items():
    part("bush__%d" % n, [(leafy(cs, 3, 900, 2, .2), "s_leaf_soft"), (leafy(tops(cs, 3), 3, 260, 1.5, .2), "s_leaflt_soft")])


def petals(n, R, rx, ry, cy, z, th=3.2):
    return [mv(ell((0, R, 0), (rx, ry, th), seg=10), 0, cy, z, rz=360 * i / n) for i in range(n)]


part("flower__body", [(tube([(0, 0, 0), (2, 16, 2), (0, 34, 0)], 2.2, 5, 6), c(LEAF)), (ell((7, 12, 1), (8, 3.4, 2.4), (0, 0, 32), 8), c(LEAF)),
                      (petals(5, 9, 7, 7.5, 34, 2), "s_petal"), (ell((0, 34, 4), (6, 6, 4), seg=10), c(SUN))])
part("daisy__body", [(petals(8, 36, 13, 24, 0, 0, 7), c(WHITE)), (ell((0, 0, 5), (18, 18, 11), seg=16), c(SUN))])
part("reeds__body", [([tube(p, [5, 4.5, 1.6], 10, 6, .5) for p in ([(-10, 0, 0), (-44, 44, 8), (-70, 90, 12)], [(10, 0, 0), (40, 34, -6), (70, 70, -8)], [(0, 0, 6), (-14, 50, 16), (-40, 96, 22)], [(6, 0, 4), (22, 44, 14), (52, 96, 18)])], c("59B45E")),
                     ([tube(p, 3.4, 8, 6) for p in ([(-20, 0, 0), (-28, 80, 0), (-40, 150, 0)], [(0, 0, 0), (2, 100, 0), (-4, 180, 0)], [(20, 0, 0), (32, 70, 0), (46, 130, 0)])], c(LEAF)),
                     ([capsule((-3, 154, 0), (-5, 190, 0), 9, 8, 10), capsule((41, 114, 0), (51, 142, 0), 8.5, 7.5, 10), capsule((-36, 128, 0), (-41, 152, 0), 7.5, 7, 10)], c(BARK, "soft"))])
grain = [ell((sx * 7, 148 - i * 15 + (2 if sx > 0 else 0), (i % 2) * 3 - 1), (5.8, 10.5, 5.5), (0, 0, -24 * sx), 8) for i in range(5) for sx in (-1, 1)]
part("wheat__body", [(tube([(0, 0, 0), (4, 75, 2), (0, 148, 0)], 2.3, 6, 5), c("C9A23B")), (grain + [ell((0, 162, 0), (4.5, 10, 4.5), seg=8)], c("F0C24B"))])
cap = lathe([(50, 42), (59, 45), (61, 54), (54, 80), (38, 100), (18, 110), (1, 113)], seg=32)
spots = [ell((x, y, surf(cap, x, y) - 1), (r, r, 4), (-35 * (y - 50) / 50, 55 * x / 60, 0), 10) for x, y, r in ((-24, 78, 9), (14, 92, 7.5), (36, 64, 7), (-46, 58, 5), (4, 62, 6))]
part("mushroom__body", [(lathe([(19, 0), (21, 6), (15, 24), (16, 50)], seg=20), c(CREAM)), (cap, c(RED, "gloss")), (spots, c(WHITE))])
bo = []
for i, (x, y, z, a, b, d) in enumerate([(-32, 18, 2, 30, 24, 26), (10, 28, -8, 36, 34, 30), (47, 15, 4, 25, 20, 22), (4, 9, 26, 19, 14, 15)]):
    q = ell((0, 0, 0), 1, seg=18)
    warp(q, lambda u, v, w: tuple(math.copysign(abs(t) ** .8, t) for t in (u, v, w)))
    bo.append(warp(q, lambda u, v, w: (u * a + x + 2 * sin(v * 3 + i), v * b + y + 2 * sin(u * 3 + i * 2), w * d + z)))
part("rocks__body", [(bo[:2], c("A9A2C6")), (bo[2:], c("BDB6D6"))])
part("stone__body", [(displace(ell((0, 17, 0), (27, 18, 20), seg=18), lambda x, y, z: 1.2 * sin(x * .1 + z * .12)), c("A9A2C0", "gloss"))])
hy = fuse([ell((0, 24, 0), (90, 74, 62)), ell((0, 78, 0), (56, 52, 44))], 5, 6, 0)
displace(hy, lambda x, y, z: 2.2 * sin(atan2(z, x) * 22 + y * .05))
cut(hy, box((0, -200, 0), (900, 400, 900), 0))
part("hay__body", [(simplify(hy, 1500), c("F0C24B", "soft")), ([capsule(a, b, 2.4, 1.6, 6) for a, b in (((-50, 30, 50), (-72, 46, 66)), ((20, 90, 40), (38, 112, 52)), ((54, 40, 46), (80, 50, 56)), ((-16, 118, 20), (-30, 146, 26)), ((0, 20, 60), (14, 8, 78)))], c("C99A2E"))])
# the enormous turnip: the root's tip at -42, the body's shoulder at 160
ribs = lambda x, y, z: 2.5 * sin(5 * atan2(z, x))
tb = displace(lathe([(2, -42), (12, -24), (60, 2), (112, 34), (146, 74), (150, 100), (134, 132), (90, 154), (40, 160), (6, 156)], seg=48, sz=.86), ribs)
tp = warp(lathe([(146, 74), (152, 100), (136.5, 133), (92, 156), (40, 163), (2, 158)], seg=48, sz=.86), lambda x, y, z: (x, y + 5 * sin(6 * atan2(z, x)) * max(0, (110 - y) / 36), z))
displace(tp, lambda x, y, z: ribs(x, y, z) + 1.5)
lv = []
for x, y, z, b in ((-40, 250, 14, -30), (0, 285, -10, 0), (44, 250, 16, 30), (-84, 222, -8, -50), (88, 216, -10, 50), (10, 240, 34, 6)):
    lv.append(fuse([tube([(0, 150, 0), (x * .4, 190, z * .5), (x * .8, y - 24, z)], [9, 11, 12], 10, 8), tube([(x * .45, 185, z * .6), (x * .9, y - 30, z), (x + b * .3, y, z * 1.2)], [12, 27, 7], 14, 12, .36)], 3.4, 3, 420))
part("turnip__body", [(tb, c(WHITE, "gloss")), (tp, c("B05BC9", "gloss")), (lv, c("4FB65A"))])
mound = fuse([ell((0, -50, 0), (262, 96, 150)), ell((-120, -30, 60), (90, 50, 70)), ell((130, -34, 50), (96, 48, 70))], 9, 4, 0)
displace(mound, lambda x, y, z: lump(x, y, z, 4, .06))
mound = cut(mound, box((0, -160, 0), (700, 200, 500), 0))
part("turnip__mound", [(simplify(mound, 900), c("A97A4E", "soft")), ([ell((x, y, z), (r, r * .7, r), seg=10) for x, y, z, r in ((-170, 4, 96, 12), (150, 2, 112, 14), (-60, 4, 148, 10), (60, 0, 152, 12), (210, -6, 60, 10), (-222, -8, 40, 9))], c("8A5F3A", "soft"))])
part("berries__body", [([ell((x, -y, z), 8, seg=12) for x, y, z in ((0, 0, 4), (12, -4, 0), (6, -14, 2), (-10, -6, -2), (18, 8, 2), (2, -4, -8))], c("8A3B9E", "gloss")), (ell((-2, 22, 0), (10, 4, 5), (0, 0, 24), 8), c(LEAF))])
ca = displace(lathe([(1, -82), (4, -76), (6.5, -60), (9, -44), (11.5, -26), (14, -10), (14.5, -3), (9, 2), (2, 3)], seg=18), lambda x, y, z: -.5 * max(0, sin(y * .35)) ** 4)
part("carrot__body", [(ca, c("FF8A2C")), ([tube(p, [3.6, 3.4, 2], 6, 6) for p in ([(-4, 0, 0), (-13, 20, 4), (-8, 34, 4)], [(0, 0, 0), (1, 22, -2), (8, 38, 0)], [(4, 0, 0), (14, 14, 4), (26, 22, 2)], [(0, 0, 0), (-4, 20, 8), (2, 30, 12)])], c(LEAF))])
part("onion__body", [(displace(lathe([(4, 0), (20, 3), (30, 16), (28, 30), (14, 42), (5, 50), (3, 56), (1, 58)], seg=30), lambda x, y, z: .9 * sin(8 * atan2(z, x))), c("C77DB5", "gloss")),
                     ([tube([(0, 50, 0), (x * .5, 62, z), (x, 74, z)], [2.8, 2.2, 1.2], 5, 6) for x, z in ((-10, 0), (12, 2), (1, -4))], c(LEAF))])
part("potato__body", [(displace(ell((0, 18, 0), (30, 19, 21), seg=20), lambda x, y, z: lump(x, y, z, 1.6, .14)), c("D2A268")), ([ell((x, y, z), 2.6, seg=8) for x, y, z in ((-10, 22, 19), (12, 14, 18), (2, 30, 14))], c("9E7442"))])
cb = [(displace(ell((0, 34, 0), (30, 32, 29), seg=24), lambda x, y, z: .8 * sin(6 * atan2(z, x))), c("A8E08E"))]
for i in range(7):
    a = TAU * i / 7
    lf = warp(ell((0, 0, 0), (25, 27, 6), seg=14), lambda x, y, z: (x * (1 + .08 * sin(y * .5)), y, z - .012 * (x * x + y * y) + 9))
    warp(lf, lambda x, y, z: (x * cos(a) + (z + 24) * sin(a), y + 27, -x * sin(a) + (z + 24) * cos(a)))
    rib = tube([(0, -24, 5), (0, -8, 13.5), (0, 10, 13), (0, 22, 6)], [3, 2.6, 1.8, .8], 10, 6)
    side = [tube([(0, v, 14), (sx * 9, v + 7, 12.5), (sx * 16, v + 11, 9)], [1.5, 1.2, .6], 6, 5) for v in (-10, 2) for sx in (-1, 1)]
    for q in [rib] + side:
        warp(q, lambda x, y, z: (x * cos(a) + (z + 25.5) * sin(a), y + 27, -x * sin(a) + (z + 25.5) * cos(a)))
    cb += [(lf, c("8FD37A" if i % 2 else "7CC667")), ([rib] + side, c("D3F2BE"))]
part("cabbage__body", cb)

# ================================================================= food and kitchen
part("bowl__body", [(lathe([(22, 0), (26, 2), (44, 8), (54, 24), (56, 34), (53, 37), (49, 33), (40, 18), (4, 14)], seg=36), "s_c_gloss"), (torus((0, 34, 0), 53.5, 3, (90, 0, 0), 32, 8), "s_lip_gloss")])
part("bowl__full", [(lathe([(46, 22), (50, 30), (44, 38), (30, 43), (1, 46)], seg=28), c("F3DDB0", "gloss"))])
part("bowl__spoon", [(tube([(14, 24, 8), (36, 58, 14), (54, 86, 18)], [4, 3.4, 5], 10, 8, .7), c(STEEL, "gloss"))])
part("steam__wisp", [([tube([(x, 0, z), (x - 10, 16, z), (x, 34, z), (x + 9, 50, z), (x, 66, z)], [1.5, 5, 6, 5, 1], 16, 8) for x, z in ((0, 0), (22, -4))], c(WHITE, "glass"))])
part("pot__body", [(lathe([(36, 0), (52, 6), (62, 28), (60, 56), (56, 68), (64, 70), (64, 77), (56, 77), (50, 66), (44, 40), (3, 36)], seg=40), c("4A4468", "gloss")), ([torus((sx * 64, 50, 0), 12, 4, (0, 0, 0), 18, 8) for sx in (-1, 1)], c("35304F", "gloss")),
                   ([capsule((x, 4, z), (x * 1.1, 0, z * 1.1), 7, 6, 8) for x, z in ((-30, 22), (30, 22), (0, -38))], c("35304F"))])
part("pot__full", [(fuse([ell((-28, 74, 4), (24, 20, 24)), ell((2, 82, 4), (30, 27, 30)), ell((28, 76, 0), (24, 20, 24)), lathe([(50, 58), (50, 72)])], 3.4, 4, 700), c("F3DDB0", "gloss"))])
part("pot__over", [(fuse([lathe([(56, 66), (62, 74), (58, 82), (20, 88), (1, 89)], seg=24), tube([(-50, 76, 24), (-66, 60, 34), (-66, 24, 36), (-72, 4, 42)], [12, 12, 11, 14], 14), tube([(48, 76, 26), (64, 56, 36), (62, 16, 36), (66, 4, 40)], [12, 11, 12, 15], 14),
                          tube([(0, 78, 52), (4, 58, 64), (0, 30, 64)], [11, 11, 14], 10), ell((-74, 5, 46), (34, 9, 26)), ell((70, 5, 44), (36, 9, 28))], 3.4, 5, 1400), c("F3DDB0", "gloss"))])
part("pot__soup", [(lathe([(51, 62), (51, 71), (1, 72)], seg=28), "s_soup_gloss"), ([ell((-20, 72, 10), (8, 5, 8), seg=10), ell((10, 72, -16), (7, 4, 7), seg=10)], c("FF8A2C")), ([ell((16, 72, 14), (7, 5, 7), seg=10), ell((-10, 72, -14), (6, 4, 6), seg=10)], c("8FD37A"))])
lo = fuse([ell((0, 34, 0), (72, 40, 38)), box((0, 20, 0), (128, 40, 64), 18)], 3.4, 5, 0)
part("loaf__body", [(simplify(lo, 1200), c("E0A458")), ([tube([(x + z * .45, 33 + 40 * sqrt(max(.05, 1 - (x / 72) ** 2 - (z / 38) ** 2)), z) for z in (24, 12, 0, -14)], [3, 5, 5, 3], 9, 8) for x in (-36, 0, 36)], c("F6D9A4"))])
part("mug__body", [(lathe([(20, 0), (24, 3), (25, 46), (23, 50), (20, 47), (20, 40), (1, 40)], seg=28), c(PINK, "gloss")), (lathe([(20.5, 38), (20.5, 43), (1, 43.5)], seg=20), c("6B3F2A", "gloss")), (torus((28, 25, 0), 12, 4, seg=18, rs=8), c(PINK, "gloss")),
                   ([ell((-6, 46, 4), (8, 6, 7), seg=10), ell((7, 46, -3), (7, 6, 7), seg=10)], c("FFF8EC"))])
part("rollingPin__body", [(lathe([(8, -50), (10.5, -47), (10.5, 47), (8, 50)], seg=18, tilt=90), c("E8C08A")), ([mv(lathe([(3, -14), (6, -12), (5, 0), (6.4, 10), (3, 15)], seg=12, tilt=90), sx * 62) for sx in (-1, 1)], c(WOOD2))])


def swirl(R, y, n, r):
    return [ell((R * cos(TAU * i / n), y, R * sin(TAU * i / n)), (r, r * .8, r), seg=8) for i in range(n)]


part("cake__body", [(lathe([(60, 0), (70, 2), (71, 5), (62, 6), (2, 6)], seg=32), c(WHITE, "gloss")), (lathe([(54, 4), (55, 8), (55, 44), (50, 50), (2, 50)], seg=32), c(PINK)),
                    (displace(lathe([(55.5, 34), (57, 39), (55, 49), (48, 53), (2, 53)], seg=48), lambda x, y, z: 0), c(CREAM)), (lathe([(40, 50), (41, 54), (41, 84), (36, 91), (2, 92)], seg=28), c(CREAM)),
                    (swirl(41, 80, 14, 6) + swirl(50, 53, 18, 5), c(PINK)), (ell((0, 102, 0), 11, seg=14), c("E5432F", "gloss")), (tube([(0, 110, 0), (4, 120, 0), (12, 125, 0)], 1.8, 5, 6), c(LEAF))])
ch = plate([(-52, 0), (52, 0), (52, 50)], 46, 0, 4)
for x, y, z, r in ((20, 18, 25, 8), (38, 34, 25, 6), (-8, 10, 25, 5), (36, 8, 25, 4), (20, 36, 4, 8), (-16, 18, -8, 6)):
    cut(ch, ell((x, y, z), r, seg=12))
part("cheese__body", [(ch, c("FFD34A"))])
jl = displace(lathe([(42, 2), (43, 10), (38, 44), (28, 64), (14, 72), (1, 73)], seg=48), lambda x, y, z: 2.6 * sin(10 * atan2(z, x)) * min(1, (74 - y) / 30))
part("jelly__body", [(lathe([(44, 0), (54, 1), (55, 4), (46, 5), (2, 5)], seg=28), c(WHITE, "gloss")), (jl, c("F2603E", "gloss")), (ell((0, 76, 0), (12, 7, 12), seg=12), c("FFF8EC")), (ell((0, 85, 0), 6, seg=10), c("E5432F", "gloss"))])
BLUE = c("8FC8F0", "gloss")
part("teapot__body", [([lathe([(26, 0), (30, 3), (48, 22), (51, 42), (42, 64), (28, 76), (26, 78)], seg=36), lathe([(27, 76), (28, 79), (16, 86), (2, 88)], seg=24), tube([(38, 30, 0), (66, 42, 0), (74, 66, 0), (88, 84, 0)], [13, 9, 7, 7], 14, 10),
                        tube([(-40, 64, 0), (-72, 66, 0), (-74, 38, 0), (-46, 26, 0)], 5.5, 14, 8)], BLUE), (ell((0, 93, 0), 7, seg=12), c(SUN, "gloss")), (torus((0, 34, 0), 50, 2.8, (90, 0, 0), 32, 8), c(WHITE, "gloss"))])
part("seedBowl__seeds", [([ell((x, y + 3, z), (5, 3.6, 4), (0, 40 * i, 20), 8) for i, (x, y, z) in enumerate(((-10, 33, 8), (8, 34, 10), (0, 35, -4), (-22, 32, -2), (22, 32, -6), (14, 34, 22), (-18, 32, 18), (2, 33, 26), (-4, 34, -22), (30, 31, 10), (-32, 31, 8)))], c("8A6A3A")),
                         (lathe([(44, 24), (42, 31), (1, 35)], seg=20), c("D9AE4C"))])


def cookie(x, y, z, tilt):
    t = math.radians(tilt)
    chips = [ell((x + dx, y + dy * cos(t) - 5 * sin(t), z + dy * sin(t) + 5 * cos(t)), 2.8, seg=8) for dx, dy in ((-6, 5), (7, -3), (1, 10), (-3, -8), (9, 7))]
    return ell((x, y, z), (18, 18, 6), (tilt, 0, 0), 18), chips


ck = [cookie(14, 12, 18, -60), cookie(46, 13, 6, -55), cookie(28, 27, 2, -40)]
part("milkCookies__plate", [(lathe([(50, 0), (68, 2), (71, 6), (60, 6), (2, 4)], seg=32, sz=.62), c(WHITE, "gloss")), (lathe([(14, 4), (15, 6), (20, 62), (17.5, 62), (13, 9), (1, 9)], (-40, 0, 0), 24), c("B9D8FF", "glass")), (ck[0][0], c("D9A066")), (ck[0][1], c("5A3F2E"))])
part("milkCookies__more", [(lathe([(13, 8), (17, 44), (1, 44)], (-40, 0, 0), 20), c(WHITE, "gloss")), ([ck[1][0], ck[2][0]], c("D9A066")), (ck[1][1] + ck[2][1], c("5A3F2E"))])
weave = lathe([(40, 0), (44, 2), (47, 8), (49, 14), (51, 20), (54, 26), (56, 32), (58, 36), (54, 37), (50, 32), (42, 6), (2, 6)], seg=56, sz=.8)
displace(weave, lambda x, y, z: 1.6 * sin(14 * atan2(z / .8, x)) * (1 if int(y // 6) % 2 else -1) if 4 < y < 34 else 0)
part("basket__body", [(weave, c("D9A26C")), (warp(torus((0, 0, 0), 56, 4, (90, 0, 0), 36, 8), lambda x, y, z: (x, y + 35, z * .8)), c(WOOD2)), (tube([(-54, 34, 0), (-40, 70, 0), (0, 86, 0), (40, 70, 0), (54, 34, 0)], 4.6, 20, 8), c(WOOD))])
part("picnic__body", [([box((0, 25, 0), (112, 50, 66), 10)], c(WOOD)), (box((0, 47, 0), (120, 10, 72), 4.5), c("D9A26C")), ([box((0, y, 33), (108, 4, 4), 1.5) for y in (16, 30)] + [box((x, 22, 33), (4, 40, 4), 1.5) for x in (-36, -12, 12, 36)], c(WOOD2)),
                      (tube([(-40, 50, 0), (-26, 78, 0), (0, 88, 0), (26, 78, 0), (40, 50, 0)], 4.5, 16, 8), c(WOOD2)),
                      ([plate([(80, 6), (132, 6), (106, 46)], 10, 13, 3), plate([(80, 6), (132, 6), (106, 46)], 10, -5, 3)], c("FFE7A8")), (plate([(77, 4), (135, 4), (106, 49)], 6, 4, 2), c("6CC46A")),
                      ([ell((162, 17, 14), (18, 17, 18), seg=18), ell((240, 64, 0), 8, seg=10)], c("E5432F", "gloss")), (tube([(162, 32, 14), (165, 40, 14), (172, 43, 14)], 2, 5, 6), c(LEAF)),
                      (plate([(192, 4), (252, 4), (252, 44), (192, 14)], 38, 0, 3), c("FFE2C2")), (plate([(189, 14), (254, 46), (254, 58), (189, 24)], 42, 0, 4), c(PINK))])
part("marshmallow__body", [(capsule((0, 0, 0), (132, 0, 0), 3.4, 2.8, 8), c(WOOD2)), (mv(lathe([(13, -20), (17, -15), (17, 15), (13, 20)], seg=22, tilt=90), 146), c("FFF8EC", "soft")), (mv(lathe([(12, -8), (17.6, -5), (17.6, 4), (13.4, 8)], seg=22, tilt=-90), 160), c("E0A458"))])
part("pea__body", [(ell((0, 0, 0), 10, seg=20), c("6CD07A", "gloss"))])

# ================================================================= objects
part("wateringCan__body", [([lathe([(40, 0), (41, 3), (36, 58), (33, 61), (30, 56), (2, 54)], seg=28, sz=.8), tube([(34, 22, 0), (60, 50, 0), (88, 82, 0)], [9, 6.5, 6], 10, 10)], c(SUN, "gloss")), ([mv(lathe([(6, -4), (14, 4), (14, 8), (2, 9)], seg=18), 90, 85, 0, rz=-48), warp(torus((0, 0, 0), 39.5, 2.8, (90, 0, 0), 28, 8), lambda x, y, z: (x, y + 26, z * .8))], c("F2B52A", "gloss")),
                           (tube([(-32, 58, 0), (-22, 84, 0), (0, 92, 0), (22, 84, 0), (30, 60, 0)], 4.5, 16, 8), c("E9A21E"))])
part("loom__body", [([box((x, 110, 0), (18, 220, 20), 5) for x in (-81, 81)], c(WOOD)), ([box((0, 220, 0), (204, 20, 26), 7), box((0, 80, 0), (204, 18, 26), 6), box((0, 6, 0), (150, 12, 20), 5)] + [box((x, 7, 0), (24, 14, 78), 6) for x in (-81, 81)], c(WOOD2)),
                    ([capsule((x, 88, 2), (x, 212, 2), 1.6, 1.6, 6) for x in range(-60, 61, 12)], c("EDE8F7", "soft")), (box((0, 100, 3), (128, 26, 7), 3), c("B48CF0", "soft")), (box((0, 118, 3), (128, 10, 7), 3), c(SUN, "soft"))])
gb = fuse([ell((0, 26, 0), (42, 30, 32)), ell((0, 10, 0), (38, 12, 30)), capsule((0, 44, 0), (0, 62, 0), 20, 13), lathe([(13, 58), (24, 74), (20, 78), (8, 70)], seg=20)], 2.4, 4, 1100)
part("goldBag__body", [(gb, c("D9A441", "soft")), ([torus((0, 60, 0), 16, 3.8, (90, 0, 0), 22, 8), ell((0, 60, 18), 5.5, seg=10)], c(BARK))])
part("goldBag__coins", [([lathe([(8, 0), (9, 1.5), (9, 4), (8, 5)], p, 16, tilt=t) for p, t in (((46, 1, 14), 0), ((54, 6, 10), 12), ((-44, 1, 20), 0))], c("FFD34A", "gloss"))])
oval = lambda rx, ry: [(rx * cos(TAU * i / 40), 170 + ry * sin(TAU * i / 40)) for i in range(40)]
part("mirror__body", [(warp(torus((0, 0, 0), 1, .14, (0, 0, 0), 44, 12), lambda x, y, z: (x * 62, y * 101 + 170, z * 62)), c(SUN, "gloss")), (plate(oval(57, 96), 6, 2, 2), c("CFE8FA", "gloss")), (plate(oval(62, 101), 8, -6, 2), c(WOOD2)),
                      ([capsule((-30, 200, 4), (16, 246, 4), 3, 3, 6), capsule((-30, 176, 4), (34, 238, 4), 2.6, 2.6, 6)], c(WHITE)), (lathe([(34, 0), (36, 6), (16, 12), (9, 22), (9, 68)], seg=24), c(WOOD2)), (ell((0, 282, 0), (13, 13, 10), seg=14), c(PINK, "gloss"))])
part("trumpet__body", [([tube([(0, 0, 0), (40, 0, 0), (72, 0, 0)], [4, 5.5, 8], 10, 12), mv(lathe([(7, 0), (9, 8), (15, 20), (27, 30), (28, 33), (24, 32), (8, 14), (1, 12)], seg=28), 70, rz=-90), warp(torus((0, 0, 0), 13, 3.2, seg=22, rs=8), lambda x, y, z: (38 + x * 1.7, y - 9, z))], c(SUN, "gloss")),
                       (mv(lathe([(7, 0), (8, 3), (4, 8)], seg=14), -4, rz=-90), c("E9A21E", "gloss")), ([capsule((x, 4, 0), (x, 15, 0), 3.6, 3.6, 8) for x in (26, 37, 48)], c("F7F3EA", "gloss"))])
part("medal__body", [(warp(lathe([(22, -4), (24, -2), (24, 2), (22, 4)], seg=32), lambda x, y, z: (x, z, -y)), c(SUN, "gloss")), (puff(star_pts(14), 3.5, 4), c(WHITE, "gloss")), ([tube([(sx * 15, 60, -4), (sx * 8, 40, -2), (0, 22, 0)], 5.5, 8, 8, .4) for sx in (-1, 1)], c(RED, "soft"))])
part("beans__body", [([ell((x, y, z), (10, 6.6, 6.6), (0, 30 * i, 25 * i), 12) for i, (x, y, z) in enumerate(((-18, 4, 0), (0, 14, 0), (18, 4, 2), (-6, -6, 8), (12, -8, 6)))], c("5BCB6E", "gloss"))])
MOUTH = "M-58 -2 L-58 -80 A58 58 0 0 1 58 -80 L58 -2Z"
ov = lathe([(132, 0), (134, 10), (134, 110), (128, 140), (112, 172), (78, 206), (36, 222), (1, 226)], seg=40, sz=.78)
cut(ov, plate(outline("M-60 6 L-60 -80 A60 60 0 0 1 60 -80 L60 6Z"), 150, 80, 2))
bricks = [(x, y) for x, y in ((-100, 110), (-84, 152), (94, 130), (104, 90), (-106, 60), (106, 40), (40, 182), (-34, 188), (4, 206))]
part("oven__body", [(ov, c("C96B4E")), (tube([(-67, 4, 92), (-67, 80, 92), (-47, 128, 96), (0, 148, 98), (47, 128, 96), (67, 80, 92), (67, 4, 92)], 13, 28, 10), c("E08A68")), (box((0, 5, 100), (170, 10, 60), 4), c("A54E36")),
                    ([box((x, y, 104 * sqrt(max(.02, 1 - (x / 134) ** 2)) * (1 if y < 120 else max(.2, 1 - ((y - 120) / 108) ** 2)) - 2), (34, 12, 9), 4, 2, (-max(0, y - 120) * .55, math.degrees(math.asin(x / 136)) * .9, 0)) for x, y in bricks] + [lathe([(24, 206), (26, 258), (33, 260), (33, 274), (18, 274), (16, 262)], (0, 0, -16), 20)], c("B5573E"))])
part("oven__dark", [(plate(outline(MOUTH), 6, 8, 1), c(DARK))])


def flames(spec):  # glowing colours stay at about 2/3 value: the tone curve bleaches brighter ones
    out = []
    for x, y, z, r, col in spec:
        f = lathe([(1, 0), (r * .8, r * .25), (r, r * .75), (r * .72, r * 1.45), (r * .34, r * 2.1), (1, r * 2.7)], (0, 0, 0), 18)
        warp(f, lambda a, b, d: (a + x + r * .16 * sin(b / r * 2.4), b + y, d * .8 + z))
        out.append((f, c(col, "glow")))
    return out


part("oven__fire", flames([(-24, 12, 40, 20, "A83A08"), (10, 12, 34, 27, "AC4C0C"), (36, 12, 44, 17, "A83A08"), (-6, 12, 56, 14, "B8841A"), (18, 12, 58, 12, "B8841A")]) +
     [([capsule((-40, 11, 44), (40, 13, 50), 8, 8, 10), capsule((-36, 11, 60), (36, 12, 38), 7, 7, 10)], c("7A4E30")), (plate(outline(MOUTH), 6, 9, 1), c("7A2410", "glow"))])
part("windmill__body", [(lathe([(72, 0), (73, 6), (46, 256), (48, 262)], seg=28), c("F2D9A6")), (lathe([(58, 254), (60, 260), (30, 290), (4, 316), (1, 318)], seg=28), c(RED)), (plate(outline("M-20 0 L-20 -44 A20 20 0 0 1 20 -44 L20 0Z"), 14, 70, 3), c(BARK)),
                        ([box((0, 130, 58), (28, 30, 12), 5), box((0, 190, 52), (24, 26, 12), 5)], c("BDE5FF", "gloss")), ([torus((0, y, 0), r, 3.4, (90, 0, 0), 32, 8) for y, r in ((90, 64.5), (168, 56))], c("E0BF85"))])
cloth, sticks = [], []
for i in range(4):
    rz = i * 90 + 20
    cloth.append(mv(box((0, 95, 0), (32, 150, 4), 1.9, 2), rz=rz))
    sticks += [mv(box((0, 90, 3), (7, 176, 7), 3, 2), rz=rz)] + [mv(box((0, y, 4), (36, 5, 5), 2, 2), rz=rz) for y in (40, 75, 110, 145, 168)]
part("windmill__sails", [(cloth, c(WHITE, "soft")), (sticks, c(BARK)), (ell((0, 0, 6), (16, 16, 12), seg=18), c(SUN, "gloss"))])


def flour(x, y, z, r):
    return fuse([ell((x, y, z), (r, r * .95, r * .85)), capsule((x, y + r * .7, z), (x, y + r * 1.1, z), r * .42, r * .3), lathe([(r * .26, y + r), (r * .52, y + r * 1.35), (r * .3, y + r * 1.3)], (x, 0, z), 14)], 2.6, 4, 600)


AX = [(-62, 56), (70, 56), (-62, -56), (70, -56)]
part("cart__body", [(box((0, 85, 0), (222, 12, 92), 5), c(WOOD2)), ([box((0, 88 + 15 * k, z), (226, 13, 10), 4) for k in range(3) for z in (44, -44)] + [box((sx * 108, 88 + 15 * k, 0), (10, 13, 80), 4) for k in range(3) for sx in (-1, 1)], c(WOOD)),
                    ([flour(-60, 124, 4, 36), flour(-6, 130, 8, 40), flour(50, 126, 2, 37)], c("F2E6CF", "soft")), ([capsule((108, 90, 0), (196, 78, 0), 6, 5, 10)] + [torus((x, 38, z), 31, 7, seg=30, rs=10) for x, z in AX], c(BARK)),
                    ([mv(capsule((0, -28, 0), (0, 28, 0), 4, 4, 8), x, 38, z, rz=45 * k) for k in range(4) for x, z in AX], c(WOOD2)), ([ell((x, 38, z), (10, 10, 9), seg=12) for x, z in AX], c("5A3F2E"))])


def shoe(dx, dz):
    s = fuse([ell((10, 13, 0), (29, 14, 15)), ell((-16, 15, 0), (20, 16, 14)), capsule((-16, 14, 0), (-12, 42, 0), 14, 14)], 1.8, 4, 700)
    return mv(cut(s, ell((-11, 56, 0), (10, 22, 10))), dx, 2, dz)


PAIR = ((-28, 0), (30, 4))
part("shoes__pair", [([shoe(*p) for p in PAIR], "s_c_gloss"), ([box((dx + 3, 4, dz), (74, 8, 30), 3.8) for dx, dz in PAIR], c("5A3F2E")), ([capsule((dx + 5 + k * 8, 32 - k * 5, dz - 8), (dx + 5 + k * 8, 32 - k * 5, dz + 10), 2.2, 2.2, 6) for dx, dz in PAIR for k in range(2)], c(WHITE)),
                     ([torus((dx - 12, 45, dz), 12, 3.4, (90, 0, 0), 20, 8) for dx, dz in PAIR], "s_lt_gloss")])


def boot(x):
    b = fuse([lathe([(15, 2), (14, 30), (15, 62)], (x - 13, 0, 0), 24), ell((x - 2, 12, 0), (27, 13, 15)), ell((x - 14, 10, 0), (16, 11, 15))], 1.8, 4, 800)
    return cut(b, lathe([(11, 30), (11, 80)], (x - 13, 0, 0), 18))


part("boots__pair", [([boot(-24), boot(38)], c(RED, "gloss")), ([torus((x - 13, 61, 0), 14, 3.4, (90, 0, 0), 22, 8) for x in (-24, 38)], c("FF8A6B", "gloss")), ([box((x - 2, 4, 0), (58, 8, 33), 3.8) for x in (-24, 38)], c("8A2F22"))])
rc = fuse([lathe([(66, 0), (67, 5), (44, 120), (38, 146), (20, 156), (14, 152)], seg=32, sz=.5), tube([(-34, 140, 0), (-60, 110, 4), (-66, 70, 8)], [15, 14, 15], 12), tube([(34, 140, 0), (60, 110, 4), (66, 70, 8)], [15, 14, 15], 12), ell((0, 160, -6), (32, 24, 18))], 3.2, 5, 0)
cut(rc, ell((0, 164, 12), (21, 18, 16)))
z_ = [surf(rc, 0, y, 20) for y in (136, 100, 70, 36, 8)]
zb = [surf(rc, -11, y, 24) for y in (116, 78, 40)]
zp = [surf(rc, sx * 32, 46, 20) for sx in (-1, 1)]
part("raincoat__body", [(simplify(rc, 1700), c(SUN, "gloss")), (tube(list(zip((0,) * 5, (136, 100, 70, 36, 8), z_)), 1.8, 10, 6), c("D99E1E")), ([ell((-11, y, z), (5, 5, 3.6), seg=10) for y, z in zip((116, 78, 40), zb)], c(INK, "gloss")),
                        ([box((sx * 32, 46, z), (24, 8, 7), 3, 3, (0, 18 * sx, 0)) for sx, z in zip((-1, 1), zp)], c("E9B020", "gloss"))])
part("shears__body", [([torus(p, 12, 4.2, seg=22, rs=8) for p in ((-12, -10, 0), (13, -13, 0))], c(RED, "gloss")), ([plate([(-6, -3), (4, -6), (56, 62), (46, 74)], 6, 2.5, 2), plate([(-2, 2), (8, -8), (70, 48), (62, 60)], 6, -3.5, 2)], c(STEEL, "gloss")), (ell((7, 6, 5), (4.5, 4.5, 4), seg=10), c(SUN, "gloss"))])
le = plate(outline("M-60 0 Q-70 -24 -50 -34 L-8 -28 L40 -38 Q68 -22 56 0 Q10 8 -60 0Z"), 9, 0, 3)
bm = bmesh.new(); bm.from_mesh(le.data); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 18], cuts=3); bm.to_mesh(le.data); bm.free()
part("leather__body", [(warp(le, lambda x, y, z: (x, z + 6 + max(0, abs(x) - 30) * .4 + y * .8, 18 - y)), c("A0623A", "soft")), ([capsule((x, 18, 9), (x + 6, 18, 9), 2, 2, 6) for x in range(-26, 24, 12)], c(WHITE))])
wax = displace(lathe([(13, 4), (13, 50), (13.5, 60), (13, 67), (10, 72), (2, 70)], seg=24), lambda x, y, z: 1.6 * sin(5 * atan2(z, x)) if 48 < y < 68 else 0)
part("candle__body", [([lathe([(30, 0), (35, 2), (36, 6), (26, 7), (2, 7)], seg=28), torus((37, 11, 0), 9, 3, seg=16, rs=8)], c(SUN, "gloss")), (wax, c(CREAM)), (capsule((0, 68, 0), (0, 80, 0), 1.6, 1.4, 6), c(DARK))])
part("candle__flame", [(lathe([(1, 0), (7, 5), (9, 13), (6, 24), (2.5, 32), (.5, 37)], seg=18), c("AC540E", "glow")), (lathe([(1, 2), (4.4, 6), (5, 12), (2, 20)], (0, 0, 5.5), 12), c("B89638", "glow"))])
fb = box((0, 115, 0), (262, 230, 96), 8)
cut(fb, plate(outline("M-80 12 L-80 -80 A80 80 0 0 1 80 -80 L80 12Z"), 90, 30, 1))
br = []
for r in range(8):
    for k in range(6):
        x, y = -110 + k * 44 + (22 if r % 2 else 0), 14 + r * 28
        if abs(x) < 122 and (abs(x) > 102 or y > 178):
            br.append(box((x, y, 47), (38 if abs(x) < 112 else 22, 22, 7), 3, 2))
part("fireplace__body", [(fb, c("B5573E")), (br, c("D67A5C")), (box((0, 238, 6), (304, 26, 124), 8), c(WOOD2)), (plate(outline("M-80 0 L-80 -80 A80 80 0 0 1 80 -80 L80 0Z"), 5, -15, 1), c(DARK)), (tube([(-85, 8, 48), (-85, 84, 48), (-60, 144, 48), (0, 169, 48), (60, 144, 48), (85, 84, 48), (85, 8, 48)], 10, 26, 10), c("E8B49A")),
                         (box((0, 4, 62), (250, 8, 64), 3.8), c("A9A2C0")), ([capsule((-54, 17, 20), (54, 19, 26), 11, 10, 12), capsule((-44, 18, 2), (46, 16, 6), 10, 11, 12), capsule((-36, 33, 14), (40, 35, 10), 9, 9, 12)], c("7A4E30")), ([ell((sx * 63, 18, 23 + sx * 3), (3, 9, 9), seg=12) for sx in (-1, 1)], c("E8C08A"))])
part("fireplace__fire", flames([(-32, 28, 14, 24, "A83A08"), (4, 30, 8, 36, "AC4C0C"), (38, 28, 14, 22, "A83A08"), (-8, 28, 32, 16, "B8841A"), (18, 28, 32, 18, "B8841A")]))


def hats(spec):
    out = [torus((x, 8, 0), 16, 4.4, (90, 0, 0), 22, 8) for x, _ in spec] + [ell((x, 38, 0), 7.4, seg=12) for x, _ in spec]
    return [(lathe([(17, 6), (18, 10), (12, 26), (3, 36), (1, 37)], (x, 0, 0), 22), c(col, "soft")) for x, col in spec] + [(out, c(WHITE, "soft"))]


part("tinyClothes__body", [(fuse([box((-48, 24, 0), (32, 48, 18), 8), capsule((-62, 38, 0), (-72, 18, 2), 8, 7), capsule((-34, 38, 0), (-24, 18, 2), 8, 7)], 1.6, 3, 420), c(RED, "soft")), ([ell((-48, y, 9), 2.6, seg=8) for y in (14, 24, 34)], c(SUN, "gloss")),
                           (fuse([box((8, 40, 0), (44, 18, 18), 7), capsule((-4, 38, 0), (-5, 9, 2), 10, 10), capsule((20, 38, 0), (21, 9, 2), 10, 10)], 1.6, 3, 420), c(GRN, "soft"))] + hats([(60, SKY), (104, SUN)]))
part("pedestal__body", [(displace(lathe([(66, 12), (60, 22), (60, 100), (60, 180), (66, 196)], seg=56), lambda x, y, z: -2.6 * max(0, sin(14 * atan2(z, x))) if 20 < y < 190 else 0), c("F7F3EA")), ([box((0, 9, 0), (182, 18, 150), 6), box((0, 207, 0), (182, 26, 150), 8)], c("E9E2D2")),
                        (lathe([(34, 219), (40, 224), (34, 231), (4, 227)], seg=24), c("C8372D", "soft")), (box((0, 115, 60), (124, 52, 14), 6), c(WHITE, "gloss"))])
part("pedestal__glass", [(lathe([(70, 221), (70, 290), (62, 325), (40, 350), (14, 360), (1, 361)], seg=36), c("CFE8FA", "glass")), (ell((0, 364, 0), 8, seg=12), c(SUN, "gloss"))])


def page(sx):
    b = box((sx * 43, 34, 0), (84, 60, 9), 3, 2)
    bm = bmesh.new(); bm.from_mesh(b.data)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 50 and abs(e.verts[0].co.x - e.verts[1].co.x) > 40], cuts=6, use_grid_fill=True)
    bm.to_mesh(b.data); bm.free()
    return warp(b, lambda x, y, z: (x, y + 6 * sin(abs(x) / 84 * math.pi), z + 11 * sin(abs(x) / 84 * math.pi * .9) - 2))


part("openBook__body", [([page(-1), page(1)], c("FFFDF6")), ([box((sx * 45, 33, -7), (92, 70, 7), 3) for sx in (-1, 1)] + [capsule((0, 2, -7), (0, 64, -7), 5, 5, 10)], c("C8372D")), ([capsule((sx * 20, y + 5, 10), (sx * 64, y + 5, 11.5), 1.6, 1.6, 6) for sx in (-1, 1) for y in (18, 30, 42)], c(STEEL))])
part("hammer__body", [(capsule((0, 6, 0), (0, -66, 0), 6, 7, 12), c(WOOD2)), ([box((-4, 15, 0), (36, 22, 22), 5), mv(lathe([(12, 0), (14, 3), (14, 10), (12, 13)], seg=20), 14, 15, rz=-90), capsule((-20, 15, 0), (-32, 8, 0), 8, 4, 10)], c("A9A2C0", "gloss"))])


def sail(pts):
    b = plate(pts, 7, 0, 2.5)
    return warp(b, lambda x, y, z: (x, y, z + 9 - abs(x) * .14))


TAIL = ((-14, -140, RED), (14, -215, SKY), (-6, -280, GRN))
part("kite__body", [(sail([(0, 90), (-62, 10), (0, -90)]), "s_c_soft"), (sail([(0, 90), (62, 10), (0, -90)]), "s_lt_soft"), ([capsule((0, 86, 12), (0, -86, 12), 3.4, 3.4, 8), tube([(-58, 10, 5), (0, 10, 14), (58, 10, 5)], 3.2, 10, 8)], c(WOOD2)),
                    (tube([(0, -90, 4), (-15, -140, 4), (0, -190, 0), (15, -240, 4), (0, -290, 0)], 1.8, 20, 6), c(INK))] + [([puff([(x, y), (x + sx * 19, y + 12), (x + sx * 19, y - 12)], 5, 3, 5) for sx in (-1, 1)] + [ell((x, y, 3), 5, seg=8)], c(col, "soft")) for x, y, col in TAIL])


def dome(R, H):
    """Half an umbrella skin: 8 scalloped panels."""
    n, vs = 64, []
    for i in range(9):
        t = max(.02, i / 8 * math.pi / 2)
        for k in range(n):
            a = TAU * k / n
            s = abs(sin(a * 4))
            r = R * sin(t) * (1 - .05 * (1 - s) * sin(t))
            vs.append((r * cos(a), H * cos(t) + 12 * s * sin(t) ** 4 - 3, r * sin(a)))
    return vs, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(8) for k in range(n)] + [tuple(range(n))]


v1, f1 = dome(110, 108)
v2, f2 = dome(106, 104)
m0 = len(v1)
um = from_pydata(v1 + v2, f1 + [tuple(m0 + q for q in reversed(f)) for f in f2] + [(512 + k, 512 + (k + 1) % 64, m0 + 512 + (k + 1) % 64, m0 + 512 + k) for k in range(64)])
part("umbrella__body", [(um, "s_c_gloss"), ([tube([(107 * sin(t) * cos(a), 108 * cos(t) - 2, 107 * sin(t) * sin(a)) for t in (.1, .5, .9, 1.25, 1.52)], 2.4, 8, 6) for a in (math.pi * k / 4 for k in range(8))] + [ell((0, 112, 0), (7, 9, 7), seg=12)], "s_dk"),
                        (tube([(0, 106, 0), (0, 40, 0), (0, -60, 0), (0, -146, 0)], 3.4, 8, 8), c("7A6F93", "gloss")), (tube([(0, -138, 0), (0, -156, 0), (-10, -168, 0), (-21, -162, 0), (-22, -150, 0)], 5.6, 14, 10), c(WOOD2))])
part("bench__body", [([box((0, 75, -14 + 24 * k), (262, 13, 21), 5) for k in (0, 1)] + [box((0, y, -32), (242, 18, 11), 5) for y in (142, 114)], c(WOOD)), ([box((sx * 102, 38, z), (17, 76, 15), 5) for sx in (-1, 1) for z in (-24, 14)] + [box((sx * 102, 108, -40), (15, 92, 10), 4) for sx in (-1, 1)], c(WOOD2))])
part("bucket__body", [(lathe([(27, 0), (28, 2), (38, 58), (40, 62), (36, 62), (34, 54), (2, 52)], seg=30), c("A9A2C0", "gloss")), (torus((0, 18, 0), 31.5, 2.4, (90, 0, 0), 28, 8), c("8F87AB", "gloss")), (lathe([(35, 50), (36, 57), (1, 58)], seg=24), c("7FC8F8", "gloss")), (tube([(-37, 60, 0), (-24, 88, 4), (0, 98, 6), (24, 88, 4), (37, 60, 0)], 2.8, 16, 8), c("6E668A", "gloss"))])
part("flame__body", flames([(0, 0, 0, 30, "AC4C0C"), (14, 4, -6, 24, "A83A08"), (-14, 2, -2, 20, "AA440A"), (3, 2, 18, 15, "B8841A")]))
part("giftBox__bow", [([puff([(0, 0), (sx * 8, 11), (sx * 18, 17), (sx * 29, 15), (sx * 34, 5), (sx * 30, -5), (sx * 20, -8), (sx * 9, -5)], 8, 0, 8) for sx in (-1, 1)] + [ell((0, 2, 0), (8, 8, 10), seg=12)] + [tube([(0, 0, 4), (sx * 12, -8, 10), (sx * 22, -20, 12)], [5, 5, 4], 6, 8, .4) for sx in (-1, 1)], "s_rib_gloss")])
sk = fuse([ell((-40, 62, 0), (54, 56, 46)), ell((14, 70, 0), (62, 66, 52)), ell((44, 50, 4), (46, 48, 42)), ell((0, 28, 0), (72, 32, 52)), lathe([(44, 110), (40, 124), (48, 138), (40, 142), (30, 130)], (0, 0, 0), 28, sz=.8)], 4.5, 5, 0)
displace(sk, lambda x, y, z: 1.8 * sin(9 * atan2(z, x)) * max(0, min(1, (y - 60) / 40)))
part("sack__body", [(simplify(sk, 1500), c("B07A4C", "soft")), (warp(torus((0, 0, 0), 42, 4.6, (90, 0, 0), 30, 8), lambda x, y, z: (x, y + 122, z * .84)), c("7A4E30")), (puff(star_pts(24, .5, 5, (-20, 152)), 8, 4, 8), c(SUN, "gloss")), (box((27, 152, -4), (34, 48, 30), 6), c(SKY, "gloss")), (box((27, 152, -4), (8, 50, 32), 3), c(WHITE)), (ell((-44, 138, -6), 20, seg=16), c("D8433A", "gloss"))])
stk = fuse([tube([(0, -14, 0), (0, -60, 0), (4, -84, 0)], [21, 21, 22], 12), capsule((8, -90, 0), (38, -92, 0), 21, 19)], 2.2, 4, 800)
part("stocking__body", [(warp(stk, lambda x, y, z: (x, y, z * .72)), "s_c_soft"), ([box((0, -13, 0), (58, 26, 40), 11), ell((46, -92, 0), (14, 19.5, 15), seg=14)], c("F7F3EA", "soft")), (torus((0, 4, 0), 7, 2.4, seg=14, rs=6), c(INK))])
part("stocking__full", [(puff(star_pts(17, .5, 5, (-10, 12)), 6, 0, 6), c(SUN, "gloss")), (tube([(14, -8, 0), (15, 20, 0), (18, 42, 0), (28, 50, 0), (36, 42, 0)], 5, 16, 10), c(WHITE, "gloss")), ([torus(p, 4.8, 1.8, (70, 0, 20), 14, 6) for p in ((14.4, 4, 0), (15, 16, 0), (16, 28, 0), (18.6, 40, 0))], c("D8433A", "gloss"))])
part("armchair__body", [([fuse([box((0, 140, -40), (216, 176, 52), 24)], 5, 5, 700), box((0, 24, 0), (206, 40, 130), 12)], "s_c_soft"), ([fuse([box((sx * 100, 62, 6), (58, 116, 138), 22)], 5, 5, 450) for sx in (-1, 1)] + [ell((x, y, -14), 5, seg=8) for x, y in ((-48, 186), (0, 186), (48, 186), (-24, 150), (24, 150))], "s_dk_soft"),
                        (fuse([box((0, 64, 14), (150, 46, 120), 17)], 4, 5, 450), "s_lt_soft"), ([lathe([(8, 0), (10, 10)], (sx * 86, 0, z), 12) for sx in (-1, 1) for z in (-46, 56)], c(WOOD2))])
part("bell__body", [(lathe([(52, -8), (53, -4), (44, 4), (40, 16), (36, 40), (24, 58), (8, 64), (1, 64)], seg=36), c("CFC9E0", "gloss")), ([torus((0, -5, 0), 51, 3, (90, 0, 0), 36, 8), ell((0, -16, 0), 11, seg=14)], c("FFD25E", "gloss")),
                    ([puff([(0, 64), (sx * 18, 80), (sx * 34, 80), (sx * 35, 62), (sx * 22, 56)], 7, 6, 7) for sx in (-1, 1)] + [ell((0, 64, 8), (7, 7, 8), seg=10)], c("D8433A", "gloss"))])
for nm, col, sp in (("a", PINK, [(-50, -6, 0), (50, -6, 0)]), ("b", PLUM, [(0, 16, -10), (0, -26, 12)])):
    part("sugarplums__" + nm, [([ell(p, 19, seg=18) for p in sp], c(col, "gloss")), ([ell((p[0] + dx, p[1] + dy, p[2] + sqrt(361 - dx * dx - dy * dy)), 2.2, seg=6) for p in sp for dx, dy in ((-6, 7), (7, -2), (-2, -9), (3, 12), (-12, -2), (12, 7))], c(WHITE)),
                               ([tube([(p[0], p[1] + 17, p[2]), (p[0] + 4, p[1] + 26, p[2]), (p[0] + 11, p[1] + 28, p[2])], 2, 5, 6) for p in sp], c(LEAF))])
loop = lambda a: (54 * cos(a), -12 * max(0, sin(a)), 40 * sin(a))
part("scarf__body", [([tube([loop(TAU * i / 24) for i in range(25)], 11, 50, 12), tube([(44, -10, 34), (54, -26, 42), (56, -50, 42)], [10, 11, 12], 10, 10, .5)], c(RED, "soft")),
                     ([torus(loop(a), 10.6, 2.4, (0, math.degrees(atan2(-54 * sin(a), 40 * cos(a))), 0), 16, 6) for a in (1.0, 1.4, 1.8, 2.2, 2.6)] + [ell((55, y, 42), (13, 2.8, 7.2), seg=10) for y in (-30, -42)] + [tube([(55 + dx, -52, 42), (55 + dx, -62, 43)], 2.4, 4, 6, smooth=False) for dx in (-8, 0, 8)], c(WHITE, "soft"))])
blocks = {0: [], 1: []}
for r in range(3):
    for k in range(12):
        a = TAU * (k + (r % 2) * .5) / 12
        if sin(a) > -.3:
            blocks[(k + r) % 2].append(box((67 * cos(a), 16 + r * 26, 57 * sin(a)), (31, 22, 12), 5, 2, (0, 90 - math.degrees(a), 0)))
part("well__body", [(lathe([(66, 0), (68, 4), (66, 84), (73, 86), (73, 96), (54, 96), (52, 84), (50, 30), (2, 28)], seg=36, sz=.85), c("A9A2C0")), (blocks[0], c("D3CDE0")), (blocks[1], c("BDB6CF")), (lathe([(51, 60), (51, 66), (1, 67)], seg=24, sz=.85), c("7FC8F8", "gloss")),
                    ([box((x, 146, 0), (14, 126, 14), 4) for x in (-56, 56)], c(WOOD2)), (plate([(-98, 194), (0, 262), (98, 194), (86, 188), (0, 246), (-86, 188)], 116, 0, 4), c(RED)), ([plate([(-72, 198), (0, 250), (72, 198)], 84, 0, 3), lathe([(13, 106), (14, 108), (18, 134), (15, 134), (12, 116), (1, 114)], seg=20)], c(WOOD)),
                    ([capsule((-66, 172, 0), (72, 172, 0), 6, 6, 10), torus((0, 122, 0), 16.4, 2, (90, 0, 0), 20, 6), tube([(72, 172, 0), (80, 160, 6), (84, 152, 10)], 4, 6, 8)], c(BARK)), (capsule((0, 170, 0), (0, 134, 0), 2.2, 2.2, 6), c("D8B57A"))])
part("torch__body", [(mv(lathe([(10, -34), (12, -31), (12, -2), (15, 4)], seg=20), rz=-90), c(SKY, "gloss")), (mv(lathe([(15, 3), (17, 6), (17, 14), (15, 16)], seg=22), rz=-90), c("3C86CC", "gloss")), (mv(lathe([(14, 14), (12, 18), (1, 19)], seg=20), rz=-90), c("B89E40", "glow")), (ell((-14, 12, 0), (6, 3, 4), seg=10), c(RED, "gloss"))])
part("crownIcon__body", [(plate(outline("M-40 0 L-44 -50 L-20 -28 L0 -60 L20 -28 L44 -50 L40 0Z"), 14, 8, 5), c(SUN, "gloss")), ([ell(p, 6, seg=12) for p in ((-44, 52, 8), (0, 62, 8), (44, 52, 8))], c(SUN, "gloss")), (ell((0, 14, 15), (7, 7, 5), seg=12), c(RED, "gloss")), ([ell((sx * 23, 13, 15), (5, 5, 4), seg=10) for sx in (-1, 1)], c(SKY, "gloss"))])
part("chair__body", [([box((sx * 40, 88, -32), (15, 176, 15), 5) for sx in (-1, 1)] + [box((0, 160, -32), (86, 18, 11), 5), box((0, 124, -32), (84, 14, 10), 4)] + [box((sx * 46, 34, 32), (15, 68, 15), 5) for sx in (-1, 1)] + [box((0, 30, 32), (84, 8, 8), 3)], "s_c"), ([box((0, 74, 0), (118, 20, 92), 9)] + [ell((sx * 40, 178, -32), 10, seg=12) for sx in (-1, 1)], "s_lt")])
part("chair__broken", [([box((-34, 14, 6), (62, 17, 50), 7, 3, (8, 0, 12)), box((34, 10, 22), (56, 15, 40), 6, 3, (0, 20, -6))], "s_lt"), ([mv(box((0, 0, 0), (14, l, 14), 5), x, y, z, rz=r) for l, x, y, z, r in ((70, 52, 22, -4, -62), (66, -32, 42, -20, 36), (58, 64, 36, -16, -70), (60, -70, 8, 34, 84), (52, 12, 8, 46, 78))] + [mv(box((0, 0, 0), (88, 17, 11), 5), 6, 50, -26, rz=-22)], "s_c")])


def tower(x, w, h, z):
    return lathe([(w * .54, 0), (w * .5, 8), (w * .48, h - 18), (w * .57, h - 10), (w * .57, h)], (x, 0, z), 28)


def cone(x, y, r, h, z):
    return lathe([(r * .9, y - 4), (r, y), (r * .52, y + h * .42), (r * .2, y + h * .76), (1, y + h)], (x, 0, z), 28)


def windows():
    return [plate([(px + x, py + y) for px, py in outline("M-14 0 V-22 A14 14 0 0 1 14 -22 V0Z")], 8, z, 3) for x, y, z in ((-185, 226, 50), (185, 226, 50), (0, 252, 53), (-185, 130, 50), (185, 130, 50))]


part("castle__body", [([box((0, 100, 0), (340, 200, 100), 6), tower(-185, 92, 300, 6), tower(185, 92, 300, 6), tower(0, 124, 330, -6)], "s_st"),
                      ([box((x + 11, 208, 44), (24, 32, 14), 5) for x in range(-130, 126, 41)] + [torus((x, h - 16, z), r, 4, (90, 0, 0), 28, 8) for x, h, r, z in ((-185, 300, 49, 6), (185, 300, 49, 6), (0, 330, 65, -6))] + [tube([(-51, 2, 54), (-51, 80, 54), (-36, 116, 54), (0, 131, 54), (36, 116, 54), (51, 80, 54), (51, 2, 54)], 7, 24, 8)], "s_stlt"),
                      ([cone(-185, 300, 62, 92, 6), cone(185, 300, 62, 92, 6), cone(0, 330, 80, 92, -6)], "s_roof"), (plate(outline("M-46 0 L-46 -80 A46 46 0 0 1 46 -80 L46 0Z"), 12, 50, 4), "s_gate"),
                      ([capsule((x, 4, 57), (x, 118 - abs(x) * .5, 57), 2.4, 2.4, 6) for x in (-24, 0, 24)] + [capsule((-42, y, 57), (42, y, 57), 2.4, 2.4, 6) for y in (30, 62)], "s_gatedk"),
                      ([capsule((x, y, 6), (x, y + 62, 6), 2.6, 2.4, 8) for x, y in ((-185, 388), (185, 388))], c(WOOD2)), ([warp(plate([(x, 424), (x + 23, 422), (x + 46, 420), (x + 46, 446), (x + 23, 447), (x, 448)], 5, 6, 2), lambda a, b, d: (a, b + 3 * sin(a * .12), d + 4 * sin(a * .12))) for x in (-184, 186)], c(SUN, "soft"))])
part("castle__dark", [(windows(), c(INK))])
part("castle__lit", [(windows(), c("B88E34", "glow"))])
# the cave at w = 220, h = 190 (lh-3d-things.js stretches it)
cvn = fuse([ell((0, 60, -40), (160, 206, 130)), ell((-96, 30, 0), (74, 96, 84)), ell((100, 26, 0), (70, 88, 80)), ell((-30, 180, -20), (100, 74, 80)), box((0, -2, -30), (300, 16, 180), 6)], 9, 3, 0)
displace(cvn, lambda x, y, z: lump(x, y, z, 6, .035))
MOUTH2 = "M%g %g Q%g -190 0 -190 Q%g -190 %g %gZ"
cut(cvn, plate(outline(MOUTH2 % (-105, 12, -105, 105, 105, 12)), 190, 62, 4))
cut(cvn, box((0, -200, 0), (900, 400, 900), 0))
part("cave__body", [(simplify(cvn, 1900), c("8F84AE")), (plate(outline(MOUTH2 % (-112, 0, -112, 112, 112, 0)), 6, -32, 1), c("2C2342"))])


def dm(a, t):
    return (100 * cos(a) * cos(t), 150 * max(0, sin(t)) ** .9, 62 * sin(a) * cos(t))


ropes = [tube([dm(TAU * k / 12 + d * t * .75, t) for t in (0, .35, .7, 1.05, 1.35, 1.57)], 1.7, 12, 5) for k in range(12) for d in (-1, 1)]
part("net__body", [(ropes + [tube([dm(TAU * k / 24, 0) for k in range(25)], 3.2, 48, 7)], c("D8B57A", "soft"))])  # w 200, h 150
part("ropeBits__body", [([tube([(a[0], 5 + (i % 2) * 2, a[1]) for i, a in enumerate(p)], 4.2, 20, 7) for p in ([(-160, 0), (-130, 16), (-100, 4), (-74, -8), (-50, 6)], [(40, 14), (62, 30), (84, 20), (110, 10)], [(-40, 24), (-18, 14), (0, 20)])], c("D8B57A", "soft"))])
part("mouseHole__body", [(plate(outline("M-34 0 L-34 -34 A34 34 0 0 1 34 -34 L34 0Z"), 4, 2, 1), c("2C2038")), (tube([(-38, 4, 4), (-38, 34, 4), (-26.9, 60.9, 4), (0, 72, 4), (26.9, 60.9, 4), (38, 34, 4), (38, 4, 4)], 6, 24, 8), c(WOOD2))])

# ================================================================= the letters (Baloo 2 ExtraBold, fonts/glyphs.json)
G = json.loads((pathlib.Path(__file__).resolve().parent / "fonts" / "glyphs.json").read_text())


def thin(ps, e):
    """Fewer points on an outline: drop the ones closer than e to the line between their neighbours."""
    out = [tuple(p) for p in ps]
    k = True
    while k and len(out) > 6:
        k = False
        i = 0
        while i < len(out) and len(out) > 6:
            a, b, q = out[i - 1], out[(i + 1) % len(out)], out[i]
            d = math.dist(a, b) or 1
            if abs((b[0] - a[0]) * (a[1] - q[1]) - (a[0] - q[0]) * (b[1] - a[1])) / d < e and d < 16:
                out.pop(i)
                k = True
            i += 1
    return out


def glyph(cs, depth, z, bevel, grow, res, e):
    cu = bpy.data.curves.new("tmp", "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = depth / 2 - bevel, bevel, res, grow - bevel
    for ps in cs:
        ps = thin(ps, e)
        i = min(range(len(ps)), key=lambda k: ps[k][0])  # Blender looks at the leftmost point to tell in from out, and
        for a, b in ((i - 1, i), (i, (i + 1) % len(ps))):  # guesses wrong on a straight left edge: give it a clear tip
            if abs(ps[a][0] - ps[b][0]) < .6 and math.dist(ps[a], ps[b]) > 3:
                ps.insert(a % len(ps) + 1, (min(ps[a][0], ps[b][0]) - .3, (ps[a][1] + ps[b][1]) / 2))
                break
        sp = cu.splines.new("POLY")
        sp.points.add(len(ps) - 1)
        for p, q in zip(sp.points, ps):
            p.co = (q[0], q[1], 0, 1)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new("tmp", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.02)
    for v in bm.verts:
        v.co = V(v.co.x, v.co.y, v.co.z + z)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("tmp", me)
    bpy.context.scene.collection.objects.link(o)
    return o


for cp, g in G.items():
    if g["c"]:
        part("letter__" + cp, [(glyph(g["c"], 16, 0, 2.6, .6, 1, .35), "s_fill_gloss"), (glyph(g["back"], 8, -5, 1.2, 0, 0, .35), c(INK))])


def note(double):
    out = []
    for grow, z, m in ((0, 0, "s_fill_gloss"), (4.4, -7, c(INK))):
        xs = (0, 42) if double else (0,)
        obs = [ell((13 + x, 10, z), (14 + grow, 10.5 + grow, 8 - grow * .7), (0, 0, 22), 12) for x in xs] + [tube([(24 + x, 12, z), (24 + x, 70, z)], 4 + grow, 3, 8, 1 - grow * .12) for x in xs]
        flag = [(24, 68, z), (66, 72, z)] if double else [(24, 70, z), (36, 58, z), (46, 50, z), (42, 34, z)]
        obs.append(tube(flag, [7 + grow] if double else [6 + grow, 7 + grow, 5 + grow, 2.4 + grow], 3 if double else 9, 8, .8 - grow * .1))
        out.append((obs, m))
    return out


part("letter__9834", note(False))
part("letter__9835", note(True))

HARD = "loom castle well cart chair bench fireplace oven picnic pedestal openBook kite crownIcon mirror windmill shears letter cheese medal hammer mouseHole leather".split()
THIN = {"xtree__body": .45, "cart__body": .5, "castle__body": .55, "castle__lit": .4, "castle__dark": .4, "cake__body": .55, "fireplace__body": .55, "net__body": .6, "well__body": .55, "umbrella__body": .6, "windmill__sails": .5,
        "mirror__body": .6, "scarf__body": .6, "picnic__body": .7, "loom__body": .7, "sugarplums__a": .6, "sugarplums__b": .6, "wheat__body": .6, "shoes__pair": .6, "boots__pair": .7, "tinyClothes__body": .7, "cabbage__body": .5, "turnip__body": .75, "oven__body": .75, "armchair__body": .75, "sack__body": .7, "windmill__body": .7, "basket__body": .75, "milkCookies__more": .6, "bench__body": .7, "chair__body": .7, "pot__body": .7, "rocks__body": .7, "raincoat__body": .7, "xtree__lit": .6, "bell__body": .75, "loaf__body": .7, "turnip__mound": .7, "tree__apples1": .6, "tree__apples2": .6, "tree__apples3": .6}
for o in bpy.data.objects:  # thin out for the download, then: big flat faces stay flat, only the soft edges are round
    if o.get("keep"):
        k = 1 if o.name.startswith("letter") else THIN.get(o.name, .85)
        if k < .85 or len(o.data.polygons) > 1500 and not o.name.startswith(("tree", "oak", "flower")):
            apply(o, "DECIMATE", ratio=k)
        if o.name.split("__")[0] in HARD:
            apply(o, "WEIGHTED_NORMAL", mode="FACE_AREA", weight=50)
export("things")
