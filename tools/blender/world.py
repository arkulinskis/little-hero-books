"""The animals kit: every animal of the story pictures (lh-scenes.js) as a 3D toy -> theme/assets/lh3d-world.glb.

    bash tools/blender/build.sh world        (KINDS=bear,fox in the environment builds only those, for a quick look)

Every animal is modelled FACING THE VIEWER (+z), whatever way it is drawn; heads are their own parts, modelled round
0,0,0 facing +z. lh-3d-world.js puts the head on, turns the animal the way it is drawn and picks moods and poses, so
the numbers (head positions, yaw) live there. Parts: <kind>__body, __head, __legs, __eyes, __eyes_sleep, __mouth_wow ...
"""
import os
import random
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kitlib import *

ONLY = [k for k in os.environ.get("KINDS", "").split(",") if k]
INK, WHITE, PINK, RED, SUN, GOLD = "c_2A2140_gloss", "c_FFFFFF_gloss", "c_FF8FB8_soft", "c_EF5A36", "c_FFC93C", "c_FFC93C_metal"
BEAK, MOUTH = "c_FF9A3C_gloss", "c_7A2638"


# ------------------------------------------------------------------ helpers
_ell, _fuse, _simplify = ell, fuse, simplify


def ell(c, r, rot=(0, 0, 0), seg=None):
    """kitlib's ellipsoid with as many sides as its size needs (the whole kit must stay small)."""
    m = max(r) if hasattr(r, "__len__") else r
    return _ell(c, r, rot, min(seg or 99, max(8, min(20, round(6.5 + m * .26)))))


def capsule(p0, p1, r0, r1=None, seg=16):
    """A limb with round ends, as a short tube (kitlib's hull version keeps doubled faces, which show as small holes)."""
    return tube([p0, p1], [r0, r0 if r1 is None else r1], n=3, seg=min(seg, max(7, min(14, round(7 + r0 * .32)))))


def fuse(objs, voxel=2.0, smooth=6, tris=3000):
    return _fuse(objs, voxel, smooth, round(tris * .56))


def simplify(ob, tris):
    return _simplify(ob, round(tris * .56))


_part = part


def part(name, pieces):
    """kitlib's part, with the odd broken face of a boolean or a simplified surface taken out first."""
    for o, _ in pieces:
        for q in o if isinstance(o, (list, tuple)) else [o]:
            q.data.validate()
    return _part(name, pieces)


def es_obj(es, seg=None):
    """[(centre, radii, rot?), ...] -> ellipsoids"""
    return [ell(e[0], e[1], e[2] if len(e) > 2 else (0, 0, 0), seg) for e in es]


def surf(es, x, y, default=0.0):
    """The front (largest z) of a pile of unrotated ellipsoids at x, y."""
    best = None
    for e in es:
        c, r = e[0], e[1]
        r = r if hasattr(r, "__len__") else (r, r, r)
        q = 1 - ((x - c[0]) / r[0]) ** 2 - ((y - c[1]) / r[1]) ** 2
        if q > 0:
            z = c[2] + r[2] * math.sqrt(q)
            best = z if best is None else max(best, z)
    return default if best is None else best


