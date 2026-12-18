import anvil.js
import anvil.server
from anvil import *

from ._anvil_designer import CartoonTemplate
from ... import books, lh, router, state
from ...Components.Reader import voice_base

ACTS = [("auto", "Automatic"), ("still", "Stand still"), ("bob", "Sway"), ("walk", "Walk"), ("run", "Run"), ("hop", "Hop"),
        ("wave", "Wave"), ("cheer", "Cheer"), ("dance", "Dance"), ("spin", "Spin"), ("talk", "Talk"), ("sleep", "Sleep")]
CAMS = [("auto", "Automatic"), ("still", "Still"), ("in", "Zoom in"), ("out", "Zoom out"), ("left", "Pan left"),
        ("right", "Pan right"), ("follow", "Follow")]
FXS = [("auto", "Automatic"), ("none", "None"), ("sparkle", "Sparkles"), ("snow", "Snow"), ("rain", "Rain"),
       ("leaves", "Leaves"), ("hearts", "Hearts"), ("confetti", "Confetti"), ("bubbles", "Bubbles"), ("stars", "Stars"),
       ("zzz", "Zzz")]
TRS = [("auto", "Automatic"), ("iris", "Circle"), ("fade", "Fade"), ("wipe", "Wipe"), ("cut", "Cut")]
GROUPS = {"act": ACTS, "cam": CAMS, "fx": FXS, "tr": TRS}
MUSIC = [("Small and grand wonder", "small-and-grand-wonder"), ("Toulouse", "toulouse"), ("Bright road", "bright-road"),
         ("A boy and his friends", "a-boy-and-his-friends"), ("Coming home", "coming-home"), ("A moment", "a-moment"),
         ("No music", "off")]
SHAPES = ("wide", "reel", "square")


def blank_direction():
    return {"v": 1, "shape": "wide", "music": MUSIC[0][1], "narrator": "mine", "captions": True, "sfx": True, "shots": {}}


