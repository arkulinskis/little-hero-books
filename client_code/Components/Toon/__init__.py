import json

from anvil import *
import anvil.js

from ._anvil_designer import ToonTemplate
from ... import lh


class Toon(ToonTemplate):
    """The cartoon player. Set `book` and `direction`; the page talks to it through the methods below (the engine's
    controller does the work). It stops playing and lets go of the keyboard when the page closes (hide)."""

    def __init__(self, **properties):
        self._book, self._direction, self._ctl, self._ready = None, None, None, False
        super().__init__(**properties)
        self._ready = True
        self._mount()

    def _mount(self):
        if not self._ready or not self._book:
            return
        self._unmount()
        opts = {"direction": json.dumps(self._direction or {}),
                "onShot": anvil.js.report_exceptions(lambda k: self.raise_event("shot", index=int(k))),
                "onPath": anvil.js.report_exceptions(self._path),
                "onEnd": anvil.js.report_exceptions(lambda: self.raise_event("ended"))}
        self._ctl = lh.toon_player(self.dom_nodes["mount"], self._book, opts)

    def _path(self, k, points):
        self.raise_event("path", index=int(k), points=json.loads(points))

    def _unmount(self):
        if self._ctl is not None:
            self._ctl.destroy()
            self._ctl = None

    @handle("", "show")
    def form_show(self, **event_args):
        if self._ctl is None:
            self._mount()

    @handle("", "hide")
    def form_hide(self, **event_args):
        self._unmount()

    # ---- what the page can ask
    def shots(self):
        """The scenes as plain dicts: k, kind (title/page/end), i, start, dur, act, cam, fx, tr, auto, say, path, text."""
        return json.loads(self._ctl.shots()) if self._ctl is not None else []

    def total(self):
        return float(self._ctl.total()) if self._ctl is not None else 0.0

    def current(self):
        return int(self._ctl.current()) if self._ctl is not None else 0

    def go(self, k):
        if self._ctl is not None:
            self._ctl.go(k)

    def play(self):
        if self._ctl is not None:
            self._ctl.play()

    def pause(self):
        if self._ctl is not None:
            self._ctl.pause()

    def set_direction(self, direction):
        """Show a changed direction straight away (keeps the place in the cartoon)."""
        self._direction = direction
        if self._ctl is not None:
            self._ctl.setDirection(json.dumps(direction or {}))

    def set_shape(self, shape):
        if self._ctl is not None:
            self._ctl.setShape(shape)

    def record_path(self, k):
        """Get ready to record scene k's path: the owner then presses and drags the hero. False = no hero there."""
        return bool(self._ctl.recordPath(k)) if self._ctl is not None else False

    def cancel_record(self):
        if self._ctl is not None:
            self._ctl.cancelRecord()

    def make_video(self, progress, until=0):
        """Play the whole cartoon once and record it. Waits; returns the video (a JavaScript Blob).
        progress(fraction) is called every ~0.4 s. Raises anvil.js.ExternalError when it can't (or was cancelled)."""
        if self._ctl is None:
            raise RuntimeError("The cartoon isn't ready yet.")
        return self._ctl.exportVideo({"onProgress": progress, "until": until})

    def cancel_video(self):
        if self._ctl is not None:
            self._ctl.cancelExport()

    @property
    def book(self):
        return self._book

    @book.setter
    def book(self, value):
        self._book = value
        self._mount()

    @property
    def direction(self):
        return self._direction

    @direction.setter
    def direction(self, value):
        self._direction = value
        if self._ctl is not None:
            self._ctl.setDirection(json.dumps(value or {}))
