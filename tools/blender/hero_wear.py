# Clothes, hands and shoes of the hero kit. Run by hero.py (shares its helpers), not on its own.
# ruff: noqa
# 0,0,0 = the hip line of the age-6 body; shoulders y 82. The engine scales them to the other ages.
DZ = .7
PROF = [(4, -9), (30, -8.5), (40, -5), (44.5, 1), (45, 10), (44, 26), (42.5, 44), (42, 60), (39.5, 70), (34, 78), (24, 83), (8, 86), (1, 86)]


def R_at(y):
    for (r0, y0), (r1, y1) in zip(PROF[2:], PROF[3:]):
        if y0 <= y <= y1 and y1 > y0:
            return r0 + (r1 - r0) * (y - y0) / (y1 - y0)
    return PROF[2][0] if y < 0 else 1


def tz(x, y):
    r = R_at(y)
    return DZ * math.sqrt(max(0, r * r - x * x))


def on(ob, lift=0, back=False):
    """Lay a flat piece (z = height) on the belly (or the back)."""
    s = -1 if back else 1
    warp(ob, lambda x, y, z: (x, y, s * (tz(x, y) + z + lift)))
    if back:
        ob.data.flip_normals()
    return ob


def band(y0, y1, grow=1.2, n=4):
    ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
    return lathe([(R_at(ys[0]) - 4, y0)] + [(R_at(y) + grow, y) for y in ys] + [(R_at(ys[-1]) - 4, y1)], seg=44, sz=DZ)


def wear(name, pieces):
    part("outfit__" + name, pieces)


def skirt(y0, y1, r0, r1, folds=9, amp=3.0, thick=4, sz=.78, n=8):
    """A flared skirt from y0 (top) down to y1, with folds that open toward the hem. Open below."""
    seg, verts, faces, prof = 96, [], [], []
    for i in range(n + 1):
        t = i / n
        prof.append((r0 + (r1 - r0) * t ** .85, y0 + (y1 - y0) * t, t))
    prof += [(r - thick, y + (2 if t == 1 else 0), t) for r, y, t in reversed(prof)]
    for r, y, t in prof:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            q = r + amp * t * math.cos(a * folds * 2)
            verts.append((q * math.sin(a), y, q * math.cos(a) * (DZ + (sz - DZ) * t)))
    m = len(prof)
    for i in range(m):
        j = (i + 1) % m
        faces += [(i * seg + k, i * seg + (k + 1) % seg, j * seg + (k + 1) % seg, j * seg + k) for k in range(seg)]
    return from_pydata(verts, faces)


def torso():
    return lathe([(max(1, r), y) for r, y in spline(PROF, 30)], seg=44, sz=DZ)


part("torso", [(torso(), "s_top_soft")])
part("pelvis", [(ell((0, -2, 0), (39, 13, 27)), "s_leg_soft")])
collar = lambda R=27, r=4.5, y=80: ring(y, R, r, (0, 0), DZ + .1, 1.0, 40)
for n in ("tee", "shorts"):
    wear(n, [(join([collar(), band(-3, 2, 1.4)]), OD)])
wear("stripes", [(join([band(y, y + 9, 1.0) for y in (9, 29, 49, 66)]), "c_FFFFFF_soft"), (collar(), OD)])
wear("overalls", [(join([band(-8, 22, 1.8), on(fuse([plate([(-28, 18), (28, 18), (25, 49), (-25, 49)], 5, .6, 2)], 1.6, 2, 1200)), on(box((0, 27, 1), (28, 18, 6), 2.4))] +
                        [on(tube([(s * 23, 46, 1.5), (s * 28, 62, 1.5), (s * 30, 74, 0)], 4.6, 12, 8, .8)) for s in (-1, 1)] + [on(tube([(s * 30, 74, 0), (s * 22, 50, 1), (s * 12, 20, 1)], 4.4, 14, 8, .8), 0, True) for s in (-1, 1)]), OC),
                  ([on(ell((s * 24, 45, 4), (5, 5, 3), seg=14)) for s in (-1, 1)], "c_FFC93C_metal")])
