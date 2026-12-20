"""Narrator Recorder: a taskbar (tray) app that works through the narration queue for Little Hero App and keeps
going after the PC sleeps, restarts or the app is closed. Main Python (pystray + Pillow):

    pythonw tools/narrate/tray.pyw          (the Startup-folder shortcut does this at every sign-in)

Right-click the tray icon: what it's doing (and how long is left), Pause / Resume, Stop, Start, "Look for new stories
and names", the log, the recordings folder, "Start with Windows", Quit. Icon colour: green recording, amber paused,
grey stopped or idle, red a job failed.

How it carries on: the queue is OUT/queue.json (jobs waiting / done / failed), what you asked for is OUT/tray.json
("run" / "pause" / "stop"), and narrate.py keeps every finished sentence, page and name on disk, so a job that was cut
off (PC turned off, Quit) starts again and skips what's already made. Sleep just freezes the job; it continues on wake.
Pause and Stop reach the running job through OUT/control.json (it checks before every sentence). Quit leaves your
choice as it was, so the next start resumes; Stop means "don't continue until I press Start".

Power (2026-12-19, the user's ask: "run full power at night while I am not using the pc"): OUT/power.json
{"mode": "gentle" | "night" | "full"}. Gentle = below-normal priority, the PC may sleep. Full power = normal priority
and the PC is kept awake while a job runs. "night" (the default) is gentle by day and full power from 23:00 to 07:00 or
when nobody has touched the mouse or keyboard for 15 minutes; it switches back as soon as you are back.
Two jobs at once (two languages side by side) is built in but off (MAX_SLOTS = 1): measured 2026-12-19 on the 8 GB
RTX 4070 Laptop, one Chatterbox needs ~4-5 GB, two filled the card (7.7 GB) and both crawled; bf16 was 2x slower.
Set MAX_SLOTS = 2 on a card with 12 GB or more. Slot 2 has its own control-2.json / progress-2.json (narrate.py reads
LHB_CONTROL / LHB_PROGRESS).

A job = one command: {"label", "py": "tts" | "cbx" | "main", "script", "args"}. "tts" runs in the IndexTTS venv
(narrate.py, English), "cbx" in the Chatterbox venv (narrate.py --lang fr|es|it|ru, 2026-12-19), "main" in this
Python (check.py, faster-whisper). New languages or story sets: add jobs to queue.json (or the menu).
"""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = Path(os.environ.get("LHB_NARRATION", str(REPO.parent / "little-hero-books-narration")))
QUEUE, WANT, CONTROL, PROGRESS, LOG = (OUT / n for n in ("queue.json", "tray.json", "control.json", "progress.json", "tray.log"))
POWER = OUT / "power.json"
SLOT_FILES = {1: ("control.json", "progress.json"), 2: ("control-2.json", "progress-2.json")}
NIGHT = (23, 7)          # full power from 23:00 to 07:00 in "night" mode
AWAY_MIN = 15            # ... or after this many minutes with no mouse / keyboard
BELOW_NORMAL, NORMAL = 0x00004000, 0x00000020
MAX_SLOTS = 1            # see the docstring: two at once does not fit an 8 GB card
TTS_PY = Path("C:/Users/arkvi/AI/indextts/.venv/Scripts/python.exe")
CBX_PY = Path("C:/Users/arkvi/AI/chatterbox/.venv/Scripts/python.exe")
LANG_NAMES = {"fr": "French", "es": "Spanish", "it": "Italian", "ru": "Russian"}
MAIN_PY = Path(sys.executable).with_name("python.exe")
STARTUP = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup/Narrator Recorder.lnk"
NO_WINDOW = 0x08000000
COLOURS = {"run": (61, 190, 139), "pause": (255, 176, 46), "stop": (150, 150, 160), "idle": (150, 150, 160), "fail": (224, 72, 60)}

