"""Email it: send one of your books to family and friends by email (added 2026-12-15, the user's ask).

The owner types up to 5 addresses, their own name and a short note. Each person gets an email from Anvil's Email
service with the cover picture (drawn in the browser: LH.coverPicture, sent as a JPEG), the note and a big "Read the
book" button: the book's family link (#read/<key>), made first if the book has none. A wrapped gift stays a surprise:
the email says there is a present and the link shows it wrapped.

Privacy: the addresses are used once to send and are never stored. The table `book_emails` keeps only who sent how
many emails when (for the daily limit). The sender's own email address is only shown if they tick "Let them reply
to me" (Anvil's send() has no Reply-To, so the address goes in the text).
Limits: 5 people per email, 25 people a day per account. Before the Schema Mismatch is accepted (no `book_emails`
table yet) the limit falls back to this browser session.
"""
import datetime as dt
import html
import re

import anvil.email
import anvil.server
from anvil.tables import app_tables

from . import common as C
from . import Gifts, Painting, Stories, Voice

MAX_TO = 5
PER_DAY = 25
FROM = "books"  # books@<the app's domain> where Anvil allows it, otherwise Anvil's own address
EMAIL_RE = re.compile(r"^[^@\s,;<>\"]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$")
INK, BRAND, PAPER, SOFT = "#2B2350", "#D9532E", "#FFF8EC", "#6D6490"


def _table():
    try:
        return app_tables.book_emails
    except AttributeError:  # table not created yet (Schema Mismatch not accepted)
        return None


def parse_addresses(raw):
    """'a@x.com, b@y.org' (commas, semicolons, spaces or new lines) -> (clean unique list, list of bad bits)."""
    parts = [p.strip().strip("<>").strip() for p in re.split(r"[\s,;]+", str(raw or "")) if p.strip()]
    good, wrong = [], []
    for p in parts:
        if EMAIL_RE.match(p):
            if p.lower() not in [g.lower() for g in good]:
                good.append(p)
        else:
            wrong.append(p[:60])
    return good, wrong


def sent_today(me):
    """How many people this account emailed books to in the last 24 hours (None: no table yet)."""
    t = _table()
    if t is None:
        return None
    since = C.now() - dt.timedelta(hours=24)
    return sum(int(r["recipients"] or 0) for r in t.search(sender=me) if r["sent"] and r["sent"] >= since)


def _origin():
    from . import seo_routes
    return seo_routes.origin()


def _title(story, hero_row):
    return str(story["title"]).replace("{name}", (hero_row["name"] if hero_row else "") or "Your hero")


def _esc(s):
    return html.escape(str(s or ""), quote=True)


def build(title, hero_name, sender, note, url, gift, reply_email, has_cover):
    """(subject, text, html) for one book email. Pure: tested on its own."""
    if gift and not gift.get("opened"):
        subject = "%s sent you a present: a Little Hero book" % sender
        when = ""
        if gift.get("open_on"):
            d = dt.date.fromisoformat(gift["open_on"])
            when = " It opens on %d %s." % (d.day, d.strftime("%B"))
        lead = "%s sent you a present! It's a picture book starring %s, still wrapped.%s" % (sender, hero_name, when)
        button = "Open the present"
    else:
        subject = "%s sent you a book: %s" % (sender, title)
        lead = "%s sent you a picture book starring %s: “%s”." % (sender, hero_name, title)
        button = "Read the book"
    reply = ("To reply, write to %s." % reply_email) if reply_email else \
        "This email comes from Little Hero App, so replies don't reach %s." % sender
    tail = ("You got this email because %s typed your address into Little Hero App to send you this book. "
            "We used it once, to send this email, and didn't keep it." % sender)
    text = "\n\n".join(x for x in [lead, ("%s wrote:\n%s" % (sender, note)) if note else "",
                                   "%s: %s" % (button, url),
                                   "It reads in any browser, on a phone or a computer, without an account.",
                                   reply, tail, "Little Hero App: personalised picture books. %s" % _origin()] if x)
    note_html = ('<div style="margin:18px 0;padding:14px 16px;background:#fff;border-left:4px solid %s;border-radius:10px;'
                 'white-space:pre-wrap;font-size:16px;line-height:1.5">%s</div>' % (BRAND, _esc(note))) if note else ""
    cover = ('<img src="cid:cover" alt="The cover of %s" width="520" style="display:block;width:100%%;max-width:520px;'
             'height:auto;border-radius:16px;margin:0 auto 18px">' % _esc(title)) if has_cover else ""
    body = (
        '<div style="background:%s;padding:24px 12px;font-family:Nunito,Arial,sans-serif;color:%s">'
        '<div style="max-width:560px;margin:0 auto;background:#FFFDF7;border-radius:20px;padding:24px 20px">'
        '%s<h1 style="font-size:24px;line-height:1.25;margin:0 0 8px;color:%s">%s</h1>'
        '<p style="font-size:16px;line-height:1.5;margin:0">%s</p>%s'
        '<p style="text-align:center;margin:22px 0"><a href="%s" style="display:inline-block;background:%s;color:#fff;'
        'text-decoration:none;font-weight:800;font-size:18px;padding:14px 26px;border-radius:999px">%s</a></p>'
        '<p style="font-size:14px;line-height:1.5;color:%s;margin:0 0 8px">It reads in any browser, on a phone or a '
        'computer, without an account. %s</p>'
        '<p style="font-size:12px;line-height:1.5;color:%s;margin:16px 0 0">%s<br><a href="%s" style="color:%s">'
        'Little Hero App</a>: personalised picture books.</p></div></div>'
    ) % (PAPER, INK, cover, INK, _esc(title), _esc(lead), note_html, _esc(url), BRAND, _esc(button), SOFT, _esc(reply),
         SOFT, _esc(tail), _esc(_origin()), SOFT)
    return subject, text, body