zig = [((R_at(51) + 1.5) * math.sin(2 * math.pi * i / 32), 51 + (6 if i % 2 else -5), (R_at(51) + 1.5) * DZ * math.cos(2 * math.pi * i / 32)) for i in range(33)]
wear("jumper", [(tube(zig, 3, 33, 7, smooth=False), "s_second_soft"), (join([band(-7, 5, 2.4), ring(81, 25, 7, (0, 0), DZ + .12, 1.2)]), OD)])
wear("cardigan", [(on(fuse([plate([(-13, -6), (13, -6), (15, 62), (9, 80), (-9, 80), (-15, 62)], 4, -.6, 1.5)], 1.6, 2, 1000)), "c_F7F3EA_soft"),
                  (join([on(tube([(s * 9, 82, 1), (s * 15, 62, 2), (s * 14, 30, 2), (s * 13, -5, 2)], 4, 20, 8)) for s in (-1, 1)] + [band(-7, 1, 2)]), OD), ([on(ell((-19, y, 2), (4.4, 4.4, 3), seg=12)) for y in (56, 34, 12)], GOLD)])


def hoodp():
    return fuse([ring(80, 33, 9, (0, -4), .86), ell((0, 66, -33), (36, 25, 15), (16, 0, 0)), ell((0, 78, -30), (38, 13, 14))], 2.2, 5, 2200)


wear("hoodie", [(hoodp(), OD), (join([on(fuse([plate([(-30, 8), (30, 8), (24, 36), (-24, 36)], 5, 1, 2.2)], 1.6, 2, 1200)), band(-8, 3, 2.2)]), OD),
                (join([on(tube([(s * 9, 78, 3), (s * 11, 60, 3), (s * 13, 44, 3)], 2.2, 10, 7)) for s in (-1, 1)] + [on(ell((s * 13, 42, 3.4), (3.2, 4, 3), seg=10)) for s in (-1, 1)]), "c_F7F3EA")])
zip_ = lambda r=1.6: on(tube([(0, 80, .5), (0, 40, 1), (0, -4, 1)], r, 16, 6))
sides = lambda r: [on(tube([(s * 35, 70, 0), (s * 37, 34, 0), (s * 38, -4, 0)], r, 16, 6, .7)) for s in (-1, 1)]
wear("tracksuit", [(join([zip_(), ring(82, 25, 7, (0, 0), DZ + .12, 1.3), band(-8, 1, 2)]), OD), (sides(2.6), "c_FFFFFF"), (on(ell((0, 68, 2.5), (3.4, 4.4, 3), seg=12)), "c_C5CBD8_metal")])
seven = [(x, y + 34) for x, y in [(-9, 13), (10, 13), (10, 7), (1, -14), (-7, -14), (2, 6), (-9, 6)]]
wear("jersey", [([on(plate(seven, 3.6, 1, 1.2)), on(tube([(-14, 81, 1), (0, 68, 1.4), (14, 81, 1)], 3, 14, 8)), on(plate([(-x, y) for x, y in seven], 3.6, 1, 1.2), 0, True)] + sides(2.8), "c_FFFFFF")])
wear("sailor", [(join([on(fuse([plate([(-24, 80), (-31, 54), (0, 39), (31, 54), (24, 80), (0, 60)], 5, 1, 1.8)], 1.6, 2, 1200)), on(box((0, 62, 1), (58, 30, 5), 2.4, 3), 0, True), ring(80, 27, 5, (0, 0), DZ + .1)]), OC), (on(tube([(-27, 57, 4), (0, 44, 4), (27, 57, 4)], 1.5, 14, 6)), "c_FFFFFF"),
                (on(join([puff([(s * x, y + 38) for x, y in ((0, 0), (14, 8), (17, 0), (14, -8))], 5, 3, 0, 4) for s in (-1, 1)] + [ell((0, 38, 6), (4.6, 4.8, 4), seg=12)])), "s_bowc")])