def secs(s):
    s = int(round(s))
    return "%d:%02d" % (s // 60, s % 60)


class Cartoon(CartoonTemplate):
    """#cartoon/<book id> (yours or an example book) or #cartoon/link/<family-link key>: the book played as a cartoon
    (Components/Toon, engine lh-toon.js). Anyone watching can pick the shape (Wide / Reel / Square) and make a video.
    The owner also gets the director: per scene the action, camera, effect, transition, a speech bubble and a path
    recorded by holding and dragging the hero; for the whole cartoon the music, narrator, captions and sound effects.
    Changes show at once and save a second later (save_cartoon); "Back to automatic" / "Start over" undo them."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self._mine, self._sel, self._recording, self._id, self._key = False, 0, False, None, None
        self._shots, self._dir, self._pending_show = [], blank_direction(), False
        for p in (self.acts_panel, self.cams_panel, self.fx_panel, self.tr_panel):
            p.add_event_handler("x-chip", self._chip)
        if len(args) >= 2 and args[0] == "link":
            self._open_link(args[1])
        else:
            self._open_book(args[0] if args else "")

    # ---- loading
    def _fail(self, title, text, signin=False, go="cartoons"):
        """The friendly page instead of the cartoon. go = which button: cartoons, present (a family link that's still
        wrapped) or site (a broken family link)."""
        self.found.visible, self.locked.visible = False, True
        self.private_title.text = title
        self.private_text.text = text
        self.private_signin.visible = signin
        self.private_go.visible = go == "cartoons"
        self.private_present.visible = go == "present"
        self.private_site.visible = go == "site"
        if self._key:
            state.set_attr(self.private_present, "href", router.href("read", self._key))

    def _open_book(self, book_id):
        r = anvil.server.call("get_cartoon", book_id)
        me = state.me()
        if not r.get("ok"):
            self._fail("This cartoon is private", (r.get("error") or "") + " Cartoons can only be watched by the family "
                       "who made them" + ("." if me else ", so try signing in."), signin=not me)
            return
        c = r["cartoon"]
        self._id, self._mine = c["id"], bool(c["mine"])
        self._saving = bool(c.get("saving"))
        book = books.as_book(r["story"], c["hero"], id=c["id"], dedication=c.get("dedication") or "",
                             voice=c.get("voice") or {}, voiceBase=voice_base(), look3d=c.get("look3d") is not False)
        self.book_link.url = router.href("book", c["id"])
        self.copy_link.visible = not self._mine
        self.copy_link.url = router.href("studio", "copy", c["hero"]["id"])
        self.cta.visible = not self._mine and not me
        self.cta.hero = c["hero"]
        self._start(book, c.get("direction"), demo=bool(c["demo"]))

    def _open_link(self, key):
        self._key = key
        r = anvil.server.call("get_shared_book", key)
        if not r.get("ok"):
            self._fail("This family link doesn’t work", r.get("error") or "", go="site")
            return
        b = r["book"]
        if b.get("gift") and not state.store_get("opened:" + key, False):
            self._fail("This one is still wrapped", "Open the present first: the cartoon is inside it.", go="present")
            return
        book = books.as_book(r["story"], b["hero"], dedication=b.get("dedication") or "", voice=b.get("voice") or {},
                             voiceBase=voice_base(), look3d=b.get("look3d") is not False)
        self.back_cartoons.visible, self.back_book.visible = False, True
        state.set_attr(self.back_link, "href", router.href("read", key))
        self.book_link.url = router.href("read", key)
        self.copy_link.visible = False
        self.cta.visible = not state.me()
        self.cta.hero = b["hero"]
        self._start(book, b.get("cartoon"), demo=False)

    def _start(self, book, direction, demo):
        self.found.visible, self.locked.visible = True, False
        if not self._key:
            self.back_cartoons.visible, self.back_book.visible = True, False
        self.book = book
        d = blank_direction()
        d.update(direction or {})
        d["shots"] = dict((direction or {}).get("shots") or {})
        self._dir = d
        self.title.text = lh.title(book["story"], book["hero"])
        self.voice_badge.visible = bool(book.get("voice"))
        self.voice_badge.text = "Your recorded voice" if self._mine else "A recorded voice"
        self.director.visible = self._mine
        self.stage_area.classes["solo"] = not self._mine
        self.video_button.visible = lh.can_make_video()
        # 2026-12-18: making a video needs a free account; visitors see the button greyed
        self.video_button.enabled = bool(state.me())
        self.video_button.tooltip = "" if state.me() else "Sign up free to make a video of this cartoon"
        hero = book["hero"]["name"]
        if self._mine and book.get("voice"):
            sound = "%s hears your recorded voice where you recorded a page, and the device’s reading voice elsewhere." % hero
        else:
            sound = "The narrator is this device’s reading voice. Record your voice in the book and the cartoon uses it."
        if not lh.can_make_video():
            sound += " This browser can’t make videos: try Chrome, Edge or Safari on a computer."
        else:
            sound += " Videos carry the music, sound effects and recorded voices (a device’s reading voice can’t be recorded)."
        self.sound_note.text = sound
        self.toon.direction = self._dir
        self.toon.book = book
        self._shapes()
        self._fill_whole()
        self._shots = self.toon.shots()
        self.length_badge.text = "Cartoon · " + secs(self.toon.total())
        self._badge()
        self._sel = self.toon.current()
        self._panel()

    # ---- shape
    def _shapes(self):
        for name, b in (("wide", self.shape_wide), ("reel", self.shape_reel), ("square", self.shape_square)):
            b.role = ["seg-btn", "on"] if self._dir.get("shape") == name else ["seg-btn"]

    def _shape(self, name):
        self._dir["shape"] = name
        self.toon.set_shape(name)
        self._shapes()
        if self._mine:
            self._changed()

    @handle("shape_wide", "click")
    def shape_wide_click(self, **event_args):
        self._shape("wide")

    @handle("shape_reel", "click")
    def shape_reel_click(self, **event_args):
        self._shape("reel")

    @handle("shape_square", "click")
    def shape_square_click(self, **event_args):
        self._shape("square")

    # ---- the director: one scene at a time
    @handle("toon", "shot")
    def toon_shot(self, index, **event_args):
        if index != self._sel and not self._recording:
            self._sel = index
            self._panel()

    def _shot(self):
        return self._shots[self._sel] if 0 <= self._sel < len(self._shots) else None

    def _user(self, create=False):
        s = self._shot()
        if not s or s["kind"] != "page":
            return None
        key = str(s["i"])
        if create and key not in self._dir["shots"]:
            self._dir["shots"][key] = {}
        return self._dir["shots"].get(key)

    def _panel(self):
        if not self._mine:
            return
        s = self._shot()
        n = len(self._shots)
        self.prev_button.enabled = self._sel > 0
        self.next_button.enabled = self._sel < n - 1
        page = bool(s) and s["kind"] == "page"
        self.scene_controls.visible = page
        self.other_note.visible = not page
        if not s:
            return
        hero = self.book["hero"]["name"]
        if not page:
            self.scene_title.text = "The title" if s["kind"] == "title" else "The End"
            self.scene_state.text = secs(s["dur"]) + " · plays by itself"
            self.scene_text.text = s["text"]
            self.other_note.text = ("The title and The End play by themselves. Pick a scene (the numbers under the "
                                    "cartoon, or the arrows here) to direct it.")
            return
        u = self._user() or {}
        self.scene_title.text = "Scene %d of %d" % (s["i"] + 1, n - 2)
        self.scene_state.text = secs(s["dur"]) + (" · directed by you" if u else " · automatic")
        text = s["text"]
        self.scene_text.text = (text[:150].rsplit(" ", 1)[0] + "…") if len(text) > 160 else text
        self.acts_title.text = "What %s does" % hero
        auto = s.get("auto") or {}
        for group, panel in (("act", self.acts_panel), ("cam", self.cams_panel), ("fx", self.fx_panel), ("tr", self.tr_panel)):
            chosen = u.get(group) or "auto"
            items = []
            for key, label in GROUPS[group]:
                if key == "auto":
                    pick = dict(GROUPS[group]).get(auto.get(group), "")
                    label = "Automatic: " + pick if pick else label
                items.append({"group": group, "key": key, "label": label, "on": key == chosen})
            panel.items = items
        self.hero_controls.visible = bool(s.get("hero"))
        self.acts_panel.visible = bool(s.get("hero"))
        if not s.get("hero"):
            self.acts_title.text = "%s isn’t in this picture, so the camera tells this scene." % hero
        self.say_box.text = u.get("say") or ""
        self.say_box.placeholder = "Something %s says (optional)" % hero
        has_path = bool(u.get("path"))
        self.clear_path_button.visible = has_path and not self._recording
        self.record_button.visible = not self._recording
        self.cancel_record_button.visible = self._recording
        self.record_button.text = "Record a new path" if has_path else "Record a path"
        self.path_note.text = ("Press Record, then hold %s on the picture and drag: the scene plays while you hold, and "
                               "%s follows your finger. Let go to stop." % (hero, hero)) if not has_path else \
            ("%s walks the path you recorded (%s)." % (hero, secs(u["path"][-1][0])))
        self.auto_button.visible = bool(u)

    def _chip(self, group, key, **event_args):
        u = self._user(create=True)
        if u is None:
            return
        if key == "auto":
            u.pop(group, None)
        else:
            u[group] = key
        self._apply()

    def _apply(self):
        """A scene changed: tidy the direction, show it, save soon."""
        for k in list(self._dir["shots"].keys()):
            if not self._dir["shots"][k]:
                del self._dir["shots"][k]
        self.toon.set_direction(self._dir)
        self._shots = self.toon.shots()
        self.length_badge.text = "Cartoon · " + secs(self.toon.total())
        self._panel()
        self._changed()

    @handle("prev_button", "click")
    def prev_button_click(self, **event_args):
        self._sel = max(0, self._sel - 1)
        self.toon.go(self._sel)
        self._panel()

    @handle("next_button", "click")
    def next_button_click(self, **event_args):
        self._sel = min(len(self._shots) - 1, self._sel + 1)
        self.toon.go(self._sel)
        self._panel()

    @handle("say_box", "change")
    def say_box_change(self, **event_args):
        u = self._user(create=True)
        if u is None:
            return
        text = (self.say_box.text or "").strip()[:80]
        if text:
            u["say"] = text
        else:
            u.pop("say", None)
        self._apply_later()

    @handle("say_box", "pressed_enter")
    def say_box_enter(self, **event_args):
        self.toon.go(self._sel)
        self.toon.play()

    def _apply_later(self):
        self._pending_show = True
        self.save_timer.interval = 0.8

    @handle("record_button", "click")
    def record_button_click(self, **event_args):
        if self.toon.record_path(self._sel):
            self._recording = True
            self._panel()
            state.toast("Now hold %s on the picture and drag." % self.book["hero"]["name"])

    @handle("cancel_record_button", "click")
    def cancel_record_button_click(self, **event_args):
        self.toon.cancel_record()
        self._recording = False
        self._panel()

    @handle("toon", "path")
    def toon_path(self, index, points, **event_args):
        self._recording = False
        self._sel = index
        u = self._user(create=True)
        if u is not None:
            u["path"] = points
        self._apply()
        state.toast("Path recorded! Press Play this scene to watch it.", "ok")

    @handle("clear_path_button", "click")
    def clear_path_button_click(self, **event_args):
        u = self._user()
        if u:
            u.pop("path", None)
        self._apply()

    @handle("play_scene_button", "click")
    def play_scene_button_click(self, **event_args):
        self.toon.go(self._sel)
        self.toon.play()

    @handle("auto_button", "click")
    def auto_button_click(self, **event_args):
        s = self._shot()
        if s and s["kind"] == "page":
            self._dir["shots"].pop(str(s["i"]), None)
        self._apply()

    # ---- the whole cartoon
    def _fill_whole(self):
        for dd, name in ((self.music_dd, "Music"), (self.narrator_dd, "Narrator")):
            sel = anvil.js.get_dom_node(dd)
            sel = sel if sel.tagName == "SELECT" else sel.querySelector("select")
            if sel:
                sel.setAttribute("aria-label", name)
        self.music_dd.items = MUSIC
        self.music_dd.selected_value = self._dir.get("music") or MUSIC[0][1]
        voice = bool(self.book.get("voice"))
        self.narrator_dd.items = [("Your recorded voice, then the device voice" if voice else "The device’s reading voice", "mine"),
                                  ("The device’s reading voice", "device"), ("No narrator (captions only)", "off")]
        if not voice:
            self.narrator_dd.items = [("The device’s reading voice", "mine"), ("No narrator (captions only)", "off")]
        n = self._dir.get("narrator") or "mine"
        self.narrator_dd.selected_value = n if n in [v for _, v in self.narrator_dd.items] else "mine"
        self.captions_cb.checked = self._dir.get("captions") is not False
        self.sfx_cb.checked = self._dir.get("sfx") is not False

    def _whole(self, **event_args):
        self._dir.update(music=self.music_dd.selected_value, narrator=self.narrator_dd.selected_value,
                         captions=bool(self.captions_cb.checked), sfx=bool(self.sfx_cb.checked))
        self._apply()

    @handle("music_dd", "change")
    def music_dd_change(self, **event_args):
        self._whole()

    @handle("narrator_dd", "change")
    def narrator_dd_change(self, **event_args):
        self._whole()

    @handle("captions_cb", "change")
    def captions_cb_change(self, **event_args):
        self._whole()

    @handle("sfx_cb", "change")
    def sfx_cb_change(self, **event_args):
        self._whole()

    def _badge(self):
        directed = bool(self._dir["shots"]) or self._dir.get("music") != MUSIC[0][1] or self._dir.get("shape") != "wide" \
            or self._dir.get("narrator") != "mine" or not self._dir.get("captions", True) or not self._dir.get("sfx", True)
        self.direct_badge.text = "Directed by you" if (self._mine and directed) else "Automatic direction"

    # ---- saving
    def _changed(self):
        self._badge()
        if not self._mine:
            return
        self.save_state.text = "Saving…"
        self.save_timer.interval = 1

    @handle("save_timer", "tick")
    def save_timer_tick(self, **event_args):
        self.save_timer.interval = 0
        if self._pending_show:
            self._pending_show = False
            self._apply()
            return
        r = state.call_quiet("save_cartoon", self._id, self._dir)
        if r and r.get("ok"):
            self.save_state.text = "Saved"
        else:
            self.save_state.text = (r or {}).get("error") or "Not saved yet: check your connection."

    @handle("reset_button", "click")
    def reset_button_click(self, **event_args):
        if not confirm("Every scene goes back to the automatic direction, with the first music and the wide shape.",
                       title="Start this cartoon over?", buttons=[("Keep my changes", False), ("Start over", True)],
                       role="lh-dialog"):
            return
        if state.call("reset_cartoon", self._id):
            self._dir = blank_direction()
            self._fill_whole()
            self._shapes()
            self.toon.set_direction(self._dir)
            self._shots = self.toon.shots()
            self._badge()
            self._panel()
            self.save_state.text = "Back to automatic."

    # ---- the video
    @handle("video_button", "click")
    def video_button_click(self, **event_args):
        from ...Dialogs.ToonVideo import ToonVideo
        alert(ToonVideo(toon=self.toon, book=self.book, shape=self._dir.get("shape") or "wide"), buttons=[],
              dismissible=False, role="lh-dialog")
