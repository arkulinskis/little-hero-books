from anvil import *

from ._anvil_designer import ToonChipTemplate
from ... import state


class ToonChip(ToonChipTemplate):
    """One choice in the cartoon director (an action, a camera move, an effect, a transition).
    item = {"group", "key", "label", "on"}. Raises x-chip(group, key) on the RepeatingPanel."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.classes["on"] = bool(self.item.get("on"))
        self.classes["auto"] = self.item.get("key") == "auto"
        state.set_attr(self, "aria-pressed", "true" if self.item.get("on") else "false")

    def chip_click(self, event):
        self.parent.raise_event("x-chip", group=self.item["group"], key=self.item["key"])
