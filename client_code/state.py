"""App-wide client state and small helpers every form uses.

    state.me()                 the signed-in person as a dict {id, email, name, is_admin, joined}, or None
    state.set_me(me)           after sign in / sign out / a profile change
    state.call(fn, *args)      anvil.server.call that turns an expected {"ok": False, "error": ...} reply into a toast
                               and returns None; any other reply comes back unchanged. Unexpected errors still raise.
    state.toast(msg, kind)     a short notification; kind "ok" or "error" picks the colour (theme roles)
    state.store_get/store_set  this browser's storage (same keys as the JavaScript version, so drafts carry over)
    state.set_theme(t)         "auto", "light" or "dark"
    state.confetti()           the celebration from the drawing engine
    state.set_frame(f)         the site frame setting {style, who, snow} (Admin -> Site frame); shows or hides it
    state.set_attr(c, name, v) an HTML attribute on a component's root (href on a named <a>, aria-label ...)
"""
import anvil.js
import anvil.server
from anvil import Notification
from anvil.js import window

_state = {"me": None, "frame": None}


def me():
    return _state["me"]


def set_me(value):
    _state["me"] = value or None
    window.LH.lab3d.allow(True)  # 3D pictures (theme/assets/lh-3d-boot.js): everyone, on by default (2026-12-18)
    _paint_frame()  # "admins only" frames appear / go away on sign in and out


def set_frame(value):
    _state["frame"] = value or None
    _paint_frame()


def frame():
    return _state["frame"]


def _paint_frame():
    """The see-through seasonal frame over every page (theme/assets/site-frame.js). who: off, admins (a preview only
    admins see), season (everyone, 15 Nov to 31 Dec), everyone."""
    f = _state["frame"] or {}
    who = f.get("who") or "off"
    show = who == "everyone" or (who == "admins" and is_admin())
    if who == "season":
        from . import books
        show = books.in_span(books.SEASONS["christmas"])
    sf = window.get("SiteFrame")
    if not sf:
        return
    if show:
        sf.show(f.get("style") or "christmas", {"snow": f.get("snow", True) is not False})
    else:
        sf.hide()


def is_admin():
    m = _state["me"]
    return bool(m and m.get("is_admin"))


def toast(message, kind=None):
    timeout = 6.5 if kind == "error" else 3.2
    try:
        n = Notification(message, timeout=timeout, role=kind)
    except TypeError:  # the open-source App Server 1.18 has no `role` yet: its older `style` gives the same classes
        n = Notification(message, timeout=timeout, style={"ok": "success", "error": "danger"}.get(kind or "", "info"))
    n.show()


def call(fn, *args):
    """Server call for the normal "do something" flows. {"ok": False, "error"} replies are expected problems
    (a missing name, a book that is private): show them and return None."""
    r = anvil.server.call(fn, *args)
    if isinstance(r, dict) and r.get("ok") is False:
        toast(r.get("error") or "That didn't work.", "error")
        return None
    return r


def call_quiet(fn, *args):
    """No spinner, nothing shown if it fails (reading counters and other background calls)."""
    try:
        return anvil.server.call_s(fn, *args)
    except anvil.server.AppOfflineError:
        return None


def set_attr(component, name, value):
    """Set an HTML attribute (href, aria-label, title) on a component's root element.
    (HtmlComponent.attrs does this on hosted Anvil, but the open-source App Server 1.18 doesn't have it yet.)"""
    node = anvil.js.get_dom_node(component)
    if value is None:
        node.removeAttribute(name)
    else:
        node.setAttribute(name, str(value))


def store_get(key, default=None):
    v = window.UI.store.get(key, None)
    return default if v is None else v


def store_set(key, value):
    window.UI.store.set(key, value)


def lab_on():
    """Is the app drawing in 3D (everyone, on unless switched off in this browser)?"""
    return bool(window.LH.lab3d.on())


def set_lab(on):
    """Switch the 3D lab, then reload: every picture on the page is drawn again the other way."""
    window.LH.lab3d.set(bool(on))
    window.location.reload()


def theme():
    return window.UI.theme()


def set_theme(value):
    window.UI.setTheme(value)


def confetti():
    window.LH.confetti()


def t(text):
    """Words in the visitor's language, for text that ends up inside data (a hero's default name, titles) rather than
    on the page, where lh-i18n.js translates by itself."""
    try:
        return window.LH.t(text)
    except Exception:
        return text


def plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


def initials(name):
    parts = (name or "?").split()
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]


def short_date(iso):
    """'2026-11-02T...' -> '2 Nov'."""
    if not iso:
        return ""
    y, m, d = iso[:10].split("-")
    return "%d %s" % (int(d), MONTHS[int(m) - 1])


def month_year(iso):
    if not iso:
        return ""
    y, m = iso[:7].split("-")
    return "%s %s" % (MONTHS_LONG[int(m) - 1], y)


# The unit counts ago() builds with plural(), spelled out for the translation extractor (tools/i18n/extract.py)
AGO_UNITS = ("{0} minute", "{0} minutes", "{0} hour", "{0} hours", "{0} day", "{0} days", "{0} week", "{0} weeks",
             "{0} month", "{0} months", "{0} year", "{0} years")


def ago(iso):
    """'3 days ago' from an ISO time, using the browser clock."""
    if not iso:
        return ""
    secs = (window.Date.now() - window.Date.parse(iso)) / 1000
    if secs < 60:
        return "just now"
    n = secs / 60
    for size, unit in [(60, "minute"), (24, "hour"), (7, "day"), (4.35, "week"), (12, "month"), (10 ** 9, "year")]:
        if n < size:
            return "%s ago" % plural(int(n), unit)
        n = n / size
    return ""


def feedback():
    """Open the Prepsto feedback panel (the app's only feedback channel)."""
    if window.get("Prepsto") and window.Prepsto.open:
        window.Prepsto.open()
    else:
        window.open("https://prepsto.com/#f/qgsqghg", "_blank", "noopener")
