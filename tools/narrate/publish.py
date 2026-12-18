"""Send the narration (made by narrate.py) to Cloudflare R2 and write theme/assets/lh-narration.js. Main Python:

    python tools/narrate/publish.py            copy into APP_MAKER/media/public/vo/lhb*/, write lh-narration.js,
                                               upload (r2_deploy.py --only=vo/lhb), refresh the ?v= hashes (assets.py)
    python tools/narrate/publish.py --no-upload   only write lh-narration.js (local testing)

R2 keys: vo/lhb/<piece hash>.mp3 (page audio between names) and vo/lhb-names/<name hash>.mp3 (a name's three clips),
served by the arkvital-media Worker (CORS *, immutable: a changed piece gets a new hash). lh-narration.js holds
LH.NARRATION = {base, names_base, stories: {key: {title: {she|he|they: pieces}, pages: [{she|he|they: pieces}]}},
lens: [characters per page template, so an edited story falls back to the device voice],
lines: {belongs, dedication, dedication_generic, end, goodnight: pieces}, names: {hash: [m0, m1, p0, p1, f0, f1]}}
where pieces = ["<hash>", "m", "<hash>", ...] (m / p / f = the name's medial / possessive / final clip). Only name
hashes go in the page, never the names themselves.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = Path(os.environ.get("LHB_NARRATION", str(REPO.parent / "little-hero-books-narration")))
MEDIA = REPO.parent / "APP_MAKER" / "media"
BASE = "https://arkvital-media.addanapp.workers.dev/"
JS = REPO / "theme" / "assets" / "lh-narration.js"


def pieces(uid):
    f = OUT / "units" / (uid + ".json")
    if not f.exists():
        return None
    return json.loads(f.read_text(encoding="utf-8"))["pieces"]


def main():
    man = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    names = json.loads((OUT / "names.json").read_text(encoding="utf-8")) if (OUT / "names.json").exists() else {}
    data = {"base": BASE + "vo/lhb/", "names_base": BASE + "vo/lhb-names/", "stories": {}, "lines": {}, "names": {}}
    sys.path.insert(0, str(HERE))
    import narrate
    lens = {s["key"]: [len(t) for t in s["pages"]] for s in narrate.stories()}
    used, missing = set(), 0
    for key, st in man["stories"].items():
        title = {p: pieces(u) for p, u in st["title"].items()}
        pages = [{p: pieces(u) for p, u in pg.items()} for pg in st["pages"]]
        if any(v is None for v in title.values()) or any(v is None for pg in pages for v in pg.values()):
            missing += 1
            print("  not complete yet, left out: %s" % key)
            continue
        data["stories"][key] = {"title": title, "pages": pages, "lens": lens.get(key, [])}
        for v in list(title.values()) + [v for pg in pages for v in pg.values()]:
            used.update(x for x in v if len(x) > 1)
    for k, u in man["lines"].items():
        v = pieces(u)
        if v is not None:
            data["lines"][k] = v
            used.update(x for x in v if len(x) > 1)
    for k, rec in names.items():
        c = rec["clips"]
        data["names"][k] = c["m"] + c["p"] + c["f"]
    JS.write_text("/* lh-narration.js: the narrator's recordings (made by tools/narrate/narrate.py, written by publish.py; do "
                  "not edit by hand). Played by lh-narrator.js. */\nwindow.LH = window.LH || {};\nLH.NARRATION = " +
                  json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8", newline="\n")
    print("lh-narration.js: %d stories, %d lines, %d names, %d pieces (%d KB)" % (
        len(data["stories"]), len(data["lines"]), len(data["names"]), len(used), JS.stat().st_size // 1024))
    if "--no-upload" in sys.argv:
        return
    dst, dstn = MEDIA / "public" / "vo" / "lhb", MEDIA / "public" / "vo" / "lhb-names"
    dst.mkdir(parents=True, exist_ok=True)
    dstn.mkdir(parents=True, exist_ok=True)
    for h in used:
        if not (dst / (h + ".mp3")).exists():
            shutil.copy2(OUT / "pieces" / (h + ".mp3"), dst / (h + ".mp3"))
    for k in names:
        if not (dstn / (k + ".mp3")).exists():
            shutil.copy2(OUT / "names" / (k + ".mp3"), dstn / (k + ".mp3"))
    subprocess.run([sys.executable, "-I", str(MEDIA / "r2_deploy.py"), "--only=vo/lhb"], check=True)
    subprocess.run([sys.executable, str(REPO / "tools" / "assets.py")], check=True, cwd=str(REPO))


if __name__ == "__main__":
    main()
