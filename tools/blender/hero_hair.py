# Hair, beard, dino spikes and hats of the hero kit. Run by hero.py (shares its helpers), not on its own.
# ruff: noqa
HC, HR = (0, 2, -4), (82, 87, 80)   # the hair's own skull, a little bigger than the round head
FAR = 260


def opening(d, zc=6, low=-FAR):
    """Cutter: everything below a hairline (right to left, drawing coordinates), from zc toward the viewer."""
    pts = [(x, -y) for x, y in svg_path(d, 8)[0][0]]
    poly = pts + [(-FAR, pts[-1][1]), (-FAR, low), (FAR, low), (FAR, pts[0][1])]
    return plate(poly, 300, zc + 150, 0, 0)


def slab(y0, y1, z0=-FAR, z1=FAR):
    return box((0, (y0 + y1) / 2, (z0 + z1) / 2), (FAR * 2, abs(y1 - y0), z1 - z0), 0)


def grooves(n=26, amp=1.5, c=HC, twist=0.0):
    def f(x, y, z):
        a = math.atan2(x - c[0], z - c[2]) + twist * (y / 80)
        return amp * min(1, math.hypot(x, z - c[2]) / 45) * math.cos(a * n)
    return f


def skin_out(p, r, k=1.0):
    """Point on the hair skull in the direction (lon, lat) degrees: lon 0 = front, 90 = the right of the picture."""
    lo, la = math.radians(p[0]), math.radians(p[1])
    return (HC[0] + HR[0] * k * math.sin(lo) * math.cos(la), HC[1] + HR[1] * k * math.sin(la), HC[2] + HR[2] * k * math.cos(lo) * math.cos(la))


def cap(hairline, nape=-46, r=HR, ears=True, zc=4, groove=(26, 1.5), add=(), voxel=2.4, smooth=4, tris=2600, twist=0.0):
    """Skull of hair minus the face, below the nape and round the ears, + extra volumes, melted together."""
    o = ell(HC, r, seg=48)
    if groove:
        o = fuse([o], 3, 0, 0)
        displace(o, grooves(groove[0], groove[1], twist=twist))
    cut(o, opening(hairline, zc))
    cut(o, slab(nape, -FAR))
    if ears:
        for s in (-1, 1):
            cut(o, ell((s * 80, -12, 2), (24, 21, 19)))
    return fuse([o] + list(add), voxel, smooth, tris)


LINES = {
    "crop": "M77 -2 C72 -26 64 -38 52 -44 C44 -34 30 -36 20 -48 C10 -36 -10 -36 -20 -48 C-30 -36 -44 -34 -52 -44 C-64 -38 -72 -26 -77 -2",
    "swoop": "M78 -2 C74 -22 68 -32 60 -38 C34 -26 -6 -34 -36 -62 C-46 -38 -64 -20 -78 4",
    "spiky": "M77 -2 C70 -28 58 -42 42 -46 C22 -40 -20 -40 -42 -46 C-58 -42 -70 -28 -77 -2",
    "sleek": "M76 0 C68 -40 40 -58 0 -60 C-40 -58 -68 -40 -76 0",
    "part": "M80 30 C74 -18 52 -48 8 -60 L0 -50 L-8 -60 C-52 -48 -74 -18 -80 30",
    "bangs": "M80 14 C74 -6 70 -24 66 -31 C30 -25 -30 -25 -66 -31 C-70 -24 -74 -6 -80 14",
    "buzz": "M76 -8 C70 -40 46 -60 0 -62 C-46 -60 -70 -40 -76 -8",
    "sidepart": "M78 -4 C72 -28 60 -42 46 -48 C20 -50 -10 -58 -26 -72 C-36 -50 -58 -24 -80 10",
    "bowl": "M82 12 L74 12 C73 -10 71 -22 68 -30 Q0 -27 -68 -30 C-71 -22 -73 -10 -74 12 L-82 12",
    "quiff": "M77 -2 C72 -26 62 -40 50 -46 C30 -40 -30 -40 -50 -46 C-62 -40 -72 -26 -77 -2",
    "mop": "M82 20 L72 0 L66 -22 L52 -17 L44 -36 L28 -27 L16 -42 L0 -28 L-14 -42 L-28 -27 L-42 -38 L-52 -17 L-66 -24 L-72 0 L-82 20",
    "pixie": "M78 -6 C74 -30 62 -44 50 -48 C30 -40 10 -26 -24 -17 C-44 -11 -64 -10 -78 4"}


def H(name, pieces):
    part("hair__" + name, pieces if isinstance(pieces, list) else [(pieces, HAIR)])


def locks(specs, n=14):
    return [tube(p, r, n, 10) for p, r in specs]


def comb(specs, n=16):
    """Locks lying on the skull: [([(lon, lat, height 1 = on the skin), ...], radii), ...]."""
    return [tube([skin_out(p[:2], 0, p[2]) for p in pts], r, n, 10) for pts, r in specs]


