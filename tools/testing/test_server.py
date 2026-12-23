"""Server tests against the strict mock of Anvil (tools/testing/mock).

    python tools/testing/test_server.py          -> prints ALL OK, or the first failure   (no -I: reads anvil.yaml)

call(name, ...) runs a server function the way the browser does: by name, with require_user enforced,
and the reply must be JSON (a datetime or a row in a reply fails here, like it would break the page).
Add tests for every new server function: the happy path, bad input, and someone who isn't allowed.
"""
import datetime as dt
import importlib
import json
import os
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
_tmp = pathlib.Path(tempfile.mkdtemp())
shutil.copytree(PROJECT / "server_code", _tmp / "app")
(_tmp / "app" / "__init__.py").write_text("")
os.environ["ANVIL_APP_YAML"] = str(PROJECT / "anvil.yaml")  # the mock's tables follow the app's own schema
sys.path[:0] = [str(HERE / "mock"), str(_tmp)]
import anvil.server  # noqa: E402
import anvil.users  # noqa: E402
import anvil.secrets  # noqa: E402
anvil.secrets.SECRETS["admin_emails"] = "admin@example.com"  # the App Secret, faked
from anvil.tables import app_tables as T  # noqa: E402

M = {p.stem: importlib.import_module("app." + p.stem) for p in sorted((PROJECT / "server_code").glob("*.py"))}
now = dt.datetime.now(dt.timezone.utc)


def call(name, *args):
    r = anvil.server.call(name, *args)
    json.dumps(r)  # strict: must be JSON-able
    return r


def as_user(row):
    anvil.users.CURRENT[0] = row
    anvil.server.session.use(row.get_id() if row is not None else None)


def denied(name, *args):
    try:
        call(name, *args)
    except anvil.server.PermissionDenied:
        return True
    return False


def ok(r, msg=""):
    assert isinstance(r, dict) and r.get("ok"), (msg, r)
    return r


def bad(r, msg=""):
    assert isinstance(r, dict) and r.get("ok") is False and r.get("error"), (msg, r)
    return r


def person(email, name=None, **kw):
    return T.users.add_row(email=email, enabled=True, signed_up=now, display_name=name, **kw)


# ---------------------------------------------------------------------------------- accounts
admin = person("admin@example.com", "The Admin")
ana = person("ana@example.com", "Ana")
bob = person("bob@example.com")

as_user(None)
assert call("get_me") is None
assert denied("update_profile", "X")
as_user(admin)
assert call("get_me")["is_admin"] is True, "ADMIN_EMAILS become admins on first sign-in"
as_user(ana)
me = call("get_me")
assert me["name"] == "Ana" and me["is_admin"] is False
assert ana["last_seen"] is not None
as_user(bob)
assert call("get_me")["name"] == "Bob", "a name comes from the email when none is set"
bad(call("update_profile", " x "))
assert ok(call("update_profile", "  Bob   Stone "))["me"]["name"] == "Bob Stone"

# ---------------------------------------------------------------------------------- feedback
as_user(None)
bad(call("submit_feedback", "bug", "hi"))
ok(call("submit_feedback", "bug", "The button is broken", "guest@example.com", {"page": "#home", "evil": "x" * 9999}))
fb = T.feedback.search()[0]
assert fb["name"] == "Guest" and fb["email"] == "guest@example.com" and "evil" not in fb["context"] and fb["status"] == "new"
for i in range(4):
    ok(call("submit_feedback", "idea", "Idea number %d" % i))
bad(call("submit_feedback", "idea", "One too many this hour"), "rate limit")
as_user(ana)
ok(call("submit_feedback", "nonsense-kind", "Signed-in feedback"))
assert T.feedback.get(message="Signed-in feedback")["kind"] == "other"
assert denied("list_feedback")
as_user(admin)
lst = call("list_feedback")
assert lst["counts"]["new"] == 6 and len(lst["items"]) == 6
fid = lst["items"][0]["id"]
ok(call("set_feedback_status", fid, "done", "Fixed it"))
assert call("list_feedback", "done")["items"][0]["note"] == "Fixed it"
bad(call("set_feedback_status", fid, "weird"))
bad(call("set_feedback_status", "nope", "done"))
ok(call("delete_feedback", fid))
assert len(call("list_feedback")["items"]) == 5

# ---------------------------------------------------------------------------------- admin
as_user(ana)
for fn, args in [("admin_overview", ()), ("list_users", ()), ("set_admin", (bob.get_id(), True)), ("demo_load", ()), ("demo_remove", ())]:
    assert denied(fn, *args), fn
as_user(admin)
ov = call("admin_overview")
assert ov["users"] == 3 and ov["admins"] == 1 and ov["feedback_new"] == 5
assert len(call("list_users")["users"]) == 3 and len(call("list_users", "bob")["users"]) == 1
ok(call("set_admin", bob.get_id(), True))
assert bob["is_admin"] is True
bad(call("set_admin", admin.get_id(), False), "can't remove your own admin")
ok(call("set_enabled", bob.get_id(), False))
assert bob["enabled"] is False
bad(call("set_enabled", admin.get_id(), False))
ok(call("set_enabled", bob.get_id(), True))
ok(call("set_admin", bob.get_id(), False))
assert bob["is_admin"] is False

# site frame (Admin -> Site frame): anyone reads it, only admins change it
as_user(None)
assert call("site_frame") == {"style": "christmas", "who": "off", "snow": True}
as_user(ana)
assert denied("admin_set_site_frame", "everyone")
as_user(admin)
assert ok(call("admin_set_site_frame", "admins"))["frame"]["who"] == "admins"
assert ok(call("admin_set_site_frame", None, False))["frame"] == {"style": "christmas", "who": "admins", "snow": False}
bad(call("admin_set_site_frame", "nobody-knows"))
bad(call("admin_set_site_frame", None, None, "halloween"))
as_user(None)
assert call("site_frame")["who"] == "admins"

# ---------------------------------------------------------------------------------- the stories
import re  # noqa: E402
St = M["Stories"]
MORE = M["StoriesMore"].STORIES_MORE if "StoriesMore" in M else []
assert len(St.STORIES) == 19 + len(MORE) and len({s["key"] for s in St.STORIES}) == len(St.STORIES)
assert len([s for s in St.STORIES if s.get("original")]) >= 3
for s in St.STORIES:
    assert 8 <= len(s["pages"]) <= 11, s["key"]
    assert 220 <= St.words(s) <= (700 if s.get("verse") else 650), (s["key"], St.words(s))
    assert set(re.findall(r"\{(\w+)\}", " ".join(s["pages"]) + s["title"])) <= St.TOKENS, s["key"]
    assert "{name}" in s["title"] and ("public domain" in s["source"] or (s.get("original") and "brand-new" in s["source"]))
bad(call("get_story", "nope"))
bad(call("get_story", None))
assert len(ok(call("get_story", "bears"))["story"]["text"]) == 9

# ---------------------------------------------------------------------------------- library + demo data (guests)
DD = M["DemoData"]
as_user(None)
lib = call("get_library")
assert DD.state() == "loaded", "demo loads on first visit"
assert len(lib["stories"]) == len(St.STORIES) and lib["mine"] == [] and lib["heroes"] == [] and len(lib["examples"]) == len(DD.DEMO_HEROES)
assert denied("get_shelf") and denied("save_hero", None, "X", "she", {}) and denied("make_book", "x", "bears")
ex = lib["examples"][0]
assert ok(call("get_hero", ex["id"]))["mine"] is False, "example heroes can be copied by anyone"
demo_book = T.books.search(is_demo=True)[0]
gb = ok(call("get_book", demo_book.get_id()))
assert gb["book"]["demo"] and not gb["book"]["mine"] and gb["book"]["share_key"] is None

