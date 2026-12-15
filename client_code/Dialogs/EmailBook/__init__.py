import anvil.js
from anvil import *

from ._anvil_designer import EmailBookTemplate
from ... import lh, state


class EmailBook(EmailBookTemplate):
    """"Email it": send a book to up to 5 people (EmailBook.py). Each gets the cover picture (LH.coverPicture, drawn here),
    the note and a button to the family link, which the server makes if the book has none. A wrapped gift stays wrapped.
    Updates book["share_key"] / book["shared"] in place; closes with the number of people it went to, or None."""

    def __init__(self, book, **properties):
        super().__init__(**properties)
        self.book = book
        hero = book.get("hero") or {}
        name = hero.get("name") or "your hero"
        self.intro.text = ("Send %s to grandparents, friends and family. They read it in any browser, no account "
                           "needed, and see %s’s name and cartoon, never your email (unless you tick the box)."
                           % (lh.title(book["story"], hero), name))
        if book.get("gift") and not (book["gift"] or {}).get("opened"):
            self.intro.text += " It’s gift-wrapped, so they get the wrapped present."
        me = state.me() or {}
        self.name_box.text = me.get("name") or ""
        self.note_box.placeholder = "We made this for %s. Read it together at bedtime!" % name

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)

    def _cover(self):
        """The cover as a JPEG Media, or None if the browser couldn't draw it (the email still goes, without it)."""
        try:
            return anvil.js.to_media(lh.cover_picture(self.book))
        except Exception as e:
            print("cover picture failed: %r" % (e,))
            return None

    @handle("send_button", "click")
    def send_button_click(self, **event_args):
        if not (self.to_box.text or "").strip():
            state.toast("Type at least one email address.", "error")
            self.to_box.focus()
            return
        if not (self.name_box.text or "").strip():
            state.toast("Type your name, so they know who it's from.", "error")
            self.name_box.focus()
            return
        self.send_button.enabled = False
        self.send_button.text = "Sending…"
        try:
            r = state.call("email_book", self.book["id"], self.to_box.text or "", self.name_box.text or "",
                           self.note_box.text or "", bool(self.reply_box.checked), self._cover())
        finally:
            self.send_button.enabled = True
            self.send_button.text = "Send"
        if r:
            self.book["share_key"] = r.get("share_key")
            self.book["shared"] = True
            state.toast("Sent to %s!" % state.plural(r["sent"], "person", "people"), "ok")
            self.raise_event("x-close-alert", value=r["sent"])