def curls(pts, r, k=.97, jitter=.16):
    return [ell(skin_out(p, 0, k), r * (1 + jitter * math.sin(i * 2.4)), seg=14) for i, p in enumerate(pts)]


def scatter(n, keep):
    """Even points over the skull (lon, lat) that pass keep(lon, lat)."""
    out = []
    for i in range(n):
        la = math.degrees(math.asin(1 - 2 * (i + .5) / n))
        lo = (i * 137.508) % 360
        lo = lo - 360 if lo > 180 else lo
        if keep(lo, la):
            out.append((lo, la))
    return out


def curly_keep(lo, la):
    """A hairline for curls: above the brows in front, down the sides behind the ears."""
    a = abs(lo)
    return la > 36 if a < 50 else la > 36 - (a - 50) * .9 if a < 95 else la > (-28 if a > 110 else -2)


H("crop", cap(LINES["crop"], add=comb([([(lo * .5, 78, .95), (lo * .8, 58, .99), (lo, 37, .97)], [5, 15, 6]) for lo in (-44, -16, 14, 42)])))
H("buzz", [(cap(LINES["buzz"], -40, (77.5, 80.5, 74.5), groove=None, smooth=9, voxel=2, tris=2000), "s_hair_soft")])
H("sidepart", cap(LINES["sidepart"], add=comb([([(-48, 60, .95), (-14, 62, 1.02), (26, 50, 1.02), (58, 30, .97)], [6, 17, 15, 5]), ([(-60, 72, .95), (30, 80, 1.02), (72, 48, .98)], [6, 16, 6]), ([(-40, 62, .95), (-66, 40, 1), (-78, 16, .97)], [5, 10, 5])]), twist=.5))
H("swoop", cap(LINES["swoop"], add=comb([([(-52, 52, .95), (-14, 54, 1.04), (24, 42, 1.05), (56, 24, .98)], [6, 20, 18, 5]), ([(-70, 64, .95), (10, 74, 1.04), (66, 44, 1)], [6, 19, 7])]), twist=.7))
H("quiff", cap(LINES["quiff"], add=comb([([(-46, 46, .97), (-22, 56, 1.08), (14, 64, 1.2), (52, 66, 1.28), (74, 62, 1.2)], [9, 22, 25, 18, 7]), ([(-8, 42, .97), (14, 50, 1.06), (44, 52, 1.1), (64, 46, 1.02)], [8, 18, 17, 7])])))
sp = [((-62, 66, 6), (-76, 98, 8)), ((-34, 80, 14), (-42, 118, 18)), ((0, 88, 14), (4, 126, 18)), ((34, 80, 14), (46, 116, 16)), ((62, 64, 6), (80, 94, 6)), ((-50, 70, -36), (-66, 98, -48)), ((-14, 86, -30), (-18, 120, -42)),
      ((22, 84, -30), (28, 118, -42)), ((54, 66, -36), (70, 94, -46)), ((-40, 46, -66), (-52, 66, -88)), ((0, 54, -72), (0, 78, -98)), ((40, 46, -66), (52, 66, -88)), ((-22, 72, 46), (-30, 92, 66)), ((20, 74, 46), (26, 94, 66)), ((-30, 10, -78), (-38, 16, -98)), ((28, 10, -78), (36, 16, -98))]
H("spiky", cap(LINES["spiky"], add=[capsule(a, b, 17, 2.6, 12) for a, b in sp], smooth=2, tris=3200))
mh = [((0, 70, 46), (0, 100, 66)), ((0, 84, 26), (0, 126, 38)), ((0, 88, 2), (0, 138, 4)), ((0, 84, -24), (0, 130, -36)), ((0, 68, -50), (0, 106, -74)), ((0, 42, -70), (0, 66, -98)), ((0, 10, -80), (0, 22, -104))]
H("mohawk", [(fuse([capsule(a, b, 16, 5, 12) for a, b in mh] + [tube([(0, 66, 52), (0, 88, 10), (0, 72, -50), (0, 10, -82), (0, -30, -76)], 13, 20)], 2.4, 3, 2400), HAIR),
             (cap(LINES["buzz"], -36, (76.5, 79, 73.5), groove=None, smooth=3, tris=1500), "s_hairlt_soft")])
H("bowl", cap(LINES["bowl"], -34, (86, 90, 83), ears=False, zc=-2, groove=(34, 1.5), tris=3000))
H("pixie", cap(LINES["pixie"], add=comb([([(56, 60, .96), (14, 54, 1.02), (-28, 34, 1.03), (-62, 12, .97)], [6, 18, 16, 4]), ([(60, 78, .95), (-40, 68, 1.02), (-80, 34, .98)], [6, 16, 6]), ([(178, -10, .98), (174, -26, .99), (168, -42, .95)], [13, 11, 4]), ([(-164, -8, .98), (-160, -24, .99), (-156, -40, .95)], [13, 11, 4]), ([(152, -8, .98), (150, -24, .99), (148, -38, .95)], [12, 10, 4])]), twist=-.6))
mop = [([skin_out((lo, 62), 0, 1), skin_out((lo * 1.04, 30), 0, 1.07), skin_out((lo * 1.06, -2 - (i % 2) * 8 - (12 if abs(lo) > 100 else 0)), 0, 1.1), skin_out((lo * 1.07, -22 - (i % 3) * 6 - (10 if abs(lo) > 100 else 0)), 0, 1.12)], [10, 15, 11, 3])
       for i, lo in enumerate(list(range(80, 181, 20)) + list(range(-160, -79, 20)))]
