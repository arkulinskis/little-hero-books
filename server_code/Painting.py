"""The painted edition: every picture of a book repainted in a picture-book style by Image Enhancer.

Image Enhancer is Arkvital's own image service (github.com/arkulinskis/image-enhancer): an Anvil app with a queue,
and a PC that repaints one picture at a time with an open image model (FLUX.2 [klein] 4B in ComfyUI). Nothing goes
to an outside AI company. This module is the only part of Little Hero App that talks to it (enhancer_client.py).

How a book gets painted:
  1. On the book page the owner presses "Paint this book" and picks a style (Dialogs/Paint). The browser draws each
     page's picture as a PNG (LH.paintPicture: the cover, the dedication portrait, every story picture, the waving
     hero on The End) and sends them one by one: paint_page(book_id, page, style, png).
  2. paint_page keeps the drawing (column `source`) and sends it to Image Enhancer, asking it to keep the scene and
     the child's look (fidelity "strict"). The row remembers the job id and the estimated finish time.
  3. The picture comes back two ways: Image Enhancer calls the webhook /paint-done when a job finishes (signed with
     the webhook secret), and paint_status (the book page asks every 15 s while pages are open) checks the jobs too.
     Either way the result is saved in `picture` with a fresh random `key`; /painting/<key> serves it.
  4. The reader shows painted pictures where there are any (a Painted / Drawn switch), the family link too, and the
     PDF can use them. Repainting keeps the old picture on screen until the new one arrives.
  6. The skin check (2026-11-09, after a fair child came out dark): when a picture arrives, the owner's browser
     compares the child's skin in the painting with the drawing (LH.skinCheck: the hero's skin pixels found by
     drawing the page again with the skin in a marker colour) and reports it (paint_verdict). Too far off: the page
     is painted again from the same vector drawing with a new seed, at most MAX_AUTO_RETRIES times; after that the
     page is flagged in the reader with "Repaint this page".
  5. Every finished picture is also kept in `saved_paintings` (book, page, style, look = a fingerprint of the story and
     the hero's look). Going back to a style the book was painted in before reuses those pictures at once
     (paint_saved): nothing is sent again. Editing the hero changes the fingerprint, so old saved pictures stop
     matching (and are deleted the next time the Paint dialog opens). "Paint fresh" skips the saved pictures.

One row per page in table `paintings` (page 0 = cover, 1 = the dedication page, 2.. = the story, last = The End;
the same numbers as voice_pages). Statuses: sending (not accepted by the service yet: tried again on the next
check), queued, working, done, failed.

Setup (the Anvil side): App Secrets `image_enhancer_key` (a key made on Image Enhancer's Apps & keys page) and
`image_enhancer_webhook_secret` (shown with it). The service's address: Admin -> Painting (app_settings
"enhancer_api"), else the App Secret `image_enhancer_url`, else enhancer_client.API.
"""
import datetime as dt
import hashlib
import json
import re
import secrets

import anvil
import anvil.secrets
import anvil.server
from anvil.tables import app_tables
import anvil.tables.query as q

from . import common as C
from . import Stories, Voice
from . import enhancer_client as enhancer

STYLES = [
    {"key": "kids_book", "label": "Storybook", "note": "Soft gouache paint, like a classic bedtime picture book."},
    {"key": "watercolor", "label": "Watercolour", "note": "Light washes of colour on textured paper."},
    {"key": "cartoon_3d", "label": "3D cartoon", "note": "Round, soft and glossy, like an animated film."},
    {"key": "claymation", "label": "Clay", "note": "Little modelling-clay figures in a handmade set."},
    {"key": "comic", "label": "Comic book", "note": "Bold ink lines and bright, flat colours."},
    {"key": "fantasy", "label": "Fairy-tale painting", "note": "Rich, glowing colours, like an old book of fairy tales."},
]
BY_STYLE = {s["key"]: s for s in STYLES}
DEFAULT_API = enhancer.API
OPEN = ("sending", "queued", "working")
MAX_BYTES = 8 * 1024 * 1024          # a page picture is ~0.3-1.5 MB as PNG
PAGES_PER_DAY = 150                 # per person: about ten books a day
CHECK_EVERY = 10                    # seconds between two checks of the same book's jobs
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{20,40}$")
# Asked of the painter on every page, after the style (the service adds "keep the composition" for strict).
# What the painter is told besides the style. Lessons from real tests (2026-11-09, FLUX.2 [klein] on the studio PC):
# - never name a feature the child may not have: the old rule said "keep ... glasses" for everyone, and every child
#   (and Papa Bear) came out with glasses. Glasses, hats and freckles are named only in hero_words, only if chosen;
# - don't say "page" or "book": the model paints an open book into the picture; "add no creatures" drops the bears;
# - say the skin colour first, in its own sentence: otherwise darker skin comes out lighter in soft-light styles.
PROMPT = ("Keep every character, the animals too, in the same place, size and pose, with the same face, hair and clothes, "
          "and the child's skin exactly as dark or light as in the {pic}. Gentle and friendly for young children. "
          "Add nothing new and no text.")
# 2026-12-18: everyone sees 3D pictures, and a book painted while 3D is on starts from the 3D render (a soft toy-like
# scene with real light and depth). The painter is told so, and the words say "picture" instead of "drawing".
SOURCE_3D = ("This image is a soft 3D render of the scene: use its shapes, depth and light as the guide, keep every "
             "figure's proportions, and turn the toy-like render into the style asked for.")