# ---------------------------------------------------------------------------------- heroes
as_user(ana)
bad(call("save_hero", None, " ", "she", {"hair": "curly"}), "needs a name")
bad(call("save_hero", None, "Mila", "it", {"hair": "curly"}), "pronoun must be she/he/they")
bad(call("save_hero", None, "Mila", "she", "not a dict"))
bad(call("save_hero", None, "Mila", "she", {"evil": "x"}), "an empty look after cleaning is refused")
mila = ok(call("save_hero", None, "  Mila  ", "she", {"hair": "curly", "skin": "s3", "evil": "x", "hairColor": "<script>", "cheeks": True}))["hero"]
assert mila["name"] == "Mila" and "evil" not in mila["look"] and "hairColor" not in mila["look"] and mila["look"]["cheeks"] is True
# the newer choices (ages, face paint, head coverings) are kept
nu = ok(call("save_hero", mila["id"], "Mila", "she", {"size": "a12", "mark": "stars", "hat": "hijab", "hair": "curlylong", "outfit": "astro"}))["hero"]
assert nu["look"] == {"size": "a12", "mark": "stars", "hat": "hijab", "hair": "curlylong", "outfit": "astro"}, nu["look"]
ok(call("save_hero", mila["id"], "Mila Rose", "she", {"hair": "bob"}))
h = ok(call("get_hero", mila["id"]))
assert h["hero"]["name"] == "Mila Rose" and h["mine"] and h["hero"]["look"] == {"hair": "bob"}
bad(call("save_hero", ex["id"], "Mine now", "she", {"hair": "bob"}), "example heroes can't be edited")
as_user(bob)
bad(call("get_hero", mila["id"]), "heroes are private")
bad(call("save_hero", mila["id"], "Hack", "he", {"hair": "bob"}))
bad(call("delete_hero", mila["id"]))
assert call("get_library")["heroes"] == []

# ---------------------------------------------------------------------------------- books
as_user(ana)
bad(call("make_book", mila["id"], "nope"))
bad(call("make_book", ex["id"], "bears"), "books star your own heroes")
b = ok(call("make_book", mila["id"], "bears", "For Mila"))["book"]
assert b["mine"] and b["story"]["key"] == "bears" and b["dedication"] == "For Mila" and not b["shared"] and b["hero"]["name"] == "Mila Rose"
again = ok(call("make_book", mila["id"], "bears", ""))
assert again["existed"] and again["book"]["id"] == b["id"] and again["book"]["dedication"] == "For Mila", "the same book isn't made twice"
ok(call("make_book", mila["id"], "pea"))
shelf = call("get_shelf")
assert len(shelf["books"]) == 2 and shelf["stats"]["books"] == 2 and len(shelf["heroes"]) == 1 and shelf["heroes"][0]["books"] == 2
assert len(shelf["examples"]) == len(DD.DEMO_BOOKS) + 1 and all(x["demo"] and not x["mine"] for x in shelf["examples"])
assert len(ok(call("get_book", b["id"]))["story"]["text"]) == 9
ok(call("book_read", b["id"]))
ok(call("book_read", b["id"]))
assert call("get_book", b["id"])["book"]["times_read"] == 2 and call("get_shelf")["stats"]["reads"] == 2
assert ok(call("update_book", b["id"], "  Love you  "))["book"]["dedication"] == "Love you"
sh = ok(call("share_book", b["id"], True))["book"]
key = sh["share_key"]
assert key and sh["shared"]
as_user(None)
shared = ok(call("get_shared_book", key))
assert shared["book"]["hero"]["name"] == "Mila Rose" and "id" not in shared["book"]["hero"] and shared["book"]["share_key"] is None
assert "ana@example.com" not in json.dumps(shared) and len(shared["story"]["text"]) == 9
bad(call("get_shared_book", "short"))
bad(call("get_shared_book", "x" * 20))
bad(call("get_shared_book", None))
bad(call("get_book", b["id"]), "books are private")
as_user(bob)
bad(call("get_book", b["id"]))
bad(call("update_book", b["id"], "x"))
bad(call("share_book", b["id"], True))
bad(call("delete_book", b["id"]))
assert call("get_shelf")["books"] == []
ok(call("book_read", b["id"]))
as_user(ana)
assert call("get_book", b["id"])["book"]["times_read"] == 2, "someone else's read doesn't count"
ok(call("share_book", b["id"], False))
as_user(None)
bad(call("get_shared_book", key), "a link that was turned off stops working")

# ---------------------------------------------------------------------------------- Email it (EmailBook.py)
import anvil  # noqa: E402
import anvil.email  # noqa: E402
EB = M["EmailBook"]
OUT = anvil.email.OUTBOX
assert EB.parse_addresses(" a@x.com; B@y.org\nA@X.com, nope ") == (["a@x.com", "B@y.org"], ["nope"])
jpg = anvil.BlobMedia("image/jpeg", b"\xff\xd8\xff" + b"x" * 5000, name="cover.jpg")
assert denied("email_book", b["id"], "g@example.com", "Ana")
as_user(bob)
bad(call("email_book", b["id"], "g@example.com", "Bob"), "only the owner emails a book")
as_user(ana)
bad(call("email_book", b["id"], "", "Ana"))
bad(call("email_book", b["id"], "grandma@example", "Ana"), "a bad address is named")
bad(call("email_book", b["id"], "g@example.com", "   "), "a name is needed")
bad(call("email_book", b["id"], ", ".join("p%d@example.com" % i for i in range(6)), "Ana"), "5 at a time")
bad(call("email_book", b["id"], "g@example.com", "Ana", "", False, anvil.BlobMedia("text/html", b"<x>")), "only pictures")
assert not T.books.get_by_id(b["id"])["share_key"] and not OUT
r = ok(call("email_book", b["id"], "grandma@example.com, Grandpa@Example.com", "Ana", "Read it\n<b>tonight</b>!", False, jpg))
assert r["sent"] == 2 and r["left"] == 23 and r["share_key"] == T.books.get_by_id(b["id"])["share_key"]
assert [m["to"] for m in OUT] == ["grandma@example.com", "Grandpa@Example.com"], "one email each, nobody sees the others"
m = OUT[0]
assert m["subject"] == "Ana sent you a book: Mila Rose and the Three Bears" and m["from_name"] == "Ana via Little Hero App"
assert "#read/" + r["share_key"] in m["text"] and "#read/" + r["share_key"] in m["html"]
assert "&lt;b&gt;tonight&lt;/b&gt;" in m["html"] and "<b>tonight" not in m["html"], "the note is escaped"
assert m["inline_attachments"]["cover"] is jpg and 'src="cid:cover"' in m["html"]
assert "ana@example.com" not in m["text"] + m["html"], "the sender's email stays private unless they tick the box"
ok(call("get_shared_book", r["share_key"]))
del OUT[:]
ok(call("email_book", b["id"], "aunt@example.com", "Ana", "", True))
assert "ana@example.com" in OUT[0]["text"] and "cid:cover" not in OUT[0]["html"], "reply address shown; no cover is fine"
assert sorted(x["recipients"] for x in T.book_emails.search(sender=ana)) == [1, 2]
assert "aunt@example.com" not in json.dumps([dict(x) for x in T.book_emails.search()], default=str), "addresses aren't kept"
assert ok(call("email_book", b["id"], ", ".join("q%d@example.com" % i for i in range(5)), "Ana"))["left"] == 17
T.book_emails.add_row(sender=ana, sent=now, recipients=16)
e = bad(call("email_book", b["id"], "x1@example.com, x2@example.com", "Ana"), "25 people a day")
assert "1 left" in e["error"], e
old = EB.anvil.email.send
EB.anvil.email.send = lambda **kw: (_ for _ in ()).throw(RuntimeError("quota"))
for x in T.book_emails.search(sender=ana):
    x.delete()