H("mop", cap(LINES["mop"], -40, (86, 91, 84), ears=False, zc=0, add=locks(mop), smooth=3, tris=3600))
H("curly", fuse([cap(LINES["sleek"], -20, groove=None, tris=0, voxel=4)] + curls(scatter(120, curly_keep), 19), 2.8, 2, 4200))
af = fuse([ell((0, 26, -30), (116, 112, 94), seg=48)], 4, 0, 0)
cut(af, opening("M70 34 C68 -18 48 -44 0 -46 C-48 -44 -68 -18 -70 34", -2))
cut(af, slab(-62, -FAR))
H("afro", [(displace(fuse([af], 3.2, 5, 5200), lambda x, y, z: 2.6 * (math.sin(x * .21) * math.sin(y * .23 + 1) + math.sin(y * .19 + z * .2) * math.cos(x * .17 + z * .22))), "s_hair_soft")])


def woolly(c, r, n=26, tris=1300):
    o = [ell(c, r * .93, seg=20)]
    for i in range(n):
        la = math.asin(1 - 2 * (i + .5) / n)
        lo = i * 2.39996
        o.append(ell((c[0] + r * .84 * math.cos(la) * math.sin(lo), c[1] + r * .84 * math.sin(la), c[2] + r * .84 * math.cos(la) * math.cos(lo)), r * .3, seg=10))
    return fuse(o, max(1.6, r * .06), 2, tris)


def sleek(nape=-44, line_="sleek", **kw):
    return cap(LINES[line_], nape, **{**dict(groove=(30, 1.2), tris=2000), **kw})


def twisted(ob, cx, cz, n=5, amp=1.5, climb=.32):
    """Rope-like grooves round a bun or a tail."""
    return displace(ob, lambda x, y, z: amp * math.sin(math.atan2(x - cx, z - cz) * n + y * climb))


H("puff", [(join([sleek(), woolly((0, 112, -14), 50, 40, 2000)]), HAIR), (torus((0, 80, -10), 30, 5, (90, 0, 0), 28, 8), "s_acc")])
H("puffs", [(join([sleek(), woolly((-78, 64, -8), 42), woolly((78, 64, -8), 42)]), HAIR)])
H("bun", [(join([sleek(), twisted(fuse([ell((0, 104, -14), (32, 28, 31))], 2, 2, 0), 0, -14)]), HAIR), (torus((0, 82, -12), 22, 5, (90, 0, 0), 28, 8), "s_acc")])
H("spacebuns", [(join([sleek()] + [twisted(fuse([ell((s * 54, 88, -10), (28, 26, 27))], 2, 2, 900), s * 54, -10) for s in (-1, 1)]), HAIR)])
kn = [(-46, 44), (-16, 50), (16, 50), (46, 44), (-84, 40), (84, 40), (0, 78), (-60, 72), (60, 72), (-120, 34), (120, 34), (-156, 30), (156, 30), (180, 62), (-110, 4), (110, 4), (-150, -8), (150, -8)]
H("knots", [(join([sleek(groove=None, tris=1500)] + [o for p in kn for o in (ell(skin_out(p, 0, 1.06), 13, seg=14), ell(skin_out(p, 0, 1.2), 7.5, seg=12))]), HAIR)])
rows = []
for i in range(-4, 5):
    x = i * 15.5
    k = math.sqrt(max(.08, 1 - (x / 84) ** 2))
    pts = [(x * (1 + .06 * math.sin(q)), HC[1] + HR[1] * .985 * k * math.sin(q), HC[2] + HR[2] * .985 * k * math.cos(q)) for q in (math.radians(la) for la in range(32, 205, 14))]
    pts = [p for p in pts if p[1] > -50]
    n = len(pts) * 4
    rows.append(tube(spline(pts, n), [5.4 + 1.5 * math.sin(j * 1.7) for j in range(n)], n, 8, smooth=False))
H("cornrows", [(cap(LINES["sleek"], -40, (77.5, 81, 75), groove=None, tris=1400), "s_hairlt_soft"), (join(rows), HAIR)])
lc = []
for i, lo in enumerate(list(range(62, 181, 14)) + list(range(-168, -61, 14))):
    d = (math.sin(math.radians(lo)), math.cos(math.radians(lo)))
    lc.append(tube([skin_out((lo, 34), 0, 1.0), skin_out((lo, -4), 0, 1.06), (d[0] * 93, -50, -4 + d[1] * 82), (d[0] * 91, -92 - (i % 3) * 13, -4 + d[1] * 80)], [7, 8.4, 8, 6.5], 18, 9))