def shirt_tie(col):
    return [(on(fuse([plate([(-20, 81), (20, 81), (0, 34)], 4, 0, 1.4)], 1.5, 2, 900)), "c_F7F3EA"), (on(join([plate([(0, 76), (-6.5, 64), (-5.5, 60), (0, 30), (5.5, 60), (6.5, 64)], 5, 2.4, 1.6), ell((0, 70, 4), (6, 5, 3.6), seg=12)])), col)]


def lapels():
    return join([on(fuse([plate([(s * x, y) for x, y in ((20, 83), (30, 78), (27, 62), (17, 56), (2, 33), (-1, 33))], 4.4, 2, 1.6)], 1.5, 2, 800)) for s in (-1, 1)] + [on(ell((0, y, 2), (3.4, 3.4, 2.6), seg=12)) for y in (22, 8)])


wear("uniform", shirt_tie("c_C8372D") + [(lapels(), OD), (on(puff([(13, 48), (30, 48), (30, 36), (21.5, 27), (13, 36)], 3, .8, 0, 4)), GOLD), ([on(tube([(-5.5, y, 5.2), (5.5, y + 5, 5.2)], 1.2, 4, 6)) for y in (54, 44)], GOLD)])
wear("suit", shirt_tie("c_EF5A36") + [(lapels(), OD)])
wear("raincoat", [(hoodp(), OD), (skirt(8, -28, 47, 57, 4, 1.4), OC), (join([on(tube([(0, 80, 1), (0, 40, 1.6), (0, -4, 1.6)], 1.5, 14, 6)), on(box((22, 14, 1.5), (20, 5, 4), 2))]), OD), ([on(box((-7, y, 3), (12, 6.5, 5), 2.5)) for y in (52, 28, 8)], "c_F7F3EA_gloss")])
dots = lambda y, r, sz, n=20, s=2.4: [ell((r * math.sin(2 * math.pi * i / n), y, r * sz * math.cos(2 * math.pi * i / n)), s, seg=8) for i in range(n)]
wear("dress", [(skirt(22, -36, 41, 68, 8, 3), OC), (band(17, 25, 2), OD), (dots(-30, 68.5, .78, 24), "c_FFFFFF")])
wear("skirt", [(skirt(14, -32, 43, 64, 11, 3.6), OC), (join([band(9, 17, 2)] + [on(ell((-10, y, .6), (3.2, 3.2, 2.4), seg=10)) for y in (56, 36)]), OD)])
wear("tutu", [(skirt(17, -18, 41, 80, 14, 5, 3, .84), "s_clothlt_soft"), (skirt(17, -6, 42, 70, 12, 5, 3, .84), "s_clothpale_soft"), (band(12, 20, 2), OD)])
wear("gown__long", [(skirt(22, -61, 41, 78, 7, 4, 4, .84, 12), OC), (dots(-52, 77.5, .84, 26), "c_FFFFFF"),
                    ([warp(puff(star_pts(7, .5), 2.4, 0, 2, 4), lambda x, y, z, X=X, Y=Y, Z=Z: (x + X, y + Y, z + Z)) for X, Y, Z in ((-16, -20, 50), (20, -38, 55), (-30, -44, 52), (2, -6, 45))], "c_FFFFFF_gloss")])