bad(call("email_book", b["id"], "x@example.com", "Ana"), "a send that fails is an error, not a success")
EB.anvil.email.send = old
del OUT[:]
ok(call("share_book", b["id"], False))
as_user(None)

# ---------------------------------------------------------------------------------- recorded voice (Voice.py)
import anvil  # noqa: E402
V = M["Voice"]
snd = lambda n=3000, t="audio/webm;codecs=opus": anvil.BlobMedia(t, (bytes(range(256)) * (n // 256 + 1))[:n], name="rec")
as_user(ana)
assert call("get_book", b["id"])["book"]["voice"] == {}
r = ok(call("save_voice", b["id"], 2, snd(), 4.26))
assert r["page"] == 2 and list(r["voice"]) == ["2"] and r["voice"]["2"]["seconds"] == 4.3
k1 = r["voice"]["2"]["key"]
row = T.voice_pages.get(key=k1)
assert row["audio"].content_type == "audio/webm", "codecs are dropped from the stored type"
r = ok(call("save_voice", b["id"], 2, snd(5000, "audio/mp4"), 6))
assert len(T.voice_pages.search(book=T.books.get_by_id(b["id"]), page=2)) == 1 and r["voice"]["2"]["key"] != k1, "redo replaces the page"
k2 = r["voice"]["2"]["key"]
ok(call("save_voice", b["id"], 0, snd(), 2))
ok(call("save_voice", b["id"], 11, snd(), 2))
bad(call("save_voice", b["id"], 12, snd(), 2), "past The End")
bad(call("save_voice", b["id"], -1, snd(), 2))
bad(call("save_voice", b["id"], 2.5, snd(), 2))
bad(call("save_voice", b["id"], True, snd(), 2))
bad(call("save_voice", b["id"], "2", snd(), 2))
bad(call("save_voice", b["id"], 3, "not media", 2))
bad(call("save_voice", b["id"], 3, anvil.BlobMedia("image/png", b"x" * 3000), 2), "only sound")
bad(call("save_voice", b["id"], 3, snd(50), 2), "empty recording")
bad(call("save_voice", b["id"], 3, snd(V.MAX_BYTES + 10), 2), "too big")
assert ok(call("save_voice", b["id"], 3, snd(), "x"))["voice"]["3"]["seconds"] == 0
assert ok(call("save_voice", b["id"], 4, snd(3000, "video/webm"), 9999))["voice"]["4"]["seconds"] == V.MAX_SECONDS
assert T.voice_pages.get(key=call("get_book", b["id"])["book"]["voice"]["4"]["key"])["audio"].content_type == "audio/webm"
assert sorted(call("get_book", b["id"])["book"]["voice"]) == ["0", "11", "2", "3", "4"]
ok(call("delete_voice", b["id"], 3))
ok(call("delete_voice", b["id"], 4))
bad(call("delete_voice", b["id"], 40))
assert sorted(ok(call("delete_voice", b["id"], 0))["voice"]) == ["11", "2"]
# the audio endpoint: whole file, byte ranges (Safari), unknown keys
ep = anvil.server.ENDPOINTS["/voice/:key"]
anvil.server.request.headers = {}
res = ep(key=k2)
assert res.status == 200 and res.headers["Content-Type"] == "audio/mp4" and res.body.length == T.voice_pages.get(key=k2)["audio"].length
anvil.server.request.headers = {"range": "bytes=0-99"}
res = ep(key=k2)
assert res.status == 206 and res.body.length == 100 and res.headers["Content-Range"].startswith("bytes 0-99/")
anvil.server.request.headers = {"range": "bytes=-10"}
assert ep(key=k2).body.length == 10
anvil.server.request.headers = {"range": "bytes=999999-"}
assert ep(key=k2).status == 416
anvil.server.request.headers = {"if-none-match": '"%s"' % k2}
assert ep(key=k2).status == 304, "the browser's copy is still good"
anvil.server.request.headers = {}
assert ep(key=k2).headers["Cache-Control"] == "private, no-cache"
assert ep(key=k1).status == 404, "a replaced recording's address is gone"
assert ep(key="short").status == 404 and ep(key="../../etc/passwd-xxxxxxxxxxxxxxx").status == 404
# family link: the visitor gets the voice; turning the link off (or a new link) changes the audio addresses
sh2 = ok(call("share_book", b["id"], True))["book"]
as_user(None)
fam = ok(call("get_shared_book", sh2["share_key"]))["book"]["voice"]
assert sorted(fam) == ["11", "2"] and fam["2"]["key"] != k2, "a new family link means new audio addresses"
assert ep(key=k2).status == 404 and ep(key=fam["2"]["key"]).status == 200
assert denied("save_voice", b["id"], 2, snd(), 2) and denied("delete_voice", b["id"], 2)
as_user(bob)
bad(call("save_voice", b["id"], 2, snd(), 2), "someone else's book")
bad(call("delete_voice", b["id"], 2))
bad(call("delete_voice", b["id"]))
assert len(T.voice_pages.search()) == 2
as_user(ana)
ok(call("share_book", b["id"], False))
assert ep(key=fam["2"]["key"]).status == 404, "turning the family link off stops the old audio addresses"
demo_book = T.books.search(is_demo=True)[0]
bad(call("save_voice", demo_book.get_id(), 2, snd(), 2), "example books can't be recorded")
assert ok(call("delete_voice", b["id"]))["voice"] == {} and not T.voice_pages.search(), "delete all"
ok(call("save_voice", b["id"], 5, snd(), 3))  # removed with the hero below

# ---------------------------------------------------------------------------------- painted edition (Painting.py)
import hashlib  # noqa: E402
import hmac  # noqa: E402
import anvil.http as H  # noqa: E402
import anvil.secrets as S  # noqa: E402
P = M["Painting"]
API = P.DEFAULT_API
P.CHECK_EVERY = 0  # check the studio on every call in the tests
JOBS = {}
STUDIO = {"down": False, "n": 0}


def fake_studio(url, method, data):
    """A tiny Image Enhancer: jobs in JOBS, statuses changed by the test."""
    if STUDIO["down"]:
        raise H.HttpError(503, json.dumps({"ok": False, "error": "Image Enhancer is restarting."}))
    path = url[len(API):]
    if path == "/jobs" and method == "POST":
        body = json.loads(data)
        if body["style"] == "nope":
            raise H.HttpError(400, json.dumps({"ok": False, "error": "Unknown style."}))
        STUDIO["n"] += 1
        jid = "job_%04d" % STUDIO["n"]
        JOBS[jid] = {"id": jid, "status": "queued", "style": body["style"], "fidelity": body["fidelity"],
                     "ref": body.get("ref"), "callback": body.get("callback_url"), "prompt": body.get("prompt"),
                     "format": body.get("format"), "size": body.get("size"), "image_len": len(body["image"]), "seed": body.get("seed"),
                     "image_sha": __import__("hashlib").sha1(__import__("base64").b64decode(body["image"])).hexdigest(),
                     "eta_at": (now + dt.timedelta(minutes=5)).isoformat(), "error": None}
        return json.dumps({"ok": True, "job": JOBS[jid]})
    if path.startswith("/jobs?status=open"):
        return json.dumps({"ok": True, "jobs": [j for j in JOBS.values() if j["status"] in ("queued", "working")]})
    if path == "/queue":
        return json.dumps({"ok": True, "pc_online": True, "paused": False, "queue_length": 2, "average_seconds": 45,
                           "eta_new_job_seconds": 120})
    parts = path.split("?")[0].split("/")  # ["", "jobs", id, ...]
    jid = parts[2] if len(parts) > 2 else ""
    if jid not in JOBS:
        raise H.HttpError(404, json.dumps({"ok": False, "error": "No job %s for this key." % jid}))
    if path.endswith("/result"):
        return anvil.BlobMedia("image/jpeg", b"\xff\xd8\xff" + jid.encode() * 200, name="result.jpg")
    if path.endswith("/cancel"):
        JOBS[jid]["status"] = "cancelled"
    return json.dumps({"ok": True, "job": JOBS[jid]})


H.REPLIES[API] = fake_studio
def png(n=4000, t="image/png", w=1216, h=851, tag=b""):
    """A picture shaped like the app's vector drawing of a page: a PNG header with its size (IHDR), then filler."""
    head = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + w.to_bytes(4, "big") + h.to_bytes(4, "big") + tag
    return anvil.BlobMedia(t, (head + bytes(range(256)) * (n // 256 + 1))[:max(n, len(head))], name="p.png")



as_user(ana)
bk = b["id"]
bk_row = T.books.get_by_id(bk)
assert call("get_book", bk)["book"]["paint"] == {} and call("get_book", bk)["book"]["paint_state"] is None
# the studio isn't set up yet: the dialog says so, nothing is sent
info = ok(call("paint_info", bk))
assert info["ready"] is False and info["queue"] is None and len(info["styles"]) == 6 and info["pages"] == 12
bad(call("paint_page", bk, 0, "kids_book", png()), "no key yet")
S.SECRETS["image_enhancer_key"] = "ie_test_key"
info = ok(call("paint_info", bk))
assert info["ready"] and info["queue"]["online"] and info["queue"]["waiting"] == 2 and info["state"] is None
# bad input and people who aren't allowed
bad(call("paint_page", bk, 12, "kids_book", png()), "past The End")
bad(call("paint_page", bk, -1, "kids_book", png()))
bad(call("paint_page", bk, "1", "kids_book", png()))
bad(call("paint_page", bk, 1, "realistic", png()), "only the picture-book styles")
bad(call("paint_page", bk, 1, "kids_book", "not media"))
bad(call("paint_page", bk, 1, "kids_book", png(t="text/html")), "only pictures")
bad(call("paint_page", bk, 1, "kids_book", png(100)), "too small")
# only the book's own vector drawing can be the base: not a painted JPEG, not a sample picture (800 x 560), no other size
bad(call("paint_page", bk, 1, "kids_book", png(t="image/jpeg")), "a JPEG (a painted picture) is never a base")
bad(call("paint_page", bk, 1, "kids_book", png(w=800, h=560)), "a style sample is never a base")
bad(call("paint_page", bk, 1, "kids_book", png(w=1215, h=851)), "only the drawing's own sizes")
bad(call("paint_page", bk, 1, "kids_book", anvil.BlobMedia("image/png", b"\xff\xd8\xff" + b"x" * 4000)), "not really a PNG")
assert P.png_size(png(w=1024, h=1024).get_bytes()) == (1024, 1024)
bad(call("paint_page", bk, 1, "kids_book", png(P.MAX_BYTES + 10)), "too big")
bad(call("paint_page", T.books.search(is_demo=True)[0].get_id(), 1, "kids_book", png()), "example books can't be painted")
as_user(bob)
for fn, args in (("paint_info", (bk,)), ("paint_page", (bk, 0, "kids_book", png())), ("paint_status", (bk,)), ("paint_remove", (bk,))):
    bad(call(fn, *args), "someone else's book: " + fn)
as_user(None)
assert denied("paint_info", bk) and denied("paint_page", bk, 0, "kids_book", png()) and denied("paint_status", bk)
assert not T.paintings.search() and not JOBS
# send every page; no webhook secret yet = no callback address
as_user(ana)
for i in range(12):
    r = ok(call("paint_page", bk, i, "kids_book", png()))
    assert r["page"] == i and r["status"] == "queued", r
assert len(JOBS) == 12 and all(j["fidelity"] == "strict" and j["callback"] is None and j["format"] == "jpeg" for j in JOBS.values())
assert JOBS["job_0001"]["ref"] == "lhb:%s:0" % bk and "Add nothing new" in JOBS["job_0001"]["prompt"]
hero_now = bk_row["hero"]
assert JOBS["job_0001"]["prompt"].startswith(P.hero_words(hero_now["look"], "she")) and "The child is a girl" in JOBS["job_0001"]["prompt"], \
    "the hero in words comes first"
assert all("glass" not in j["prompt"].lower() for j in JOBS.values()), "a child without glasses: glasses are never mentioned"
assert "glass" not in P.PROMPT.lower() and not any("glass" in t.lower() for t in P.STYLE_EXTRA.values())
# each page also carries its own words (2026-12-08), filled in for the hero, after the hero and rules
hero_name = hero_now["name"]
for j in JOBS.values():
    core, _, scene = j["prompt"].partition("What this picture shows, in the words that go with it")
    assert scene and len(core.strip()) <= P.CORE_PROMPT and len(j["prompt"]) <= P.MAX_PROMPT, j["prompt"]
    assert "{" not in j["prompt"] and "do not write any of these words" in scene and hero_name + " is the child" in scene
assert "The cover picture of the story %s and the Three Bears" % hero_name in JOBS["job_0001"]["prompt"]
assert "A portrait of %s" % hero_name in JOBS["job_0002"]["prompt"]
assert "at the edge of a sunny wood" in JOBS["job_0003"]["prompt"] and JOBS["job_0003"]["prompt"].endswith("”")
assert ("Just then, %s came skipping" % hero_name) in JOBS["job_0004"]["prompt"] and " her favourite song" in JOBS["job_0004"]["prompt"]
assert "%s waves goodbye" % hero_name in JOBS["job_0012"]["prompt"]
assert P.page_words(bk_row, 12) == "" and P.page_words(bk_row, None) == "" and P.prompt_for(bk_row, "comic") ==     P.prompt_for(bk_row, "comic", 99), "no page (or a page past the end) = no page words"
# every pass starts from the drawing that was sent: the studio got exactly those bytes; one stable seed per page + style
sent0 = T.paintings.get(book=bk_row, page=0)["source"].get_bytes()
assert JOBS["job_0001"]["image_sha"] == __import__("hashlib").sha1(sent0).hexdigest()
assert JOBS["job_0001"]["seed"] == P.seed_for(bk_row, 0, "kids_book") and JOBS["job_0002"]["seed"] != JOBS["job_0001"]["seed"]
assert "book" not in P.PROMPT.lower() and "page" not in P.PROMPT.lower(), "the model paints an open book when told 'page of a book'"
juniper = {"size": "kid", "skin": "s2", "hair": "curly", "hairColor": "ginger", "eyeColor": "green", "freckles": True,
           "cheeks": True, "glasses": "round", "outfit": "overalls", "outfitColor": "sky", "hat": "none"}
assert P.hero_words(juniper, "she") == ("Her skin is fair, as light as in the drawing. The child is a girl of about 6 with "
                                        "green eyes, ginger curly hair, freckles and rosy cheeks, wearing sky-blue dungarees "
                                        "and round glasses.")
kofi = {"size": "kid", "skin": "s7", "hair": "crop", "hairColor": "black", "eyeColor": "dark", "cheeks": True,
        "freckles": False, "glasses": "none", "outfit": "cape", "outfitColor": "tomato", "hat": "none"}
assert P.hero_words(kofi, "he") == ("His skin is dark brown, as dark as in the drawing. The child is a boy of about 6 with "
                                    "dark brown eyes, black short hair and rosy cheeks, wearing a red superhero cape.")
assert P.hero_words({"skin": "s20", "hair": "none", "hat": "hijab", "size": "a1"}, "they") == \
    "Their skin is very deep brown, as dark as in the drawing. The child is a child of about 1 with no hair yet, wearing a hijab."
assert "<" not in P.hero_words({"hair": "bob", "hairColor": "<script>x", "eyeColor": "evil\"one"})
assert P.hero_words(None) == "" and P.hero_words({}) == ""
# where the child is + 3D renders named as such (2026-12-18)
assert P.where_words({"x0": .1, "y0": .6, "x1": .25, "y1": .9}) == "on the left, near the bottom"
assert P.where_words({"x0": .4, "y0": .1, "x1": .6, "y1": .9}) == "in the middle, big and close up"
assert P.where_words({"x0": 2, "y0": 0, "x1": 1, "y1": 1}) == "" and P.where_words(None) == ""
h3 = P.hint_of({"x0": .7, "y0": .5, "x1": .9, "y1": .8}, True)
assert h3 == {"src": "3d", "where": "on the right, halfway up"} and P.hint_of(None) == {"src": "drawing"}
worst = {"size": "a12", "skin": "s16", "hair": "curlylong", "hairColor": "strawberry", "eyeColor": "lightbrown",
         "freckles": True, "cheeks": True, "glasses": "star", "hat": "flower", "outfit": "astro", "outfitColor": "berry"}
for st in P.BY_STYLE:
    hero_row = type("H", (), {"__getitem__": lambda self, k: worst if k == "look" else "they"})()
    book_row = {"hero": hero_row}
    text = P.prompt_for(book_row, st)
    assert len(text) <= P.CORE_PROMPT and text.startswith("Their skin is light brown"), (st, len(text))
st = call("get_book", bk)["book"]["paint_state"]
assert st["status"] == "painting" and st["open"] == 12 and st["done"] == 0 and st["total"] == 12 and st["style_label"] == "Storybook"
assert 0 < st["seconds_left"] <= 300 and st["page_status"]["11"] == "queued"
# the studio finishes some: one status call for all open jobs (more than 3 open), then the finished ones
JOBS["job_0001"]["status"] = "done"
JOBS["job_0003"]["status"] = "working"
JOBS["job_0005"].update(status="failed", error="Out of memory on the studio PC.")
del H.CALLS[:]
r = ok(call("paint_status", bk))
assert any("/jobs?status=open" in c["url"] for c in H.CALLS), "one list call when many pages are open"
assert list(r["paint"]) == ["0"] and r["state"]["done"] == 1 and r["state"]["failed"] == 1 and r["state"]["working"] == 1
assert r["state"]["error"] == "Out of memory on the studio PC." and r["state"]["page_status"]["4"] == "failed"
k0 = r["paint"]["0"]["key"]
row0 = T.paintings.get(key=k0)
assert row0["picture"].content_type == "image/jpeg" and row0["picture_style"] == "kids_book" and row0["status"] == "done"
assert call("get_book", bk)["book"]["paint"]["0"]["key"] == k0
# the picture endpoint
ep = anvil.server.ENDPOINTS["/painting/:key"]
anvil.server.request.headers = {}
res = ep(key=k0)
assert res.status == 200 and res.headers["Content-Type"] == "image/jpeg" and res.headers["Cache-Control"] == "private, no-cache"
anvil.server.request.headers = {"if-none-match": '"%s"' % k0}
assert ep(key=k0).status == 304
anvil.server.request.headers = {}
assert ep(key="x" * 24).status == 404 and ep(key="../../secret").status == 404
# a job the studio forgot is sent again (the same drawing, the same seed); the studio being down keeps pages waiting
first11 = JOBS.pop("job_0012")
ok(call("paint_status", bk))
assert T.paintings.get(book=bk_row, page=11)["status"] == "queued" and "job_0013" in JOBS, "sent again after a 404"
assert JOBS["job_0013"]["image_sha"] == first11["image_sha"] and JOBS["job_0013"]["seed"] == first11["seed"]
STUDIO["down"] = True
r = ok(call("paint_page", bk, 3, "kids_book", png()))
assert r["status"] == "sending", "kept, to be sent again"
row3 = T.paintings.get(book=bk_row, page=3)
assert row3["status"] == "sending" and "restarting" in row3["error"]
ok(call("paint_status", bk))  # still down: nothing breaks
STUDIO["down"] = False
ok(call("paint_status", bk))
assert T.paintings.get(book=bk_row, page=3)["status"] == "queued", "sent once the studio answers"
# repainting a done page in another style keeps the old picture until the new one is ready
ok(call("paint_page", bk, 0, "watercolor", png()))
r = ok(call("paint_status", bk))
assert r["paint"]["0"]["key"] == k0 and r["paint"]["0"]["style"] == "kids_book" and r["state"]["page_status"]["0"] == "queued"
new0 = T.paintings.get(book=bk_row, page=0)["job_id"]
JOBS[new0]["status"] = "done"
r = ok(call("paint_status", bk))
assert r["paint"]["0"]["key"] != k0 and r["paint"]["0"]["style"] == "watercolor" and ep(key=k0).status == 404
# "Paint fresh": a new random seed (none sent), the same kind of drawing
ok(call("paint_page", bk, 6, "kids_book", png(tag=b"fresh"), True))
assert JOBS[T.paintings.get(book=bk_row, page=6)["job_id"]]["seed"] is None
ok(call("paint_page", bk, 6, "kids_book", png()))
assert JOBS[T.paintings.get(book=bk_row, page=6)["job_id"]]["seed"] == P.seed_for(bk_row, 6, "kids_book"), "stable again"
# replacing a page that is still waiting cancels its old job
old5 = T.paintings.get(book=bk_row, page=5)["job_id"]
ok(call("paint_page", bk, 5, "kids_book", png()))
assert JOBS[old5]["status"] == "cancelled" and len(T.paintings.search(book=bk_row, page=5)) == 1
# the webhook: signed with the webhook secret; with the secret set, new pages carry the callback address
S.SECRETS["image_enhancer_webhook_secret"] = "whsec_test"
ok(call("paint_page", bk, 4, "kids_book", png()))
j4 = T.paintings.get(book=bk_row, page=4)["job_id"]
assert JOBS[j4]["callback"] == "https://app-test.anvil.app/_/api/paint-done"
hook = anvil.server.ENDPOINTS["/paint-done"]
JOBS[j4]["status"] = "done"
body = json.dumps({"event": "job.done", "job": JOBS[j4]}).encode()
anvil.server.request.body = body
anvil.server.request.headers = {"X-Enhancer-Signature": "sha256=" + "0" * 64}
assert hook().status == 403 and T.paintings.get(book=bk_row, page=4)["status"] != "done", "a bad signature changes nothing"
anvil.server.request.headers = {"X-Enhancer-Signature": "sha256=" + hmac.new(b"whsec_test", body, hashlib.sha256).hexdigest()}
assert hook().status == 200 and T.paintings.get(book=bk_row, page=4)["status"] == "done", "the webhook saves the picture"
anvil.server.request.headers, anvil.server.request.body = {}, None
# the daily limit counts new pages only
P.PAGES_PER_DAY = len(T.paintings.search())
ok(call("paint_page", bk, 4, "kids_book", png()), "repainting a page isn't a new page")
made = ok(call("make_book", mila["id"], "goats"))
assert made["existed"] is False
bk2 = made["book"]["id"]
bad(call("paint_page", bk2, 0, "kids_book", png()), "daily limit")
P.PAGES_PER_DAY = 150
# the family link shows the painted pictures; a new link changes their addresses
done_keys = dict((k, v["key"]) for k, v in call("get_book", bk)["book"]["paint"].items())
sh = ok(call("share_book", bk, True))["book"]
as_user(None)
fam = ok(call("get_shared_book", sh["share_key"]))["book"]
assert sorted(fam["paint"]) == sorted(done_keys) and "paint_state" not in fam
assert all(fam["paint"][k]["key"] != done_keys[k] for k in done_keys) and all(ep(key=v).status == 404 for v in done_keys.values())
as_user(ana)
ok(call("share_book", bk, False))
# back to the drawings: rows go, waiting jobs are cancelled
waiting = [r["job_id"] for r in T.paintings.search(book=bk_row) if r["status"] == "queued"]
r = ok(call("paint_remove", bk))
assert r["paint"] == {} and r["state"] is None and not T.paintings.search(book=bk_row)
assert waiting and all(JOBS[j]["status"] == "cancelled" for j in waiting)
# saved styles: every finished picture is kept per style; "Back to the drawings" keeps them; switching back reuses them
sv = ok(call("paint_info", bk))["saved"]
assert sv.get("watercolor") == [0] and 0 in sv.get("kids_book", []) and 4 in sv["kids_book"], sv
n_jobs = len(JOBS)
r = ok(call("paint_saved", bk, "watercolor"))
assert r["used"] == [0] and r["missing"] == list(range(1, 12)) and len(JOBS) == n_jobs, "nothing sent again"
assert r["paint"]["0"]["style"] == "watercolor" and r["state"]["page_status"]["0"] == "done"
k_saved = r["paint"]["0"]["key"]
anvil.server.request.headers = {}
assert ep(key=k_saved).status == 200, "a reused picture gets its own address"
r = ok(call("paint_saved", bk, "kids_book"))
assert sorted(r["used"]) == sorted(sv["kids_book"]) and r["paint"]["0"]["style"] == "kids_book" and len(JOBS) == n_jobs
assert ep(key=k_saved).status == 404, "switching style retires the old address"
assert ok(call("paint_saved", bk, "comic"))["used"] == [], "a style never painted has nothing saved"
bad(call("paint_saved", bk, "nope"))
as_user(bob)
bad(call("paint_saved", bk, "kids_book"))
bad(call("paint_forget", bk))
as_user(None)
assert denied("paint_saved", bk, "kids_book") and denied("paint_forget", bk)
as_user(ana)
ok(call("paint_remove", bk))
assert ok(call("paint_info", bk))["saved"].get("watercolor") == [0], "back to the drawings keeps the saved styles"
# a new painting of a page replaces its saved picture once done
ok(call("paint_page", bk, 0, "watercolor", png()))
j0 = T.paintings.get(book=bk_row, page=0)["job_id"]
JOBS[j0]["status"] = "done"
ok(call("paint_status", bk))
assert len(T.saved_paintings.search(book=bk_row, page=0, style="watercolor")) == 1
# editing the hero changes the look: saved pictures stop matching and go when the dialog opens
ok(call("save_hero", mila["id"], "Mila", "she", {"hair": "bob", "skin": "s5"}))
assert ok(call("paint_info", bk))["saved"] == {} and not T.saved_paintings.search(book=bk_row), "pruned after a hero edit"
assert ok(call("paint_saved", bk, "watercolor"))["used"] == []
# the new look is saved again, and paint_forget deletes saved pictures but keeps the painting on show
ok(call("paint_page", bk, 2, "comic", png()))
JOBS[T.paintings.get(book=bk_row, page=2)["job_id"]]["status"] = "done"
ok(call("paint_status", bk))
assert ok(call("paint_info", bk))["saved"] == {"comic": [2]}
assert ok(call("paint_forget", bk))["saved"] == {} and not T.saved_paintings.search(book=bk_row)
# 3D pictures (everyone since 2026-12-18): pictures painted from the 3D renders are saved apart from those painted
# from the drawings
assert not ana["is_admin"], "3D painting is for everyone, not only admins"
ok(call("paint_page", bk, 2, "comic", png()))  # page 2 from the drawing again
JOBS[T.paintings.get(book=bk_row, page=2)["job_id"]]["status"] = "done"
ok(call("paint_status", bk))
assert ok(call("paint_info", bk, True))["saved"] == {}, "nothing painted from 3D yet"
ok(call("paint_page", bk, 3, "comic", png(), False, True))
JOBS[T.paintings.get(book=bk_row, page=3)["job_id"]]["status"] = "done"
ok(call("paint_status", bk))
assert ok(call("paint_info", bk, True))["saved"] == {"comic": [3]} and ok(call("paint_info", bk))["saved"] == {"comic": [2]}
assert ok(call("paint_saved", bk, "comic", True))["used"] == [3]
ok(call("paint_forget", bk))
assert ok(call("paint_status", bk))["paint"]["2"]["style"] == "comic", "the painting on show stays"
# the skin check: the browser reports, the server keeps, repaints from the drawing (new seed) or flags
row2 = T.paintings.get(book=bk_row, page=2)
drawing2 = __import__("hashlib").sha1(row2["source"].get_bytes()).hexdigest()
assert call("get_book", bk)["book"]["paint"]["2"] == {"key": row2["key"], "style": "comic", "done": True, "checked": False, "flag": False}
r = ok(call("paint_verdict", bk, 2, '{"drawn": 89.5, "painted": 92.0, "picture": 4.0, "relative": -1.5, "pixels": 4000}'))
assert not r["retry"] and not r["flag"] and r["paint"]["2"]["checked"] and row2["verified"] is True and row2["skin_check"]["relative"] == -1.5
ok(call("paint_page", bk, 2, "comic", png()))
assert row2["verified"] is None and row2["auto_retries"] == 0, "a new painting is checked again"
JOBS[row2["job_id"]]["status"] = "done"
ok(call("paint_status", bk))
before = len(JOBS)
ok(call("paint_saved", bk, "comic"))  # (puts the saved comic picture back: also unchecked)
r = ok(call("paint_verdict", bk, 2, {"drawn": 89.5, "painted": 38.0, "picture": -2.0, "relative": -49.5, "pixels": 4000}))
assert r["retry"] and not r["flag"] and len(JOBS) == before + 1 and row2["status"] == "queued" and row2["auto_retries"] == 1
retry_job = JOBS[row2["job_id"]]
assert retry_job["seed"] is None and retry_job["image_sha"] == drawing2, "repainted from the same vector drawing, new seed"
assert not T.saved_paintings.search(book=bk_row, page=2, style="comic"), "a picture that doesn't look like the child isn't kept"
assert r["state"]["rechecking"] == 1 and r["paint"]["2"]["done"] is False, "the old picture stays on show meanwhile"
retry_job["status"] = "done"
ok(call("paint_status", bk))
assert ok(call("paint_verdict", bk, 2, {"relative": 41}))["retry"] and row2["auto_retries"] == 2
JOBS[row2["job_id"]]["status"] = "done"
ok(call("paint_status", bk))
r = ok(call("paint_verdict", bk, 2, {"relative": -44}))
assert r["flag"] and not r["retry"] and row2["verified"] is False and r["state"]["flagged"] == [2] and r["paint"]["2"]["flag"]
assert len(JOBS) == before + 2, "at most two automatic repaints"
# nothing to judge, or nothing to measure
ok(call("paint_page", bk, 2, "comic", png(), True))
assert not ok(call("paint_verdict", bk, 2, {"relative": -60}))["retry"] and row2["status"] == "queued", "only finished pictures"
JOBS[row2["job_id"]]["status"] = "done"
ok(call("paint_status", bk))
assert not ok(call("paint_verdict", bk, 2, {"skipped": "hero too small on this page"}))["flag"] and row2["verified"] is True
assert not ok(call("paint_verdict", bk, 2, "not json"))["retry"]
bad(call("paint_verdict", bk, 40, {"relative": 0}))
as_user(bob)
bad(call("paint_verdict", bk, 2, {"relative": -60}))
as_user(None)
assert denied("paint_verdict", bk, 2, {"relative": -60})
as_user(ana)
ok(call("paint_page", bk, 1, "comic", png()))  # removed with the hero below
ok(call("paint_page", bk2, 1, "comic", png()))
ok(call("delete_book", bk2))
assert not [x for x in T.paintings.search() if x["book"] is None or x["book"].get_id() == bk2] and T.paintings.search(book=bk_row),     "removing a book removes its paintings (and only its own)"
# admin: the studio's address, the secrets, a connection check
assert denied("admin_painting") and denied("admin_painting_save", "https://x.anvil.app") and denied("admin_painting_check")
as_user(admin)
d = call("admin_painting")
assert d["key"] and d["webhook"] and d["api"] == API and not d["custom"] and d["stats"]["books"] == 1
bad(call("admin_painting_save", "not a web address"))
r = ok(call("admin_painting_save", "https://image-enhancer-live.anvil.app/"))
assert r["api"] == "https://image-enhancer-live.anvil.app/_/api/v1" and call("admin_painting")["custom"]
assert ok(call("admin_painting_save", "https://image-enhancer-live.anvil.app/_/api"))["api"].endswith(".app/_/api/v1")
bad(call("admin_painting_check"), "the new address has no fake studio")
assert ok(call("admin_painting_save", ""))["api"] == API
c = ok(call("admin_painting_check"))
assert c["online"] and c["waiting"] == 2
S.SECRETS.pop("image_enhancer_key")
bad(call("admin_painting_check"), "no key")
S.SECRETS["image_enhancer_key"] = "ie_test_key"
as_user(ana)

# ---------------------------------------------------------------------------------- stories people write (UserStories.py)
as_user(None)
assert denied("save_story", "", "T", "", "", "", [{"text": "x"}]) and denied("start_story", "bears") and denied("my_stories")
as_user(ana)
d = ok(call("start_story", "bears"))["story"]
assert d["key"] == "" and d["base"] == "bears" and len(d["text"]) == 9 and d["pics"][3] == "bears:3" and d["cover"] == "bears:cover"
blank = ok(call("start_story", None))["story"]
assert len(blank["text"]) == 1 and blank["base"] == ""
bad(call("save_story", "", "   ", "", "", "", [{"text": "Hi"}]), "needs a title")
bad(call("save_story", "", "My story", "", "", "", []), "needs a page")
bad(call("save_story", "", "My story", "", "", "", [{"text": "  "}]), "no empty pages")
bad(call("save_story", "", "My story", "", "", "", [{"text": "x"}] * 17), "16 pages at most")
pages = [{"text": "{name} met a {dragon} and <b>{he}</b> laughed.", "pic": "dragon:2"}, {"text": "The end of {his} day.", "pic": "nope:1"},
         {"text": "Bye!", "pic": "bears:99"}]
s1 = ok(call("save_story", "", "{name} and the Kind Dragon", "A gentle one", "#3DBE8B", "lion:cover", pages, "dragon"))["story"]
k1 = s1["key"]
assert k1.startswith("u-") and s1["custom"] and s1["color"] == "#3dbe8b" and s1["cover"] == "lion:cover" and s1["base"] == "dragon"
assert s1["text"][0] == "{name} met a dragon and <b>{he}</b> laughed.", "unknown tokens lose their braces"
assert s1["pics"][0] == "dragon:2" and s1["pics"][1] == "star:1" and s1["pics"][2] == "star:2", "unknown pictures fall back"
assert s1["plain"] == "The Kind Dragon" and "Hiccupy" in s1["source"]
assert [m["key"] for m in call("my_stories")["stories"]] == [k1] and [m["key"] for m in call("get_library")["mine"]] == [k1]
assert ok(call("get_story", k1))["story"]["text"][1] == "The end of {his} day."
assert ok(call("get_user_story", k1))["books"] == 0
s1b = ok(call("save_story", k1, "{name} and the Kind Dragon", "", "#nothex", "", pages[:2]))["story"]
assert s1b["key"] == k1 and len(s1b["text"]) == 2 and s1b["color"] == "#ef5a36" and s1b["cover"] == "dragon:2"
wb = ok(call("make_book", T.heroes.search(owner=ana)[0].get_id(), k1))["book"]
gb = ok(call("get_book", wb["id"]))
assert gb["story"]["custom"] and gb["story"]["pics"] == ["dragon:2", "star:1"] and len(gb["story"]["text"]) == 2
assert M["Voice"].page_count(T.books.get_by_id(wb["id"])) == 5, "cover + dedication + 2 pages + The End"
wsh = ok(call("share_book", wb["id"], True))["book"]["share_key"]
as_user(None)
assert ok(call("get_shared_book", wsh))["story"]["text"][0].startswith("{name} met"), "family links open written stories"
bad(call("get_story", k1), "written stories are private")
as_user(bob)
bad(call("get_story", k1))
bad(call("get_user_story", k1))
bad(call("save_story", k1, "Mine now", "", "", "", pages))
bad(call("delete_story", k1))
assert call("get_library")["mine"] == [] and call("my_stories")["stories"] == []
bob_hero = ok(call("save_hero", None, "Bo", "he", {"hair": "crop"}))["hero"]
bad(call("make_book", bob_hero["id"], k1), "books only from your own written stories")
ok(call("delete_hero", bob_hero["id"]))
as_user(ana)
assert ok(call("get_user_story", k1))["books"] == 1
assert ok(call("delete_story", k1))["books"] == 1
assert not T.user_stories.search() and not T.books.search(story=k1), "deleting a story deletes its books"
bad(call("get_book", wb["id"]))
ok(call("delete_story", k1), "deleting twice is fine")

# limits, and removing a hero removes their books
as_user(ana)
for i in range(11):
    ok(call("save_hero", None, "Kid %d" % i, "they", {"hair": "crop"}))
bad(call("save_hero", None, "One too many", "they", {"hair": "crop"}))
assert ok(call("delete_hero", mila["id"]))["removed_books"] == 2
assert not T.voice_pages.search(), "removing a hero removes the recordings of their books"
assert not T.paintings.search(), "removing a hero removes the paintings of their books"
assert not T.saved_paintings.search(), "removing a hero removes the saved styles of their books"
assert call("get_shelf")["books"] == [] and not T.books.search(owner=ana)
pea = ok(call("make_book", T.heroes.search(owner=ana)[0].get_id(), "pea"))["book"]
ok(call("save_voice", pea["id"], 1, snd(), 3))
ok(call("delete_book", pea["id"]))
assert not T.voice_pages.search(), "removing a book removes its recordings"
ok(call("delete_book", pea["id"]), "deleting twice is fine")

# ---------------------------------------------------------------------------------- admin: library + demo data
as_user(ana)
assert denied("admin_library")
as_user(admin)
assert len(call("admin_library")["stories"]) == len(St.STORIES)  # 19 + the new stories
ov = call("admin_overview")
assert ov["heroes"] == 11 and ov["books"] == 0 and ov["shared"] == 0
ok(call("demo_remove"))
assert DD.state() == "removed" and not T.heroes.search(is_demo=True) and not T.books.search(is_demo=True) and len(T.heroes.search()) == 11
assert not T.users.search(is_demo=True)
as_user(None)
call("get_library")
assert DD.state() == "removed", "removed demo data doesn't come back by itself"
as_user(admin)
ok(call("demo_load"))
ok(call("demo_load"))
assert len(T.heroes.search(is_demo=True)) == len(DD.DEMO_HEROES) and len(T.books.search(is_demo=True)) == len(DD.DEMO_BOOKS) + 1, "reloading replaces the demo"

# ---------------------------------------------------------------------------------- cartoons (Cartoons.py, 2026-12-11)
CT = M["Cartoons"]
as_user(None)
cg = ok(call("get_cartoons"))
assert cg["mine"] == [] and cg["heroes"] == [] and len(cg["examples"]) == len(DD.DEMO_BOOKS) + 1 and all(c["demo"] for c in cg["examples"])
demo_c = cg["examples"][0]
dc = ok(call("get_cartoon", demo_c["id"]))
assert dc["cartoon"]["direction"] is None and dc["cartoon"]["voice"] == {} and len(dc["story"]["text"]) >= 1, "examples play automatically"
bad(call("get_cartoon", "nope"))
assert denied("save_cartoon", demo_c["id"], {})
as_user(ana)
bad(call("save_cartoon", demo_c["id"], {}), "example cartoons can't be directed")
kid = T.heroes.search(owner=ana)[0].get_id()
cb = ok(call("make_book", kid, "bears"))["book"]
mine = ok(call("get_cartoons"))["mine"]
assert [c["id"] for c in mine] == [cb["id"]] and not mine[0]["directed"] and mine[0]["mine"]
d = {"shape": "reel", "music": "toulouse", "narrator": "off", "captions": False, "sfx": True, "evil": 1,
     "shots": {"0": {"act": "hop", "cam": "nope", "fx": "snow", "tr": "iris", "say": "  Hello <b>bears</b>!  " + "x" * 200,
                     "path": [[1.5, 400, 600], [0.5, 300, 650.123], [2, 5000, -5000]]},
               "3": {"act": "auto", "cam": "auto", "fx": "auto", "tr": "auto"}, "99": {"act": "walk"}}}
sd = ok(call("save_cartoon", cb["id"], d))["direction"]
assert sd["shape"] == "reel" and sd["music"] == "toulouse" and sd["narrator"] == "off" and sd["captions"] is False and "evil" not in sd
s0 = sd["shots"]["0"]
assert s0["act"] == "hop" and s0["cam"] == "auto" and s0["fx"] == "snow" and len(s0["say"]) <= CT.MAX_SAY
assert [p[0] for p in s0["path"]] == [0.5, 1.5, 2] and s0["path"][-1][1:] == [1200, -100], "paths are sorted and kept on the stage"
assert set(sd["shots"]) == {"0"}, "automatic scenes and pages the book doesn't have are dropped"
gc = ok(call("get_cartoon", cb["id"]))["cartoon"]
assert gc["direction"]["shape"] == "reel" and gc["mine"] and ok(call("get_cartoons"))["mine"][0]["directed"]
bad(call("save_cartoon", cb["id"], "not a dict"))
bad(call("save_cartoon", cb["id"], {"shots": {"0": {"path": [[0, "a", 1]]}}}))
bad(call("save_cartoon", cb["id"], {"shots": {"x": {}}}))
ok(call("save_cartoon", cb["id"], dict(d, shape="square")))
assert len(T.cartoons.search()) == 1 and T.cartoons.search()[0]["direction"]["shape"] == "square", "one row per book"
# the family link carries the direction; nobody else can see or change it
key = ok(call("share_book", cb["id"], True))["book"]["share_key"]
as_user(None)
assert ok(call("get_shared_book", key))["book"]["cartoon"]["shape"] == "square"
bad(call("get_cartoon", cb["id"]))
as_user(bob)
bad(call("get_cartoon", cb["id"]))
bad(call("save_cartoon", cb["id"], d))
bad(call("reset_cartoon", cb["id"]))
assert call("get_cartoons")["mine"] == []
as_user(ana)
ok(call("reset_cartoon", cb["id"]))
assert ok(call("get_cartoon", cb["id"]))["cartoon"]["direction"] is None and not T.cartoons.search()
ok(call("save_cartoon", cb["id"], d))
ok(call("delete_book", cb["id"]))
assert not T.cartoons.search(), "removing a book removes its cartoon direction"
cb2 = ok(call("make_book", kid, "pea"))["book"]
ok(call("save_cartoon", cb2["id"], d))
ok(call("delete_hero", kid))
assert not T.cartoons.search(), "removing a hero removes the directions of their cartoons"
# before the table exists (Schema Mismatch not accepted yet) everything still works
real = CT._table
CT._table = lambda: None
assert CT.direction_for(None) is None and not CT.available()
cb3 = ok(call("make_book", T.heroes.search(owner=ana)[0].get_id(), "pea"))["book"]
assert bad(call("save_cartoon", cb3["id"], d))["error"] == CT.LATER
assert ok(call("get_cartoon", cb3["id"]))["cartoon"]["saving"] is False
ok(call("delete_book", cb3["id"]))
CT._table = real

# ---------------------------------------------------------------------------------- Privacy & Terms
if "legal_server" in M:
    as_user(ana)
    st = call("legal_state")
    assert st["signedIn"] and st["accepted_version"] is None
    ok(call("legal_accept", st["version"], "signup"))
    assert ana["legal_source"] == "signup" and call("legal_state")["accepted_version"] == st["version"]

# ---------------------------------------------------------------------------------- every callable is covered by a permission check
# A callable that changes data without require_user / a C.require_* check is a security hole. List the public ones here.
PUBLIC = {"count_visit", "log_client_error", "session_ping", "get_me", "submit_feedback", "legal_state", "legal_accept", "get_story", "get_hero", "get_library", "get_book",
          "get_shared_book", "gift_opened", "get_cartoons", "get_cartoon", "site_frame"}
for name, (f, need) in sorted(anvil.server.CALLABLES.items()):
    if name in PUBLIC:
        continue
    assert need, "%s is callable by anyone: add require_user=True (or list it in PUBLIC in test_server.py)" % name

print("ALL OK (%d server functions)" % len(anvil.server.CALLABLES))
