"""Landing-page themes (2026-12-18): a season can dress the front page with its own look and words and pick the stories
shown first. The theme in season is used; #landing/<theme> previews any of them (e.g. #landing/christmas). Add a theme
here: span (month, day) .. (month, day), copy, featured story keys (missing ones are skipped), the open-book picture
(story key + page index) and a page line, and a CSS class (app.css: .lp-theme-<key>)."""
import datetime


class Theme:
    def __init__(self, eyebrow="", h1="", lead="", cta_read="", cta_read_href="", featured_head="", featured_sub="",
                 featured=(), art=("bears", 3), art_text="", art_num=1, span=None):
        self.eyebrow, self.h1, self.lead = str(eyebrow), str(h1), str(lead)
        self.cta_read, self.cta_read_href = str(cta_read), str(cta_read_href)
        self.featured_head, self.featured_sub = str(featured_head), str(featured_sub)
        self.featured = [str(k) for k in featured]
        self.art_key, self.art_page = str(art[0]), art[1]
        self.art_text, self.art_num = str(art_text), int(art_num)
        self.span = span  # ((month, day), (month, day)) or None


THEMES = {
    "christmas": Theme(**{
        "span": ((11, 15), (12, 31)),
        "eyebrow": "Christmas stories, starring your child",
        "h1": "This Christmas, the hero of the story is <em>your child</em>",
        "lead": ("Snowy nights, a sleigh that needs a helper, a reindeer who lost his jingle. Read a Christmas story "
                 "right now, no account needed, then make your child the hero of every page."),
        "cta_read": "Read a Christmas story",
        "cta_read_href": "#story/christmas",
        "featured_head": "Christmas stories to read tonight",
        "featured_sub": "No account needed: open one and press Read to me. Sign up free to put your own child in it.",
        "featured": ["christmas", "santahelper", "jingle", "xmaswish", "firtree", "mitten", "snowmaiden", "gingerbread"],
        "art": ("christmas", 8),
        "art_text": ("By the very last line, {name}’s eyes were closing. Outside, the snow fell softly, and far away, "
                     "high above the rooftops, something jingled."),
        "art_num": 10,
    }),
    "default": Theme(**{
        "span": None,
        "eyebrow": "Personalised picture books",
        "h1": "Classic bedtime stories, <em>starring your child</em>",
        "lead": ("Build a cartoon look-alike of your little one, from curls to freckles. Then watch them step into "
                 "{count} stories (or one you write yourself), read them as books or cartoons, and keep each one as a PDF."),
        "cta_read": "Read a story now",
        "cta_read_href": "#story/bears",
        "featured_head": "Jump into a story",
        "featured_sub": "No account needed: open one and press Read to me. Sign up free to put your own child in it.",
        "featured": ["bears", "dragon", "foxgrapes", "bremen", "frogprince", "puddles", "owlcat", "tortoise"],
        "art": ("bears", 3),
        "art_text": ("{name} tried the big bowl. “Too hot!” Then the middle bowl. “Too cold!” Then the wee bowl. "
                     "“Just right!” said {name}, and before {he} knew it, the little bowl was empty. Oops!"),
        "art_num": 4,
    }),
}


def _md(today=None):
    d = today or datetime.date.today()
    return (d.month, d.day)


def current(preview=None, today=None):
    """The theme key to show: a preview asked for by address, else the one in season, else "default"."""
    if preview in THEMES:
        return preview
    md = _md(today)
    for key, t in THEMES.items():
        span = t.span
        if span and tuple(span[0]) <= md <= tuple(span[1]):
            return key
    return "default"