# Where the child is (2026-12-18): the box around the hero's skin, measured in the browser (LH.heroWhere), told in
# words so the painter knows which figure the hero words describe (pages with three bears, a wolf or a crowd).
WHERE = "In this image the child{name} is {where}."
STYLE_EXTRA = {
    "fantasy": "Keep the same place, house, trees and sky; make it magical only with light and colour.",
    "claymation": "Model the child in clay of exactly the drawn skin colour.",
}
# The page's own words ride along (2026-12-08, the user's ask), so the painter knows who and what the drawing shows
# ("Papa Bear", "the porridge", "the red door") instead of guessing from shapes. The words only explain the drawing:
# the painter is told to recognise things with them, never to write them or to add what the drawing doesn't show.
SCENE_INTRO = ("What this picture shows, in the words that go with it (use them only to recognise who and what is "
               "in the {pic}; {who}do not write any of these words, and add nothing they mention that isn't shown): ")
MAX_SCENE = 900   # characters of the page's words (a verse page of the Christmas poem is ~450)
MAX_PROMPT = 1500  # Image Enhancer keeps at most this many characters of an app's extra words (600 before 2026-12-08)
# The part that must always arrive in full: hero + rules + style fix. Image Enhancer versions before 2026-12-08 cut the
# extra words at 600, so these stay under that and the page's words come last (only they get cut on an old service).
# 900 since 2026-12-18 (the 3D and where-is-the-child sentences); the live service keeps 1,500 since 2026-12-08.
CORE_PROMPT = 900
# Part of every saved painting's fingerprint: change it when the words sent to the painter change for the better, so
# pictures saved with older words aren't reused ("2026-11-09b": the fix for invented glasses and lighter skin;
# "2026-12-08": the page's own words are sent too).
# "2026-12-18": where the child is, and the 3D render named as such.
WORDS_VERSION = "2026-12-18"
PRONOUN_WORDS = {
    "she": {"he": "she", "He": "She", "him": "her", "his": "her", "His": "Her", "child": "girl", "royal": "princess",
            "royals": "princesses"},
    "he": {"he": "he", "He": "He", "him": "him", "his": "his", "His": "His", "child": "boy", "royal": "prince",
           "royals": "princes"},
    "they": {"he": "they", "He": "They", "him": "them", "his": "their", "His": "Their", "child": "child",
             "royal": "royal", "royals": "royals"},
}  # the same as LH.PRONOUNS in theme/assets/lh-avatar.js
WAITING = "Waiting to reach the painting studio. It will be sent again in a moment."
# The skin check (LH.skinCheck): how far the child's skin may move in lightness (CIE L*, relative to the whole picture)
# before the page is painted again. Measured 2026-11-09: correct paintings stay within about +-16 (style lighting
# included); a fair child painted dark, or the reverse, moves 40 or more.
SKIN_TOLERANCE = 25
MAX_AUTO_RETRIES = 2

# How the hero looks, in words, from the studio choices (theme/assets/lh-avatar.js), so the painting looks like the
# child the parent designed.
AGES = {"a1": 1, "toddler": 2, "a3": 3, "a4": 4, "a5": 5, "kid": 6, "a7": 7, "a8": 8, "a9": 9, "a10": 10, "a11": 11,
        "a12": 12}
KIND = {"she": "girl", "he": "boy"}
SKIN_WORDS = {"s9": "very fair", "s1": "very fair", "s10": "fair", "s2": "fair", "s11": "light", "s3": "light",
              "s12": "light golden", "s13": "medium", "s4": "medium", "s14": "medium tan", "s5": "tan",
              "s15": "tan brown", "s16": "light brown", "s6": "brown", "s17": "brown", "s7": "dark brown",
              "s18": "dark brown", "s8": "deep brown", "s19": "deep brown", "s20": "very deep brown"}
LIGHT_SKINS = {"s9", "s1", "s10", "s2", "s11", "s3", "s12", "s13", "s4"}
HAIR_STYLES = {"fuzz": "baby-fuzz", "buzz": "buzz-cut", "crop": "short", "sidepart": "side-parted", "swoop": "swept",
               "quiff": "quiffed", "spiky": "spiky", "mohawk": "mohawk", "bowl": "bowl-cut", "pixie": "pixie-cut",
               "mop": "shaggy", "curly": "curly", "afro": "afro", "puff": "afro-puff", "puffs": "two-puff",
               "knots": "Bantu-knot", "cornrows": "cornrow", "locs": "loc", "bun": "top-bun", "spacebuns": "space-bun",
               "pigtails": "pigtail", "ponytail": "ponytail", "sidepony": "side-ponytail", "bob": "bob",
               "wavy": "wavy", "long": "long", "longbangs": "long fringed", "curlylong": "long curly", "braids": "braided"}
GLASSES = {"round": "round glasses", "square": "square glasses", "oval": "oval glasses", "tiny": "little round glasses",
           "big": "big round glasses", "bright": "brightly framed glasses", "browline": "browline glasses",
           "cateye": "cat-eye glasses", "aviator": "aviator glasses", "sun": "sunglasses", "heart": "heart-shaped glasses",
           "star": "star-shaped party glasses", "threed": "3D glasses", "swim": "swim goggles", "visor": "a sporty visor"}
HATS = {"bow": "a bow", "flower": "a flower in the hair", "clips": "hair clips", "headband": "a star headband",
        "tiara": "a tiara", "cap": "a cap", "beanie": "a beanie", "sunhat": "a sun hat", "beret": "a beret",
        "helmet": "a bike helmet", "cowboy": "a cowboy hat", "party": "a party hat", "crown": "a crown",
        "wizard": "a wizard hat", "pirate": "a pirate hat", "bunny": "bunny ears", "cat": "cat ears", "hijab": "a hijab",
        "turban": "a patka", "kippah": "a kippah"}
OUTFITS = {"tee": "T-shirt", "stripes": "striped top", "shorts": "T-shirt and shorts", "overalls": "dungarees",
           "jumper": "jumper", "cardigan": "cardigan", "hoodie": "hoodie", "tracksuit": "tracksuit", "jersey": "football kit",
           "sailor": "sailor top", "uniform": "school blazer", "raincoat": "raincoat", "dress": "dress", "skirt": "skirt",
           "tutu": "tutu", "gown": "party gown", "pyjamas": "pyjamas", "cape": "superhero cape", "dino": "dinosaur suit",
           "astro": "astronaut suit"}
