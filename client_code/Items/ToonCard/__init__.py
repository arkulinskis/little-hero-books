from anvil import *
import anvil.js

from ._anvil_designer import ToonCardTemplate
from ... import lh, router, state


class ToonCard(ToonCardTemplate):
    """A cartoon on the Cartoons page: the cover picture with a play button, the title, whose it is.
    item = a cartoon from get_cartoons (+ "show_owner" on the example shelf). The whole card links to #cartoon/<id>."""

    def __init__(self, **properties):
        super().__init__(**properties)
        c = self.item
        state.set_attr(self, "href", router.href("cartoon", c["id"]))
        state.set_attr(self, "aria-label", "Watch the cartoon " + lh.title(c["story"], c["hero"]))
        anvil.js.get_dom_node(self.poster).innerHTML = lh.scene_svg(c["story"], "cover", c["hero"], clip=lh.uid("tc"),
                                                                    flat=c.get("look3d") is False)
        self.title.text = lh.title(c["story"], c["hero"])
        self.who.text = ("Starring %s" % c["hero"]["name"]) if not c.get("show_owner") else ("%s’s cartoon" % c["hero"]["name"])
        self.badge.visible = bool(c.get("directed"))
        self.badge.text = "Directed by you"