H("locs", [(join([sleek(-20, ears=False, zc=10, groove=(30, 1.6))] + lc), HAIR)])


def curtain(yb, rb, zc=8, waves=0.0, n=30, amp=1.8, hairline="part", tris=3800):
    """Long loose hair: the skull of hair going down into a shell behind the face, open at the front."""
    o = ell(HC, (84, 89, 82), seg=48)
    out = lathe([(80, 20), (84, 0), (86 + (rb - 86) * .5, yb * .5), (rb, yb * .86), (rb - 3, yb * .97), (rb - 12, yb)], (0, 0, -6), 56, 1, .9)
    inn = lathe([(67, 30), (68, 0), (70, yb * .5), (rb - 19, yb * .9), (rb - 19, yb - 30)], (0, 0, -6), 48, 1, .88)
    cut(out, inn)
    cut(out, box((0, yb / 2, zc + 150), (340, 600, 300), 0))
    o = fuse([o, out], 3, 0, 0)
    g = grooves(n, amp)
    displace(o, (lambda x, y, z: g(x, y, z) + waves * math.sin(y * .13 + abs(x) * .02)) if waves else g)
    cut(o, opening(LINES[hairline], zc))
    cut(o, ell((0, -20, 20), (71, 72, 66)))
    return fuse([o], 2.6, 3, tris)


H("bob", curtain(-58, 92, 12, hairline="bangs", tris=3200))
H("long", curtain(-140, 92, 10))
H("longbangs", curtain(-140, 92, 12, hairline="bangs"))
H("wavy", curtain(-98, 94, 12, waves=3.4, n=22, amp=2.2))
cl = curls(scatter(110, curly_keep), 20)
for j, y in enumerate(range(10, -120, -22)):
    for lo in range(66, 295, 19):
        d = math.radians(lo + (j % 2) * 9)
        if math.cos(d) < .34:
            cl.append(ell((math.sin(d) * 86, y, -6 + math.cos(d) * 76), 17.5 + 2 * math.sin(lo + j), seg=12))
H("curlylong", fuse([cap(LINES["sleek"], -20, ears=False, groove=None, tris=0, voxel=4)] + cl, 3, 2, 5600))


def tail(pts, r, cx, cz, tris, n=7):
    return twisted(fuse([tube(pts, r, 28)], 2.2, 2, tris), cx, cz, n, 1.3, 0)


H("pigtails", [(join([sleek(-44, "part", ears=False, zc=0)] + [tail([(s * 74, 18, -12), (s * 100, 14, -10), (s * 120, -20, -4), (s * 119, -60, 2), (s * 112, -84, 4)], [9, 19, 20, 15, 3], s * 112, 0, 1000) for s in (-1, 1)]), HAIR),
               ([torus((s * 80, 18, -12), 11, 4.6, (0, 70 * s, 0), 22, 8) for s in (-1, 1)], "s_acc")])
H("ponytail", [(join([sleek(), tail([(28, 76, -46), (66, 92, -56), (102, 62, -56), (112, 6, -46), (104, -54, -38)], [12, 21, 25, 19, 3], 92, -50, 1500)]), HAIR), (torus((38, 80, -48), 15, 5.5, (0, 68, 24), 24, 8), "s_acc")])
H("sidepony", [(join([sleek(), tail([(-58, 52, 0), (-88, 52, 8), (-110, 10, 14), (-112, -50, 18), (-100, -112, 18)], [10, 20, 24, 19, 3], -106, 14, 1500)]), HAIR), (torus((-66, 54, 1), 14, 5.2, (0, -64, 0), 24, 8), "s_acc")])
br = []
for s in (-1, 1):
    br += [ell((s * (74 + (4 if i % 2 else -4)), -14 - i * 20, 14 + i * 1.5), (15.5 - i, 14, 14 - i), (0, 0, (26 if i % 2 else -26)), 16) for i in range(6)]
    br.append(capsule((s * 73, -138, 23), (s * 73, -152, 24), 6, 10, 12))
H("braids", [(join([sleek(-44, "part", ears=False, zc=2)] + br), HAIR), ([torus((s * 73, -133, 22), 7.5, 4, (90, 0, 0), 20, 8) for s in (-1, 1)], "s_acc")])
H("fuzz", [(join([tube(p, [3.4, 3, 1.6], 18, 8) for p in ([(-5, 74, 6), (-10, 98, 10), (10, 106, 10), (17, 92, 10), (7, 88, 10)], [(-34, 66, 16), (-32, 80, 20), (-20, 86, 22)], [(34, 66, 16), (33, 80, 20), (22, 88, 22)],
                                                          [(-12, 72, -26), (-14, 90, -32), (-2, 94, -34)], [(20, 70, -24), (24, 86, -28), (14, 94, -30)])]), HAIR)])
