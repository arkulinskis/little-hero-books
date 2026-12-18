from anvil import *

from ._anvil_designer import FeatureStoryTemplate
from ... import lh, router, state


class FeatureStory(FeatureStoryTemplate):
    """A featured story on the landing page (2026-12-18): its cover with today's example kid, opening the story to read
    at once, no account needed. item = {"story": {key, title, color}, "hero": {...}}."""

    def __init__(self, **properties):
        super().__init__(**properties)
        s = self.item["story"]
        state.set_attr(self.dom_nodes["link"], "href", router.href("story", s["key"]))
        state.set_attr(self.dom_nodes["link"], "aria-label", "Read " + lh.title(s, self.item["hero"]))
