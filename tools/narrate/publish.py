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


def langs_recorded():
    """en plus every language with a manifest.<lang>.json."""
    return ["en"] + sorted(p.name.split(".")[1] for p in OUT.glob("manifest.*.json"))


def main():
    sys.path.insert(0, str(HERE))
    import narrate
    want = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--lang=")]
    used, name_dirs = set(), []
    for lang in (want or langs_recorded()):
        u, nd = one(lang, narrate)
        used |= u
        name_dirs.append(nd)
    versions()
    if "--no-upload" in sys.argv:
        return
    dst = MEDIA / "public" / "vo" / "lhb"
    dst.mkdir(parents=True, exist_ok=True)
    for h in used:
        if not (dst / (h + ".mp3")).exists():
            shutil.copy2(OUT / "pieces" / (h + ".mp3"), dst / (h + ".mp3"))
    for src, sub, keys in name_dirs:
        d = MEDIA / "public" / "vo" / sub
        d.mkdir(parents=True, exist_ok=True)
        for k in keys:
            if not (d / (k + ".mp3")).exists():
                shutil.copy2(src / (k + ".mp3"), d / (k + ".mp3"))
    subprocess.run([sys.executable, "-I", str(MEDIA / "r2_deploy.py"), "--only=vo/lhb"], check=True)
    subprocess.run([sys.executable, str(REPO / "tools" / "assets.py")], check=True, cwd=str(REPO))


def versions():
    """window.LH_NARR_V in anvil.yaml: {lang: hash of narration-<lang>.js}; lh-i18n.js loads the file only when listed."""
    import hashlib
    import re
    v = {}
    for f in sorted(JS.parent.glob("narration-*.js")):
        v[f.stem.split("-", 1)[1]] = hashlib.sha1(f.read_bytes()).hexdigest()[:10]
    y = REPO / "anvil.yaml"
    yml = y.read_bytes().decode("utf-8")
    tag = "window.LH_NARR_V = %s;" % json.dumps(v, separators=(",", ":"))
    if "window.LH_NARR_V" in yml:
        yml = re.sub(r"window\.LH_NARR_V = \{[^}]*\};", lambda m: tag, yml)
    else:
        yml = re.sub(r"(window\.LH_I18N_V = \{[^}]*\};)", lambda m: m.group(1) + " " + tag, yml, count=1)
    y.write_bytes(yml.encode("utf-8"))


def one(lang, narrate):
    """Write the data file for one language; returns (piece hashes, (name clip folder, R2 folder, name keys))."""
    sfx = "" if lang == "en" else "." + lang
    sub = "lhb-names" if lang == "en" else "lhb-names-" + lang
    man = json.loads((OUT / ("manifest%s.json" % sfx)).read_text(encoding="utf-8"))
    nf = OUT / ("names%s.json" % sfx)
    names = json.loads(nf.read_text(encoding="utf-8")) if nf.exists() else {}
    data = {"lang": lang, "base": BASE + "vo/lhb/", "names_base": BASE + "vo/" + sub + "/", "stories": {}, "lines": {}, "names": {}}
    lens = {s["key"]: [len(t) for t in s["pages"]] for s in narrate.stories()}
    if lang != "en":
        narrate.LANG = "en"
        narrate.set_lang(lang)
        lens = {k: [len(t) for t in v["pages"]] for k, v in narrate.translated().items()}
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
    # English: lh-narration.js (loaded for everyone, LH.NARRATION). Another language: narration-<lang>.js, loaded by
    # lh-i18n.js only for visitors reading in that language (LH.NARRATION_L).
    js = JS if lang == "en" else JS.with_name("narration-%s.js" % lang)
    var = "LH.NARRATION" if lang == "en" else "LH.NARRATION_L"
    js.write_text("/* %s: the narrator's recordings in %s (made by tools/narrate/narrate.py, written by publish.py; do "
                  "not edit by hand). Played by lh-narrator.js. */\nwindow.LH = window.LH || {};\n%s = " % (js.name, lang, var) +
                  json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8", newline="\n")
    print("%s: %d stories, %d lines, %d names, %d pieces (%d KB)" % (
        js.name, len(data["stories"]), len(data["lines"]), len(data["names"]), len(used), js.stat().st_size // 1024))
    return used, (OUT / ("names" if lang == "en" else "names-" + lang), sub, list(names))


if __name__ == "__main__":
    main()