H("tufts", [(fuse([ell((s * 73, 16 + dy, dz), (13, 15, 15), seg=16) for s in (-1, 1) for dy, dz in ((8, -8), (-4, -20), (12, -26))] + [ell(skin_out((lo, 2 + 5 * (i % 2)), 0, .96), 15, seg=14) for i, lo in enumerate(range(118, 246, 14))], 2.4, 3, 2400), HAIR)])

bd = fuse([ell((0, -50, 4), (79, 62, 69), seg=44)], 3, 0, 0)
displace(bd, grooves(24, 1.6, (0, -20, 4)))
pts = [(x, -y) for x, y in svg_path("M74 2 C56 28 40 33 26 29 C12 23 -12 23 -26 29 C-40 33 -56 28 -74 2", 8)[0][0]]
cut(bd, plate([(FAR, pts[0][1])] + pts + [(-FAR, pts[-1][1]), (-FAR, FAR), (FAR, FAR)], 700, 0, 0, 0))
cut(bd, box((0, 0, -FAR - 6), (FAR * 2, FAR * 2, FAR * 2), 0))
part("facial__beard", [(fuse([bd] + locks([([(x, -84, 34 - abs(x) * .3), (x * .9, -104, 34 - abs(x) * .3), (x * .7, -116 + abs(x) * .4, 34)], [17, 13, 4]) for x in (-34, -12, 12, 34)]), 2.6, 3, 2200), HAIR)])
cs = lambda a: (math.cos(math.radians(a)), math.sin(math.radians(a)))
part("dino__spikes", [([capsule((66 * cs(a)[0], 66 * cs(a)[1], -18), (110 * cs(a)[0], 110 * cs(a)[1], -24), 19, 4, 12) for a in (20, 55, 90, 125, 160)] +
                       [capsule((0, 66 * cs(a)[0], -66 * cs(a)[1] - 6), (0, 108 * cs(a)[0], -106 * cs(a)[1] - 6), 17, 4, 12) for a in (38, 72, 104)], "s_clothdk")])

# ============================================================ hats
OC, OD, OL = "s_cloth_soft", "s_clothdk_soft", "s_clothlt_soft"


def dome(y0, r=(88, 95, 87), c=(0, 2, -4), n=12):
    a0 = math.asin((y0 - c[1]) / r[1])
    prof = [(r[0] * math.cos(a0) - 5, y0 - 2)] + [(r[0] * math.cos(a0 + (math.pi / 2 - a0) * i / n), c[1] + r[1] * math.sin(a0 + (math.pi / 2 - a0) * i / n)) for i in range(n + 1)]
    return lathe(prof, (c[0], 0, c[2]), 48, 1, r[2] / r[0])


def ring(y, R, r, c=(0, -4), sz=.985, sy=1.0, seg=48):
    """A horizontal roll (hat band, belt, collar) at height y."""
    return warp(torus((0, 0, 0), R, r, (90, 0, 0), seg, 12), lambda x, yy, z: (x + c[0], yy * sy + y, z * sz + c[1]))


def hat(name, pieces):
    part("hat__" + name, pieces)


