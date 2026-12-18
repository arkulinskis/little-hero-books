"""Python face of the drawing engines (theme/assets/lh-*.js, window.LH).

The cartoon people, the 108 story pictures, the page-turning reader and the PDF writer stay JavaScript: they build
thousands of SVG strings and canvas pixels, which the browser does fast and Skulpt (Anvil's client Python) does slowly.
Forms never touch window.LH directly; they call these functions (or use the Components.* that wrap them).
Python dicts and lists become JavaScript objects automatically on the way in.
"""
from anvil.js import window

LH = window.LH
STORY_KEYS = ["bears", "beanstalk", "turnip", "porridge", "emperor", "hen", "elves", "pea", "gingerbread", "duckling",
              "goats", "tortoise", "lion", "stonesoup", "mice", "star", "puddles", "dragon", "christmas"]
GENERIC = {"name": "Little Hero", "pronoun": "they", "look": None, "generic": True}
PRONOUN_LABELS = {"she": "she / her", "he": "he / him", "they": "they / them"}


def avatar_svg(look, **opts):
    """The cartoon (look=None draws the dashed 'your hero here' outline). opts: pose, mood, crop ('head'/'hat'), fit."""
    return LH.avatarSvg(look, opts)


def scene_svg(story_key, page, hero, **opts):
    """One story picture: page 0..8 or 'cover'. opts: clip (unique id), outline, grain."""
    return LH.sceneSvg(story_key, page, hero, opts)


def pic_svg(ref, hero, **opts):
    """A library picture by reference ("bears:3", "bears:cover"): what a written story's page borrows."""
    key, _, page = (ref or "star:cover").partition(":")
    return LH.sceneSvg(key, "cover" if page == "cover" else int(page or 0), hero, opts)


def pic_name(ref, stories):
    """'The Three Bears, page 4' for a picture reference (stories = the library's story list)."""
    key, _, page = (ref or "").partition(":")
    s = next((x for x in stories if x["key"] == key), None)
    if s is None:
        return "A picture"
    return s["plain"] + (", cover" if page == "cover" else ", page %d" % (int(page or 0) + 1))


def has_pictures(story_key):
    """Does this library story have its pictures in this browser (lh-scenes.js or lh-stories-more.js)?"""
    return bool(LH.hasStoryPictures(story_key))


def cover_html(story, hero, sub=None, outline=False, flat=False):
    return LH.coverHtml(story, hero, {"sub": sub, "outline": outline, "flat": bool(flat)})


def title(story, hero):
    """'{name} and the Three Bears' with the hero's name (or 'Little Hero')."""
    return LH.title(story, hero)


def fill(text, hero):
    """Swap {name} {he} {his} ... for the hero's name and pronouns."""
    return LH.fill(text, hero or GENERIC)


def dedication(book):
    return LH.dedication(book)


def uid(prefix="lh"):
    return LH.uid(prefix)


def normal(look):
    """A look with every key filled in (new options get their defaults)."""
    return dict(LH.normal(look))


def random_look(keep=None):
    return dict(LH.normal(LH.randomLook(keep)))


def default_look():
    return dict(LH.normal(LH.DEFAULT_LOOK))


def options(key):
    """The choices for one look key: [[value, label], ...] (colour keys are plain values)."""
    return list(LH.OPTIONS[key])


def colour_of(key, value):
    table = {"skin": "skin", "hairColor": "hair", "eyeColor": "eye"}.get(key, "cloth")
    return LH.COL[table][value]


def colour_name(value):
    return LH.COLOR_NAMES[value] or value


def pdf_pages(book, opts):
    return LH.pdfPages(book, opts).length


def print_sizes():
    return [dict(s) for s in LH.PRINT_SIZES]


def bleeds():
    return [dict(b) for b in LH.BLEEDS]


def file_name(book, opts):
    return LH.fileName(book, opts)


def make_pdf(book, progress, opts):
    """Draw every page and write the PDF (a JavaScript Blob). Waits until it is done; progress(i, total) is called
    after each page."""
    return LH.makePdf(book, progress, opts)


def reader(node, book, opts):
    """Mount the page-turning reader into a DOM node. Returns its controller (go, destroy)."""
    return LH.reader(node, book, opts)


def paint_picture(book, index):
    """One page's picture as a PNG (a JavaScript Blob) for the painting studio. Waits until it is drawn."""
    return LH.paintPicture(book, index)


def hero_where(book, index):
    """Where the hero is in a page's picture, as fractions of it: {x0, y0, x1, y1, px} or {} (hero too small)."""
    import json
    try:
        return json.loads(LH.heroWhere(book, index)) or None
    except Exception:
        return None


def skin_check(book, index, src):
    """Compare the hero's skin in a painted picture (its address) with the drawing. A JSON string: {skipped} or
    {drawn, painted, picture, relative, pixels} (lightness, CIE L*). Waits until both pictures are drawn."""
    return LH.skinCheck(book, index, src)


def has_paint(book):
    return bool(LH.hasPaint(book))


# ---- Gift it (2026-11-20): the present, the countdown and the printable card (lh-book.js)
def today():
    """The viewer's own date, 'YYYY-MM-DD' (window.LH_TODAY overrides it in tests)."""
    return str(LH.today())


def gift_html(hero, gift, state, story=None):
    """The wrapped present (state: locked, ready, unwrapping, open), with the book's cover inside when story is given."""
    return LH.giftHtml(hero, gift, state, story)


def gift_sleeps(open_on):
    """Nights until the present opens (0 = today, past, or any time)."""
    return int(LH.giftSleeps(open_on or None))


def gift_day(open_on, long=False):
    """'25 Dec', or 'Thursday 25 December' with long=True ('' for any time)."""
    return str(LH.giftDay(open_on or None, bool(long)))


def gift_card(book, gift, url):
    """The 5 x 7 in gift card with a QR code to url, as a PNG (a JavaScript Blob). Waits until it is drawn."""
    return LH.giftCard(book, gift, url)


def cover_picture(book):
    """The cover's drawing as a JPEG (a JavaScript Blob) for "Email it". Waits until it is drawn."""
    return LH.coverPicture(book)


def share_or_save(blob, name, title):
    """Phones: the share sheet with the file; elsewhere a download. Returns 'shared', 'cancelled' or 'saved'."""
    return str(LH.shareOrSave(blob, name, title))


def share_link(url, title, text):
    """The phone's share sheet for a link. Returns 'shared', 'cancelled' or 'none' (no share sheet here)."""
    return str(LH.shareLink(url, title, text))


# ---- Cartoons (2026-12-11): every book plays as an animated cartoon (lh-toon.js)
def toon_player(node, book, opts):
    """Mount the cartoon player into a DOM node. Returns its controller (play, pause, go, setDirection, setShape,
    recordPath, startExport, shots, state, destroy). book = as_book(...) with voiceBase; opts: direction (JSON),
    onShot(k), onPath(k, points JSON), onEnd()."""
    return LH.toon.player(node, book, opts)


def can_make_video():
    """This browser can record the cartoon as a video (MediaRecorder + canvas.captureStream)."""
    return bool(LH.toon.canExport())


def video_kind():
    """'mp4' or 'webm': what a downloaded cartoon will be."""
    return "mp4" if "mp4" in str(LH.toon.videoType() or "") else "webm"
