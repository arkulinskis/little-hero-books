"""Cartoons: every book can play as an animated cartoon (added 2026-12-11, the user's ask; no AI in it).

The cartoon is "rigged" from the book in the browser (theme/assets/lh-toon.js): each story page becomes a scene with
its own picture, the hero lifted out of the picture and animated (walks, hops, waves, blinks, talks), a camera move,
effects (snow, sparkles, hearts ...), transitions, captions, the narration and music. Nothing here draws anything.

What is saved is only the owner's *direction* (table `cartoons`, one row per book): the canvas shape, the music, the
narrator, captions on/off, and per scene the action, camera, effect, transition, a speech bubble and a path the
owner recorded by dragging the hero (ToonyLoony's hold-to-record). Without a row the cartoon plays its automatic
direction. Example books play automatically and can be directed without saving.

Everything here survives the table not existing yet (before the user accepts the Schema Mismatch): direction_for()
gives None, delete_for() does nothing, save_cartoon() says directing arrives with the next update.
"""
import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import Heroes, Stories, Voice

SHAPES = ("wide", "reel", "square")
ACTS = ("auto", "still", "bob", "walk", "run", "hop", "wave", "cheer", "dance", "spin", "talk", "sleep")
CAMS = ("auto", "still", "in", "out", "left", "right", "follow")
FXS = ("auto", "none", "sparkle", "snow", "rain", "leaves", "hearts", "confetti", "bubbles", "stars", "zzz")
TRS = ("auto", "iris", "fade", "wipe", "cut")
NARRATORS = ("mine", "device", "off")
MUSIC = ("small-and-grand-wonder", "toulouse", "bright-road", "a-boy-and-his-friends", "coming-home", "a-moment", "off")
MAX_SAY = 80          # characters in a speech bubble
MAX_POINTS = 400      # points in one recorded path
MAX_SHOTS = 17        # 16 pages (written stories) + room
LATER = "Saving your direction arrives with the next update of Little Hero App. The cartoon plays as usual."


def _table():
    try:
        return app_tables.cartoons
    except AttributeError:  # table not created yet (Schema Mismatch not accepted)
        return None


def available():
    return _table() is not None


def _row(book):
    t = _table()
    if t is None or book is None:
        return None
    return t.get(book=book)  # a database error raises: callers must not read it as "none yet" and add a duplicate


