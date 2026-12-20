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


def add_jobs(jobs):
    q = read(QUEUE, [])
    n = max([j.get("id", 0) for j in q] + [0])
    for j in jobs:
        n += 1
        q.append(dict(j, id=n, state="waiting", added=time.strftime("%Y-%m-%d %H:%M")))
    write(QUEUE, q)


class Recorder:
    def __init__(self):
        self.child = None
        self.job = None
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
        write(CONTROL, {"state": state})
        log("you chose: " + state)
        self.refresh()

    # ---- the worker
    def loop(self):
        while True:
            try:
                self.step()
            except Exception as e:  # keep the tray alive whatever happens
                log("worker error: %s: %s" % (type(e).__name__, e))
                time.sleep(10)

    def step(self):
        if self.wanted() != "run":
            time.sleep(2)
            return
        q = read(QUEUE, [])
        job = next((j for j in q if j.get("state") == "waiting"), None)
        if job is None:
            time.sleep(5)
            return
        write(CONTROL, {"state": "run"})
        self.set_state(job["id"], "running")
        py = {"tts": TTS_PY, "cbx": CBX_PY}.get(job.get("py"), MAIN_PY)
        cmd = [str(py), "-u", str(HERE / job["script"])] + list(job.get("args", []))
        log("start #%d %s: %s" % (job["id"], job["label"], " ".join(job.get("args", []))))
        with open(OUT / ("job-%d.log" % job["id"]), "a", encoding="utf-8") as out:
            self.job = job
            self.child = subprocess.Popen(cmd, cwd=str(REPO), stdout=out, stderr=subprocess.STDOUT,
                                          creationflags=NO_WINDOW | 0x00004000)  # below-normal priority: the PC stays usable
            code = self.child.wait()
        self.child = None
        self.job = None
        if code == 0:
            self.set_state(job["id"], "done")
            log("done  #%d" % job["id"])
        elif code == 4:                              # narrate.py asks for a fresh process (it slows down over time)
            self.set_state(job["id"], "waiting")
            log("fresh start #%d" % job["id"])
        elif code == 3 or self.wanted() != "run":   # stopped or quit: it will start again (and skip what's made)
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
        if self.job:
            p = read(PROGRESS, {})
            label = self.job["label"]
            if p.get("total") and p.get("phase") in ("pages", "names") and p.get("status") in ("running", "paused"):
                label += ": %d of %d" % (p.get("done", 0), p["total"])
                if p.get("story"):
                    label += " (%s)" % p["story"]
                if p.get("eta_min"):
                    m = int(p["eta_min"])
                    label += ", about %s left" % ("%d h %02d min" % (m // 60, m % 60) if m >= 60 else "%d min" % m)
            if want == "pause":
                label = "Paused (when you resume: %s)" % self.job["label"].lower()
            elif want == "stop":
                label = "Stopping..."
            return ("pause" if want == "pause" else "run"), label, len(waiting)
        if want == "stop":
            return "stop", "Stopped: press Start to continue (%d job(s) waiting)" % len(waiting), len(waiting)
        if want == "pause":
            return "pause", "Paused (%d job(s) waiting)" % len(waiting), len(waiting)
        if failed and not waiting:
            return "fail", "A job failed: open the log", 0
        if not waiting:
            return "idle", "All done. Nothing waiting.", 0
        return "run", "Starting...", len(waiting)

    def refresh(self):
        if not self.icon:
            return
        kind, text, _ = self.status()
        self.icon.icon = icon_image(COLOURS[kind])
        self.icon.title = ("Narrator Recorder\n" + text)[:127]
        self.icon.update_menu()

    def ticker(self):
        while True:
            self.refresh()
            time.sleep(5)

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

    def retry_failed(self, *_):
        q = read(QUEUE, [])
        for j in q:
            if j.get("state") == "failed":
                j["state"] = "waiting"
        write(QUEUE, q)
        self.refresh()

    def quit(self, icon, *_):
        log("tray closed (your choice is kept: it continues next time)")
        if self.child and self.child.poll() is None:
            write(CONTROL, {"state": "stop"})   # the job ends after its current sentence...
            try:
                self.child.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self.child.kill()
            write(CONTROL, {"state": self.wanted()})
        icon.stop()
        os._exit(0)

    def menu(self):
        def text(_):
            return self.status()[1]
        return pystray.Menu(
            pystray.MenuItem(text, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Pause", self.pause, visible=lambda _: self.wanted() == "run"),
            pystray.MenuItem("Resume", self.resume, visible=lambda _: self.wanted() == "pause"),
            pystray.MenuItem("Start", self.resume, visible=lambda _: self.wanted() == "stop"),
            pystray.MenuItem("Stop", self.stop, visible=lambda _: self.wanted() != "stop"),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Look for new stories and names", self.look_again),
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
        if self.job:
            return OUT / ("job-%d.log" % self.job["id"])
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
    write(CONTROL, {"state": r.wanted()})
    kind, text, _ = r.status()
    r.icon = pystray.Icon("narrator-recorder", icon_image(COLOURS[kind]), "Narrator Recorder\n" + text, r.menu())
    threading.Thread(target=r.loop, daemon=True).start()
    threading.Thread(target=r.ticker, daemon=True).start()
    r.icon.run()


if __name__ == "__main__":
    main()
