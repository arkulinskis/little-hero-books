import anvil.js
from anvil import *

from ._anvil_designer import ToonVideoTemplate
from ... import lh, state

SHAPE_NAMES = {"wide": "wide (16:9)", "reel": "reel (9:16)", "square": "square (1:1)"}


def secs(s):
    s = int(round(s))
    return "%d:%02d" % (s // 60, s % 60)


class ToonVideo(ToonVideoTemplate):
    """"Make a video": the cartoon plays once from the start and the browser records it (lh-toon.js exportVideo:
    the canvas + music, sound effects and recorded voices), then it is shared (phones) or downloaded. Cancel stops it.
    Opens with the page's Toon component, the book and the shape."""

    def __init__(self, toon, book, shape, **properties):
        super().__init__(**properties)
        self.toon, self.book, self.shape = toon, book, shape
        self._busy = False
        self.bar_box.visible = False
        self.message.text = ("The cartoon plays once from the start and is recorded as a %s %s video (%s). Keep this "
                             "tab open and in front while it records." % (SHAPE_NAMES.get(shape, shape), lh.video_kind().upper(),
                                                                         secs(toon.total())))

    def _progress(self, p):
        pct = int(round(float(p) * 100))
        self.bar.style["width"] = "%d%%" % pct
        state.set_attr(self.bar_box, "aria-valuenow", str(pct))
        self.message.text = "Recording… %d%%. Keep this tab open and in front." % pct

    @handle("start_button", "click")
    def start_button_click(self, **event_args):
        self._busy = True
        self.start_button.visible = False
        self.bar_box.visible = True
        self.heading.text = "Recording your cartoon…"
        self._progress(0)
        try:
            blob = self.toon.make_video(anvil.js.report_exceptions(self._progress))
        except anvil.js.ExternalError as e:
            self._busy = False
            msg = str(e.original_error.message or "")
            if msg == "cancelled":
                return
            self.heading.text = "The video couldn’t be made"
            self.message.text = msg or "Please try again."
            self.bar_box.visible = False
            self.start_button.visible = True
            self.start_button.text = "Try again"
            return
        self._busy = False
        name = "%s (%s).%s" % (lh.title(self.book["story"], self.book["hero"]), self.shape, lh.video_kind())
        name = "".join(ch for ch in name if ch not in '\/:*?"<>|')
        how = lh.share_or_save(blob, name, lh.title(self.book["story"], self.book["hero"]))
        self.heading.text = "Your cartoon video is ready!"
        size = max(1, int(round(blob.size / 1048576.0)))
        self.message.text = ("%s (%d MB) is in your downloads. Send it to the family, or play it on the TV." % (name, size)) \
            if how == "saved" else "Shared! You can make another one any time."
        self.bar_box.visible = False
        self.privacy_note.visible = False
        self.cancel_button.visible = False
        self.done_button.visible = True
        state.confetti()

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        if self._busy:
            self.toon.cancel_video()
        self.raise_event("x-close-alert", value=None)

    @handle("done_button", "click")
    def done_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
