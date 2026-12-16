"""The HERO KIT: every studio option as a Blender model (see CONTRACT.md). Head parts are authored round the head's
centre, on the ROUND face (half width 74, height 76); lh-3d-hero.js fits them to the other faces. Face features
(eyes, brows, noses, mouths, marks, moustache) are FLAT: x, y as in the drawing, z = height above the skin; the engine
bends them onto the face. Clothes are round the hips (0,0,0 = hip line of the age-6 body, shoulders at y = 82).
The shapes are in three files: this one (heads and faces), hero_hair.py (hair and hats), hero_wear.py (clothes).

    bash tools/blender/build.sh hero
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kitlib import *  # noqa: E402,F403
import kitlib  # noqa: E402

reset()
DARK, LINE, WHITE = "c_2B2135_gloss", "c_5A2A36", "c_FFFFFF_gloss"
GOLD, CREAM = "c_FFC93C_gloss", "c_F7F3EA"
HAIR = "s_hair"


def count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def cut(ob, cutter, op="DIFFERENCE"):
    """kitlib.cut with the MANIFOLD solver: the EXACT one sometimes loses the whole shape on remeshed hair."""
    was = count(ob)
    apply(ob, "BOOLEAN", operation=op, object=cutter, solver="MANIFOLD")
    bpy.data.objects.remove(cutter)
    if count(ob) < was * .15:
        print("WEAK CUT", was, "->", count(ob))
    return ob


LIMIT = {"hair": 2150, "hat": 2000, "outfit": 2000, "dino": 1200, "glasses": 900, "torso": 900, "pelvis": 400, "eyes": 1000, "boot": 1000, "shoe": 1000, "mark": 500,
         "nose": 420, "facial": 1400, "ghost": 900, "mouth": 620, "brows": 320, "ear": 420, "hand": 620}


def part(name, pieces):
    """kitlib.part + a triangle limit per kind + real edges where a shape turns sharply (soft everywhere else)."""
    pieces = [(join(o) if isinstance(o, (list, tuple)) else o, m) for o, m in pieces]
    lim, n = LIMIT[name.split("__")[0]], sum(count(o) for o, m in pieces)
    if n > lim:
        for o, m in pieces:
            if count(o) > 420:   # little details keep their shape
                simplify(o, max(420, int(count(o) * lim / n)))
    ob = kitlib.part(name, pieces)
    if ob.data.validate():
        print("REPAIRED", name)
    ob.data.set_sharp_from_angle(angle=math.radians(58))
    return ob


def circle(r, c=(0, 0), n=28, ry=None):
    ry = r if ry is None else ry
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def line(d, r, z=None, n=14, seg=8, k=8):
    """A stroke of the drawing as a rounded worm lying on the surface."""
    out = []
    for pts, closed in svg_path(d, k):
        if closed:
            pts = pts + [pts[0]]
        rr = max(r) if hasattr(r, "__len__") else r
        zz = rr * .55 if z is None else z
        out.append(tube([(x, -y, zz) for x, y in pts], r, n=n, seg=seg))
    return join(out)


def clip(poly, window):
    """Sutherland-Hodgman: poly cut to a convex window (both lists of points)."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(window, window[1:] + window[:1]))
    w = window if area > 0 else window[::-1]
    out = poly
    for a, b in zip(w, w[1:] + w[:1]):
        def side(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        src, out = out, []
        for p, q in zip(src, src[1:] + src[:1]):
            sp, sq = side(p), side(q)
            if sp >= 0:
                out.append(p)
            if sp * sq < 0:
                t = sp / (sp - sq)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        if not out:
            return []
    res = [out[0]]
    for p in out[1:]:
        if math.dist(p, res[-1]) > .2:
            res.append(p)
    return res


# ============================================================ heads: the 16 faces are made by the engine itself (headGeo in
# lh-3d-hero.js, from the 2D outlines), so features always sit exactly on the skin. Here: ears, question mark.
ear = cut(ell((8, 0, -2), (13, 17, 9), (0, 28, 0)), ell((13, 0, 9), (8, 11, 6), (0, 28, 0)))
part("ear", [(fuse([ear], 1.1, 3, 700), "s_skin_skin"), (ell((10, 0, 1.2), (7, 10, 4), (0, 28, 0), 14), "s_skinmid_skin")])
part("ghost__q", [([tube([(-17, 22, 5), (-13, 38, 5), (3, 44, 5), (19, 35, 5), (17, 18, 5), (3, 8, 5), (1, -6, 5)], 8.5, 30), ell((1, -26, 5), 10)], GOLD)])

# ============================================================ eyes (the one on the right of the picture)
K = 1.12   # the drawing's ink line adds to its size; the models have none


def sc(pts, k=K):
    return [(x * k, y * k) for x, y in pts]


def lid(pts, r=1.7, top=.12):
    """The dark lash line along the top edge of an eye shape."""
    ys = [p[1] for p in pts]
    cut_y = min(ys) + (max(ys) - min(ys)) * (.5 + top)
    up = sorted([p for p in pts if p[1] >= cut_y], key=lambda p: p[0])
    return tube([(x, y, 1.5) for x, y in up], [r * .55, r, r * 1.1, r, r * .55], 18, 8)


def eye(name, shape, iris, pupil, shines, h=4.4, extra=(), rlid=1.7):
    """shape: outline points; iris (x, y, rx, ry); pupil the same; shines [(x, y, r)]."""
    shape = sc(shape)
    cx, cy = sum(p[0] for p in shape) / len(shape), sum(p[1] for p in shape) / len(shape)
    R = max(math.dist(p, (cx, cy)) for p in shape)
    window = [(cx + (x - cx) * .95, cy + (y - cy) * .93) for x, y in shape]
    ix, iy, irx, iry = (v * K for v in iris)
    ip = clip(circle(irx, (ix, iy), 30, iry), window)
    px, py, prx, pry = (v * K for v in pupil)
    pp = clip(circle(prx, (px, py), 20, pry), window)
    zi = h * math.sqrt(max(0, 1 - (math.dist((ix + irx * .8, iy), (cx, cy)) / R) ** 2)) * .8
    pieces = [(puff(shape, h, 0, 0, 6), WHITE), (puff(ip, 2.6, zi, 0, 5), "s_eye_gloss"), (puff(pp, 1.2, zi + 2.0, 0, 4), DARK)]
    pieces.append(([ell((x * K, y * K, zi + 3.2), (r * K, r * K, 1.1), seg=14) for x, y, r in shines], "c_FFFFFF_glow"))
    pieces.append((lid(shape, rlid), DARK))
    part("eyes__" + name, pieces + list(extra))


RND = dict(shape=circle(13, (0, 0), 32, 14), iris=(0, -1, 9.4, 9.8), pupil=(0, -1, 5, 5.2), shines=[(3.2, 3.2, 2.9), (-3, -4.5, 1.4)])
eye("round", **RND)
eye("lashes", **RND, extra=[([tube([(a * K, b * K, 2), ((a + c) * .55 * K, (b + d) * .53 * K, 3.5), (c * K, d * K, 3.5)], [1.8, 1.5, .7], 8, 6)
                              for a, b, c, d in ((9, 10, 15, 17), (12.5, 5, 19.5, 8), (4, 13, 6, 20))], DARK)])
eye("sparkle", circle(15, (0, 0), 32, 17), (0, -2, 11.5, 12), (0, -2, 6.2, 6.4), [(4, 4.2, 3.9), (-4.2, -7, 2.1)])
eye("big", circle(17, (0, 1), 34, 19), (0, -2, 12.8, 13.4), (0, -2, 6.8, 7), [(5, 4.4, 4.4), (-5, -8, 2.3)], 5)
eye("bright", circle(11, (0, 0), 30, 16), (0, -2, 8.2, 11.6), (0, -2, 4.2, 6.2), [(2.6, 3.2, 2.6), (-2.4, -7, 1.3)])
eye("almond", outline("M-15 2 Q0 -14 15 2 Q0 13 -15 2Z"), (0, -.8, 6.9, 6.9), (0, -.8, 3.7, 3.7), [(2.4, 1.8, 2.1)], 3.8, rlid=2)
eye("sleepy", outline("M-14 1 Q0 -7 14 1 Q0 14 -14 1Z"), (0, -4, 8, 8), (0, -4, 4, 4), [(3, -2, 2)], 3.8, rlid=2.8)
eye("monolid", outline("M-15 2 Q0 -8 15 2 Q0 11 -15 2Z"), (0, -3, 6.6, 6.6), (0, -3, 3.6, 3.6), [(2, -1.4, 1.8)], 3.6, rlid=2.5)
eye("cat", outline("M-15 3 Q-2 -11 16 -7 Q5 12 -15 3Z"), (1, -1, 7.2, 7.2), (1, -1, 2.3, 5.6), [(3, 2, 1.8)], 3.8, rlid=2.1)
eye("droopy", outline("M-15 -3 Q0 -12 15 3 Q-1 12 -15 -3Z"), (-1, -1, 7.2, 7.2), (-1, -1, 3.7, 3.7), [(1.2, 2, 2)], 3.8, rlid=2)
eye("side", circle(13, (0, 0), 32, 14), (5.6, -1, 9, 9.4), (6.6, -1, 4.7, 4.9), [(8.4, 3, 2.4)])
eye("starry", circle(14, (0, 0), 32, 15), (0, -1, 10.4, 10.8), (0, -1, 1.5, 1.5), [(4.4, 6.4, 1.7)],
    extra=[(plate([(x, y - 1) for x, y in star_pts(8.6, .5)], 3, 7.6, 1.2), "c_FFE27A_glow")])
HEARTI = "M0 7 C-8 1 -8 -5 -4 -5 C-1.5 -5 0 -3 0 -2 C0 -3 1.5 -5 4 -5 C8 -5 8 1 0 7Z"
eye("hearts", circle(14, (0, 0), 32, 15), (0, -1, 10.4, 10.8), (0, -1, 1.5, 1.5), [(4.2, 5.4, 1.7)],
    extra=[(plate(sc(outline(HEARTI), 1.25), 3, 7.6, 1.2), "c_FF4F7E_gloss")])
part("eyes__dot", [(ell((0, 0, 1.5), (9.2, 9.8, 5.5)), "s_eyedk_gloss"), (ell((2.8, 3.2, 6.4), (2.8, 2.8, 1.1), seg=12), "c_FFFFFF_glow")])
part("eyes__tiny", [(ell((0, -1, 1), (6.2, 6.6, 4.2)), "s_eyedk_gloss"), (ell((1.9, 1.2, 4.7), (1.9, 1.9, .9), seg=12), "c_FFFFFF_glow")])
part("eyes__closed", [(line("M-12 4 Q0 -10 12 4", [1.7, 2.7, 1.7]), DARK)])
part("eyes__sleep", [(line("M-12 0 Q0 10 12 0", [1.7, 2.7, 1.7]), DARK)])

# ============================================================ brows (drawn for the left one)
BROWS = {"soft": ("M-12 2 Q0 -6 12 2", 4.5), "bold": ("M-12 2 Q0 -6 12 2", 7), "thin": ("M-12 2 Q0 -6 12 2", 3), "thick": ("M-12 2 Q0 -6 12 2", 9),
         "arched": ("M-13 4 Q-2 -10 13 0", 4.5), "straight": ("M-12 0 L12 0", 5), "round": ("M-13 5 Q0 -12 13 5", 5),
         "angled": ("M12 2 L-3 -6 L-13 0", 5), "bushy": ("M-15 3 Q0 -9 15 2", 11), "short": ("M-6 1 Q0 -3 6 1", 6.5),
         "wavy": ("M-13 2 Q-6 -6 0 0 Q6 5 13 -3", 4.5), "flick": ("M12 3 Q-2 -6 -10 -2 L-15 -8", 5), "brave": ("M-12 -5 Q0 -3 12 3", 6),
         "worried": ("M-12 2 Q2 0 12 -7", 4.8)}
for n, (d, w) in BROWS.items():
    r = w * .52
    o = line(d, [r * .6, r, r * 1.05, r, r * .6], r * .5, 16)
    if n == "bushy":
        o = join([o] + [ell((x, 3.5 - abs(x) * .22 + (i % 2) * 2, 3), (3.4, 4.6, 3.4), (0, 0, 24 - i * 8), 10) for i, x in enumerate((-12, -7, -2, 3, 8, 12))])
    part("brows__" + n, [(o, "s_brow")])
part("brows__dots", [(ell((2, 0, 1), (6, 4.6, 3.4), seg=16), "s_brow")])
part("brows__tapered", [(tube([(13, 0, 1.5), (6, 4.4, 1.8), (-2, 6, 1.6), (-13, 1, 1)], [3.6, 3, 2, .8], 16, 8), "s_brow")])

# ============================================================ mouths
RED, TONGUE = "c_7A2638", "c_FF7F8E_gloss"


def opened(name, d, tongue=None, teeth=(), extra=()):
    pts = outline(d, 9)
    p = [(puff(pts, 1.0, 0, 0, 3), RED), (tube([(x, y, .9) for x, y in pts + [pts[0]]], 1.9, len(pts) + 1, 7, smooth=False), LINE)]
    if tongue:
        x, y, rx, ry = tongue
        p.append((puff(clip(circle(rx, (x, -y), 22, ry), [(a * .93, y0) for a, y0 in pts]), 2.6, .6, 0, 4), TONGUE))
    if teeth:
        p.append(([plate(clip(outline(t), [(a * .97, b) for a, b in pts]), 2.8, 1.5, 1.0) for t in teeth], WHITE))
    part("mouth__" + name, p + list(extra))


def curve(name, d, r=2.5, extra=()):
    part("mouth__" + name, [(line(d, [r * .7, r, r * 1.05, r, r * .7], n=18), LINE)] + list(extra))


U = "M-19 34 Q0 62 19 34 Z"
TOP = "M-12.5 34.5 L12.5 34.5 L11 42 L-11 42Z"
curve("smile", "M-17 36 Q0 52 17 36")
opened("grin", U, (0, 47, 9, 5))
opened("toothy", U, (0, 48.5, 8, 4), [TOP])
opened("giggle", "M-24 32 Q0 72 24 32 Z", (0, 52, 12, 7))
opened("ooh", "M-8 44 A8 10 0 1 0 8 44 A8 10 0 1 0 -8 44Z")
curve("tongue", "M-17 36 Q0 52 17 36", extra=[(puff(outline("M-8 41 Q-9 59 0 59 Q9 59 8 41Z"), 4, .4, 0, 5), TONGUE)])
opened("gap", U, (0, 48.5, 8, 4), ["M-12.5 34.5 L-3 34.5 L-3 42 L-11 42Z", "M3 34.5 L12.5 34.5 L11 42 L3 42Z"])
curve("bunny", "M-17 36 Q0 50 17 36", extra=[([box((-3.8, -47, 1.8), (6.6, 9.6, 3.4), 1.5), box((3.8, -47, 1.8), (6.6, 9.6, 3.4), 1.5)], WHITE)])
curve("smirk", "M-14 42 Q4 48 18 33")
curve("tiny", "M-7 40 Q0 45 7 40", 2.2)
curve("cat", "M-14 37 Q-7 46 0 39 Q7 46 14 37")
opened("braces", U, (0, 49, 8, 4), [TOP], [(tube([(-11, -38.4, 3.2), (11, -38.4, 3.2)], .7, 4, 6), "c_9AA3B5_metal"),
                                           ([box((x, -38.4, 3.4), (3.2, 3.2, 1.6), .5, 1) for x in (-8, -2.7, 2.7, 8)], "c_C5CBD8_metal")])
opened("beam", "M-22 32 L22 32 Q21 64 0 64 Q-21 64 -22 32Z", (0, 55, 11, 6), ["M-20 32.5 L20 32.5 L18 40 L-18 40Z"])
part("mouth__pout", [(ell((0, -41, 1.5), (6.8, 3.4, 4)), "c_E06A80_gloss"), (ell((0, -45.4, 1.5), (5.8, 3.4, 4.4)), "c_E06A80_gloss")])
part("mouth__lips", [(puff(outline("M-16 38 Q-8 33 0 36.5 Q8 33 16 38 Q0 52 -16 38Z"), 4.2, 0, 0, 5), "c_E46F86_gloss"), (line("M-14 38.5 Q0 42 14 38.5", 1, 4), "c_A8435A")])
curve("silly", "M-18 40 Q-12 33 -6 40 Q0 47 6 40 Q12 33 18 40")
opened("cheesy", "M-20 35 Q0 58 20 35 Z", None, ["M-19 35.6 L-7.6 35.6 L-7.6 46 L-13 43Z", "M-6.8 35.6 L6.8 35.6 L6.8 46 L-6.8 46Z", "M7.6 35.6 L19 35.6 L13 43 L7.6 46Z"])
curve("sleep", "M-9 40 Q0 46 9 40", 2.2)
curve("oops", "M-14 44 Q-7 38 0 44 Q7 50 14 44")
curve("sad", "M-14 48 Q0 36 14 48")

# ============================================================ noses
SK, SM, SD = "s_skin_skin", "s_skinmid_skin", "s_skindk"
part("nose__button", [(ell((0, -21, 1), (8, 6.6, 8)), SM)])
part("nose__dot", [(ell((0, -22, 0), (4.4, 4.2, 4)), SM)])
part("nose__wide", [(fuse([ell((0, -21, 1), (9, 6.4, 8)), ell((-8, -22.5, 0), (6, 5, 5)), ell((8, -22.5, 0), (6, 5, 5))], .9, 4, 700), SM)])
part("nose__snub", [(ell((0, -19.5, 2), (8, 6.6, 8), (-14, 0, 0)), SM), ([ell((s * 3.4, -23.6, 6.2), (1.7, 1.4, 1.4), seg=10) for s in (-1, 1)], SD)])
part("nose__pug", [(ell((0, -22, 1), (11.5, 7.6, 7.5)), SM), ([ell((s * 4.4, -24, 7), (2, 2.2, 1.6), seg=10) for s in (-1, 1)], SD)])
part("nose__nostrils", [(ell((0, -21, -1), (8, 5, 4)), SK), ([ell((s * 4.4, -23, 2), (2.3, 2.1, 1.5), seg=12) for s in (-1, 1)], SD)])
part("nose__curve", [(fuse([tube([(0, -8, 0), (4, -15, 5), (1, -23, 6)], [2.4, 4.6, 5.4], 12), ell((1, -22, 4), 5.4)], .8, 4, 600), SM)])
part("nose__line", [(line("M-6 25 Q0 29 6 25", [1.2, 2, 1.2]), SD)])
part("nose__pointy", [(fuse([tube([(0, -6, 0), (-1, -15, 6), (-2, -22, 13)], [2.6, 5, 4], 12), ell((0, -22, 2), (7, 5, 5))], .8, 4, 600), SM)])
part("nose__long", [(fuse([tube([(0, 0, 0), (0, -12, 5), (0, -23, 9)], [3, 4.6, 6.6], 14), ell((-5, -25, 2), 4), ell((5, -25, 2), 4)], .9, 4, 700), SM)])
part("nose__triangle", [(puff(outline("M0 12 L9.5 26 Q0 29.5 -9.5 26Z"), 7, 0, 0, 5), SM)])
part("nose__heart", [(puff(outline("M0 28 C-11 21 -10 12 -5 12 C-2 12 0 14.5 0 16 C0 14.5 2 12 5 12 C10 12 11 21 0 28Z"), 6, 0, 0, 5), "s_skinhk")])
part("nose__kitty", [(puff(outline("M-7.5 18 Q0 15.5 7.5 18 L0 26.5Z"), 5, 0, 0, 5), "c_FF9FB2_gloss")])
part("nose__cherry", [(ell((0, -20, 5), 10), "c_FF5566_gloss")])

# ============================================================ face paint, marks, moustache
HEART = "M0 9 C-11 2 -12 -7 -6 -8 C-3 -8.5 -1 -6 0 -4 C1 -6 3 -8.5 6 -8 C12 -7 11 2 0 9Z"


def spark(x, y, r):
    return puff([(x + (r if i % 2 == 0 else r * .3) * math.sin(i * math.pi / 4), y + (r if i % 2 == 0 else r * .3) * math.cos(i * math.pi / 4)) for i in range(8)], 1.8, 0, 0, 3)


# 0, 0 = the middle of the cheek on the right of the picture (ex + 20, ey + 26); pairs are mirrored by the engine
part("mark__dimples", [(line("M-4 8 q-1 5 -5 6", 1.4), SD)])
part("mark__mole", [(ell((2, -14, 0), (3.4, 3.4, 2.2), seg=12), "s_skindk")])
part("mark__birthmark", [(puff(outline("M-9 -4 c6 -6 14 -3 13 3 c-1 7 -10 9 -15 5 c-3 -3 -2 -6 2 -8Z"), 1.1, 0, 0, 3), "s_skinhk")])
part("mark__plaster", [(box((0, 2, 1.2), (34, 14, 3.2), 1.5, 2, (0, 0, 28)), "c_F3CFA2"), (box((0, 2, 2), (11, 10.5, 3.6), 1.4, 2, (0, 0, 28)), "c_E3AE7C")])
part("mark__stars", [(puff([(x + 2, y + 2) for x, y in star_pts(12, .48)], 2.6, 0, 0, 4), GOLD), (puff([(x - 12, y - 10) for x, y in star_pts(7, .48)], 2, 0, 0, 4), "c_4EA8F5_gloss")])
part("mark__heart", [(puff(outline(HEART), 2.8, 0, 0, 5), "c_FF5C8A_gloss")])
part("mark__flower", [([ell((6.4 * math.cos(math.radians(q)), 6.4 * math.sin(math.radians(q)), .6), (5, 5, 2), seg=14) for q in range(0, 360, 72)], "c_FF8FB8_gloss"), (ell((0, 0, 1.6), (4, 4, 2.2), seg=12), GOLD)])
part("mark__moon", [(plate(outline("M4 -10 A10 10 0 1 0 4 10 A7.5 7.5 0 1 1 4 -10Z", 8), 3, .8, 1.2), "c_FFE27A_gloss")])
part("mark__rainbow", [(line("M%s 6 A%s %s 0 0 1 %s 6" % (-r, r, r, r), 1.9, 1), "c_" + c) for c, r in (("EF5A36", 12.5), ("FFC93C", 8.6), ("4EA8F5", 4.8))])
part("mark__glitter", [([spark(4, 30, 8), spark(-2, 7, 4.2)], "c_FFC93C_glow"), (spark(11, 14, 5.2), "c_B48CF0_glow")])
part("mark__whiskers", [([line(d, [1.6, 1.4, .6], 1.6) for d in ("M-14 2 q12 -5 24 -5", "M-14 8 q13 -1 26 1", "M-14 14 q12 2 23 7")], "c_3A3160")])
part("mark__tiger", [([line(d, [.8, 2.6, 2], 1) for d in ("M-6 -3 l16 -5", "M-6 6 l18 -2", "M-5 13 l15 3")], "c_FF8A2A")])
part("facial__moustache", [(fuse([tube([(s, -31, 4), (s * -12, -29, 6), (s * -25, -31, 5), (s * -38, -37, 2)], [5, 7.5, 6, 2.2], 20) for s in (1, -1)], 1.1, 3, 1400), HAIR)])


# ============================================================ glasses: one lens (right of the picture), centre 0,0,0
def frame(pts, r, m, glass=None, name=None, both=()):
    ringo = tube([(x, y, 0) for x, y in pts + [pts[0]]], r, len(pts) + 1, 10, smooth=False)
    part("glasses__" + name, [(ringo, m)] + ([(plate([(x * .97, y * .97) for x, y in pts], 1.2, 0, .5, 1), glass)] if glass else []) + list(both))


def rrect(w, h, r, n=5):
    return [(sx * (w - r) + r * math.cos(a), sy * (h - r) + r * math.sin(a)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270))
            for a in (math.radians(a0 + 90 * i / n) for i in range(n + 1))]