PLURAL_OUTFITS = {"overalls", "pyjamas", "shorts"}
HAIR_COLOURS = {"dark": "dark brown", "strawberry": "strawberry-blonde", "ash": "ash-blonde", "lightbrown": "light brown",
                "cherry": "cherry-red"}
EYE_COLOURS = {"dark": "dark brown", "lightbrown": "light brown"}
CLOTH_COLOURS = {"tomato": "red", "sun": "yellow", "sky": "sky-blue", "grass": "green", "plum": "purple",
                 "berry": "berry-pink", "white": "cream", "steel": "steel-blue", "lemon": "lemon-yellow", "lime": "lime-green"}


def _clean_word(v):
    return re.sub(r"[^a-z -]", "", str(v or "").lower())[:20]


def hero_words(look, pronoun=None, pic="drawing"):
    """The hero in words, from the studio choices, e.g. "Her skin is fair, as light as in the drawing. The child is a
    girl of about 6 with green eyes, ginger curly hair, freckles and rosy cheeks, wearing sky-blue dungarees and round
    glasses." Glasses, hats and freckles are named only when the hero has them. Empty without a look."""
    if not isinstance(look, dict) or not look:
        return ""
    join = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
    skin = ""
    if look.get("skin") in SKIN_WORDS:
        pos = {"she": "Her", "he": "His"}.get(pronoun or "", "Their")
        skin = "%s skin is %s, as %s as in the %s. " % (pos, SKIN_WORDS[look["skin"]],
                                                         "light" if look["skin"] in LIGHT_SKINS else "dark", pic)
    age = AGES.get(look.get("size") or "")
    who = "a %s%s" % (KIND.get(pronoun or "", "child"), " of about %d" % age if age else "")
    feats = []
    eye = _clean_word(look.get("eyeColor"))
    if eye:
        feats.append("%s eyes" % EYE_COLOURS.get(eye, eye))
    hair = look.get("hair") or ""
    if hair == "none":
        feats.append("no hair yet")
    elif hair in HAIR_STYLES:
        col = _clean_word(look.get("hairColor"))
        feats.append(("%s %s hair" % (HAIR_COLOURS.get(col, col), HAIR_STYLES[hair])).strip())
    if look.get("freckles"):
        feats.append("freckles")
    if look.get("cheeks"):
        feats.append("rosy cheeks")
    wear = []
    if look.get("outfit") in OUTFITS:
        col = _clean_word(look.get("outfitColor"))
        item = ("%s %s" % (CLOTH_COLOURS.get(col, col), OUTFITS[look["outfit"]])).strip()
        wear.append(item if look["outfit"] in PLURAL_OUTFITS else ("an " if item[0].lower() in "aeiou" else "a ") + item)
    if look.get("glasses") in GLASSES:
        wear.append(GLASSES[look["glasses"]])
    if look.get("hat") in HATS:
        wear.append(HATS[look["hat"]])
    text = skin + "The child is " + who
    if feats:
        text += " with " + join(feats)
    if wear:
        text += ", wearing " + join(wear)
    return text + "."


def _fill(text, name, pronoun):
    """A story's tokens filled in for the hero, as LH.fill does in the browser; verse line breaks become spaces."""
    p = PRONOUN_WORDS.get(pronoun or "", PRONOUN_WORDS["they"])
    text = re.sub(r"\{(\w+)\}", lambda m: name if m.group(1) == "name" else p.get(m.group(1), m.group(0)), str(text))
    return re.sub(r"\s+", " ", text).strip()


def _book_part(book_row, key):
    try:
        return book_row[key]
    except Exception:
        return None


def page_words(book_row, page):
    """What one page's picture shows, in words: the story text printed on that page (tokens filled in for the hero),
    or for the pages without story text a short line (cover: the title and blurb; 1: the hero's portrait; last: the
    hero waving goodbye). "" when the page or story is unknown."""
    if page is None or book_row is None:
        return ""
    s = Stories.get(_book_part(book_row, "story"))
    hero = _book_part(book_row, "hero")
    if not s or hero is None:
        return ""
    try:
        name, pronoun = (hero["name"] or "").strip() or "the child", hero["pronoun"]
    except Exception:
        return ""
    pages = list(s.get("pages") or [])
    p = int(page)
    if p == 0:
        text = "The cover picture of the story %s: %s" % (s["title"], s.get("blurb") or "")
    elif p == 1:
        text = "A portrait of {name}, the child the story is about."
    elif 2 <= p < len(pages) + 2:
        text = pages[p - 2]
    elif p == len(pages) + 2:
        text = "The last picture of the story: {name} waves goodbye."
    else:
        return ""
    text = _fill(text, name, pronoun)
    if len(text) > MAX_SCENE:
        text = text[:MAX_SCENE].rsplit(" ", 1)[0] + "…"
    return text


def where_words(where):
    """{x0, y0, x1, y1} (fractions of the picture, the hero's skin) -> "on the left, near the bottom". "" if unknown."""
    try:
        x0, y0, x1, y1 = (float(where[k]) for k in ("x0", "y0", "x1", "y1"))
    except Exception:
        return ""
    if not (0 <= x0 <= x1 <= 1 and 0 <= y0 <= y1 <= 1):
        return ""
    cx, cy, tall = (x0 + x1) / 2, (y0 + y1) / 2, y1 - y0
    side = "on the left" if cx < .36 else "on the right" if cx > .64 else "in the middle"
    height = "near the top" if cy < .34 else "near the bottom" if cy > .66 else "halfway up"
    if tall > .6:
        return "%s, big and close up" % side
    return "%s, %s%s" % (side, height, ", small and far away" if tall < .12 and (x1 - x0) < .12 else "")