wear("gown", [(band(17, 26, 2), OD), ([fuse([ell((s * 37, 68, 0), (18, 16, 17))], 1.8, 3, 600) for s in (-1, 1)], "s_clothpuff_soft")])
wear("pyjamas", [([on(ell((x, y, .4), (4.4, 4.4, 1.8), seg=12)) for x, y in ((-20, 56), (18, 38), (-14, 16), (22, 4), (-27, 30), (14, 62))] + [on(ell((x, y, .4), (4.4, 4.4, 1.8), seg=12), 0, True) for x, y in ((-20, 56), (18, 38), (-14, 16), (22, 4), (-4, 60), (2, 24))], "c_FFFFFF"),
                 (join([zip_(), collar(27, 5)]), OD), ([on(ell((5, y, 2), (3.2, 3.2, 2.2), seg=10)) for y in (48, 22)], "c_FFFFFF_gloss")])
cp = fuse([plate([(-36, 76), (36, 76), (50, 30), (64, -20), (72, -58), (0, -62), (-72, -58), (-64, -20), (-50, 30)], 6, 0, 2.4)], 2.6, 2, 2600)
warp(cp, lambda x, y, z: (x, y, z - 33 - (76 - y) * .13 + 4 * math.sin(x * .16) * min(1, (76 - y) / 70) + (x / 60) ** 2 * 9))
wear("cape__long", [(cp, OC)])
wear("cape", [(join([ring(79, 31, 5, (0, 0), DZ + .16), on(fuse([plate([(x, y + 42) for x, y in star_pts(21, .5)], 5, .8, 1.6)], 1.4, 2, 900))]), OC), (band(3, 13, 2.2), "c_FFC93C"), (on(box((0, 8, 3), (16, 12, 5), 2.4)), "c_FFC93C_metal")])
wear("dino", [(hoodp(), OD), (on(fuse([plate(circle(24, (0, 34), 30, 31), 6, 0, 2.4)], 1.8, 3, 1200)), "s_clothbelly_soft"),
              ([on(tube([(-15, y, 3), (0, y - 3, 3.4), (15, y, 3)], 1.2, 10, 6)) for y in (48, 32, 16)] + [fuse([tube([(10, 12, -24), (30, 4, -48), (56, -8, -56), (78, -26, -48)], [22, 18, 12, 4], 24, 14)], 2.2, 3, 1200)], OC),
              ([capsule(a, b, 8, 2.5, 10) for a, b in (((20, 22, -40), (22, 38, -48)), ((42, 12, -56), (48, 26, -64)), ((62, -6, -58), (70, 4, -64)), ((0, 60, -30), (0, 64, -48)), ((0, 38, -32), (0, 42, -52)))], OD)])
wear("astro", [(ring(81, 31, 8, (0, 0), DZ + .18, 1.1), "c_A9A6B5_metal"), (on(box((0, 38, 4), (44, 30, 11), 4)), "c_D9DCE8"), (on(ell((-11, 38, 10), (4.6, 4.6, 3), seg=12)), "c_EF5A36_glow"), (on(ell((0, 38, 10), (4.6, 4.6, 3), seg=12)), "c_FFC93C_glow"), (on(ell((11, 38, 10), (4.6, 4.6, 3), seg=12)), "c_3DBE8B_glow"),
               (on(ell((-26, 62, 1), (8, 8, 2.6), seg=16)), OC), (band(4, 12, 2.4), "c_A9A6B5"), (box((0, 42, -42), (56, 60, 24), 9, 4), "c_E6E4EE"), ([box((s * 15, 42, -55), (8, 36, 6), 2.5) for s in (-1, 1)], "s_cloth")])
wear("apron", [(fuse([on(plate([(-27, 2), (27, 2), (26, 62), (-26, 62)], 4, 1.4, 1.5)), warp(plate([(-34, 6), (34, 6), (38, -32), (0, -38), (-38, -32)], 4, 0, 1.5), lambda x, y, z: (x, y, z + 35 - (x / 45) ** 2 * 13))], 1.8, 3, 2000), "c_F7F3EA_soft"), (box((0, 8, 36), (33, 22, 6), 3), "s_clothlt_soft"),
               ([on(tube([(s * 25, 60, 1), (s * 22, 76, 1), (s * 18, 84, -6)], 2.6, 10, 6)) for s in (-1, 1)] + [band(3, 8, 1)], "c_F7F3EA")])