@anvil.server.callable(require_user=True)
def email_book(book_id, to, sender, note="", show_email=False, cover=None):
    """Email one of your books to up to 5 people. to: the addresses as typed. cover: the cover JPEG/PNG (optional).
    Returns {"ok", "sent": n, "left": people left today or None}."""
    me = C.require_user()
    r = C.row_by_id(app_tables.books, book_id)
    if r is None or r["owner"] != me or r["is_demo"]:
        return C.fail("You can only email your own books.")
    story = Stories.get(r["story"])
    if story is None or r["hero"] is None:
        return C.fail("This book can't be opened any more, so it can't be emailed.")
    good, wrong = parse_addresses(to)
    if wrong:
        return C.fail("This doesn't look like an email address: %s" % wrong[0])
    if not good:
        return C.fail("Type at least one email address.")
    if len(good) > MAX_TO:
        return C.fail("You can send to up to %d people at a time." % MAX_TO)
    sender = C.text(sender, 60)
    if not sender:
        return C.fail("Type your name, so they know who it's from.")
    note = C.text(note, 600, multiline=True)
    done = sent_today(me)
    if done is None:
        if C.rate_limited("email_book", 5, 24 * 3600):
            return C.fail("You've sent a lot of books today. Please try again tomorrow.")
    elif done + len(good) > PER_DAY:
        left = max(0, PER_DAY - done)
        return C.fail("You can email books to %d people a day. %s" % (
            PER_DAY, ("You have %d left today." % left) if left else "Please try again tomorrow."))
    pic = None
    if cover is not None:
        ctype = str(getattr(cover, "content_type", "") or "")
        size = getattr(cover, "length", 0) or 0
        if ctype not in ("image/jpeg", "image/png") or size > 2_000_000:
            return C.fail("The cover picture couldn't be attached. Please try again.")
        pic = cover
    if not r["share_key"]:
        r["share_key"] = C.link_key()
        Voice.new_keys(r)
        Painting.new_keys(r)
    url = "%s/#read/%s" % (_origin(), r["share_key"])
    gift = Gifts.gift_for(r)
    reply_email = me["email"] if show_email else None
    subject, text, body = build(_title(story, r["hero"]), r["hero"]["name"] or "your hero", sender, note, url, gift,
                                reply_email, pic is not None)
    kw: dict = {"from_address": FROM, "from_name": "%s via Little Hero App" % sender, "subject": subject,
          "text": text, "html": body}
    if pic is not None:
        kw["inline_attachments"] = {"cover": pic}
    sent = 0
    for address in good:  # one email each: nobody sees the other addresses
        try:
            anvil.email.send(to=address, **kw)
        except Exception as e:
            print("email_book to one address failed: %r" % (e,))
            if sent == 0:
                return C.fail("The email couldn't be sent just now. Please try again in a minute.")
            break
        sent += 1
    t = _table()
    if t is not None:
        t.add_row(sender=me, sent=C.now(), recipients=sent)
    if sent < len(good):
        return C.fail("Sent to %d of %d people, then sending stopped. Please try the others again in a minute." % (
            sent, len(good)))
    left = None if done is None else max(0, PER_DAY - done - sent)
    return C.ok(sent=sent, left=left, share_key=r["share_key"], shared=True)