def hint_of(where=None, lab=False):
    """What a page's painting remembers besides the picture: is it a 3D render, and where the child is."""
    h = {"src": "3d" if lab else "drawing"}
    w = where_words(where) if isinstance(where, dict) else ""
    if w:
        h["where"] = w
    return h


def _row_hint(row):
    try:
        h = row["hint"]
    except Exception:  # before the owner accepts the Schema Mismatch (paintings.hint)
        h = None
    if isinstance(h, dict) and h:
        return h
    try:  # older rows: the look fingerprint says whether the source was a 3D render
        return {"src": "3d"} if row["book"] is not None and _row_look(row) == look_key(row["book"], True) else {}
    except Exception:
        return {}


def prompt_for(book_row, style, page=None, hint=None):
    """The extra words sent with each page: the hero in words, where the child is, the rules, the style's own fix,
    whether the source is a 3D render and (with a page) that page's own words with how to use them. The hero, rules
    and style fix stay under CORE_PROMPT; if they don't, the style fix goes first (never the hero). The page's words
    come last and are the only part ever shortened."""
    hint = hint or {}
    pic = "3D picture" if hint.get("src") == "3d" else "drawing"
    hero = book_row["hero"] if book_row is not None else None
    try:
        name = (hero["name"] or "").strip() if hero is not None else ""
    except Exception:
        name = ""
    who = hero_words(hero["look"], hero["pronoun"], pic) if hero is not None else ""
    where = WHERE.format(name=(" (%s)" % name) if name else "", where=hint["where"]) if hint.get("where") else ""
    rules = PROMPT.format(pic=pic)
    src = SOURCE_3D if hint.get("src") == "3d" else ""
    for words in ([who, where, rules, src, STYLE_EXTRA.get(style, "")], [who, where, rules, src], [who, where, rules]):
        core = " ".join(w for w in words if w)
        if len(core) <= CORE_PROMPT:
            break
    core = core[:CORE_PROMPT]
    scene = page_words(book_row, page)
    if not scene:
        return core
    intro = SCENE_INTRO.format(pic=pic, who=("%s is the child described above; " % name) if name else "")
    room = MAX_PROMPT - len(core) - len(intro) - 3
    if room < 40:
        return core
    if len(scene) > room:
        scene = scene[:room].rsplit(" ", 1)[0] + "…"
    return "%s %s“%s”" % (core, intro, scene)


def seed_for(book_row, page, style):
    """The same seed every time a page is painted in a style: the same drawing, words and seed give the same picture.
    "Paint fresh" sends no seed (the studio picks a random one)."""
    raw = "%s:%d:%s" % (book_row.get_id(), int(page), style)
    return int(hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8], 16)


# The only pictures accepted as the base of a painting: the app's own vector drawing of a page, as LH.paintPicture
# makes it (PNG; scenes 1216 x 851, the dedication portrait and The End 1024 x 1024). A painted picture (JPEG) or
# anything else can never become the base, so every pass starts from the drawing.
SOURCE_SIZES = {(1216, 851), (1024, 1024)}


def png_size(data):
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def api_address():
    """Admin -> Painting's saved address, else the App Secret image_enhancer_url, else the built-in one."""
    url = C.get_setting("enhancer_api") or _secret("image_enhancer_url").strip().rstrip("/")
    if url and not url.endswith("/_/api/v1"):
        url = url.split("/_/api")[0] + "/_/api/v1"
    return url or DEFAULT_API


def _secret(name):
    try:
        return anvil.secrets.get_secret(name) or ""
    except Exception:
        return ""


def configured():
    """True once the API key is in App Secrets."""
    return bool(_secret("image_enhancer_key"))


def _use():
    enhancer.API = api_address()


def _callback_url():
    """Where Image Enhancer reports finished pictures. It only calls https addresses (so not the local test server)."""
    if not _secret("image_enhancer_webhook_secret"):
        return None
    try:
        origin = anvil.server.get_app_origin().rstrip("/")
    except Exception:
        return None
    return origin + "/_/api/paint-done" if origin.startswith("https://") else None


# ------------------------------------------------------------------------------------------- rows
def _rows(book_row):
    """This book's painted pages. Until the owner accepts the Schema Mismatch after a deploy, the live database has
    no paintings table yet: books keep working, just without paintings."""
    try:
        t = app_tables.paintings
    except AttributeError:  # table not created yet
        return []
    return list(t.search(book=book_row))  # a database error raises: delete_for/new_keys must not skip pictures


def _key():
    return secrets.token_urlsafe(18)


def _when(value):
    if not value:
        return None
    try:
        d = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def _get(row, col, default=None):
    """A column that may not exist yet (before the owner accepts the Schema Mismatch)."""
    try:
        v = row[col]
    except Exception:
        return default
    return default if v is None else v


def _set(row, **values):
    for k, v in values.items():
        try:
            row[k] = v
        except Exception as e:  # column not created yet; traceable, since auto_retries relies on it
            print("Painting._set %s failed: %r" % (k, e))


def paint_for(book_row, rows=None):
    """{"<page>": {"key", "style", "done", "checked", "flag"}}: every page with a painted picture (also while a repaint
    is on its way). done = the picture shown is the latest one; checked = the skin check ran; flag = it failed even
    after the automatic repaints."""
    out = {}
    for r in rows if rows is not None else _rows(book_row):
        if r["picture"] is not None and r["key"]:
            verified = _get(r, "verified")
            out[str(int(r["page"]))] = {"key": r["key"], "style": r["picture_style"] or r["style"],
                                        "done": r["status"] == "done", "checked": verified is not None,
                                        "flag": verified is False}
    return out


