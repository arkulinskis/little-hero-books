from anvil import *

from ._anvil_designer import CartoonsTemplate
from ... import books, state


class Cartoons(CartoonsTemplate):
    """#cartoons: every book is also a cartoon (lh-toon.js plays it). Yours (newest first, "Directed by you" when you
    changed something), new cartoons for your first hero (makes the book, then opens its cartoon), and the example
    cartoons everyone can watch. Guests see the examples and the make-yours card. One server call: get_cartoons."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.new_panel.add_event_handler("x-make", self._make)
        d = state.call("get_cartoons") or {"mine": [], "examples": [], "heroes": []}
        me = state.me()
        mine, heroes = d["mine"], d["heroes"]
        self._heroes = heroes
        self.mine_part.visible = bool(me)
        self.mine_panel.items = mine
        self.no_mine.visible = not mine
        self.mine_note.text = state.plural(len(mine), "cartoon") if mine else ""
        self.no_hero_link.visible = not heroes
        self.no_mine_text.text = ("Pick a story below and %s stars in a cartoon of it." % heroes[0]["name"]) if heroes \
            else "Design a cartoon look-alike of your child, then pick a story: every book plays as a cartoon."
        lead = heroes[0] if heroes else None
        made = set((c["hero"]["id"], c["story"]["key"]) for c in mine)
        nxt = [s for s in books.seasonal(books.stories()) if lead and (lead["id"], s["key"]) not in made][:4] if lead else []
        self.new_part.visible = bool(nxt)
        if lead:
            self.new_title.text = "New cartoons for %s" % lead["name"]
        self.new_panel.items = [{"story": s, "hero": lead} for s in nxt]
        ex = [dict(c, show_owner=True) for c in d["examples"]]
        self.examples_part.visible = bool(ex)
        self.examples_panel.items = ex
        self.cta.visible = not me
        if ex:
            self.cta.hero = ex[0]["hero"]

    def _make(self, story, **event_args):
        h = self._heroes
        books.make_book(story, h, h[0]["id"] if h else None, then="cartoon")
