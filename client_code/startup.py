"""The app starts here (anvil.yaml: startup module). One server call to learn who is signed in (Anvil's loading
spinner shows meanwhile), the Privacy & Terms kit, then the page for the address in the browser bar."""
import anvil.server

from . import legal, router, state
from . import session_guard
from . import visit_count

session_guard.start()  # an expired server session reloads quietly instead of "Session expired, refresh now"
visit_count.start()  # +1 on today's visits after 10 seconds; nothing about the visitor is kept

LEGAL_THEME = {"accent": "#ef5a36"}  # colours for the Privacy & Terms page (match app.css)

legal.setup(LEGAL_THEME)
from anvil.js import window
state.set_me(anvil.server.call("get_me", window.LH.lang or "en"))  # the language: stories come back in it
if state.me():
    legal.refresh_soon()
router.start()
state.set_frame(state.call_quiet("site_frame"))  # the seasonal frame (Admin -> Site frame), after the page is up