def state_for(book_row, rows=None):
    """How the painting of one book is going (for its owner), or None if it was never painted."""
    rows = rows if rows is not None else _rows(book_row)
    if not rows:
        return None
    total = Voice.page_count(book_row)
    count = {"sending": 0, "queued": 0, "working": 0, "done": 0, "failed": 0}
    eta, error, styles, pages = None, None, {}, {}
    for r in rows:
        s = r["status"] if r["status"] in count else "failed"
        count[s] += 1
        pages[str(int(r["page"]))] = s
        styles[r["style"]] = styles.get(r["style"], 0) + 1
        if s in OPEN and r["eta"] and (eta is None or r["eta"] > eta):
            eta = r["eta"]
        if s == "failed" and not error:
            error = r["error"]
    style = max(styles, key=lambda k: styles[k]) if styles else None
    now = C.now()
    left = None
    if eta is not None:
        left = max(0, int((eta - now).total_seconds()))
    open_n = count["sending"] + count["queued"] + count["working"]
    return {"style": style, "style_label": BY_STYLE.get(style, {}).get("label", style), "total": total,
            "pages": len(rows), "done": count["done"], "failed": count["failed"], "open": open_n,
            "sending": count["sending"], "working": count["working"], "missing": max(0, total - len(rows)),
            "seconds_left": left, "error": error, "page_status": pages,
            "flagged": sorted(int(r["page"]) for r in rows if _get(r, "verified") is False),
            "rechecking": len([r for r in rows if r["status"] in OPEN and _get(r, "auto_retries", 0) > 0]),
            "status": "painting" if open_n else ("failed" if count["failed"] else "done")}


