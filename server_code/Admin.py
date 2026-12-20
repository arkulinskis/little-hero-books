"""Admin page callables: overview, users (make admin, disable), demo data. Admins only.
Feedback admin calls live in Feedback.py."""
import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import DemoData, Feedback, Stories, UserStories


@anvil.server.callable(require_user=True)
def admin_overview():
    C.require_admin()
    return {"users": len([u for u in app_tables.users.search() if not u["is_demo"]]),
            "admins": len(app_tables.users.search(is_admin=True)),
            "feedback_new": Feedback.new_count(),
            "heroes": len(app_tables.heroes.search(is_demo=False)),
            "books": len(app_tables.books.search(is_demo=False)),
            "shared": len([b for b in app_tables.books.search(is_demo=False) if b["share_key"]]),
            "written": UserStories.count_all(),
            "demo": {"state": DemoData.state(), "counts": DemoData.counts()}}


@anvil.server.callable(require_user=True)
def admin_library():
    """The story library with how many real books each story has become."""
    C.require_admin()
    made = {}
    reads = {}
    for b in app_tables.books.search(is_demo=False):
        made[b["story"]] = made.get(b["story"], 0) + 1
        reads[b["story"]] = reads.get(b["story"], 0) + (b["times_read"] or 0)
    rows = []
    for s in Stories.STORIES:
        m = Stories.meta(s)
        m["made"], m["reads"] = made.get(s["key"], 0), reads.get(s["key"], 0)
        rows.append(m)
    return {"stories": rows}


def _user(u):
    return {"id": u.get_id(), "email": u["email"], "name": C.name_of(u), "is_admin": C.is_admin(u),
            "enabled": u["enabled"] is not False, "joined": C.iso(u["signed_up"]), "last_seen": C.iso(u["last_seen"])}


@anvil.server.callable(require_user=True)
def list_users(query=None):
    C.require_admin()
    query = C.text(query, 80).lower()
    rows = [u for u in app_tables.users.search(tables.order_by("signed_up", ascending=False)) if not u["is_demo"]]
    if query:
        rows = [u for u in rows if query in (u["email"] or "").lower() or query in (u["display_name"] or "").lower()]
    return {"users": [_user(u) for u in rows[:200]], "total": len(rows)}


@anvil.server.callable(require_user=True)
def set_admin(user_id, flag):
    me = C.require_admin()
    u = C.row_by_id(app_tables.users, user_id)
    if u is None:
        return C.fail("That account no longer exists.")
    if u == me and not flag:
        return C.fail("You can't remove your own admin rights.")
    u["is_admin"] = bool(flag)
    return C.ok(user=_user(u))


@anvil.server.callable(require_user=True)
def set_enabled(user_id, flag):
    me = C.require_admin()
    u = C.row_by_id(app_tables.users, user_id)
    if u is None:
        return C.fail("That account no longer exists.")
    if u == me:
        return C.fail("You can't disable your own account.")
    u["enabled"] = bool(flag)
    return C.ok(user=_user(u))


@anvil.server.callable(require_user=True)
def demo_load():
    C.require_admin()
    DemoData.load()
    return C.ok(demo={"state": DemoData.state(), "counts": DemoData.counts()})


@anvil.server.callable(require_user=True)
def demo_remove():
    C.require_admin()
    DemoData.remove()
    return C.ok(demo={"state": DemoData.state(), "counts": DemoData.counts()})


# ---- Site frame (2026-12-20): the see-through seasonal frame (theme/assets/site-frame.js) laid over every page.
FRAME_STYLES = ("christmas",)
FRAME_WHO = ("off", "admins", "season", "everyone")  # season = everyone, 15 Nov to 31 Dec only (the browser's date)


def _frame():
    v = C.get_setting("site_frame") or {}
    return {"style": v.get("style") if v.get("style") in FRAME_STYLES else "christmas",
            "who": v.get("who") if v.get("who") in FRAME_WHO else "off",
            "snow": v.get("snow", True) is not False}


@anvil.server.callable
def site_frame():
    """The frame setting, read once when the app starts (startup.py). Everyone may read it: the browser decides
    whether to show it (admins-only preview, in season)."""
    return _frame()


@anvil.server.callable(require_user=True)
def admin_set_site_frame(who=None, snow=None, style=None):
    C.require_admin()
    f = _frame()
    if who is not None:
        if who not in FRAME_WHO:
            return C.fail("Unknown choice.")
        f["who"] = who
    if style is not None:
        if style not in FRAME_STYLES:
            return C.fail("Unknown frame.")
        f["style"] = style
    if snow is not None:
        f["snow"] = bool(snow)
    C.set_setting("site_frame", f)
    return C.ok(frame=f)
