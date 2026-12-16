"""Baloo 2 ExtraBold (OFL) -> glyphs.json: outlines (points, y up) and advance widths at font size 100, for things.py.
    python tools/blender/fonts/glyphs.py     (needs fonttools + skia-pathops)"""
import json, pathlib
import pathops
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.pens.recordingPen import DecomposingRecordingPen
H = pathlib.Path(__file__).resolve().parent
f = instantiateVariableFont(TTFont(H / "Baloo2.ttf"), {"wght": 800})
removeOverlaps(f, ignoreErrors=True)


def grown(cs, by):
    """The outline `by` units fatter (round corners, overlaps melted, pinholes dropped): the plum plate behind a letter."""
    a = pathops.Path()
    for q in cs:
        a.moveTo(*q[0])
        for p in q[1:]: a.lineTo(*p)
        a.close()
    for jig in (0, .01, .02, -.01, .03, .05):  # the union sometimes loses a piece at one exact width: check, try the next
        b = pathops.Path(a)
        b.stroke((by + jig) * 2, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 4)
        b.convertConicsToQuads()
        u = pathops.op(a, b, pathops.PathOp.UNION)
        u.convertConicsToQuads()
        if max(abs(p - q) for p, q in zip(u.bounds, b.bounds)) < .2: break
    else:
        raise SystemExit("no clean outline")
    res = []
    for con in u.contours:
        pts = []
        for op, ar in con.segments:
            if op in ("moveTo", "lineTo"): pts.append(ar[0])
            elif op == "qCurveTo":
                for i, c in enumerate(ar[:-1]):
                    e = ar[-1] if i == len(ar) - 2 else ((c[0] + ar[i + 1][0]) / 2, (c[1] + ar[i + 1][1]) / 2)
                    p0 = pts[-1]
                    pts += [tuple((1 - t) ** 2 * p0[j] + 2 * (1 - t) * t * c[j] + t * t * e[j] for j in (0, 1)) for t in (.5, 1)]
        q = []
        for p in pts:
            if not q or abs(p[0] - q[-1][0]) + abs(p[1] - q[-1][1]) > .8: q.append(p)
        if len(q) > 2 and abs(q[0][0] - q[-1][0]) + abs(q[0][1] - q[-1][1]) < .8: q.pop()
        area = abs(sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q)))) / 2
        if len(q) > 2 and area > 12: res.append([[round(v, 2) for v in p] for p in q])
    return res


gs, cmap, k = f.getGlyphSet(), f.getBestCmap(), 100 / f["head"].unitsPerEm
chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!?,.$’…-é"
out = {}
for ch in chars:
    g = cmap[ord(ch)]
    pen = DecomposingRecordingPen(gs); gs[g].draw(pen)
    cs, cur = [], None
    for op, a in pen.value:
        if op == "moveTo": cur = [a[0]]
        elif op == "lineTo": cur.append(a[0])
        elif op == "qCurveTo":
            pts = list(a); p0 = cur[-1]
            for i, c in enumerate(pts[:-1]):
                e = pts[-1] if i == len(pts) - 2 else ((c[0] + pts[i + 1][0]) / 2, (c[1] + pts[i + 1][1]) / 2)
                for s in (.25, .5, .75, 1):
                    cur.append(((1 - s) ** 2 * p0[0] + 2 * (1 - s) * s * c[0] + s * s * e[0], (1 - s) ** 2 * p0[1] + 2 * (1 - s) * s * c[1] + s * s * e[1]))
                p0 = e
        elif op == "curveTo":
            p0 = cur[-1]; c1, c2, e = a
            for s in (.2, .4, .6, .8, 1):
                t = 1 - s
                cur.append(tuple(t ** 3 * p0[j] + 3 * t * t * s * c1[j] + 3 * t * s * s * c2[j] + s ** 3 * e[j] for j in (0, 1)))
        elif op == "closePath":
            q = [cur[0]]
            for p in cur[1:]:
                if abs(p[0] - q[-1][0]) + abs(p[1] - q[-1][1]) > 4: q.append(p)
            if abs(q[0][0] - q[-1][0]) + abs(q[0][1] - q[-1][1]) < 4: q.pop()
            if len(q) > 2: cs.append([[round(p[0] * k, 2), round(p[1] * k, 2)] for p in q])
    out[ord(ch)] = {"adv": round(f["hmtx"][g][0] * k, 1), "c": cs, "back": grown(cs, 4.8)}
out[32] = {"adv": round(f["hmtx"][cmap[32]][0] * k, 1), "c": []}
(H / "glyphs.json").write_bytes(json.dumps(out).encode())
print(len(out), json.dumps({c: g["adv"] for c, g in out.items()}).replace('"', "").replace(" ", ""))