def look_key(book_row, lab=False):
    """lab=True: pictures painted from the 3D renders, kept apart from those painted from the drawings.
    A fingerprint of what the pictures show: the story and the hero's look. Saved paintings are reused only while it
    matches (edit the hero, and the book needs painting again)."""
    hero = book_row["hero"]
    look = hero["look"] if hero is not None else None
    fp = {"story": book_row["story"], "look": look or {}, "words": WORDS_VERSION}
    if Stories.is_user_key(book_row["story"]):  # a written story can swap its pictures: a different picture = paint again
        s = Stories.get(book_row["story"]) or {}
        fp["pics"] = [s.get("cover")] + list(s.get("pics") or [])
    if lab:
        fp["lab"] = "3d"
    raw = json.dumps(fp, sort_keys=True, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _set_look(row, look):
    """Remember the look a page was painted for. Before the owner accepts the Schema Mismatch the live paintings table
    has no look column yet: painting then works as before, just without saving styles."""
    try:
        row["look"] = look
    except Exception:
        pass


def _row_look(row):
    try:
        return row["look"]
    except Exception:
        return None


def _saved(book_row):
    try:
        t = app_tables.saved_paintings
    except AttributeError:  # before the owner accepts the Schema Mismatch: nothing saved yet
        return []
    return list(t.search(book=book_row))


def _lab(me, lab):
    """Is this book being painted from its 3D pictures? Everyone has 3D since 2026-12-18 (admins only before)."""
    return bool(lab)


def _save(row, style, look):
    """Keep a finished picture for this book, page and style (replacing an older one)."""
    if not look or row["picture"] is None or not style:
        return
    try:
        for old in app_tables.saved_paintings.search(book=row["book"], page=row["page"], style=style):
            old.delete()
        app_tables.saved_paintings.add_row(book=row["book"], page=row["page"], style=style, look=look,
                                           picture=row["picture"], created=C.now())
    except Exception as e:  # no saved_paintings table yet; a real failure must still be traceable
        print("Painting._save failed: %r" % (e,))


def remember(book_row, rows):
    """Pictures finished before saving existed (2026-11-09): save the done ones, unless the hero changed since."""
    hero = book_row["hero"]
    lk = look_key(book_row)
    for r in rows:
        if r["status"] != "done" or r["picture"] is None or not r["picture_style"] or _row_look(r):
            continue
        if hero is not None and hero["updated"] and r["updated"] and r["updated"] < hero["updated"]:
            continue
        _set_look(r, lk)
        _save(r, r["picture_style"], lk)


def saved_styles(book_row, prune=False, lab=False):
    """{style: [pages]} saved for the hero as they look now. prune=True deletes pictures of an older look."""
    lk, other = look_key(book_row, lab), look_key(book_row, not lab)
    out = {}
    for sp in _saved(book_row):
        if sp["look"] != lk:
            if prune and sp["look"] != other:
                sp.delete()
            continue
        out.setdefault(sp["style"], []).append(int(sp["page"]))
    return dict((k, sorted(set(v))) for k, v in out.items())


def delete_saved(book_row):
    for sp in _saved(book_row):
        sp.delete()


def delete_for(book_row, keep_saved=False):
    """Removes a book's paintings (when the book or its hero goes, or "Back to the drawings" with keep_saved);
    jobs still waiting are cancelled."""
    if not keep_saved:
        delete_saved(book_row)
    rows = _rows(book_row)
    if any(r["status"] in ("queued", "working") and r["job_id"] for r in rows) and configured():
        _use()
        for r in rows:
            if r["status"] == "queued" and r["job_id"]:
                try:
                    enhancer.cancel(r["job_id"])
                except Exception:
                    pass
    for r in rows:
        r.delete()


def new_keys(book_row):
    """Fresh addresses for every painted picture: old links stop working (the family link changed)."""
    for r in _rows(book_row):
        if r["picture"] is not None:
            r["key"] = _key()


# ------------------------------------------------------------------------------------------- talking to the service
def _submit(row):
    """Send one page to Image Enhancer. Problems with the picture fail the page; the service being out of reach
    leaves it "sending" so the next check tries again."""
    if not configured():
        row.update(status="sending", error="The painting studio isn't switched on yet.", updated=C.now())
        return
    _use()
    book = row["book"]
    try:
        job = enhancer.submit(row["source"], row["style"], prompt=prompt_for(book, row["style"], row["page"], _row_hint(row)),
                              fidelity="strict",
                              megapixels=1.0, seed=_row_seed(row),
                              size="source", fmt="jpeg", ref="lhb:%s:%d" % (book.get_id(), int(row["page"])),
                              callback_url=_callback_url())
    except enhancer.EnhancerError as e:
        if e.status in (400, 413, 415, 422):
            row.update(status="failed", error=C.text(str(e), 300) or "The studio couldn't use this picture.",
                       updated=C.now())
        else:  # 401/403 (key), 429 (hourly limit), 5xx, 0 (no connection): try again later
            row.update(status="sending", error=C.text(str(e), 300) or WAITING, updated=C.now())
        return
    except Exception:
        row.update(status="sending", error=WAITING, updated=C.now())
        return
    row.update(job_id=job.get("id"), status="queued", error=None, attempts=(row["attempts"] or 0) + 1,
               updated=C.now())
    _apply(row, job)


def _row_seed(row):
    """The stable seed for this page and style, or None when the page was sent with "Paint fresh"."""
    try:
        if row["fresh"]:
            return None
    except Exception:
        pass
    return seed_for(row["book"], row["page"], row["style"])


def _apply(row, job):
    """Update a row from a job dict the service sent (status call or webhook). Done: fetch and keep the picture."""
    status = job.get("status")
    if status == "done":
        try:
            media = enhancer.result(job["id"])
        except Exception:
            return  # try again on the next check
        if not hasattr(media, "get_bytes"):
            return
        ctype = (getattr(media, "content_type", "") or "image/jpeg").split(";")[0]
        ext = {"image/png": "png", "image/webp": "webp"}.get(ctype, "jpg")
        row.update(picture=anvil.BlobMedia(ctype, media.get_bytes(), name="page-%d.%s" % (int(row["page"]), ext)),
                   picture_style=row["style"], key=_key(), status="done", error=None, eta=None, updated=C.now())
        _set(row, verified=None, skin_check=None)
        _save(row, row["style"], _row_look(row))
    elif status in ("failed", "cancelled"):
        row.update(status="failed", eta=None, updated=C.now(),
                   error=C.text(job.get("error") or "The studio couldn't paint this page.", 300))
    elif status in ("queued", "working"):
        row.update(status=status, eta=_when(job.get("eta_at")), error=None)


def sync(book_row, rows=None, force=False):
    """Check this book's unfinished pages with the service (at most every CHECK_EVERY seconds)."""
    rows = rows if rows is not None else _rows(book_row)
    todo = [r for r in rows if r["status"] in OPEN]
    if not todo or not configured():
        return rows
    now = C.now()
    if not force and all(r["checked"] and (now - r["checked"]).total_seconds() < CHECK_EVERY for r in todo):
        return rows
    _use()
    for r in todo:
        r["checked"] = now
    for r in [r for r in todo if r["status"] == "sending"]:
        _submit(r)
    waiting = [r for r in todo if r["status"] in ("queued", "working") and r["job_id"]]
    found = {}
    if len(waiting) > 3:
        try:  # one call for every open job of this app, then single calls for the ones that just finished
            for j in enhancer._call("GET", "/jobs?status=open&limit=100").get("jobs") or []:
                found[j["id"]] = j
        except Exception:
            found = {}
    for r in waiting:
        job = found.get(r["job_id"])
        if job is None:
            try:
                job = enhancer.status(r["job_id"])
            except enhancer.EnhancerError as e:
                if e.status == 404:  # the service no longer has it: send the drawing again
                    r.update(status="sending", job_id=None, error=WAITING)
                    _submit(r)
                continue
            except Exception:
                continue
        _apply(r, job)
    return rows


def _own_book(book_id, me):
    r = C.row_by_id(app_tables.books, book_id)
    if r is None or r["owner"] != me or r["is_demo"]:
        return None
    return r


def _queue():
    """The studio's queue (is the PC on, how long is the line), or None if it can't be reached."""
    if not configured():
        return None
    _use()
    try:
        info = enhancer.queue()
    except Exception:
        return None
    return {"online": bool(info.get("pc_online")), "paused": bool(info.get("paused")),
            "waiting": int(info.get("queue_length") or 0), "average_seconds": info.get("average_seconds"),
            "first_seconds": info.get("eta_new_job_seconds")}


def _reply(book_row, rows=None):
    rows = rows if rows is not None else _rows(book_row)
    return C.ok(paint=paint_for(book_row, rows), state=state_for(book_row, rows))


# ------------------------------------------------------------------------------------------- callables
@anvil.server.callable(require_user=True)
def paint_info(book_id, lab=False):
    """For the Paint dialog: the styles, whether the studio is on, its queue, and how this book is going."""
    me = C.require_user()
    r = _own_book(book_id, me)
    if r is None:
        return C.fail("You can only paint your own books.")
    rows = sync(r, force=True)
    remember(r, rows)
    return C.ok(styles=STYLES, ready=configured(), queue=_queue(), pages=Voice.page_count(r),
                paint=paint_for(r, rows), state=state_for(r, rows), saved=saved_styles(r, prune=True, lab=_lab(me, lab)))


@anvil.server.callable(require_user=True)
def paint_page(book_id, page, style, picture, fresh=False, lab=False, where=None):
    """Keep one page's drawing and send it to be painted (replaces that page's earlier painting request). The picture
    must be the page's own vector drawing (PNG at the drawing's size): it is the truth every pass starts from.
    fresh=True: a new random seed instead of the page's stable one ("Paint fresh"). lab=True: the picture is the 3D render of that drawing.
    where: the box around the hero in the picture (LH.heroWhere), told to the painter in words."""
    me = C.require_user()
    r = _own_book(book_id, me)
    if r is None:
        return C.fail("You can only paint your own books.")
    if not configured():
        return C.fail("The painting studio isn't switched on yet. Please try again later.")
    p = Voice._page(page, r)
    if p is None:
        return C.fail("That page isn't in this book.")
    if style not in BY_STYLE:
        return C.fail("Pick one of the painting styles.")
    if not isinstance(picture, anvil.Media):
        return C.fail("The picture didn't arrive. Please try again.")
    ctype = (picture.content_type or "").split(";")[0].strip().lower()
    raw = picture.get_bytes()
    if ctype != "image/png" or png_size(raw) not in SOURCE_SIZES:
        return C.fail("Only the book's own drawings can be painted. Please reload the page and try again.")
    size = len(raw)
    if size < 500 or size > MAX_BYTES:
        return C.fail("That picture is the wrong size. Please try again.")
    try:
        old = list(app_tables.paintings.search(book=r, page=p))
    except Exception:
        return C.fail("The painting studio isn't ready yet. Please try again later.")
    since = C.now() - dt.timedelta(days=1)
    mine = [x for x in app_tables.paintings.search(created=q.greater_than(since))
            if x["book"] is not None and x["book"]["owner"] == me]
    if len(mine) >= PAGES_PER_DAY and not old:
        return C.fail("That's a lot of painting for one day. Please try again tomorrow.")
    data = anvil.BlobMedia("image/png", raw, name="page-%d.png" % p)
    if old:
        row = old[0]
        for extra in old[1:]:
            extra.delete()
        if row["status"] == "queued" and row["job_id"]:
            _use()
            try:
                enhancer.cancel(row["job_id"])
            except Exception:
                pass
        row.update(style=style, source=data, job_id=None, status="sending", error=None, eta=None, attempts=0,
                   created=C.now(), updated=C.now(), checked=None)
    else:
        row = app_tables.paintings.add_row(book=r, page=p, style=style, source=data, status="sending", attempts=0,
                                           created=C.now(), updated=C.now())
    _set_look(row, look_key(r, _lab(me, lab)))
    _set(row, fresh=bool(fresh), verified=None, auto_retries=0, skin_check=None,  # (columns may not exist yet)
         hint=hint_of(where, _lab(me, lab)))
    _submit(row)
    return C.ok(page=p, status=row["status"], error=row["error"] if row["status"] == "failed" else None)


@anvil.server.callable(require_user=True)
def paint_saved(book_id, style, lab=False):
    """Use the pictures saved from an earlier painting in this style (same hero look) at once. Returns the pages used
    and the pages still missing (the dialog sends only those)."""
    me = C.require_user()
    r = _own_book(book_id, me)
    if r is None:
        return C.fail("You can only paint your own books.")
    if style not in BY_STYLE:
        return C.fail("Pick one of the painting styles.")
    lk = look_key(r, _lab(me, lab))
    rows = {}
    for x in _rows(r):
        rows.setdefault(int(x["page"]), x)
    total = Voice.page_count(r)
    used = []
    for sp in _saved(r):
        p = int(sp["page"])
        if sp["style"] != style or sp["look"] != lk or p >= total or p in used:
            continue
        row = rows.get(p)
        if row is not None and row["status"] == "queued" and row["job_id"] and configured():
            _use()
            try:
                enhancer.cancel(row["job_id"])
            except Exception:
                pass
        if row is None:
            row = rows[p] = app_tables.paintings.add_row(book=r, page=p, attempts=0, created=C.now(), status="done")
        row.update(style=style, picture=sp["picture"], picture_style=style, key=_key(), status="done", job_id=None,
                   error=None, eta=None, updated=C.now(), checked=None)
        _set(row, verified=None, auto_retries=0, skin_check=None)
        _set_look(row, lk)
        used.append(p)
    all_rows = _rows(r)
    return C.ok(used=sorted(used), missing=[p for p in range(total) if p not in used],
                paint=paint_for(r, all_rows), state=state_for(r, all_rows))


def _number(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if -200 < f < 200 else None


@anvil.server.callable(require_user=True)
def paint_verdict(book_id, page, result):
    """The owner's browser reports the skin check of a page's painted picture (LH.skinCheck). Fine: the page is checked.
    Too far off: painted again from the stored vector drawing with a new seed (at most MAX_AUTO_RETRIES times), then
    flagged. Returns {retry, flag} and the book's paint state."""
    me = C.require_user()
    r = _own_book(book_id, me)
    if r is None:
        return C.fail("You can only check your own books.")
    p = Voice._page(page, r)
    if p is None:
        return C.fail("That page isn't in this book.")
    rows = [x for x in _rows(r) if int(x["page"]) == p]
    row = rows[0] if rows else None
    if row is None or row["status"] != "done" or row["picture"] is None:
        out = _reply(r)  # nothing to judge (already repainting, or gone)
        out.update(retry=False, flag=False)
        return out
    res = result if isinstance(result, dict) else {}
    if isinstance(result, str):
        try:
            res = json.loads(result)
        except ValueError:
            res = {}
    rel = _number(res.get("relative"))
    keep = dict((k, _number(res.get(k))) for k in ("drawn", "painted", "picture", "relative", "pixels"))
    keep["skipped"] = C.text(res.get("skipped"), 80) if res.get("skipped") else None
    retry = flag = False
    if rel is None or abs(rel) <= SKIN_TOLERANCE:
        _set(row, verified=True, skin_check=keep)
    elif _get(row, "auto_retries", 0) < MAX_AUTO_RETRIES and row["source"] is not None:
        _set(row, auto_retries=_get(row, "auto_retries", 0) + 1, skin_check=keep, fresh=True, verified=None)
        for sp in _saved(r):  # don't keep a picture that doesn't look like the child
            if int(sp["page"]) == p and sp["style"] == row["picture_style"]:
                sp.delete()
        row.update(status="sending", job_id=None, error=None, eta=None, attempts=0, updated=C.now(), checked=None)
        _submit(row)  # the stored source: the page's own vector drawing
        retry = True
    else:
        _set(row, verified=False, skin_check=keep)
        flag = True
    out = _reply(r)
    out.update(retry=retry, flag=flag)
    return out


@anvil.server.callable(require_user=True)
def paint_forget(book_id):
    """Delete the pictures saved from earlier paintings (the painting on show stays)."""
    me = C.require_user()
    r = _own_book(book_id, me)
    if r is None:
        return C.fail("You can only change your own books.")
    delete_saved(r)
    return C.ok(saved={})


@anvil.server.callable(require_user=True)
def paint_status(book_id):
    """The book page asks this while pages are being painted: checks the studio and returns what's ready."""
    me = C.require_user()
    r = _own_book(book_id, me)
    if r is None:
        return C.fail("You can only see your own books.")
    return _reply(r, sync(r))


@anvil.server.callable(require_user=True)
def paint_remove(book_id):
    """Back to the drawn pictures: the painted pages come off the book (saved styles stay, to switch back later)."""
    me = C.require_user()
    r = _own_book(book_id, me)
    if r is None:
        return C.fail("You can only change your own books.")
    remember(r, _rows(r))
    delete_for(r, keep_saved=True)
    return _reply(r, [])


# ------------------------------------------------------------------------------------------- admin
def admin_stats():
    try:
        rows = list(app_tables.paintings.search())
    except Exception:
        rows = []
    books = set(r["book"].get_id() for r in rows if r["book"] is not None)
    return {"books": len(books), "done": len([r for r in rows if r["status"] == "done"]),
            "open": len([r for r in rows if r["status"] in OPEN]),
            "failed": len([r for r in rows if r["status"] == "failed"]),
            "saved": len(_all_saved())}


def _all_saved():
    try:
        return list(app_tables.saved_paintings.search())
    except Exception:
        return []


@anvil.server.callable(require_user=True)
def admin_painting():
    C.require_admin()
    return {"api": api_address(), "default_api": DEFAULT_API, "custom": bool(C.get_setting("enhancer_api")),
            "key": configured(), "webhook": bool(_secret("image_enhancer_webhook_secret")),
            "callback": _callback_url(), "stats": admin_stats()}


@anvil.server.callable(require_user=True)
def admin_painting_save(api):
    """Save the Image Enhancer address (its API base, ending in /_/api/v1). Empty = the built-in one."""
    C.require_admin()
    a = C.text(api, 300).rstrip("/")
    if not a:
        C.set_setting("enhancer_api", None)
        return C.ok(api=DEFAULT_API)
    if not re.match(r"^https?://[A-Za-z0-9.-]+(:\d+)?(/.*)?$", a):
        return C.fail("That doesn't look like a web address. Paste the Image Enhancer app's address.")
    if not a.endswith("/_/api/v1"):
        a = re.sub(r"/_/api(/v1)?$", "", a) + "/_/api/v1"
    C.set_setting("enhancer_api", a)
    return C.ok(api=a)


@anvil.server.callable(require_user=True)
def admin_painting_check():
    """Ask the studio how it is: reachable, key accepted, PC on, queue length."""
    C.require_admin()
    if not configured():
        return C.fail("Add the App Secret image_enhancer_key first (Anvil editor: App Secrets).")
    _use()
    try:
        info = enhancer.queue()
    except enhancer.EnhancerError as e:
        if e.status in (401, 403):
            return C.fail("Image Enhancer answered, but it didn't accept the key. Make a new key on its Apps & keys page.")
        return C.fail("Image Enhancer couldn't be reached at %s (%s)." % (api_address(), C.text(str(e), 160)))
    except Exception as e:
        return C.fail("Image Enhancer couldn't be reached at %s (%s)." % (api_address(), C.text(str(e), 160)))
    return C.ok(online=bool(info.get("pc_online")), paused=bool(info.get("paused")),
                waiting=int(info.get("queue_length") or 0), average_seconds=info.get("average_seconds"))


# ------------------------------------------------------------------------------------------- HTTP
@anvil.server.http_endpoint("/paint-done", methods=["POST"])
def paint_done(**kw):
    """Image Enhancer calls this when a picture is finished (or failed). Signed with the webhook secret."""
    try:
        payload = enhancer.verified_webhook()
    except Exception:
        return anvil.server.HttpResponse(403, "Bad signature", headers={"Content-Type": "text/plain"})
    job = (payload or {}).get("job") or {}
    try:
        row = app_tables.paintings.get(job_id=job.get("id")) if job.get("id") else None
    except Exception:
        row = None
    if row is not None and row["status"] in OPEN:
        _use()
        _apply(row, job)
    return anvil.server.HttpResponse(200, "OK", headers={"Content-Type": "text/plain"})


@anvil.server.http_endpoint("/painting/:key")
def painting_file(key, **kw):
    """One painted picture. The key is the only way in (it changes with the family link and with every repaint)."""
    key = str(key or "")
    try:
        row = app_tables.paintings.get(key=key) if KEY_RE.match(key) else None
    except Exception:
        row = None
    if row is None or row["picture"] is None:
        return anvil.server.HttpResponse(404, "Not found", headers={"Content-Type": "text/plain"})
    etag = '"%s"' % key
    headers = {"Content-Type": row["picture"].content_type or "image/jpeg", "Cache-Control": "private, no-cache",
               "ETag": etag}
    req = getattr(anvil.server, "request", None)
    req_headers = (getattr(req, "headers", None) or {}) if req is not None else {}
    if req_headers.get("if-none-match") == etag:
        return anvil.server.HttpResponse(304, "", headers=headers)
    return anvil.server.HttpResponse(200, row["picture"], headers=headers)