wear("undies", [(fuse([band(-8, 16, 2.4), ell((0, -6, 0), (45, 16, 32))], 2, 3, 1600), "c_FFFFFF_soft"), ([on(ell((x, y, 2.4), (5, 5, 1.8), seg=12)) for x, y in ((-24, 8), (-5, 2), (17, 8), (32, 2), (-36, 0), (6, 11))], "c_EF5A36"), (on(ell((0, 24, 0), (3, 3, 1.4), seg=10)), "s_skindk")])
tn = skirt(4, -22, 46, 52, 5, 1.2, 4, .74, 5)
warp(tn, lambda x, y, z: (x, y if y > -8 else y + 7 * abs(((math.atan2(x, z) * 8 / math.pi) % 2) - 1), z))
wear("tunic", [(tn, OC), (band(6, 14, 2.2), "c_8A5A3B"), (on(box((0, 10, 3), (14, 12, 4), 2)), "c_FFC93C_metal"), (collar(27, 5), OD)])
rz = lambda y: (45 - y * .36) * .80
wear("robe__long", [(lathe([(40, 20), (45, 0), (54, -30), (66, -58), (68, -64), (62, -67), (4, -67)], seg=48, sz=.82), OC), (ring(-60, 66, 9, (0, 0), .82), "c_F7F3EA_soft"),
                    (fuse([warp(box((0, -26, 0), (27, 84, 8), 3), lambda x, y, z: (x, y, z + rz(y) - 2))], 2, 2, 900), "c_F7F3EA_soft"), ([ell((x, y, rz(y) + 1.5), (3, 4.5, 2.4), seg=8) for x, y in ((6, -14), (-5, -34), (6, -50))], "c_3A3160")])
wear("robe", [(on(fuse([plate([(-14, 6), (14, 6), (15, 80), (-15, 80)], 5, 1, 2)], 1.8, 2, 1000)), "c_F7F3EA_soft"), (ring(80, 29, 9, (0, 0), DZ + .16), "c_F7F3EA_soft"), (band(1, 10, 6), "c_FFC93C"), (on(ell((0, 5, 6), (9, 7, 4), seg=14)), "c_FFC93C_metal"), ([on(ell((x, y, 3.4), (3, 4.5, 2), seg=8)) for x, y in ((-6, 52), (6, 24), (5, 66))], "c_3A3160")])

# the right hand (of the picture): wrist 0,0,0, fingers +y, thumb +x; the engine turns it along the forearm
part("hand", [(fuse([ell((0, 7, 0), (10.5, 13, 7.5)), capsule((6, 3, 2), (13.5, 9.5, 3.5), 4.6, 4.2, 12), ell((0, -3, 0), (8, 8, 7.4))], 1.1, 4, 900), "s_skin_skin")])
sh = fuse([ell((0, 8, 9), (13.5, 11, 19)), ell((0, 11, -3), (12.5, 12, 12)), ell((0, 5, 4), (13, 7, 20))], 1.3, 4, 0)
cut(sh, slab(0, -60))
part("shoe", [(simplify(sh, 1000), "s_shoe"), (warp(lathe([(13.5, 0), (14.5, 1.4), (14.5, 4.4), (13.2, 5.8)], seg=32), lambda x, y, z: (x, y, z * 1.48 + 6)), "s_sole"), ([tube([(-6, 17.5, 8 + i * 6), (0, 19.8 - i * 1.6, 8 + i * 6), (6, 17.5 - i, 8 + i * 6)], 1.5, 8, 6) for i in range(2)], "s_sole")])
part("boot", [(fuse([ell((0, 9, 9), (15, 12, 20)), capsule((0, 8, -2), (0, 22, -2), 14.5, 14.5)], 1.5, 4, 1000), "s_shoe"), (ring(26, 14.5, 3.6, (0, -2), 1), "s_sole")])