def stroke(es, pts, r=2.2, lift=.4, n=14):
    """A drawn line as a thin roll lying on the surface."""
    n = max(5, min(n, round(len(pts) * 2.6)))
    p2 = spline(pts, n if len(pts) > 2 else max(4, n // 2))
    return tube([(x, y, surf(es, x, y) + lift) for x, y in p2], r, n=len(p2), seg=7, smooth=False)


def eyes(es, x, y, r, lift=-.1, ball=INK, pair=True, ry=1.12):
    """Two glossy button eyes with a highlight -> pieces."""
    out, hi = [], []
    for sx in ((-1, 1) if pair else (1,)):
        z = surf(es, sx * x, y) + r * lift
        out.append(ell((sx * x, y, z), (r, r * ry, r * .62), (0, sx * 22, 0), 18))
        hi.append(ell((sx * x - r * .28, y + r * .42, z + r * .5), (r * .32, r * .34, r * .22), seg=10))
    return [(out, ball), (hi, WHITE)]


def shut(es, x, y, w, up=False, r=2.3):
    """Closed eyes: sleeping (a hanging arc) or smiling (up=True)."""
    k = .42 * w * (1 if up else -1)
    return [([stroke(es, [(s * x - w, y), (s * x, y + k), (s * x + w, y)], r) for s in (-1, 1)], INK)]


def cheeks(es, x, y, r=9):
    return ([ell((s * x, y, surf(es, s * x, y) - r * .1), (r, r * .8, r * .3), (0, s * 38, 0), 14) for s in (-1, 1)], PINK)


def smile(es, w, y, d, r=2.2):
    return stroke(es, [(-w, y), (0, y - d), (w, y)], r)


def patch(c, r, pc, pr, grow=1.025, seg=30):
    """A coloured patch lying on an ellipsoid: where a slightly bigger copy meets a small ellipsoid."""
    return cut(_ell(c, tuple(q * grow for q in r), seg=seg), _ell(pc, pr, seg=22), "INTERSECT")


def bow(c, w, h=None, d=None):
    """A bow tie / hair bow: two puffed wings and a knot."""
    h, d = h or w * .62, d or w * .34
    out = []
    for s in (-1, 1):
        o = capsule((c[0] + s * w * .12, c[1], c[2]), (c[0] + s * w * .72, c[1], c[2]), h * .28, h * .55, 14)
        out.append(warp(o, lambda x, y, z: (x, y, c[2] + (z - c[2]) * d / h)))
    return out + [ell(c, (w * .2, w * .22, d * .75), seg=14)]


def legs(xs, zs, top, r, r1=None, seg=12):
    """Straight legs down to the ground at (+-x, z)."""
    r1 = r1 or r
    return [capsule((s * x, top, z), (s * x, r1, z), r, r1, seg) for x, z in zip(xs, zs) for s in (-1, 1)]


def turn(obs, yaw=0, pitch=0, roll=0, at=(0, 0, 0)):
    """Rotate about 0,0,0 (degrees; pitch > 0 looks down), then move by `at`."""
    M = Matrix.Rotation(math.radians(yaw), 3, "Y") @ Matrix.Rotation(math.radians(pitch), 3, "X") @ Matrix.Rotation(math.radians(roll), 3, "Z")
    def f(x, y, z):
        p = M @ Vector((x, y, z))
        return p.x + at[0], p.y + at[1], p.z + at[2]
    for o in obs if isinstance(obs, list) else [obs]:
        warp(o, f)
    return obs


def whiskers(es, x, y, w, r=1.3):
    out = []
    for s in (-1, 1):
        for dy, ty in ((2, 5), (-3, -5)):
            z = surf(es, s * x, y + dy)
            out.append(tube([(s * x, y + dy, z), (s * (x + w * .5), y + dy + ty * .4, z - 1), (s * (x + w), y + dy + ty, z - w * .22)], [r, r * .7], n=6, seg=6))
    return out


def toes(x, z, top=24, r=3.2, toe=15):
    """Thin bird legs with three toes."""
    out = []
    for s in (-1, 1):
        out += [capsule((s * x, top, z), (s * x, 4, z), r, r, 8)] + [capsule((s * x, 3.2, z), (s * x + dx, 3, z + toe), 3.4, 2.8, 8) for dx in (-8, 0, 8)]
    return out


# ------------------------------------------------------------------ animals drawn from the front
def bear():
    feet = [((s * 34, 17, 16), (28, 19, 36)) for s in (-1, 1)]
    torso = ((0, 110, 0), (78, 98, 66))
    part("bear__body", [
        (fuse(es_obj([torso] + feet), 3, 6, 2200), "s_fur_soft"),
        (ell((0, 100, 24), (54, 68, 51)), "s_furlt_soft"),
        ([ell((s * 34, 17, 47), (14, 11, 8), seg=14) for s in (-1, 1)], "s_furlt_soft")])
    skull, muz = ((0, 0, 0), (72, 66, 62)), ((0, -18, 48), (34, 25, 30))
    ears = [((s * 52, 56, -6), (24, 24, 15)) for s in (-1, 1)]
    h = [skull, muz]
    part("bear__head", [
        (fuse(es_obj([skull] + ears), 2.6, 5, 1900), "s_fur_soft"),
        ([ell((s * 52, 55, 4), (13, 13, 8), seg=16) for s in (-1, 1)] + [ell(*muz)], "s_furlt_soft"),
        (ell((0, -6, 77), (14, 10, 9), seg=18), INK), cheeks(h, 47, -10, 11)])
    part("bear__eyes", eyes(h, 27, 18, 8.5))
    part("bear__eyes_sleep", shut(h, 27, 17, 11))
    part("bear__mouth", [([stroke([muz], [(0, -16), (0, -25)], 2), smile([muz], 13, -24, 9)], INK)])
    part("bear__mouth_wow", [(ell((0, -30, surf([muz], 0, -30) - 2), (8, 9, 5), seg=14), MOUTH)])
    part("bear__mouth_sad", [(stroke([muz], [(-12, -32), (0, -25), (12, -32)], 2.2), INK)])
    for s, n in ((-1, "L"), (1, "R")):
        part("bear__arm%s" % n, [(tube([(s * 58, 162, 4), (s * 90, 128, 16), (s * 84, 92, 28)], [20, 17, 19], n=14), "s_fur_soft")])
    part("bear__armL_wave", [(tube([(-58, 162, 4), (-98, 196, 10), (-98, 250, 14)], [20, 17, 19], n=14), "s_fur_soft"), (ell((-98, 252, 27), (10, 10, 8), seg=12), "s_furlt_soft")])
    part("bear__arms_hold", [([tube([(s * 60, 160, 10), (s * 74, 120, 44), (s * 24, 110, 74)], [20, 17, 17], n=14) for s in (-1, 1)], "s_fur_soft")])
    part("bear__tie", [(bow((0, 166, 62), 34), "s_tie")])
    part("bear__hat", [(lathe([(0, 0), (42, 0), (45, 4), (42, 9), (27, 10), (25, 30), (27, 58), (24, 62), (0, 62)], (0, 60, 0)), "c_3A3159_soft"),
                       (lathe([(26, 11), (28.5, 13), (28, 22), (25, 25)], (0, 60, 0)), RED)])
    ap = plate([(-44, 172), (44, 172), (60, 40), (-60, 40)], 140, 72, 8)
    part("bear__apron", [(simplify(cut(_ell(torso[0], (83, 102, 73), seg=36), ap, "INTERSECT"), 900), "s_apron_soft"),
                         (box((0, 92, 70), (44, 28, 8), 4), "c_FFFFFF_soft")])
    fl = [ell((14 * math.cos(a), 14 * math.sin(a), 0), (9, 9, 5), seg=12) for a in (k * math.tau / 5 for k in range(5))]
    part("bear__flower", [(fl, "c_FFFFFF"), (ell((0, 0, 4), (7.5, 7.5, 6), seg=12), SUN)])


def dog():
    body = ((0, 60, 0), (45, 56, 42))
    part("dog__body", [(fuse(es_obj([body, ((0, 92, 6), (30, 26, 28))]), 2.4, 5, 1200), "s_c_soft"), (ell((0, 50, 14), (28, 36, 33)), "c_FFF1DE_soft")])
    part("dog__legs", [(fuse([capsule((s * 22, 44, 26), (s * 23, 10, 32), 11, 11) for s in (-1, 1)] + [ell((s * 23, 8, 38), (12, 8, 15)) for s in (-1, 1)] +
                             [ell((s * 38, 18, 2), (19, 18, 30)) for s in (-1, 1)], 2.2, 4, 1500), "s_c_soft")])
    part("dog__tail", [(tube([(0, 0, 0), (18, 10, -14), (32, 42, -16), (30, 62, -12)], [8, 7, 6, 4], n=16), "s_c_soft")])
    sk, mz = ((0, 0, 0), (46, 44, 41)), ((0, -17, 34), (24, 18, 24))
    h = [sk, mz]
    part("dog__head", [(fuse(es_obj([sk, ((0, -8, 14), (40, 32, 34))]), 2.2, 5, 1300), "s_c_soft"), (ell(*mz), "c_FFF1DE_soft"),
        (fuse([tube([(s * 34, 30, -2), (s * 54, 12, 2), (s * 52, -30, 8)], [12, 16, 13], n=12, flat=.6) for s in (-1, 1)], 2, 3, 1000), "c_8A5A3B_soft"),
        (patch(sk[0], (46.5, 44.5, 45), (-19, 16, 36), (17, 18, 20)), "c_8A5A3B_soft"), (ell((0, -8, 57), (10.5, 7.5, 7), seg=16), INK),
        ([stroke([mz], [(0, -14), (0, -22)], 1.7), stroke([mz], [(-13, -21), (-7, -26), (0, -22), (7, -26), (13, -21)], 1.7)], INK)])
    f = [((0, 0, 0), (47, 45, 46)), mz]
    part("dog__eyes", eyes(f, 18, 13, 6.8))
    part("dog__eyes_sleep", shut(f, 18, 13, 8.5, r=2))
    part("dog__tongue", [(ell((2, -29, 51), (6, 9, 4), (20, 0, 0), 14), "c_FF7F8E_gloss")])


def cat():
    body = ((0, 50, 0), (38, 50, 36))
    part("cat__body", [(fuse(es_obj([body, ((0, 84, 4), (26, 24, 24)), ((-32, 18, 4), (15, 17, 26)), ((32, 18, 4), (15, 17, 26))]) +
                             [capsule((s * 15, 46, 24), (s * 16, 9, 30), 9, 9) for s in (-1, 1)] + [ell((s * 16, 7, 36), (11, 7.5, 13)) for s in (-1, 1)], 2, 4, 2000), "s_c_soft"),
                       (ell((0, 46, 12), (21, 32, 28)), "c_FFF1DE_soft")])
    part("cat__tail", [(tube([(0, 0, 0), (34, -6, -6), (54, 22, -6), (46, 66, -2), (58, 94, 2)], [7, 6.5, 6, 5.5, 4.5], n=26), "s_c_soft")])
    sk, mz = ((0, 0, 0), (42, 37, 35)), ((0, -12, 25), (17, 12, 14))
    h = [sk, mz]
    part("cat__head", [(fuse([ell(*sk)] + [capsule((s * 22, 20, 0), (s * 32, 50, -2), 15, 4) for s in (-1, 1)], 1.9, 4, 1500), "s_c_soft"),
        ([capsule((s * 24, 26, 10), (s * 31, 43, 3), 7, 2.5) for s in (-1, 1)], PINK),
        ([stroke([sk], [(x, 34 - abs(x) * .06), (x * .75, 20)], 2.6, 0) for x in (-12, 0, 12)], "s_cdk_soft"),
        (ell(*mz), "c_FFF1DE_soft"), (ell((0, -5, 38), (5, 3.8, 3.6), seg=12), "c_FF7FA5_gloss"),
        (stroke([mz], [(-10, -13), (-5, -18), (0, -13), (5, -18), (10, -13)], 1.5), INK), (whiskers(h, 15, -11, 26), "c_FFFFFF")])
    g = eyes(h, 16, 4, 8.2, ball="c_4FA862_gloss")
    z = surf(h, 16, 4) + 3.6
    part("cat__eyes", g[:1] + [([ell((s * 16, 4, z), (2.9, 7.6, 2.6), seg=12) for s in (-1, 1)], INK), g[1]])
    part("cat__eyes_sleep", shut(h, 16, 4, 8, r=1.9))


def mouse():
    G = "c_B9B4C9_soft"
    part("mouse__body", [(fuse(es_obj([((0, 26, 0), (25, 27, 23)), ((-15, 9, 6), (12, 9, 14)), ((15, 9, 6), (12, 9, 14))]) +
                               [tube([(s * 18, 36, 8), (s * 24, 28, 18), (s * 14, 27, 26)], [5.5, 4.5, 4.5], n=8) for s in (-1, 1)], 1.4, 4, 1300), G),
        (ell((0, 23, 6), (16, 19, 19.5)), "c_E6E2EE_soft"), ([ell((s * 14, 4.5, 17), (8, 4.5, 11), seg=12) for s in (-1, 1)] + [ell((s * 13, 27, 27), 4, seg=10) for s in (-1, 1)], "c_FFB3C8")])
    part("mouse__tail", [(tube([(0, 0, 0), (26, -6, -4), (44, 4, -2), (50, 30, 2)], [3.6, 3, 2.4, 1.6], n=20, seg=8), "c_FF8FB8")])
    sk, sn = ((0, 0, 0), (23, 20.5, 21)), ((0, -5, 16), (12, 10, 15))
    h = [sk, sn]
    part("mouse__head", [(fuse(es_obj([sk, sn]) + [ell((s * 20, 20, -4), (16, 16, 6)) for s in (-1, 1)], 1.3, 4, 1500), G),
        ([ell((s * 20, 20, 0), (11, 11, 4.5), seg=14) for s in (-1, 1)], "c_FF9FC0_soft"), (ell((0, -2, 31), (4.6, 4, 4), seg=12), "c_FF7FA5_gloss"),
        (stroke([sn], [(-5, -9), (0, -12), (5, -9)], 1.1), INK), (whiskers(h, 8, -5, 17, 1), "c_FFFFFF"), cheeks(h, 15, -6, 4.5)])
    part("mouse__eyes", eyes(h, 9, 5, 4.4))
    part("mouse__bow", [(bow((10, 28, 4), 19), "c_FF6FA3")])
    part("mouse__tie", [(bow((0, 40, 21), 18), "c_EF5A36")])
    part("mouse__spoon", [([tube([(-20, 24, 26), (-30, 70, 24), (-34, 104, 24)], [2.2, 2.2, 2.6], n=8), ell((-35, 112, 24), (8.5, 12, 4), seg=14)], "c_C9C3D9_metal")])


def owl():
    F = "c_9B6B43_soft"
    b = [((0, 58, 0), (43, 58, 38)), ((0, 104, 2), (41, 33, 34))]
    bl = [((0, 50, 12), (28, 38, 31))]
    part("owl__body", [(fuse(es_obj(b) + [capsule((s * 24, 122, 4), (s * 33, 148, 0), 12, 4) for s in (-1, 1)], 2.2, 4, 1600), F),
        (es_obj(bl), "c_E8CFA6_soft"), ([ell((s * 41, 60, -2), (9, 36, 24), (0, 0, s * 8), 18) for s in (-1, 1)], "c_7E5433_soft"),
        ([ell((x, y, surf(bl, x, y)), (4.6, 3.2, 1.6), seg=8) for y, xs in ((64, (-12, 0, 12)), (52, (-16, -5.5, 5.5, 16)), (40, (-11, 0, 11))) for x in xs], "c_B8946A_soft"),
        ([ell((s * 17, 104, 28), (19, 19, 9)) for s in (-1, 1)], WHITE), (capsule((0, 94, 34), (0, 83, 42), 7, 2.5), "c_FFB020_gloss"),
        ([capsule((s * 18 + dx, 4, 18), (s * 18 + dx * 1.4, 3.5, 34), 4, 3.4, 8) for s in (-1, 1) for dx in (-6, 0, 6)], "c_E9A23B")])
    d = [((-17, 104, 28), (19, 19, 9)), ((17, 104, 28), (19, 19, 9))]
    part("owl__eyeR", eyes(d, 17, 104, 9.5, pair=False))
    part("owl__wink", [(stroke(d, [(8, 102), (17, 109), (26, 102)], 2.4), INK)])


def frog():
    F = "c_6CC46A_gloss"
    b = [((0, 44, 0), (49, 38, 40)), ((-24, 82, 8), (17, 17, 16)), ((24, 82, 8), (17, 17, 16))]
    ey = [((-24, 85, 18), (11.5, 12, 8.5)), ((24, 85, 18), (11.5, 12, 8.5))]
    part("frog__body", [(fuse(es_obj(b + [((-42, 15, 4), (24, 15, 28)), ((42, 15, 4), (24, 15, 28))]) + [capsule((s * 24, 32, 28), (s * 26, 7, 40), 9, 7) for s in (-1, 1)] +
                              [capsule((s * 28, 5, 36), (s * 28 + dx, 5, 52), 5.5, 5) for s in (-1, 1) for dx in (-10, 0, 10)], 2.1, 5, 2400), F),
        (ell((0, 33, 13), (32, 24, 30)), "c_D8F0B0_gloss"), (es_obj(ey, 18), WHITE),
        (stroke(b, [(-27, 59), (-12, 51), (0, 49), (12, 51), (27, 59)], 2.2), INK), cheeks(b, 34, 56, 7)])
    part("frog__eyes", eyes(ey, 23, 85, 6.2))
    part("frog__drum", [(lathe([(0, 0), (25, 0), (27, 4), (27, 32), (25, 36), (0, 36)], (0, 4, 62)), RED), (lathe([(0, 0), (24, 0), (24, 4), (0, 5)], (0, 38, 62)), "c_FFF8EC"),
        ([torus((0, y, 62), 27, 2.6, (90, 0, 0), 28, 8) for y in (8, 36)], SUN), (capsule((34, 74, 44), (10, 46, 62), 2.8), "c_A86B3A"), (ell((10, 47, 62), 6.5, seg=12), WHITE)])


def gingerbread():
    def man(ps):
        ob = fuse([ell((0, 90, 0), (41, 47, 17)), ell((0, 160, 0), (41, 41, 17))] + [tube([(x, y, 0) for x, y in p], 16, n=10) for p in ps], 2, 6, 1500)
        return warp(ob, lambda x, y, z: (x, y, z * .86))
    stand, run = [[(-12, 64), (-20, 16)], [(12, 64), (20, 16)]], [[(-12, 64), (-30, 40), (-46, 18)], [(12, 64), (32, 40), (42, 16)]]
    part("gingerbread__stand", [(man(stand + [[(s * 30, 112), (s * 74, 98)] for s in (-1, 1)]), "s_c")])
    part("gingerbread__cheer", [(man(stand + [[(s * 30, 112), (s * 70, 160)] for s in (-1, 1)]), "s_c")])
    part("gingerbread__run", [(man(run + [[(-30, 112), (-72, 136)], [(30, 112), (74, 92)]]), "s_c")])
    ring = [ell((31 * math.cos(a), 160 + 31 * math.sin(a), 13.5), (5, 2.8, 2.8), (0, 0, math.degrees(a) + 90), 8) for a in (k * math.tau / 14 for k in range(14))]
    part("gingerbread__icing", [(ring, WHITE)] + [(ell((0, y, 14), (6.5, 6.5, 6), seg=14), c) for y, c in ((114, "c_EF5A36_gloss"), (93, "c_3DBE8B_gloss"), (72, "c_FFC93C_gloss"))])
    part("gingerbread__cuff", [(tube([(-12, 0, 0), (-6, -4, 0), (0, 0, 0), (6, -4, 0), (12, 0, 0)], 2.6, n=16, seg=8), WHITE)])
    f = [((0, 160, 0), (41, 41, 15))]
    part("gingerbread__face", eyes(f, 13, 167, 5.8) + [(ell((0, 155, 15), (6, 5.5, 5), seg=12), "c_EF5A36_gloss"), cheeks(f, 25, 151, 6.5)])
    part("gingerbread__mouth", [(stroke(f, [(-14, 146), (0, 137), (14, 146)], 2.7), WHITE)])
    part("gingerbread__mouth_oops", [(stroke(f, [(-10, 139), (0, 144), (10, 139)], 2.7), WHITE)])
    part("gingerbread__mouth_wow", [(ell((0, 138, 12), (7, 8, 4), seg=14), MOUTH)])


def troll():
    S, D, HAIR = "c_8CC48A", "c_6F9D6E", "c_6A4024_soft"
    pt = [((-36, 76, 60), (40, 40, 14))]
    part("troll__body", [(fuse([lathe([(0, 22), (88, 24), (98, 46), (97, 90), (84, 150), (60, 196), (30, 214), (0, 216)], sz=.78)], 4, 5, 1100), "c_A0623A_soft"),
        (box((-36, 76, 66), (34, 34, 10), 4, rot=(-4, -16, 0)), "c_C98B4E_soft"),
        (fuse([ell((s * 42, 14, 26), (44, 18, 54)) for s in (-1, 1)], 3, 4, 900), D),
        ([ell((s * 42 + dx, 14, 74), (12, 11, 11), seg=12) for s in (-1, 1) for dx in (-22, 0, 22)], D),
        ([stroke(pt, [(-48, 64), (-24, 88)], 2.2), stroke(pt, [(-48, 88), (-24, 64)], 2.2)], "c_5A3420")])
    for n, p in (("down", [(74, 172, 4), (124, 122, 18), (118, 70, 30)]), ("up", [(74, 172, 4), (132, 226, 14), (128, 290, 20)]), ("hold", [(74, 172, 14), (98, 122, 56), (30, 112, 92)])):
        part("troll__arms_" + n, [([o for s in (-1, 1) for o in (tube([(s * x, y, z) for x, y, z in p], [21, 18, 21], n=16), ell((s * p[-1][0], p[-1][1], p[-1][2]), 25, seg=18))], S)])
    sk = ((0, 0, 0), (82, 79, 72))
    h = [sk]
    part("troll__head", [(fuse(es_obj([sk, ((0, -34, 12), (70, 42, 60))]) + [tube([(s * 72, 0, -4), (s * 104, 14, -6), (s * 118, 30, -8)], [20, 17, 6], n=12, flat=.6) for s in (-1, 1)], 3, 5, 2000), S),
        (ell((0, 22, 68), (30, 25, 28)), D),
        ([tube(p, [6, 5, 3], n=12, seg=8) for p in ([(-32, 72, 0), (-46, 98, 2), (-26, 120, 0)], [(0, 78, 0), (0, 106, 0), (16, 124, 2)], [(30, 72, 0), (38, 96, 2), (62, 104, 0)])], HAIR),
        cheeks([((0, 0, 0), (84, 81, 76))], 54, -26, 13), (ell((16, 30, 88), 4, seg=10), "c_B4D9B3")])
    wh = [((-31, 14, 56), (16, 16, 12)), ((31, 14, 56), (16, 16, 12))]
    part("troll__eyes", [(es_obj(wh, 18), WHITE)] + eyes(wh, 28, 12, 8))
    part("troll__eyes_laugh", shut(h, 33, 12, 13, True, 3))
    br = [((0, 0, 0), (86, 83, 78))]
    part("troll__brow_grumpy", [([stroke(br, [(s * 54, 42), (s * 14, 27)], 5) for s in (-1, 1)], HAIR)])
    part("troll__brow_sad", [([stroke(br, [(s * 52, 26), (s * 14, 40)], 4.5) for s in (-1, 1)], HAIR)])
    part("troll__brow_happy", [([stroke(br, [(s * 50, 36), (s * 34, 44), (s * 18, 38)], 4) for s in (-1, 1)], HAIR)])
    mh = [((0, -34, 12), (70, 42, 61)), sk]
    tusk = lambda x, y: capsule((x, y, surf(mh, x, y) + 1), (x, y + 13, surf(mh, x, y) + 5), 5, 2.4, 10)
    part("troll__mouth_grumpy", [(stroke(mh, [(-38, -44), (0, -33), (38, -44)], 3), INK), ([tusk(-20, -40), tusk(20, -40)], WHITE)])
    part("troll__mouth_sad", [(stroke(mh, [(-30, -46), (0, -34), (30, -46)], 3), INK), (ell((52, 0, 62), (6.5, 10, 5), seg=12), "c_9FD3FF_gloss")])
    part("troll__mouth_happy", [(warp(puff(outline("M-42 34 Q0 84 42 34Z"), 5), lambda x, y, z: (x, y, z - 2 + surf(mh, x, y))), MOUTH),
                                ([ell((s * 14, -39, surf(mh, 14, -39) + 3), (6, 6, 4), seg=10) for s in (-1, 1)], WHITE)])


# ------------------------------------------------------------------ animals drawn from the side (modelled toward +z, turned in the engine)
def hen():
    body = ((0, 58, -2), (41, 43, 53))
    part("hen__body", [(fuse(es_obj([body]) + [capsule((0, 72, 22), (0, 104, 34), 30, 22), capsule((0, 68, -34), (0, 88, -56), 24, 14)], 2.3, 5, 1600), "s_c_soft"),
        (fuse([capsule((dx * .4, 80, -46), (dx, 104 - abs(dx) * .4, -72), 10, 8) for dx in (-18, -6, 6, 18)], 2, 4, 700), "s_cdk_soft"),
        ([ell((s * 37, 58, -4), (10, 22, 32), (12, s * 8, 0), 18) for s in (-1, 1)], "s_cdk_soft"), (toes(17, 4), "c_E9A23B")])
    sk = ((0, 0, 0), (25, 25, 25))
    part("hen__head", [(ell(*sk), "s_c_soft"), ([ell((0, 23, -10), (5.5, 9, 8)), ell((0, 28, 1), (5.5, 10, 9)), ell((0, 23, 12), (5.5, 8, 7))], "c_FF3D5A"),
        (capsule((0, -3, 20), (0, -6, 38), 8.5, 3, 12), "c_FFB020_gloss"), ([ell((s * 4, -18, 24), (4.5, 9, 4.5), seg=12) for s in (-1, 1)], "c_FF3D5A")] + eyes([sk], 13, 5, 4.6) + [cheeks([sk], 17, -7, 5)])
    ap = cut(_ell((0, 58, -2), (44, 46, 57), seg=32), box((0, 52, 36), (100, 64, 84), 8), "INTERSECT")
    part("hen__apron", [(simplify(ap, 700), "c_FFFFFF_soft"), (box((0, 48, 54), (26, 18, 6), 3), "c_FFC6D8_soft")])
    part("hen__egg", [(lathe(spline([(0, -22), (11, -19), (17, -8), (17.5, 1), (13, 12), (6, 20), (0, 22)], 15), (0, 22, 0), 22), "c_FFD34A_metal")])


def chick():
    Y = "c_FFE36B_soft"
    h = [((0, 50, 8), (17, 17, 17))]
    part("chick__body", [(fuse([ell((0, 29, 0), (22, 21, 24)), ell((0, 50, 8), (17, 17, 17)), capsule((0, 34, -18), (0, 42, -28), 8, 4)], 1.4, 4, 900), Y),
        ([ell((s * 20, 30, -2), (5, 10, 14), (14, 0, 0), 12) for s in (-1, 1)], "c_F6CC45_soft"), (toes(8, 2, top=12, r=2.4, toe=10), "c_E9A23B"),
        (capsule((0, 48, 22), (0, 46, 34), 5.6, 2.4, 10), BEAK), ([capsule((x, 64, 6), (x * 2.2, 74, 2), 2.6, 1.4, 8) for x in (-2, 2)], Y)] + eyes(h, 8.5, 54, 3.4) + [cheeks(h, 12, 46, 4)])


def duck():
    part("duck__body", [(fuse([ell((0, 50, -2), (40, 37, 54)), capsule((0, 58, 24), (0, 92, 32), 27, 22), capsule((0, 58, -38), (0, 82, -68), 20, 6)], 2.3, 5, 1500), "s_c_soft"),
        ([ell((s * 37, 56, -8), (10, 20, 34), (-12, s * 8, 0), 18) for s in (-1, 1)], "s_cdk_soft")])
    part("duck__legs", [([capsule((s * 15, 20, 2), (s * 15, 5, 2), 4, 4, 8) for s in (-1, 1)] + [ell((s * 16, 4, 12), (12, 4, 16), seg=14) for s in (-1, 1)], BEAK)])
    sk = ((0, 0, 0), (26, 25, 25))
    part("duck__head", [(ell(*sk), "s_c_soft"), cheeks([sk], 17, -7, 5.5)])
    bill = lambda dy, p: turn(warp(ell((0, 0, 14), (12, 5, 19), seg=18), lambda x, y, z: (x * (1 + .012 * z), y, z)), pitch=p, at=(0, dy, 16))
    part("duck__bill", [(bill(-6, 4), BEAK)])
    part("duck__bill_wow", [(bill(-2, -10), BEAK), (bill(-12, 22), "c_E9822C_gloss"), (ell((0, -7, 24), (9, 5, 8), seg=12), MOUTH)])
    part("duck__eyes", eyes([sk], 12.5, 6, 4.7))
    part("duck__eyes_sleep", shut([sk], 12.5, 5, 6, r=1.7))


def cow():
    body = ((0, 132, 0), (66, 70, 140))
    part("cow__body", [(fuse(es_obj([body, ((0, 150, 88), (50, 54, 50))]) + legs((36, 36), (-92, 84), 100, 22, 17), 3.6, 6, 2600), "c_FFFFFF_soft"),
        ([patch(*body, (-58, 160, 40), (46, 44, 46), 1.02), patch(*body, (56, 170, 60), (40, 40, 40), 1.02), patch(*body, (50, 120, -60), (40, 44, 50), 1.02), patch(*body, (-50, 168, -70), (46, 40, 44), 1.02)], "c_3A3355_soft"),
        ([capsule((s * 36, 21, z), (s * 36, 19, z), 22, 22.5, 14) for s in (-1, 1) for z in (-92, 84)], "c_5A4A52"),
        ([ell((0, 66, -38), (34, 20, 34))] + [ell((s * 13, 48, -38 + z), (6, 9, 6), seg=10) for s in (-1, 1) for z in (-12, 12)], "c_FF8FB8")])
    part("cow__tail", [(tube([(0, 0, 0), (4, -14, -26), (6, -70, -30)], 5, n=14, seg=8), "c_FFFFFF_soft"), (ell((6, -82, -30), (10, 20, 10)), "c_3A3355_soft")])
    sk, mz = ((0, 0, 0), (50, 54, 46)), ((0, -36, 24), (43, 27, 34))
    h = [sk, mz]
    part("cow__head", [(fuse(es_obj([sk, ((0, -20, 12), (44, 40, 38))]) + [tube([(s * 42, 18, -6), (s * 62, 18, -6), (s * 78, 8, -4)], [11, 13, 6], n=10, flat=.6) for s in (-1, 1)], 2.8, 5, 1500), "c_FFFFFF_soft"),
        (patch(*sk, (-30, 22, 30), (26, 32, 34), 1.03), "c_3A3355_soft"), (ell(*mz), "c_FF9FC0_soft"), ([ell((s * 16, -30, 56), (6, 7, 4), seg=12) for s in (-1, 1)], "c_C95F87"),
        ([tube([(s * 26, 46, -6), (s * 40, 66, -6), (s * 30, 86, -4)], [9, 7, 3], n=12, seg=10) for s in (-1, 1)], "c_F2E6CF_gloss"),
        (stroke([mz], [(-17, -47), (0, -53), (17, -47)], 2.2), INK), (fuse([ell((0, 48, 14), (20, 12, 22)), ell((8, 40, 28), (9, 8, 10))], 2, 4, 400), "c_3A3355_soft")] + eyes(h, 22, 6, 8.2, lift=.1))
    part("cow__bell", [(lathe([(0, 0), (15, 0), (16, 4), (12, 18), (6, 24), (0, 25)], (0, -12, 0)), GOLD), (ell((0, -13, 0), 4.5, seg=10), INK)])


def sheep():
    bl = [((0, 60, 0), (32, 28, 42)), ((0, 80, -8), (22, 18, 26))]
    bl += [((26 * math.cos(a), 60 + (k % 3) * 8 - 6, 34 * math.sin(a)), (15, 14, 15)) for k, a in ((k, k * math.tau / 9) for k in range(9))]
    part("sheep__body", [(fuse(es_obj(bl), 2, 3, 2000), "c_FFFFFF_soft"), ([capsule((s * 14, 34, z), (s * 14, 6, z), 6.5, 6, 10) for s in (-1, 1) for z in (-20, 20)], "c_3A3355")])
    sk = ((0, 0, 0), (17, 21, 18))
    part("sheep__head", [(fuse(es_obj([sk, ((0, -8, 8), (12, 12, 14))]) + [tube([(s * 12, 8, -2), (s * 26, 4, 0), (s * 31, -4, 2)], [5, 6, 3], n=8, flat=.6) for s in (-1, 1)], 1.4, 4, 900), "c_4A4168_soft"),
        (fuse(es_obj([((x, 19, z), 8.5) for x, z in ((-9, 0), (0, 6), (9, 0), (0, -6))]), 1.6, 3, 400), "c_FFFFFF_soft"),
        ([ell((s * 8, 2, 14.6), (4.6, 5, 3), seg=12) for s in (-1, 1)], WHITE), ([ell((s * 7.6, 1.6, 17), (2.6, 3, 1.8), seg=10) for s in (-1, 1)], INK)])


def horse():
    C, M = "c_B87A47_soft", "c_5A3420_soft"
    body = ((0, 172, -4), (56, 60, 132))
    part("horse__body", [(fuse(es_obj([body, ((0, 186, 78), (46, 52, 46))]) + [capsule((0, 200, 92), (0, 276, 138), 42, 28)], 3.6, 6, 2000), C),
        (fuse([ell((0, 224 + i * 20, 72 + i * 11), (13, 20, 18)) for i in range(5)], 3, 4, 700), M),
        (tube([(0, 204, -124), (0, 190, -164), (4, 130, -176), (0, 86, -168)], [12, 18, 18, 6], n=18), M)])
    def lg(rx):
        out, hoof = [], []
        for s in (-1, 1):
            for z in (-92, 88):
                a = math.radians(rx * s * (1 if z > 0 else -1))
                e = (s * 32, 140 - 120 * math.cos(a), z + 120 * math.sin(a))
                out.append(capsule((s * 32, 140, z), e, 23, 13, 12)); hoof.append(capsule((e[0], e[1] + 5, e[2]), (e[0], e[1] - 2, e[2] + 2), 16, 18, 12))
        return [(out, C), (hoof, "c_3A3355")]
    part("horse__legs", lg(0))
    part("horse__legs_run", lg(24))
    sk, mz = ((0, 4, 0), (31, 34, 34)), ((0, -22, 50), (22, 20, 24))
    part("horse__head", [(fuse(es_obj([sk, ((0, -8, 26), (25, 26, 34))]) + [capsule((0, 2, 4), (0, -20, 44), 28, 19)] + [capsule((s * 17, 30, -6), (s * 22, 56, -8), 10, 3) for s in (-1, 1)], 2.4, 5, 1400), C),
        (ell(*mz), "c_D1A078_soft"), ([ell((s * 9, -16, 70), (4, 5, 3), seg=10) for s in (-1, 1)], "c_5A3420"), (stroke([mz], [(-11, -30), (0, -34), (11, -30)], 2), INK),
        (fuse([ell((0, 40, 2), (13, 14, 16)), ell((0, 28, 22), (11, 14, 10))], 2, 4, 400), M)] + eyes([sk, ((0, -8, 26), (25, 26, 30))], 23, 12, 7, lift=.2))


def swan():
    part("swan__body", [(fuse([ell((0, 50, -2), (38, 35, 56)), ell((0, 58, 26), (24, 26, 24)), capsule((0, 56, -44), (0, 72, -74), 16, 4)], 2.2, 5, 1100), "s_c_soft")])
    part("swan__wings", [([ell((s * 35, 60, -10), (9, 21, 40), (-16, s * 10, 0), 18) for s in (-1, 1)], "s_cdk_soft")])
    w = []
    for (x, y, z) in ((72, 178, 0), (86, 168, -26), (88, 146, -48), (76, 120, -60)):
        w.append(tube([(24, 70, 4), (24 + (x - 24) * .55, 70 + (y - 70) * .45, z * .5), (x, y, z)], [14, 13, 6], n=12, flat=.5))
    part("swan__wings_up", [(mirror(fuse(w, 2.4, 3, 900)), "s_c_soft")])
    part("swan__legs", [([capsule((s * 14, 26, 2), (s * 14, 5, 2), 3.6, 3.6, 8) for s in (-1, 1)] + [ell((s * 15, 4, 12), (11, 3.8, 16), seg=14) for s in (-1, 1)], BEAK)])
    part("swan__neck", [(tube([(0, 58, 30), (0, 92, 62), (0, 132, 62), (0, 168, 44), (0, 196, 50)], [17, 12, 10, 9.5, 11], n=26), "s_c_soft")])
    part("swan__neck_ugly", [(tube([(0, 60, 26), (0, 88, 44), (0, 122, 42)], [19, 14, 13], n=12), "s_c_soft")])
    part("swan__neck_sad", [(tube([(0, 60, 26), (0, 84, 54), (0, 72, 78), (0, 46, 84)], [19, 14, 12, 12], n=16), "s_c_soft")])
    sk = ((0, 0, 0), (19, 18.5, 19))
    part("swan__head", [(ell(*sk), "s_c_soft"), (capsule((0, -3, 14), (0, -7, 42), 8.5, 4, 14), "s_beak_gloss"), cheeks([sk], 12.5, -5, 4)])
    part("swan__knob", [(ell((0, 4, 18), (5.5, 5, 5), seg=12), INK)])
    part("swan__tuft", [([tube([(x, 15, -2), (x * 2, 26, -4), (x * 3.4, 33, -2)], [2.4, 1.6], n=8, seg=6) for x in (-3, 3)], "s_cdk_soft")])
    part("swan__eyes", eyes([sk], 10, 5, 3.9))
    part("swan__eyes_sad", shut([sk], 10, 4, 5, r=1.5))


def flyer():
    W = "c_FFFFFF_soft"
    h = ((0, 15, 98), (9.5, 9, 10))
    part("flyer__body", [(fuse([ell((0, 0, 0), (17, 15, 44)), capsule((0, 0, -30), (0, 4, -56), 11, 5), tube([(0, 2, 28), (0, 10, 60), (0, 14, 94)], [10, 6, 6], n=12), ell(*h)], 1.6, 4, 1000), W),
        (capsule((0, 14, 106), (0, 11, 122), 4.4, 2, 10), BEAK)] + eyes([h], 6, 18, 2.2))
    w = [tube([(0, 0, 8), (x * .5, 5, z * .5 + 6), (x, 0, z)], [11, 9, 4], n=10, flat=.4) for x, z in ((86, -4), (80, -20), (66, -32), (46, -38))]
    part("flyer__wing", [(fuse(w, 1.9, 3, 700), W)])


def bird():
    part("bird__body", [(fuse([ell((0, 0, 0), (6, 6, 14)), ell((0, 3, 13), 6), capsule((0, 0, -12), (0, 1, -22), 4.5, 2.5)], 1.2, 3, 350), "s_c"), (capsule((0, 2, 18), (0, 1, 24), 2.4, 1, 8), BEAK)])
    part("bird__wing", [(tube([(0, 0, 0), (16, 8, -1), (32, 0, -8)], [6.5, 6, 1.5], n=8, seg=8, flat=.4), "s_c")])


def bee():
    b = ((0, 0, 0), (11, 11, 16))
    part("bee__body", [(ell(*b, seg=20), "c_FFC93C_soft"), ([torus((0, 0, z), 11 * math.sqrt(1 - (z / 16) ** 2), 2.3, seg=22, rs=8) for z in (-7, 1)], "c_3A3159_soft"),
        ([tube([(s * 4, 8, 11), (s * 6, 15, 15), (s * 8, 17, 19)], 1.1, n=6, seg=6) for s in (-1, 1)], "c_3A3159"), (stroke([b], [(-4, -4), (0, -6), (4, -4)], .9), INK)] + eyes([b], 5.5, 1.5, 2.7))
    part("bee__wing", [(ell((9, 8, 0), (10, 2, 7), (0, 0, 40), 14), "c_FFFFFF_glass")])


def turkey():
    cs = ["c_C8372D", "c_FF9A3C", "c_FFC93C", "c_8A5A3B", "c_C8372D", "c_FF9A3C", "c_FFC93C"]
    fan = {}
    for i in range(7):
        o = turn(ell((0, 62, 0), (18, 70, 7), seg=20), roll=75 - i * 25, pitch=-8)
        fan.setdefault(cs[i], []).append(turn(o, at=(0, 88, -34 - (i % 2) * 5)))
    part("turkey__body", [(fuse([ell((0, 68, 0), (50, 47, 50)), capsule((0, 84, 26), (0, 106, 36), 24, 13)], 2.4, 5, 1100), "c_7A4E30_soft"),
        ([ell((s * 46, 68, 2), (10, 24, 30), (10, 0, 0), 16) for s in (-1, 1)], "c_5F3B22_soft"), (toes(16, 4, top=28), "c_E9A23B")] + [(o, m + "_soft") for m, o in fan.items()])
    sk = ((0, 0, 0), (16.5, 16, 16))
    part("turkey__head", [([ell(*sk), tube([(0, -44, -8), (0, -24, 2), (0, 0, 0)], [12, 9, 9], n=10)], "c_A9C9E8_soft"), (capsule((0, -2, 13), (0, -5, 26), 5.5, 2, 10), "c_FFB020_gloss"),
        ([ell((0, -17, 17), (5, 12, 5)), tube([(0, 6, 15), (4, 4, 20), (6, -8, 20)], [3, 2.6, 3], n=8, seg=8)], "c_FF3D5A")] + eyes([sk], 8, 4, 3.6))


def goat():
    def body(r):
        return fuse([ell((0, 104, 0), (36 * r, 40 * r, 74)), capsule((0, 118, 44), (0, 138, 58), 28, 24)] + legs((19, 19), (-44, 42), 84, 12, 9.5) + [capsule((0, 120, -62), (0, 138, -84), 9, 6)], 2.3, 5, 1700)
    for n, r in (("goat__body", 1),):
        part(n, [(body(r), "s_c_soft"), ([capsule((s * 19, 13, z), (s * 19, 11.5, z), 11.8, 12.2, 12) for s in (-1, 1) for z in (-44, 42)], "c_5A3F2E")])
    # origin = the neck's base; the skull sits at (0, 48, 30)
    sk, mz = ((0, 48, 30), (26, 25, 27)), ((0, 38, 54), (17, 15, 18))
    h = [sk, mz]
    part("goat__head", [(fuse([ell(*sk), capsule((0, -4, -4), (0, 42, 22), 24, 19)] + [tube([(s * 18, 56, 22), (s * 38, 54, 20), (s * 48, 44, 20)], [7, 8, 3], n=9, flat=.55) for s in (-1, 1)], 2, 4, 1400), "s_c_soft"),
        ([ell(*mz), tube([(0, 28, 54), (0, 14, 56), (0, 2, 52)], [8, 7, 2.5], n=8)], "s_cdk_soft"), ([ell((s * 6, 42, 70), (2.6, 3, 2), seg=8) for s in (-1, 1)], INK),
        (stroke([mz], [(-8, 32), (0, 29), (8, 32)], 1.6), INK), cheeks(h, 19, 40, 5)])
    part("goat__eyes", eyes(h, 13, 55, 5))
    part("goat__eyes_wow", eyes(h, 13, 55, 6.8))
    part("goat__eyes_happy", shut(h, 13, 54, 6.5, True, 1.8))
    H = "c_E6D5AE_gloss"
    part("goat__horns", [([tube([(s * 10, 68, 26), (s * 14, 84, 20), (s * 13, 92, 10)], [6, 5, 2.4], n=10, seg=10) for s in (-1, 1)], H)])
    part("goat__horns_mid", [([tube([(s * 10, 68, 26), (s * 17, 92, 18), (s * 18, 110, -2)], [7, 5.5, 2.4], n=12, seg=10) for s in (-1, 1)], H)])
    part("goat__horns_curly", [([tube([(s * 10, 68, 26), (s * 24, 94, 8), (s * 46, 80, -8), (s * 48, 54, 2), (s * 38, 48, 16), (s * 34, 60, 20)], [8.5, 8.5, 8, 7, 5.5, 3], n=26, seg=10) for s in (-1, 1)], H)])


def tortoise():
    S = "c_A8D27E"
    shell = ((0, 30, 0), (68, 100, 82))
    dome = cut(_ell(*shell, seg=32), box((0, -24, 0), (300, 100, 300), 0))
    P = [patch(*shell, c, r, 1.028) for c, r in (((0, 130, 0), (32, 18, 38)), ((-54, 92, 34), (24, 28, 24)), ((54, 92, 34), (24, 28, 24)), ((-54, 92, -34), (24, 28, 24)),
                                                 ((54, 92, -34), (24, 28, 24)), ((0, 90, 66), (28, 26, 24)), ((0, 90, -66), (28, 26, 24)))]
    part("tortoise__body", [(simplify(dome, 900), "c_5FA052_gloss"), (simplify(join(P), 1400), "c_7FBE6A_gloss"),
        (warp(torus((0, 29, 0), 70, 8, (90, 0, 0), 40, 10), lambda x, y, z: (x, y, z * 1.2)), "c_8FC46A"),
        ([tube([(0, 34, 60), (0, 44, 84), (0, 76, 96)], [17, 14, 14], n=12), capsule((0, 24, -78), (0, 16, -100), 9, 3), ell((0, 22, 0), (60, 9, 74))], S)])
    def lg(st):
        return [capsule((s * 46, 30, z + st * s * (1 if z > 0 else -1)), (s * 50, 13, z + 1.6 * st * s * (1 if z > 0 else -1)), 17, 15, 14) for s in (-1, 1) for z in (-44, 46)]
    part("tortoise__legs", [(lg(0), S)])
    part("tortoise__legs_step", [(lg(9), S)])
    h = [((0, 0, 0), (29, 27, 28)), ((0, -8, 10), (24, 18, 22))]
    part("tortoise__head", [(fuse(es_obj(h), 1.8, 4, 600), S), (stroke(h, [(-13, -9), (0, -16), (13, -9)], 1.8), INK), cheeks(h, 18, -5, 6)])
    part("tortoise__eyes", eyes(h, 12, 8, 5.8))
    part("tortoise__eyes_happy", shut(h, 12, 8, 6.5, True, 1.8))
    pet = [ell((12 * math.cos(a), 12 * math.sin(a), 0), (7, 4.4, 3), (0, 0, math.degrees(a)), 10) for a in (k * math.tau / 8 for k in range(8))]
    part("tortoise__medal", [([tube([(s * 15, 34, -12), (s * 10, 16, 2), (0, 4, 4)], 3.6, n=10, seg=8, flat=.6) for s in (-1, 1)], RED),
                             (turn(pet, at=(0, -4, 8)), WHITE), (ell((0, -4, 10), (6.5, 6.5, 4), seg=12), SUN)])


def hare():
    W = "c_FFF6EA_soft"
    part("hare__stand", [(fuse([ell((0, 60, 0), (38, 56, 36)), ell((0, 100, 2), (25, 28, 24)), ell((-28, 28, 8), (19, 24, 28)), ell((28, 28, 8), (19, 24, 28))] + [capsule((s * 22, 8, 4), (s * 24, 8, 40), 10, 10) for s in (-1, 1)], 2.3, 5, 1700), "s_c_soft"),
        ([ell((0, 60, 12), (24, 44, 29)), ell((0, 34, -38), 15)], W)])
    part("hare__arms", [([tube([(s * 24, 108, 6), (s * 38, 86, 18), (s * 22, 72, 36)], [9, 8, 9], n=12) for s in (-1, 1)], "s_c_soft")])
    part("hare__arms_hips", [([tube([(s * 24, 108, 4), (s * 58, 90, 6), (s * 36, 64, 18)], [9, 8, 9], n=14) for s in (-1, 1)], "s_c_soft")])
    part("hare__run", [(fuse([ell((0, 74, 0), (33, 34, 72)), ell((0, 84, 44), (26, 28, 30))] + [tube([(s * 18, 66, -44), (s * 22, 46, -86), (s * 20, 28, -134)], [20, 14, 9], n=12) for s in (-1, 1)] +
                             [tube([(s * 16, 66, 46), (s * 18, 56, 92), (s * 16, 42, 134)], [14, 9, 8], n=12) for s in (-1, 1)], 2.4, 5, 1800), "s_c_soft"), ([ell((0, 62, 10), (24, 26, 56)), ell((0, 90, -74), 15)], W)])
    part("hare__sleep", [(fuse([ell((0, 34, -8), (40, 33, 78)), ell((0, 30, 46), (30, 26, 34)), ell((-30, 22, -34), (18, 22, 32)), ell((30, 22, -34), (18, 22, 32))] + [capsule((s * 20, 9, 46), (s * 20, 8, 92), 9, 9) for s in (-1, 1)], 2.5, 5, 1400), "s_c_soft"), (ell((0, 38, -84), 14), W)])
    sk, mz = ((0, 0, 0), (36, 35, 34)), ((0, -13, 24), (19, 14, 16))
    h = [sk, mz]
    part("hare__head", [(fuse(es_obj([sk, ((0, -12, 6), (34, 24, 28))]), 2, 4, 800), "s_c_soft"), ([ell((s * 8, -14, 26), (11.5, 10, 12)) for s in (-1, 1)], W), (ell((0, -6, 38), (5.6, 4.4, 4), seg=12), "c_FF7FA5_gloss"),
        ([box((s * 4.4, -26, 33), (8, 11, 4), 1.6) for s in (-1, 1)], WHITE), (whiskers(h, 15, -14, 22, 1.1), "c_FFFFFF")])
    part("hare__eyes", eyes(h, 15, 6, 6.4))
    part("hare__eyes_wow", eyes(h, 15, 6, 8.2))
    part("hare__eyes_sleep", shut(h, 15, 5, 7.5, r=1.9))
    part("hare__blush", [cheeks([sk], 25, -6, 8)])
    part("hare__ear", [(tube([(0, -6, 0), (0, 34, -2), (0, 74, 0)], [9, 13, 6], n=14, flat=.6), "s_c_soft"), (tube([(0, 8, 5.5), (0, 36, 5.5), (0, 62, 4)], [4, 7, 3], n=10, flat=.4), "c_FF9FC0_soft")])
    part("hare__whoosh", [([capsule((x, y, -176), (x, y, -176 - l), 3, 1.5, 8) for x, y, l in ((-20, 96, 54), (6, 66, 72), (22, 36, 46))], "c_9FC7F0")])


def hedgehog():
    sp = []
    for i in range(7):
        ph = math.radians(8 + i * 24)
        n = max(3, round(11 * math.sin(ph)))
        for k in range(n):
            th = math.tau * (k + (i % 2) * .5) / n
            d = (math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), -math.cos(ph))
            if d[1] < -.25 or d[2] > .72:
                continue
            p = (d[0] * 29, 28 + d[1] * 27, -8 + d[2] * 36)
            sp.append(capsule(p, (p[0] + d[0] * 13, p[1] + d[1] * 13 + 1, p[2] + d[2] * 13 - 5), 6, 1.3, 8))
    part("hedgehog__body", [([ell((0, 28, -8), (31, 28, 38), seg=20)] + sp, "c_8A5A3B_soft")])
    f = [((0, 20, 24), (21, 17, 18)), ((0, 15, 36), (11, 9, 17))]
    part("hedgehog__face", [(fuse(es_obj(f) + [ell((s * 14, 34, 26), (5, 5, 3.5)) for s in (-1, 1)], 1.4, 4, 700), "c_F2D9A6_soft"), (ell((0, 17, 53), 4.6, seg=12), INK),
        ([ell((s * 14, 4, z), (8, 5, 10), seg=12) for s in (-1, 1) for z in (-20, 16)], "c_E0C08A"), (stroke(f, [(-6, 10), (0, 7.5), (6, 10)], 1.1), INK), cheeks(f, 14, 14, 4)] + eyes(f, 9, 25, 3.7))


def lion():
    F, L_, M = "c_E9A94B_soft", "c_F8D58E_soft", "c_B8622E_soft"
    part("lion__body", [(fuse([ell((0, 128, -26), (64, 62, 124)), ell((0, 138, 56), (60, 62, 58))], 4, 6, 1300), F), (ell((0, 110, -14), (46, 49, 98)), L_)])
    part("lion__tail", [(tube([(0, 0, 0), (0, -8, -50), (0, 22, -80), (0, 78, -74)], [10, 8, 8, 8], n=18, seg=10), F), (fuse([ell((0, 90, -72), (16, 20, 16)), ell((0, 78, -70), (14, 13, 14)), ell((0, 106, -70), (9, 12, 9))], 2.4, 3, 400), M)])
    part("lion__legs", [([capsule((s * 34, 96, z), (s * 34, 20, z), 27, 20, 16) for s in (-1, 1) for z in (-104, 68)] + [ell((s * 34, 14, z + 12), (22, 14, 28)) for s in (-1, 1) for z in (-104, 68)], F)])
    part("lion__legs_lie", [([capsule((s * 36, 18, 70), (s * 36, 16, 150), 20, 18, 16) for s in (-1, 1)] + [ell((s * 36, 15, 158), (21, 15, 24)) for s in (-1, 1)] + [ell((s * 54, 26, -84), (26, 27, 50)) for s in (-1, 1)], F)])
    sk, mz = ((0, 0, 14), (58, 56, 48)), ((0, -22, 50), (33, 23, 24))
    h = [sk, mz]
    ring = [ell((76 * math.cos(a), 76 * math.sin(a), -6 - 6 * (k % 2)), (34, 34, 30)) for k, a in ((k, k * math.tau / 12) for k in range(12))]
    back = [ell((46 * math.cos(a), 46 * math.sin(a) - 4, -40), (36, 36, 26)) for a in (k * math.tau / 7 for k in range(7))]
    part("lion__head", [(fuse(ring + back + [ell((0, 0, -20), (74, 74, 40))], 3.4, 3, 2400), M), (ell(*sk), F), ([ell((s * 46, 52, 22), (17, 17, 11), seg=18) for s in (-1, 1)], F), ([ell((s * 46, 51, 30), (10, 10, 6), seg=14) for s in (-1, 1)], L_),
        (ell(*mz), L_), (ell((0, -9, 74), (13, 9, 8), seg=16), "c_7A4E30_gloss"), cheeks(h, 40, -14, 10)])
    part("lion__eyes", eyes(h, 22, 14, 8))
    part("lion__eyes_sleep", shut(h, 22, 13, 11, r=2.4))
    part("lion__brow_sad", [([stroke([((0, 0, 14), (60, 58, 51))], [(s * 36, 28), (s * 16, 37)], 3) for s in (-1, 1)], M)])
    part("lion__mouth", [([stroke([mz], [(0, -18), (0, -24)], 2), stroke([mz], [(-17, -26), (-8, -32), (0, -25), (8, -32), (17, -26)], 2.2)], INK)])
    part("lion__mouth_sad", [(stroke([mz], [(-13, -35), (0, -27), (13, -35)], 2.4), INK)])
    part("lion__mouth_laugh", [(warp(puff(outline("M-20 20 Q0 56 20 20Z"), 4), lambda x, y, z: (x, y, z - 1 + surf([mz], x, y, 50))), MOUTH)])
    part("lion__mouth_roar", [(ell((0, -38, 56), (20, 16, 14)), MOUTH), ([capsule((s * 9, -25, 67), (s * 8, -34, 70), 4, 1.6, 10) for s in (-1, 1)], WHITE), (ell((0, -46, 64), (11, 6, 7), seg=14), "c_FF7F8E")])


def fox():
    F, W, B = "c_E8742A_soft", "c_FFF4E6_soft", "c_B8521A_soft"
    part("fox__body", [(fuse([ell((0, 80, 0), (33, 37, 64)), capsule((0, 92, 36), (0, 118, 52), 26, 22)] + legs((17, 17), (-40, 36), 62, 11, 8.5), 2.2, 5, 1600), F), (ell((0, 86, 50), (19, 30, 24)), W),
        ([capsule((s * 17, 24, z), (s * 17, 10.5, z), 10.4, 10.8, 12) for s in (-1, 1) for z in (-40, 36)] + [ell((s * 17, 6, z + 7), (10, 6, 12), seg=12) for s in (-1, 1) for z in (-40, 36)], "c_3A3355_soft")])
    part("fox__tail", [(tube([(0, 0, 0), (0, -14, -46), (0, 26, -92), (0, 82, -92)], [10, 24, 27, 14], n=20, seg=16), F), (tube([(0, 70, -94), (0, 92, -90), (0, 114, -80)], [19, 14, 3], n=10, seg=14), W)])
    sk = ((0, 0, 0), (39, 34, 33))
    part("fox__head", [(fuse([ell(*sk), ell((0, -5, 26), (16, 11, 26))] + [capsule((s * 23, 20, -2), (s * 31, 60, -4), 15, 4) for s in (-1, 1)], 2, 4, 1500), F),
        ([ell((s * 22, -14, 15), (18, 13, 17), (0, s * 20, 0)) for s in (-1, 1)] + [ell((0, -16, 34), (13.5, 9, 24))], W),
        ([capsule((s * 25, 30, 10), (s * 30, 50, 2), 7.5, 2.5) for s in (-1, 1)], "c_3A3355_soft"), (ell((0, -7, 57), (7.5, 6, 6), seg=14), INK)])
    part("fox__eyes", eyes([sk], 17, 7, 5.6) + [([stroke([((0, 0, 0), (41, 36, 37))], [(s * 8, 13), (s * 17, 16.5), (s * 27, 14)], 2.8) for s in (-1, 1)], B)])
    part("fox__eyes_wow", eyes([sk], 17, 8, 7.5))
    part("fox__eyes_sad", shut([sk], 17, 6, 7.5, r=2) + [([stroke([((0, 0, 0), (40, 35, 35))], [(s * 27, 14), (s * 11, 20)], 2.2) for s in (-1, 1)], B)])
    mo = [((0, -16, 34), (14.5, 10, 25))]
    part("fox__mouth", [(stroke(mo, [(-10, -15), (0, -21), (10, -15)], 1.8), INK)])
    part("fox__mouth_sad", [(stroke(mo, [(-8, -22), (0, -18), (8, -22)], 1.8), INK)])
    part("fox__mouth_wow", [(ell((0, -24, 44), (6, 6, 6), seg=12), MOUTH)])


def dragon():
    B = "c_FFE7A8"
    part("dragon__body", [(fuse([ell((0, 90, 0), (68, 82, 60)), capsule((0, 136, 4), (0, 160, 8), 42, 36)], 3, 5, 1200), "s_c"),
        (simplify(displace(_ell((0, 84, 21), (47, 66, 51), seg=40), lambda x, y, z: 1.3 * math.sin(y * .24)), 1600), B),
        ([tube([(s * 50, 124, 20), (s * 74, 106, 42), (s * 62, 90, 62)], [13, 11, 12], n=12) for s in (-1, 1)], "s_c"),
        ([capsule((0, y, z), (0, y + 12, z - 22), 12, 4, 12) for y, z in ((150, -38), (116, -56), (80, -58))], "c_FF9A3C")])
    part("dragon__tail", [(tube([(0, 0, 0), (-10, -22, -60), (-52, -18, -104), (-92, 30, -112)], [34, 24, 16, 9], n=22, seg=16), "s_c"),
        (turn(plate([(0, 50), (26, 8), (8, 0), (-8, 0), (-26, 8)], 14, 0, 5), roll=22, at=(-92, 26, -112)), "c_FF9A3C")])
    part("dragon__feet", [(fuse([ell((s * 36, 13, 24), (29, 15, 38)) for s in (-1, 1)], 2.6, 4, 600), "s_c"), ([ell((s * 36 + dx, 10, 58), (7, 7, 7), seg=10) for s in (-1, 1) for dx in (-16, 0, 16)], B)])
    w = [tube([(0, 0, 0), (36, 52, -6), (70, 92, -10)], [8, 7, 4], n=10)]
    w += [tube([(44, 56, -6), ((44 + x) / 2 + 4, (56 + y) / 2, (z - 6) / 2 - 2), (x, y, z)], [6, 5, 3], n=8) for x, y, z in ((108, 58, -22), (112, 8, -24))]
    web = plate([(0, -6), (4, 10), (36, 54), (70, 94), (88, 68), (108, 58), (100, 30), (112, 8), (80, 8), (62, -14), (36, 2)], 7, 0, 3)
    warp(web, lambda x, y, z: (x, y, z - 2 - .18 * x))
    part("dragon__wing", [(fuse(w + [web], 2.4, 3, 900), "c_A8E07A_gloss")])
    sk, sn = ((0, 0, 0), (57, 53, 50)), ((0, -18, 44), (40, 28, 36))
    h = [sk, sn]
    part("dragon__head", [(fuse(es_obj(h), 2.8, 5, 1300), "s_c"), ([ell((s * 13, -4, 74), (5, 4, 4), seg=10) for s in (-1, 1)], "s_cdk"), ([tube([(s * 24, 42, -8), (s * 34, 66, -14), (s * 34, 90, -10)], [12, 9, 3], n=12) for s in (-1, 1)], B),
        ([capsule((s * 50, y, -10), (s * 72, y + 6, -18), 11, 3.5, 12) for s in (-1, 1) for y in (6, -18)] + [capsule((0, 44, -24), (0, 58, -44), 11, 4, 12)], "c_FF9A3C")])
    wh = [((s * 20, 20, 36), (16, 17, 13)) for s in (-1, 1)]
    part("dragon__eyes", [(es_obj(wh, 18), WHITE)] + eyes(wh, 18, 20, 8))
    part("dragon__eyes_shut", shut([((0, 2, 0), (57, 53, 51))], 22, 18, 12, r=2.6))
    part("dragon__blush", [cheeks(h, 42, -12, 10)])
    part("dragon__mouth", [(stroke([sn], [(-26, -24), (0, -34), (26, -24)], 2.3), INK)])
    part("dragon__mouth_sad", [(stroke([sn], [(-20, -36), (0, -28), (20, -36)], 2.3), INK), ([stroke([((0, 3, 2), (58, 55, 54))], [(s * 34, 38), (s * 14, 46)], 3) for s in (-1, 1)], "s_cdk")])
    part("dragon__mouth_hic", [(ell((0, -32, 72), (9, 10, 7), seg=14), MOUTH)])
    part("dragon__mouth_laugh", [(warp(puff(outline("M-28 24 Q0 60 28 24Z"), 5), lambda x, y, z: (x, y, z - 1 + surf([sn], x, y, 50))), MOUTH)])
    part("dragon__mouth_puff", [([ell((s * 36, -20, 40), (29, 27, 27), seg=20) for s in (-1, 1)], "s_clt"), (capsule((-7, -33, 78), (7, -33, 78), 2.6, 2.6, 8), INK)])


def reindeer():
    part("reindeer__body", [(fuse([ell((0, 112, 0), (34, 36, 70)), capsule((0, 124, 44), (0, 176, 78), 24, 14)], 2.6, 5, 900), "s_fur_soft"), (ell((0, 102, 6), (25, 29, 48), seg=20), "c_E3C39A_soft"), (ell((0, 128, -68), 12, seg=14), "c_FFFFFF_soft"),
        (warp(torus((0, 112, 22), 37, 4.6, (0, 0, 0), 28, 8), lambda x, y, z: (x, y, z + (y - 112) * .3)), "c_D8433A"), (ell((0, 84, 36), 8, seg=12), GOLD)])
    part("reindeer__legs", [([capsule((s * 18, 92, z), (s * 18, 14, z), 10, 6.5, 10) for s in (-1, 1) for z in (-42, 40)], "s_fur_soft"), ([capsule((s * 18, 13, z), (s * 18, 9.5, z), 8.4, 9.4, 10) for s in (-1, 1) for z in (-42, 40)], "c_4A3430")])
    fl, hv = [], []
    for s, up in ((-1, 0), (1, 10)):
        for p in ([(s * 18, 92, -40), (s * 19, 60 + up, -66), (s * 19, 66 + up, -100)], [(s * 18, 94, 40), (s * 19, 66 + up, 72), (s * 19, 76 + up, 102)]):
            fl.append(tube(p, [10, 8, 6], n=10, seg=10)); hv.append(ell(p[-1], 8, seg=10))
    part("reindeer__legs_fly", [(fl, "s_fur_soft"), (hv, "c_4A3430")])
    sk, mz = ((0, 0, 0), (25, 22, 25)), ((0, -9, 26), (15, 12, 15))
    antler = (([(9, 17, -4), (20, 44, -8), (16, 74, -4)], [5, 4.4, 3]), ([(18, 42, -8), (34, 52, -2), (38, 68, 4)], [4, 3]), ([(14, 30, -6), (22, 34, 6), (22, 46, 14)], [3.6, 2.6]))
    part("reindeer__head", [(fuse([ell(*sk), capsule((0, -2, 4), (0, -8, 20), 19, 14)] + [tube([(s * 18, 8, -6), (s * 34, 10, -6), (s * 42, 4, -4)], [6, 7, 3], n=8, flat=.55) for s in (-1, 1)], 1.9, 4, 800), "s_fur_soft"),
        (ell(*mz), "c_E3C39A_soft"), (ell((0, -4, 40), (6.5, 6, 5.5), seg=12), "s_nose_gloss"), ([tube([(s * x, y, z) for x, y, z in p], r, n=10, seg=8) for s in (-1, 1) for p, r in antler], "c_7A4E30"),
        (stroke([mz], [(-7, -15), (0, -18), (7, -15)], 1.5), INK)] + eyes([sk, mz], 13, 5, 4.8))


def sleigh():
    X, G = "c_D8433A_gloss", "c_FFD25E_metal"
    side = outline("M-160 -40 L-170 -150 Q-172 -178 -140 -170 Q-110 -160 -96 -132 L86 -132 Q136 -132 150 -96 Q160 -56 120 -36Z")
    tub = cut(plate(side, 130, 0, 9, 3), box((-12, 120, 0), (190, 120, 104), 10))
    gold = []
    for s in (-1, 1):
        gold.append(tube([(-180, 2, s * 52), (-60, 2, s * 52), (90, 2, s * 52), (180, 10, s * 52), (206, 42, s * 52), (184, 62, s * 52)], 6, n=40, seg=10))
        gold += [capsule((x, 2, s * 52), (x, 42, s * 46), 5, 5, 8) for x in (-120, 60)]
        gold.append(tube([(-150, 60, s * 67), (-20, 47, s * 67), (130, 58, s * 67)], 4, n=20, seg=8))
        gold.append(tube([(-162, 168, s * 60), (-128, 164, s * 60), (-96, 133, s * 60), (86, 133, s * 60), (140, 110, s * 60)], 6, n=26, seg=8))
        gold.append(ell((-146, 148, s * 66), (10, 10, 5), seg=12))
    fwd = lambda o: warp(o, lambda x, y, z: (-z, y, x))
    part("sleigh__body", [(fwd(tub), X), ([fwd(o) for o in gold], G), (fwd(box((-12, 66, 0), (188, 14, 102), 5)), "c_8A5A3B_soft")])
    part("sleigh__sack", [(fuse([ell((0, 40, 0), (46, 46, 40)), ell((-20, 70, 8), (28, 26, 26)), ell((20, 74, -4), (28, 26, 26)), ell((0, 88, 0), (24, 18, 22))], 2.6, 4, 900), "c_B07A4C_soft"),
        (box((-18, 98, 10), (26, 24, 24), 3, rot=(0, 20, 12)), "c_3E9E5E"), (box((18, 100, -2), (22, 22, 22), 3, rot=(0, -14, -14)), "c_4EA8F5"), (ell((2, 108, 8), 11, seg=14), "c_FFC93C_gloss")])


def star_friend():
    pts = []
    for i in range(5):  # a star with round tips
        a = math.pi / 2 - i * math.tau / 5
        pts += [(r * math.cos(b), r * math.sin(b)) for r, b in ((95, a + .16), (100, a), (95, a - .16), (54, a - math.tau / 10))]
    f = [((0, 0, 0), (62, 62, 35))]
    part("starFriend__body", [(fuse([puff(pts, 34, 0, 34, 8)], 3, 8, 1500), "c_FFD84E_gloss"), cheeks(f, 40, -8, 8)])
    part("starFriend__eyes", eyes(f, 21, 9, 9.5))
    part("starFriend__eyes_sleep", shut(f, 21, 8, 12, r=2.6))
    part("starFriend__mouth", [(stroke(f, [(-17, -11), (0, -22), (17, -11)], 2.8), INK)])
    part("starFriend__mouth_wow", [(ell((0, -18, surf(f, 0, -18)), (7, 8, 4), seg=14), MOUTH)])
    part("starFriend__mouth_sad", [(stroke(f, [(-15, -24), (0, -15), (15, -24)], 2.8), INK), (ell((-32, -12, surf(f, -32, -12) + 1), (5, 7.5, 4), seg=12), "c_7FC8F8_gloss")])


def nest():
    R, tw = random.Random(4), []
    for k in range(26):
        a, lv = R.random() * math.tau, R.random()
        rr, y = 74 + lv * 32, 2 + lv * 32
        tw.append(tube([(rr * math.cos(a + t), y + R.uniform(-6, 7), .62 * rr * math.sin(a + t)) for t in (-.42, 0, .42)], R.uniform(4.4, 7), n=6, seg=6))
    bowl = lathe([(0, -2), (58, -2), (88, 8), (106, 30), (102, 37), (90, 32), (70, 16), (0, 12)], sz=.62)
    part("nest__body", [([bowl] + tw[:13], "c_C9A270_soft"), (tw[13:], "c_A98552_soft")])
    part("nest__egg", [(lathe(spline([(0, -38), (18, -33), (29, -14), (30, 0), (23, 20), (11, 34), (0, 38)], 15), (0, 46, 0), 24), "c_F4F1E4_gloss")])
    def shell(x, rot):
        cup = lathe([(0, 0), (16, 3), (25, 14), (28, 30), (25, 30), (22, 15), (14, 7), (0, 4)], seg=28)
        warp(cup, lambda a, b, c: (a, b + (4.5 * math.sin(7 * math.atan2(c, a)) if b > 25 else 0), c))
        return turn(warp(cup, lambda a, b, c: (a * 1.15, b * 1.25, c * 1.15)), roll=rot, at=(x, 22, 6))
    part("nest__shells", [([shell(-54, 24), shell(58, -20)], "c_F4F1E4_gloss")])


ALL = dict(bear=bear, dog=dog, cat=cat, mouse=mouse, owl=owl, frog=frog, gingerbread=gingerbread, troll=troll, hen=hen, chick=chick, duck=duck, cow=cow,
           sheep=sheep, horse=horse, swan=swan, flyer=flyer, bird=bird, bee=bee, turkey=turkey, goat=goat, tortoise=tortoise, hare=hare, hedgehog=hedgehog,
           lion=lion, fox=fox, dragon=dragon, reindeer=reindeer, sleigh=sleigh, starFriend=star_friend, nest=nest)
reset()
for name, fn in ALL.items():
    if not ONLY or name in ONLY:
        n0 = {o.name for o in bpy.data.objects}
        fn()
        t = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.name not in n0 and o.get("keep"))
        print("  %-12s %6d triangles" % (name, t))
export("world")