def _num(v, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("not a number")
    if v != v:  # NaN
        raise ValueError("not a number")
    return round(max(lo, min(hi, float(v))), 2)


def _pick(v, allowed, default):
    return v if v in allowed else default


def clean_shot(s):
    """One scene's direction. Unknown words fall back to automatic; a path is [[seconds, x, y], ...] in picture units
    (the picture is 1000 x 700), sorted by time, at most MAX_POINTS points."""
    if not isinstance(s, dict):
        return None
    out = {"act": _pick(s.get("act"), ACTS, "auto"), "cam": _pick(s.get("cam"), CAMS, "auto"),
           "fx": _pick(s.get("fx"), FXS, "auto"), "tr": _pick(s.get("tr"), TRS, "auto")}
    say = C.text(s.get("say") or "", MAX_SAY)
    if say:
        out["say"] = say
    path = s.get("path")
    if isinstance(path, list) and path:
        pts = []
        for p in path[:MAX_POINTS]:
            if not isinstance(p, (list, tuple)) or len(p) != 3:
                raise ValueError("bad point")
            pts.append([_num(p[0], 0, 60), _num(p[1], -200, 1200), _num(p[2], -100, 900)])
        pts.sort(key=lambda p: p[0])
        out["path"] = pts
    if all(out[k] == "auto" for k in ("act", "cam", "fx", "tr")) and "say" not in out and "path" not in out:
        return None  # nothing chosen: automatic
    return out


def clean_direction(d, pages):
    """The whole direction, or raises ValueError. pages = how many story pages the book has."""
    if not isinstance(d, dict):
        raise ValueError("not a direction")
    shots = {}
    raw = d.get("shots") or {}
    if not isinstance(raw, dict) or len(raw) > MAX_SHOTS:
        raise ValueError("bad scenes")
    for k, v in raw.items():
        try:
            i = int(k)
        except (TypeError, ValueError):
            raise ValueError("bad scene number")
        if i < 0 or i >= pages:
            continue
        s = clean_shot(v)
        if s:
            shots[str(i)] = s
    return {"v": 1, "shape": _pick(d.get("shape"), SHAPES, "wide"), "music": _pick(d.get("music"), MUSIC, MUSIC[0]),
            "narrator": _pick(d.get("narrator"), NARRATORS, "mine"), "captions": d.get("captions") is not False,
            "sfx": d.get("sfx") is not False, "shots": shots}


def direction_for(book):
    """The saved direction of a book (a plain dict), or None (automatic, or no cartoons table yet)."""
    try:
        r = _row(book)
        return dict(r["direction"]) if r is not None and r["direction"] else None
    except Exception as e:
        print("direction_for failed: %r" % (e,))
        return None


def delete_for(book):
    """Called before a book is deleted (book, hero, written story, demo data)."""
    r = _row(book)  # raises on a database error, so the book is not removed while this row stays behind
    if r is not None:
        r.delete()


def _story_pages(r):
    s = Stories.get(r["story"])
    return len(Stories.full(s)["text"]) if s else 0


def _can_watch(r, me):
    return r is not None and (r["is_demo"] or (me is not None and r["owner"] == me))


def _cartoon_dict(r, me, heroes):
    s = Stories.get(r["story"])
    h = r["hero"]
    key = h.get_id()
    if key not in heroes:
        heroes[key] = Heroes.hero_dict(h, books=0)
    mine = me is not None and r["owner"] == me and not r["is_demo"]
    return {"id": r.get_id(), "story": Stories.meta(s), "hero": heroes[key], "demo": bool(r["is_demo"]), "mine": mine,
            "directed": bool(mine and direction_for(r)), "created": C.iso(r["created"]), "look3d": _look3d(r)}


def _look3d(r):
    """The book's own 3D-or-drawings choice (Books.look3d; not chosen = 3D)."""
    try:
        return r["look3d"] is not False
    except Exception:
        return True


def _list(rows, me):
    heroes, out = {}, []
    for r in rows:
        if r["hero"] is None or Stories.get(r["story"]) is None:
            continue
        out.append(_cartoon_dict(r, me, heroes))
    return out


@anvil.server.callable
def get_cartoons():
    """The Cartoons page: every one of your books is a cartoon; the example books play for everyone."""
    from . import DemoData
    DemoData.ensure_loaded()
    me = C.me()
    mine = _list(app_tables.books.search(tables.order_by("created", ascending=False), owner=me, is_demo=False), me) if me else []
    return C.ok(mine=mine, examples=_list(app_tables.books.search(tables.order_by("created"), is_demo=True), me),
                heroes=Heroes.mine(me) if me else [], saving=available())


@anvil.server.callable
def get_cartoon(book_id):
    """One cartoon to watch (and, for the owner, to direct): the book, its story text, the owner's recorded voice and
    the saved direction (None = automatic)."""
    me = C.me()
    r = C.row_by_id(app_tables.books, book_id)
    if not _can_watch(r, me):
        return C.fail("That cartoon isn't on your shelf.")
    s = Stories.get(r["story"])
    if s is None or r["hero"] is None:
        return C.fail("That cartoon can't be opened any more.")
    c = _cartoon_dict(r, me, {})
    c["dedication"] = r["dedication"] or ""
    c["voice"] = Voice.voice_for(r) if c["mine"] else {}
    c["direction"] = direction_for(r) if c["mine"] else None
    c["saving"] = available()
    return C.ok(cartoon=c, story=Stories.full(s))


@anvil.server.callable(require_user=True)
def save_cartoon(book_id, direction):
    """Save how the owner directed their book's cartoon. Returns the cleaned direction."""
    me = C.require_user()
    r = C.row_by_id(app_tables.books, book_id)
    if r is None or r["owner"] != me or r["is_demo"]:
        return C.fail("You can only direct cartoons of your own books.")
    try:
        d = clean_direction(direction, _story_pages(r))
    except (ValueError, TypeError):
        return C.fail("That direction couldn't be saved. Please try again.")
    t = _table()
    if t is None:
        return C.fail(LATER)
    row = _row(r)
    if row is None:
        t.add_row(book=r, owner=me, direction=d, created=C.now(), updated=C.now())
    else:
        row.update(direction=d, updated=C.now())
    return C.ok(direction=d)


@anvil.server.callable(require_user=True)
def reset_cartoon(book_id):
    """Back to the automatic cartoon: the saved direction goes."""
    me = C.require_user()
    r = C.row_by_id(app_tables.books, book_id)
    if r is None or r["owner"] != me or r["is_demo"]:
        return C.fail("You can only direct cartoons of your own books.")
    delete_for(r)
    return C.ok()
