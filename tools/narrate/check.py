"""Listen back to the narration the way the browser builds it (pieces + a name clip, 8 ms crossfades), with
faster-whisper, and list the pages whose words don't match. Main Python (faster-whisper is installed there).

    python tools/narrate/check.py [--lang fr] [--name Mila] [--pron she] [--only bears] [--wav DIR] [--reseed]

--wav DIR   also writes every joined page as DIR/<story>-<page>.wav for listening.
--reseed    sentences in pages scoring under the bar get a new seed in OUT/reseed.json and their unit cache is removed,
            so the next `narrate.py pages` run records them again (a different take).
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import unicodedata
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = Path(os.environ.get("LHB_NARRATION", str(REPO.parent / "little-hero-books-narration")))
SR = 24000
FADE = int(0.008 * SR)
BAR = 0.9


def decode(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def name_key(name):
    n = re.sub(r"\s+", " ", unicodedata.normalize("NFC", name).strip()).lower()
    return hashlib.sha1(("lhb:" + n).encode("utf-8")).hexdigest()[:16]


def join(parts):
    """Same as LH.narrator's join in lh-book.js: short crossfade at every seam."""
    out = parts[0].copy()
    for p in parts[1:]:
        f = min(FADE, len(out), len(p))
        if f:
            ramp = np.linspace(0, 1, f, dtype=np.float32)
            mixed = out[-f:] * (1 - ramp) + p[:f] * ramp
            out = np.concatenate([out[:-f], mixed, p[f:]])
        else:
            out = np.concatenate([out, p])
    return out


def build(pieces, clips):
    parts = []
    for x in pieces:
        if x in ("m", "p", "f"):
            parts.append(clips[x])
        else:
            parts.append(decode(OUT / "pieces" / (x + ".mp3")))
    return join(parts)


CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
               ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "i", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u",
                "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya"]))


def words(t):
    t = "".join(CYR.get(c, c) for c in t.lower())
    t = unicodedata.normalize("NFKD", t.replace("’", "'"))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9' ]+", " ", t.replace("-", " ")).split()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="Mila")
    ap.add_argument("--pron", default="she")
    ap.add_argument("--only")
    ap.add_argument("--wav")
    ap.add_argument("--reseed", action="store_true")
    ap.add_argument("--lang", default="en")
    args = ap.parse_args()
    sfx = "" if args.lang == "en" else "." + args.lang
    stand = "Kit"
    if args.lang != "en":
        import sys
        sys.path.insert(0, str(HERE))
        import langs
        stand = langs.LANGS[args.lang]["stand_in"]
    man = json.loads((OUT / ("manifest%s.json" % sfx)).read_text(encoding="utf-8"))
    names = json.loads((OUT / ("names%s.json" % sfx)).read_text(encoding="utf-8"))
    k = name_key(args.name)
    if k not in names:
        raise SystemExit("no clip for %r: run narrate.py names %s" % (args.name, args.name))
    whole = decode(OUT / ("names" if args.lang == "en" else "names-" + args.lang) / (k + ".mp3"))
    clips = {kind: whole[int(a * SR):int(b * SR)] for kind, (a, b) in names[k]["clips"].items()}
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    only = set(filter(None, (args.only or "").split(",")))
    reseed = json.loads((OUT / "reseed.json").read_text()) if (OUT / "reseed.json").exists() else {}
    bad = []
    for key, st in man["stories"].items():
        if only and key not in only:
            continue
        units = [("title", st["title"][args.pron])] + [(str(i + 1), p[args.pron]) for i, p in enumerate(st["pages"])]
        for label, uid in units:
            f = OUT / "units" / (uid + ".json")
            if not f.exists():
                continue
            u = json.loads(f.read_text(encoding="utf-8"))
            audio = build(u["pieces"], clips)
            want = u["text"].replace(stand, args.name)
            segs, _ = model.transcribe(audio, language=args.lang, beam_size=5, initial_prompt=args.name)
            got = " ".join(s.text for s in segs)
            score = difflib.SequenceMatcher(None, words(want), words(got)).ratio()
            flag = "" if score >= BAR else "  <-- CHECK"
            print("%-10s %-5s %.2f%s" % (key, label, score, flag))
            if flag:
                print("    want: %s\n    got:  %s" % (" ".join(words(want)), " ".join(words(got))))
                bad.append((key, label, uid, u))
            if args.wav:
                d = Path(args.wav)
                d.mkdir(parents=True, exist_ok=True)
                with wave.open(str(d / ("%s%s-%s.wav" % (key, sfx.replace(".", "-"), label))), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
                    w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    print("\n%d page(s) under %.2f" % (len(bad), BAR))
    if args.reseed and bad:
        for key, label, uid, u in bad:
            for s in u["sentences"]:
                reseed[s["h"]] = int(s["seed"]) + 101
            (OUT / "units" / (uid + ".json")).unlink(missing_ok=True)
        now = json.loads((OUT / "reseed.json").read_text()) if (OUT / "reseed.json").exists() else {}
        now.update(reseed)   # another language's check may have written meanwhile (tray full power)
        (OUT / "reseed.json").write_text(json.dumps(now, indent=0))
        print("reseeded: rerun narrate.py pages to record them again")


if __name__ == "__main__":
    main()