DEFAULT_JOBS = [
    {"label": "Recording story pages", "py": "tts", "script": "narrate.py", "args": ["pages"]},
    {"label": "Recording names", "py": "tts", "script": "narrate.py", "args": ["names"]},
    {"label": "Listening back (checking every page)", "py": "main", "script": "check.py", "args": ["--name", "Mila", "--pron", "she", "--reseed"]},
    {"label": "Re-recording pages that came out wrong", "py": "tts", "script": "narrate.py", "args": ["pages"]},
]
for _l, _n in LANG_NAMES.items():   # the other languages, one after another (Chatterbox Multilingual)
    DEFAULT_JOBS += [
        {"label": "%s: recording story pages" % _n, "py": "cbx", "script": "narrate.py", "args": ["--lang", _l, "pages"]},
        {"label": "%s: recording names" % _n, "py": "cbx", "script": "narrate.py", "args": ["--lang", _l, "names"]},
        {"label": "%s: listening back" % _n, "py": "main", "script": "check.py", "args": ["--lang", _l, "--name", "Мила" if _l == "ru" else "Mila", "--pron", "she", "--reseed"]},
        {"label": "%s: re-recording pages that came out wrong" % _n, "py": "cbx", "script": "narrate.py", "args": ["--lang", _l, "pages"]},
        {"label": "%s: listening back again" % _n, "py": "main", "script": "check.py", "args": ["--lang", _l, "--name", "Мила" if _l == "ru" else "Mila", "--pron", "she", "--reseed"]},
        {"label": "%s: second re-recording" % _n, "py": "cbx", "script": "narrate.py", "args": ["--lang", _l, "pages"]},
    ]


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def log(msg):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def idle_minutes():
    """Minutes since the last mouse / keyboard input (Windows GetLastInputInfo)."""
    import ctypes

    class LII(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    lii = LII()
    lii.cbSize = ctypes.sizeof(LII)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0
    return ((ctypes.windll.kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 60000.0


def keep_awake(on):
    """Full power: the PC does not go to sleep while a job runs (cleared again in gentle mode / when idle)."""
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))


def power_mode():
    return read(POWER, {}).get("mode", "night")


def full_power():
    """(on, why) for right now."""
    mode = power_mode()
    if mode == "full":
        return True, "full power"
    if mode == "gentle":
        return False, "gentle"
    h = time.localtime().tm_hour
    if h >= NIGHT[0] or h < NIGHT[1]:
        return True, "night: full power"
    if idle_minutes() >= AWAY_MIN:
        return True, "you're away: full power"
    return False, "gentle (full power at night or when you're away)"


def group(job):
    """Jobs of one language run in order, never two at once."""
    a = list(job.get("args", []))
    return a[a.index("--lang") + 1] if "--lang" in a else "en"


def add_jobs(jobs):
    q = read(QUEUE, [])
    n = max([j.get("id", 0) for j in q] + [0])
    for j in jobs:
        n += 1
        q.append(dict(j, id=n, state="waiting", added=time.strftime("%Y-%m-%d %H:%M")))
    write(QUEUE, q)


class Recorder:
    def __init__(self):
        self.slots = {1: {"child": None, "job": None}, 2: {"child": None, "job": None}}
        self.lock = threading.Lock()
        self.icon = None
        if not QUEUE.exists():
            add_jobs(DEFAULT_JOBS)
        if not WANT.exists():
            write(WANT, {"state": "run"})
        # a job left "running" by a crash or a shutdown goes back to waiting
        q = read(QUEUE, [])
        for j in q:
            if j.get("state") == "running":
                j["state"] = "waiting"
        write(QUEUE, q)

    # ---- what the user asked for
    def wanted(self):
        return read(WANT, {}).get("state", "run")

    def set_wanted(self, state):
        write(WANT, {"state": state})
        for c, _ in SLOT_FILES.values():
            write(OUT / c, {"state": state})
        log("you chose: " + state)
        self.refresh()

    # ---- the worker
    @property
    def job(self):
        return self.slots[1]["job"] or self.slots[2]["job"]

    def loop(self, slot):
        while True:
            try:
                self.step(slot)
            except Exception as e:  # keep the tray alive whatever happens
                log("worker %d error: %s: %s" % (slot, type(e).__name__, e))
                time.sleep(10)

    def pick(self, slot):
        """The next job this slot may run: the first waiting one of a language no other slot is working on."""
        with self.lock:
            busy = {group(s["job"]) for n, s in self.slots.items() if n != slot and s["job"]}
            q = read(QUEUE, [])
            seen = set()   # languages whose next job has been looked at (only that one may run)
            for j in q:
                g, st = group(j), j.get("state")
                if st in ("done", "failed", "later") or g in seen:   # "later": parked until "Run the checks now"
                    continue
                seen.add(g)
                if st != "waiting" or g in busy:
                    continue
                for x in q:
                    if x.get("id") == j["id"]:
                        x["state"] = "running"
                        x["at"] = time.strftime("%Y-%m-%d %H:%M")
                write(QUEUE, q)
                return j
        return None

    def step(self, slot):
        if self.wanted() != "run" or (slot == 2 and (MAX_SLOTS < 2 or not full_power()[0])):
            time.sleep(5)
            return
        job = self.pick(slot)
        if job is None:
            time.sleep(5 if slot == 1 else 20)
            return
        ctl, prog = SLOT_FILES[slot]
        write(OUT / ctl, {"state": "run"})
        py = {"tts": TTS_PY, "cbx": CBX_PY}.get(job.get("py"), MAIN_PY)
        cmd = [str(py), "-u", str(HERE / job["script"])] + list(job.get("args", []))
        log("start #%d %s: %s%s" % (job["id"], job["label"], " ".join(job.get("args", [])), " (second job, full power)" if slot == 2 else ""))
        env = dict(os.environ, LHB_CONTROL=str(OUT / ctl), LHB_PROGRESS=str(OUT / prog))
        prio = NORMAL if full_power()[0] else BELOW_NORMAL
        with open(OUT / ("job-%d.log" % job["id"]), "a", encoding="utf-8") as out:
            self.slots[slot]["job"] = job
            child = subprocess.Popen(cmd, cwd=str(REPO), stdout=out, stderr=subprocess.STDOUT, env=env,
                                     creationflags=NO_WINDOW | prio)
            self.slots[slot]["child"] = child
            code = child.wait()
        self.slots[slot] = {"child": None, "job": None}
        if code == 0:
            self.set_state(job["id"], "done")
            log("done  #%d" % job["id"])
        elif code == 4:                              # narrate.py asks for a fresh process (it slows down over time)
            self.set_state(job["id"], "waiting")
            log("fresh start #%d" % job["id"])
        elif code == 3 or self.wanted() != "run":   # stopped, quit or full power ended: starts again, skips what's made
            self.set_state(job["id"], "waiting")
            log("stopped #%d (will continue)" % job["id"])
        elif code not in (1, 2) and job.get("crashes", 0) < 5:   # a native crash (GPU driver): try again, keeps its work
            self.set_state(job["id"], "waiting", crashes=job.get("crashes", 0) + 1)
            log("crashed #%d (exit %s), starting it again" % (job["id"], code))
        else:
            self.set_state(job["id"], "failed")
            log("FAILED #%d (exit %s): see job-%d.log" % (job["id"], code, job["id"]))
        self.refresh()

    def set_state(self, jid, state, **extra):
        with self.lock:
            q = read(QUEUE, [])
            for j in q:
                if j.get("id") == jid:
                    j["state"] = state
                    j.update(extra)
                    j["at"] = time.strftime("%Y-%m-%d %H:%M")
            write(QUEUE, q)

    # ---- what the tray shows
    def status(self):
        want, q = self.wanted(), read(QUEUE, [])
        waiting = [j for j in q if j.get("state") in ("waiting", "running")]
        failed = [j for j in q if j.get("state") == "failed"]
        running = [(n, s["job"]) for n, s in self.slots.items() if s["job"]]
        if running:
            labels = [self.job_label(n, j) for n, j in running]
            if want == "pause":
                labels = ["Paused (when you resume: %s)" % " + ".join(j["label"].lower() for _, j in running)]
            elif want == "stop":
                labels = ["Stopping..."]
            return ("pause" if want == "pause" else "run"), "\n".join(labels), len(waiting)
        return self.status_idle(want, waiting, failed)

    def job_label(self, slot, job):
        p = read(OUT / SLOT_FILES[slot][1], {})
        label = job["label"]
        if p.get("total") and p.get("phase") in ("pages", "names") and p.get("status") in ("running", "paused"):
            label += ": %d of %d" % (p.get("done", 0), p["total"])
            if p.get("story"):
                label += " (%s)" % p["story"]
            if p.get("eta_min"):
                m = int(p["eta_min"])
                label += ", about %s left" % ("%d h %02d min" % (m // 60, m % 60) if m >= 60 else "%d min" % m)
        return label

    def status_idle(self, want, waiting, failed):
        if want == "stop":
            return "stop", "Stopped: press Start to continue (%d job(s) waiting)" % len(waiting), len(waiting)
        if want == "pause":
            return "pause", "Paused (%d job(s) waiting)" % len(waiting), len(waiting)
        if failed and not waiting:
            return "fail", "A job failed: open the log", 0
        if not waiting:
            if any(j.get("state") == "later" for j in read(QUEUE, [])):
                return "idle", "Recordings done. Checks parked (Run the parked checks now)", 0
            return "idle", "All done. Nothing waiting.", 0
        return "run", "Starting...", len(waiting)

    def refresh(self):
        if not self.icon:
            return
        kind, text, _ = self.status()
        self.icon.icon = icon_image(COLOURS[kind])
        self.icon.title = ("Narrator Recorder (%s)\n%s" % (full_power()[1].split(":")[0], text))[:127]
        self.icon.update_menu()

    def ticker(self):
        last = None
        while True:
            try:
                on, why = full_power()
                busy = any(sl["child"] and sl["child"].poll() is None for sl in self.slots.values())
                keep_awake(on and busy and self.wanted() == "run")
                if on != last:
                    log("power: " + why)
                    last = on
                for n, sl in self.slots.items():
                    c = sl["child"]
                    if not c or c.poll() is not None:
                        continue
                    if n == 2 and not on and read(OUT / SLOT_FILES[2][0], {}).get("state") == "run":
                        write(OUT / SLOT_FILES[2][0], {"state": "stop"})   # you're back: the second job pauses itself out
                    try:
                        import psutil
                        p = psutil.Process(c.pid)
                        want = psutil.NORMAL_PRIORITY_CLASS if on else psutil.BELOW_NORMAL_PRIORITY_CLASS
                        for x in [p] + p.children(recursive=True):   # a venv python.exe is a launcher: the work is its child
                            if x.nice() != want:
                                x.nice(want)
                    except Exception:
                        pass
                self.refresh()
            except Exception as e:
                log("ticker error: %s" % e)
            time.sleep(5)

    def set_power(self, mode):
        write(POWER, {"mode": mode})
        log("power setting: " + mode)
        self.refresh()

    # ---- menu actions
    def pause(self, *_):
        self.set_wanted("pause")

    def resume(self, *_):
        self.set_wanted("run")

    def stop(self, *_):
        self.set_wanted("stop")

    def look_again(self, *_):
        add_jobs(DEFAULT_JOBS)
        log("queued: look for new stories and names")
        self.refresh()

    def run_checks(self, *_):
        """Parked checks and re-recordings (state "later") go back in the queue."""
        with self.lock:
            q = read(QUEUE, [])
            for j in q:
                if j.get("state") == "later":
                    j["state"] = "waiting"
            write(QUEUE, q)
        log("checks un-parked")
        self.refresh()

    def retry_failed(self, *_):
        q = read(QUEUE, [])
        for j in q:
            if j.get("state") == "failed":
                j["state"] = "waiting"
        write(QUEUE, q)
        self.refresh()

    def quit(self, icon, *_):
        log("tray closed (your choice is kept: it continues next time)")
        kids = [s["child"] for s in self.slots.values() if s["child"] and s["child"].poll() is None]
        for c, _ in SLOT_FILES.values():
            write(OUT / c, {"state": "stop"})   # the jobs end after their current sentence...
        for k in kids:
            try:
                k.wait(timeout=60)
            except subprocess.TimeoutExpired:
                k.kill()
        for c, _ in SLOT_FILES.values():
            write(OUT / c, {"state": self.wanted()})
        icon.stop()
        os._exit(0)

    def menu(self):
        def line(i):
            def f(_):
                rows = self.status()[1].split("\n")
                return rows[i] if i < len(rows) else ""
            return f
        mode = lambda m: (lambda _: power_mode() == m)
        power = pystray.Menu(
            pystray.MenuItem("Gentle: low priority, the PC stays quick", lambda *_: self.set_power("gentle"), checked=mode("gentle"), radio=True),
            pystray.MenuItem("Full power at night (23:00-07:00) and when I'm away 15 min", lambda *_: self.set_power("night"), checked=mode("night"), radio=True),
            pystray.MenuItem("Full power always (the PC may feel slower, never sleeps while recording)", lambda *_: self.set_power("full"), checked=mode("full"), radio=True),
        )
        return pystray.Menu(
            pystray.MenuItem(line(0), None, enabled=False),
            pystray.MenuItem(line(1), None, enabled=False, visible=lambda _: len(self.status()[1].split("\n")) > 1),
            pystray.MenuItem(lambda _: "Power now: " + full_power()[1], None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Pause", self.pause, visible=lambda _: self.wanted() == "run"),
            pystray.MenuItem("Resume", self.resume, visible=lambda _: self.wanted() == "pause"),
            pystray.MenuItem("Start", self.resume, visible=lambda _: self.wanted() == "stop"),
            pystray.MenuItem("Stop", self.stop, visible=lambda _: self.wanted() != "stop"),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Power", power),
            pystray.MenuItem("Look for new stories and names", self.look_again),
            pystray.MenuItem(lambda _: "Run the parked checks now (%d)" % sum(j.get("state") == "later" for j in read(QUEUE, [])),
                             self.run_checks, visible=lambda _: any(j.get("state") == "later" for j in read(QUEUE, []))),
            pystray.MenuItem("Try failed jobs again", self.retry_failed,
                             visible=lambda _: any(j.get("state") == "failed" for j in read(QUEUE, []))),
            pystray.MenuItem("Open the log", lambda *_: os.startfile(str(self.current_log()))),
            pystray.MenuItem("Open the queue", lambda *_: os.startfile(str(QUEUE))),
            pystray.MenuItem("Open the recordings folder", lambda *_: os.startfile(str(OUT))),
            pystray.MenuItem("Start with Windows", self.toggle_startup, checked=lambda _: STARTUP.exists()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit (continues next time)", self.quit),
        )

    def current_log(self):
        j = self.job
        if j:
            return OUT / ("job-%d.log" % j["id"])
        return LOG if LOG.exists() else OUT

    def toggle_startup(self, *_):
        if STARTUP.exists():
            STARTUP.unlink()
        else:
            make_shortcut()
        self.refresh()


def make_shortcut():
    pyw = Path(sys.executable).with_name("pythonw.exe")
    ps = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%s'); $s.TargetPath = '%s'; $s.Arguments = '\"%s\"'; "
          "$s.WorkingDirectory = '%s'; $s.Description = 'Narrator Recorder (Little Hero App)'; $s.Save()") % (
        STARTUP, pyw, Path(__file__).resolve(), REPO)
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW, check=False)


def icon_image(rgb):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill=rgb + (255,))
    d.rounded_rectangle((24, 12, 40, 38), radius=8, fill=(255, 255, 255, 255))      # microphone
    d.arc((17, 22, 47, 46), 0, 180, fill=(255, 255, 255, 255), width=4)
    d.line((32, 46, 32, 53), fill=(255, 255, 255, 255), width=4)
    d.line((24, 53, 40, 53), fill=(255, 255, 255, 255), width=4)
    return img


def stop_leftovers():
    """A recording job left running by a tray that crashed would fight the new one for the GPU: end it (what it made
    is kept, the new job skips it)."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match "
          "'tools[\\\\/]narrate[\\\\/](narrate|check)\\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; $_.ProcessId }")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, creationflags=NO_WINDOW)
    if r.stdout.strip():
        log("ended a leftover job (pid %s)" % r.stdout.split())


def single_instance():
    """Only one tray: a second start just exits."""
    import msvcrt
    OUT.mkdir(parents=True, exist_ok=True)
    f = open(OUT / "tray.lock", "w")
    try:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        sys.exit(0)
    return f


def main():
    lock = single_instance()  # noqa: F841 (held while the tray runs)
    if "--no-startup" not in sys.argv and not STARTUP.exists() and not (OUT / "tray-startup-asked").exists():
        make_shortcut()                              # on by default; the menu turns it off
        (OUT / "tray-startup-asked").write_text("1")
    stop_leftovers()
    r = Recorder()
    log("tray started (you chose: %s)" % r.wanted())
    for c, _ in SLOT_FILES.values():
        write(OUT / c, {"state": r.wanted()})
    kind, text, _ = r.status()
    r.icon = pystray.Icon("narrator-recorder", icon_image(COLOURS[kind]), "Narrator Recorder\n" + text, r.menu())
    threading.Thread(target=r.loop, args=(1,), daemon=True).start()
    threading.Thread(target=r.loop, args=(2,), daemon=True).start()
    threading.Thread(target=r.ticker, daemon=True).start()
    r.icon.run()


if __name__ == "__main__":
    main()