def place(ob, at, rot=(0, 0, 0), k=1.0):
    R = Matrix.Rotation(math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X") @ Matrix.Rotation(math.radians(rot[2]), 3, "Z")
    def f(x, y, z):
        p = R @ Vector((x * k, y * k, z * k))
        return p.x + at[0], p.y + at[1], p.z + at[2]
    return warp(ob, f)


def meridian(a, lats, grow=1.0):
    return [(math.sin(a) * (88 + grow) * math.cos(t), 2 + (95 + grow) * math.sin(t), -4 + math.cos(a) * (87 + grow) * math.cos(t)) for t in lats]


BOW_AT, BOW_R = (50, 74, 22), (-30, 26, -20)
wing = [puff([(s * x, y) for x, y in outline("M0 0 C-10 -10 -26 -22 -31 -14 Q-36 0 -31 14 C-26 22 -10 10 0 0Z")], 9, 0, 9, 6) for s in (1, -1)]
hat("bow", [(place(join(wing), BOW_AT, BOW_R, 1.08), OC), (place(ell((0, 0, 2), (9, 10, 11)), BOW_AT, BOW_R, 1.08), OD)])
FL_AT, FL_R = (60, 58, 38), (-24, 42, 0)
hat("flower", [(place(join([ell((15 * cs(90 - q)[0], 15 * cs(90 - q)[1], 0), (8.5, 13, 5), (0, 0, -q), 16) for q in range(0, 360, 60)]), FL_AT, FL_R), "c_FFFFFF"), (place(ell((0, 0, 3), (9, 9, 7), seg=16), FL_AT, FL_R), GOLD)])
va = .42
visor = warp(ell((0, 30, 60), (62, 5.5, 56), (7, 0, 0), 36), lambda x, y, z: (x * math.cos(va) + z * math.sin(va), y, z * math.cos(va) - x * math.sin(va)))
hat("cap", [(join([dome(26)] + [tube(meridian(i * math.pi / 3 + .3, (1.5, 1.2, .9, .6, .27)), 1.5, 16, 6) for i in range(6)]), OC), (join([visor, ell((0, 98, -4), (8, 5, 8), seg=14), ring(27, 85, 3.4)]), OD)])
hat("beanie", [(join([dome(20, (89, 96, 88))] + [tube(meridian(i * math.pi / 12, (.3, .6, .95, 1.3), 1.5), [3.5, 3.4, 3, 1.5], 14, 7) for i in range(24)]), OC),
               (displace(fuse([ring(28, 87, 11, sy=1.3)], 2.4, 2, 2200), lambda x, y, z: 1.3 * math.cos(math.atan2(x, z + 4) * 34)), OD), (woolly((0, 108, -4), 20, 22, 900), "c_F7F3EA_soft")])
band_path = [(84 * math.cos(t), 4 + 89 * math.sin(t), -2) for t in (i * math.pi / 14 for i in range(15))]
hat("headband", [(tube(band_path, 6, 40, 10, 1.5), OC), (place(puff(star_pts(19, .5), 6, 0, 6, 5), (44, 78, 12), (-26, 24, -12)), GOLD)])
hat("sunhat", [(join([dome(46, (87, 92, 86)), lathe([(60, 50), (90, 52), (118, 47), (130, 40), (131, 36), (126, 36), (112, 42), (88, 46), (60, 45)], (0, 0, -4), 52)]), OL), (ring(56, 74, 8, sy=1.1), OC)])
hat("beret", [(fuse([ell((-6, 72, -6), (99, 27, 94), (0, 0, 7)), ring(46, 76, 8)], 2.6, 6, 1700), OC), (tube([(-2, 94, -6), (-1, 104, -6), (4, 110, -6)], [5, 4, 3.4], 8, 8), OD)])
hat("helmet", [(dome(18, (92, 99, 92)), "s_cloth_gloss"),
               (join([tube([(x * (.6 if t > 1.2 else 1), 2 + 101 * math.sin(t) * math.sqrt(1 - (x / 94) ** 2), -4 + 94 * math.cos(t) * math.sqrt(1 - (x / 94) ** 2)) for t in (.42, .8, 1.2, 1.57, 1.95, 2.35, 2.75)], [2, 7, 8, 8, 8, 7, 2], 26, 8, .7) for x in (-44, 0, 44)] + [ring(19, 89, 5)]), "s_clothdk"),
               ([tube([(s * 80, 20, 6), (s * 78, -30, 22), (s * 48, -66, 26), (0, -80, 24)], 3.2, 20, 8) for s in (-1, 1)], "c_3A3160")])
brim = warp(lathe([(60, 46), (96, 48), (128, 50), (131, 54), (126, 58), (92, 54), (60, 53)], (0, 0, -4), 56, 1, .82), lambda x, y, z: (x * (1 - .0007 * abs(x)), y + (x / 120) ** 2 * 30 - (z / 100) ** 2 * 5, z))
hat("cowboy", [(fuse([lathe([(70, 48), (71, 58), (66, 92), (58, 106), (30, 109), (2, 109)], (0, 0, -4), 48), brim], 2.6, 4, 3200), OC), (ring(58, 72, 5.5, sy=1.3), "s_clothdk"), (ell((0, 59, 69), (8, 8, 4), seg=16), "c_FFC93C_metal")])
PA = ((-24, 84, -2), (0, 0, 14))
hat("party", [(place(lathe([(42, -8), (43, -4), (2, 96)], seg=36), *PA), OC), (place(join([ell((16 * math.sin(a) * k, y, 16 * math.cos(a) * k), 5.6, seg=10) for a, y, k in ((-.5, 22, 1.95), (.6, 40, 1.45), (2.4, 18, 2.05), (3.6, 44, 1.35), (4.6, 24, 1.9))]), *PA), "c_FFFFFF"),
              (place(woolly((0, 98, 0), 13, 16, 600), *PA), "c_FFC93C_soft")])


def wrap_crown(R, y0, h, points, arc=360, zc=-4, base=10):
    """A strip with points standing round the head."""
    W, pts = 2 * math.pi * R * arc / 360, []
    for i in range(points):
        x0 = -W / 2 + W * i / points
        pts += [(x0, base), (x0 + W / points / 2, h if arc == 360 else base + (h - base) * math.cos((i + .5 - points / 2) / points * 2.4))]
    pts += [(W / 2, base)] + [(W / 2 - W * i / 40, 0) for i in range(41)]
    o = fuse([plate(pts, 6, 0, 2.2, 2)], 1.6, 2, 2600)
    return warp(o, lambda x, y, z: ((R + z + y * .06) * math.sin(x / R), y + y0, (R + z + y * .06) * math.cos(x / R) + zc))


def jewels(R, y, cols, r=6, zc=-4):
    by = {}
    for c, a in cols:
        by.setdefault(c, []).append(ell((R * cs(90 - a)[0], y, R * cs(90 - a)[1] + zc), r, seg=14))
    return [(v, "c_" + c + "_gloss") for c, v in by.items()]


hat("crown", [(join([wrap_crown(57, 64, 46, 8, base=20), ring(66, 57, 5, sz=1)]), "c_FFC93C_metal"), ([ell((61 * cs(22.5 + 45 * i)[0], 112, 61 * cs(22.5 + 45 * i)[1] - 4), 5, seg=10) for i in range(8)], "c_FFE27A_gloss")] +
    jewels(62, 76, [("EF5A36", 0), ("4EA8F5", -45), ("3DBE8B", 45), ("EF5A36", 90), ("EF5A36", -90), ("4EA8F5", 135), ("3DBE8B", -135), ("EF5A36", 180)]))
hat("tiara", [(wrap_crown(64, 60, 44, 5, 130, 2, 12), "c_E3E8F6_metal")] + jewels(68, 74, [("FF5C8A", 0), ("4EA8F5", -28), ("4EA8F5", 28)], 5.5, 2))
wz = warp(lathe([(62, 44), (64, 50), (44, 96), (24, 134), (8, 168), (2, 174)], (0, 0, -4), 40), lambda x, y, z: (x + max(0, y - 70) ** 2 * .0028, y, z))
hat("wizard", [(join([wz, lathe([(50, 44), (80, 47), (108, 46), (112, 42), (108, 39), (80, 41), (50, 40)], (0, 0, -4), 48)]), "s_wizard_soft"),
               ([place(puff(star_pts(r, .5), 3.5, 0, 3, 4), p, rt) for r, p, rt in ((14, (16, 106, 36), (-24, 22, 8)), (9, (-26, 78, 46), (-24, -28, 0)), (9, (-14, 92, -52), (24, 190, 0)), (12, (34, 80, -44), (24, 150, 0)))], "c_FFC93C_glow"),
               (place(puff(star_pts(8, .5), 3, 0, 3, 4), (36, 74, 40), (-24, 42, 0)), "c_FFFFFF_glow"), (ring(52, 64, 5), GOLD)])
pr = outline("M-104 -50 Q-66 -136 0 -108 Q66 -136 104 -50 Q0 -74 -104 -50Z", 12)
bend = lambda z0, s: (lambda x, y, z: (x, y, z0 + z - (x / 104) ** 2 * 58 * s))
panels = [warp(fuse([plate(pr, 14, 0, 5, 3)], 2.6, 3, 1200), bend(z, s)) for z, s in ((62, 1), (-66, -1))]
trim = [warp(tube([(x, y + 1, 0) for x, y in outline("M-100 -56 Q-66 -132 0 -105 Q66 -132 100 -56", 12)], 3.4, 26, 7), bend(z + s * 4, s)) for z, s in ((62, 1), (-66, -1))]
hat("pirate", [(join([dome(46, (87, 92, 84))] + panels), "c_322A5C"), (join(trim), GOLD),
               (join([ell((0, 92, 80), (13, 12, 8), seg=16), ell((0, 81, 80), (7.5, 6, 7), seg=12), capsule((-15, 70, 72), (15, 60, 72), 2.8, seg=10), capsule((15, 70, 72), (-15, 60, 72), 2.8, seg=10)]), "c_FFFFFF"), ([ell((s * 4.8, 91, 87), (3, 3.6, 2), seg=10) for s in (-1, 1)], "c_2B2350")])
hat("bunny", [(tube(band_path, 5, 40, 10, 1.4), OC), ([ell((s * 34, 128, -4), (19, 46, 12), (0, 0, -12 * s)) for s in (-1, 1)], "c_F7F3EA_soft"), ([ell((s * 34, 127, 5), (10, 33, 7), (0, 0, -12 * s)) for s in (-1, 1)], "c_FFB3C8")])
hat("cat", [(tube(band_path, 5, 40, 10, 1.4), OC), ([place(puff(outline("M-25 6 Q-12 -36 -2 -54 Q4 -58 8 -50 Q20 -24 25 6 Q0 14 -25 6Z"), 9, 0, 11, 6), (s * 52, 82, 0), (-8, 0, -24 * s)) for s in (-1, 1)], OC),
            ([place(puff(outline("M-14 2 Q-6 -24 0 -36 Q4 -38 6 -32 Q12 -16 14 2 Q0 8 -14 2Z"), 5, 7, 0, 5), (s * 52, 82, 0), (-8, 0, -24 * s)) for s in (-1, 1)], "c_FFB3C8")])
hat("clips", [(place(puff(star_pts(14, .5), 5, 0, 3, 5), (-56, 60, 42), (-26, -42, 8)), GOLD), (place(puff(sc(outline(HEART), 1.3), 5, 0, 3, 5), (-34, 80, 40), (-36, -24, 14)), "c_FF8FB8_gloss"), (place(box((0, 0, 0), (27, 11, 8), 4), (60, 56, 42), (-26, 44, -20)), "s_cloth_gloss")])
hj = fuse([ell((0, 5, -8), (92, 97, 86), seg=44), lathe([(70, -40), (86, -70), (92, -104), (88, -126), (60, -130)], (0, 0, -4), 48, 1, .74)], 3, 8, 0)
displace(hj, lambda x, y, z: (1.6 * math.sin(y * .16 + abs(x) * .06) if y < -50 else .7 * math.sin(y * .14 + abs(x) * .1)))
cut(hj, plate(circle(63, (0, -2), 40, 74), 260, 126, 0, 0))
hat("hijab", [(fuse([hj], 2.6, 4, 4200), OC), (warp(torus((0, -2, 0), 64, 5, (0, 0, 0), 52, 10, 1.165), lambda x, y, z: (x, y, z + 42 - (x / 64) ** 2 * 26 - ((y + 2) / 74) ** 2 * 16)), OD), (tube([(-74, -70, 48), (-30, -92, 62), (30, -92, 62), (74, -70, 48)], [2, 5, 5, 2], 24, 8), OD)])
hat("turban", [(fuse([dome(14, (86, 100, 86)), ell((0, 104, 6), (20, 15, 19))], 2.6, 6, 2400), OC),
               ([tube([(-84, 22, 30), (-50, 46, 66), (0, 66, 68), (50, 84, 42), (70, 72, 0)], [3, 5, 5, 5, 3], 26, 8), tube([(84, 22, 30), (50, 46, 66), (0, 58, 72), (-50, 82, 42), (-70, 72, 0)], [3, 5, 5, 5, 3], 26, 8), ring(17, 84, 5.5), torus((0, 92, 6), 18, 4, (90, 0, 0), 24, 8)], OD)])
def tilt(ob, deg):
    """Turn round the hair skull's centre: sits further back on the crown."""
    a = math.radians(deg)
    return warp(ob, lambda x, y, z: (x, 2 + (y - 2) * math.cos(a) + (z + 4) * math.sin(a), -4 + (z + 4) * math.cos(a) - (y - 2) * math.sin(a)))


hat("kippah", [(tilt(dome(60, (85.5, 91, 84.5)), 14), OC), (tilt(ring(62, 64, 3.2), 14), OL)])
el = warp(lathe([(84, 24), (86, 32), (80, 62), (58, 96), (34, 124), (14, 148), (4, 158)], (0, 0, -4), 44), lambda x, y, z: (x + max(0, y - 50) ** 1.5 * .075, y - max(0, y - 120) * .1, z))
hat("elfhat", [(el, OC), (ring(30, 86, 10), "c_F7F3EA_soft"), (ell((84, 150, -4), 13), GOLD)])
nk = tube([(0, 40, -4), (4, 84, -4), (44, 106, -2), (88, 84, 4), (106, 40, 8)], [80, 60, 38, 24, 12], 30, 24)
cut(nk, slab(30, -FAR))
hat("nickhat", [(fuse([nk, dome(30, (87, 80, 86))], 2.8, 6, 2600), OC), (displace(fuse([ring(32, 86, 13, sy=1.1)], 2.6, 2, 1800), lambda x, y, z: 1.2 * math.sin(x * .3) * math.sin(z * .3 + y * .3)), "c_F7F3EA_soft"), (woolly((108, 28, 8), 17, 20, 800), "c_F7F3EA_soft")])
hat("feather", [(join([dome(50, (84, 82, 84)), lathe([(50, 46), (72, 47), (100, 50), (104, 54), (99, 57), (72, 54), (50, 52)], (0, 0, -4), 48), lathe([(62, 50), (58, 100), (52, 106), (2, 108)], (0, 0, -4), 40)]), OC), (ring(58, 63, 5), OD),
                (warp(puff(outline("M0 0 C-14 -20 -12 -56 12 -78 C22 -52 18 -20 0 0Z"), 4, 0, 4, 5), lambda x, y, z: (62 + x * .5 + y * .2, 56 + y, 6 + x * .9 + z)), "c_EF5A36")])
kc = ell((0, 2, -6), (86, 91, 85), seg=44)
cut(kc, opening("M90 6 C62 -38 32 -48 0 -50 C-32 -48 -62 -38 -90 6", 2))
cut(kc, slab(-52, -FAR))
hat("kerchief", [(fuse([kc, ell((0, -40, -82), (16, 12, 10)), capsule((-4, -44, -84), (-22, -74, -88), 8, 12), capsule((4, -44, -84), (22, -74, -88), 8, 12)], 2.6, 4, 2600), OC),
                 ([ell(tuple(HC[i] + (p[i] - HC[i]) * 1.045 for i in range(3)), 5.2, seg=10) for p in (skin_out(q, 0, 1) for q in ((-22, 62), (14, 72), (44, 50), (-60, 46), (80, 60), (110, 30), (-110, 34), (150, 50), (-150, 46), (180, 20), (140, 6), (-140, 8), (-90, 70)))], "c_FFFFFF")])