FR = "c_3A3160_gloss"
frame(circle(20, n=36), 2.5, FR, name="round")
frame(rrect(21.5, 16.5, 9), 2.5, FR, name="square")
frame(circle(21.5, n=36, ry=15.5), 2.5, FR, name="oval")
frame(circle(25.5, n=40), 3.6, FR, name="big")
frame(circle(13, (0, -2), 30), 2, FR, name="tiny")
frame(circle(20.5, n=36), 3.8, "s_cloth_gloss", name="bright")
frame(outline("M-19 -6 Q-4 -14 27 -17 Q24 14 2 14 Q-19 14 -19 -6Z", 9), 2.8, FR, name="cateye")
frame(outline("M-20 -10 Q-20 15 0 15 Q20 15 20 -10Z", 10), 1.5, "c_C5CBD8_metal", name="browline", both=[(capsule((-22, 11, .5), (22, 11, .5), 4.4), FR)])
frame(outline("M-21 -12 L21 -12 Q23 6 11 14 Q0 18 -11 14 Q-23 6 -21 -12Z", 8), 1.9, "c_F0B93C_metal", "c_78B4F0_glass", "aviator")
frame(star_pts(27, .6), 2.8, "c_EF5A36_gloss", "c_FFC93C_glass", "star")
frame(sc(outline("M0 14 C-22 2 -24 -14 -12 -15 C-5 -16 -1 -11 0 -8 C1 -11 5 -16 12 -15 C24 -14 22 2 0 14Z"), 1.18), 2.6, "c_E8457A_gloss", "c_FF8FB8_glass", "heart")
frame(rrect(22.5, 15, 12), 2.8, FR, None, "sun", [(puff([(x * .96, y * .96) for x, y in rrect(22.5, 15, 12)], 3, -1, 1, 5), "c_2B2350_gloss")])
frame(circle(21.5, n=36, ry=16.5), 4, "s_cloth_gloss", "c_78C8F5_glass", "swim")
frame(rrect(20.5, 14, 4), 3.2, "c_F7F3EA_gloss", "c_4EA8F5_glass", "threed")
frame(rrect(20.5, 14, 4), 3.2, "c_F7F3EA_gloss", "c_EF5A36_glass", "threedred")
vis = outline("M-54 -18 Q0 -24 54 -18 Q57 10 30 12 Q0 6 -30 12 Q-57 10 -54 -18Z", 12)
part("glasses__visor", [(fuse([plate(vis, 4, 0, 1.6, 2)], 1.4, 2, 1800), "c_4EA8F5_gloss"), (tube([(x, y, 1) for x, y in vis + [vis[0]]], 2.2, len(vis) + 1, 8, smooth=False), FR)])

HERE_ = pathlib.Path(__file__).resolve().parent
for more in ("hero_hair.py", "hero_wear.py"):
    exec(compile((HERE_ / more).read_text(encoding="utf-8"), str(HERE_ / more), "exec"))
export("hero")
