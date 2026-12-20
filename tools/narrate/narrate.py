"""Narrator voice for the library stories: every page recorded by an expressive AI voice (IndexTTS-2.5, local GPU), with
the child's name dropped in at play time. Runs INSIDE the IndexTTS venv (it imports IndexTTS + torchaudio there):

    C:/Users/arkvi/AI/indextts/.venv/Scripts/python.exe tools/narrate/narrate.py pages [--only bears,turnip] [--limit N]
    C:/Users/arkvi/AI/indextts/.venv/Scripts/python.exe tools/narrate/narrate.py names [--file names.txt] [Mila "Anne-Marie" ...]
    C:/Users/arkvi/AI/indextts/.venv/Scripts/python.exe tools/narrate/narrate.py plan        what would be recorded, no GPU

How the name gets in: each page is filled in for she / he / they (pages that read the same share one recording) with a
stand-in name (STAND_IN). Every sentence is recorded on its own with an emotion picked from its words (mood()), then
torchaudio's MMS forced aligner finds the stand-in name and the audio is cut around it at the quietest point. A page
becomes pieces: [audio, name, audio, name, audio]. Names are recorded the same way, in a carrier sentence, cut into
three clips: medial ("Then Mila went"), possessive ("Mila's") and final ("loved Mila."). The browser (lh-book.js
LH.narrator) joins pieces + clips into one clip and plays it; a name with no clip is read by the device voice.

Output (outside the repo, it's big): OUT/pieces/<hash>.mp3, OUT/names/<hash>.mp3 (all 3 clips in one file, offsets in
OUT/names.json), OUT/manifest.json (stories -> pages -> pronoun -> piece list). tools/narrate/publish.py uploads them to
R2 (vo/lhb/..., vo/lhb-names/...) and writes theme/assets/lh-narration.js. Reruns skip anything already made (cache by
text + mood + voice + seed). tools/narrate/check.py (main Python, faster-whisper) listens back and lists bad takes.

Other languages (2026-12-19): add --lang fr|es|it|ru (before the command) and run it in the Chatterbox venv
(C:/Users/arkvi/AI/chatterbox/.venv/Scripts/python.exe); the words come from server_code/StoryText_<lang>.py and the
per-language settings from langs.py. Output: OUT/manifest.<lang>.json, OUT/names.<lang>.json, OUT/names-<lang>/.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import types
import unicodedata
from pathlib import Path

import numpy as np

import langs as LG

LANG = "en"                                # set_lang() switches the globals below for another language

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = Path(os.environ.get("LHB_NARRATION", str(REPO.parent / "little-hero-books-narration")))
VOICE = HERE / "voice.wav"                 # the narrator's timbre (reference clip)
STAND_IN = "Kit"
SR = 24000
VOICE_ID = "heart-v1"                      # bump when VOICE changes: every cache key includes it
EMO_ALPHA = 0.8
TARGET_RMS_DB = -20.0
GAP = 0.32                                 # silence between sentences (s)
VERSE_GAP = 0.42
PRON = {
    "she": {"he": "she", "He": "She", "him": "her", "his": "her", "His": "Her", "child": "girl", "royal": "princess", "royals": "princesses"},
    "he": {"he": "he", "He": "He", "him": "him", "his": "his", "His": "His", "child": "boy", "royal": "prince", "royals": "princes"},
    "they": {"he": "they", "He": "They", "him": "them", "his": "their", "His": "Their", "child": "child", "royal": "royal", "royals": "royals"},
}
# IndexTTS emotion order: happy, angry, sad, afraid, disgusted, melancholic, surprised, calm
MOODS = {
    "warm": [0.3, 0, 0, 0, 0, 0, 0, 0.55],
    "excited": [0.6, 0, 0, 0, 0, 0, 0.35, 0.05],
    "surprised": [0.25, 0, 0, 0, 0, 0, 0.6, 0.1],
    "curious": [0.25, 0, 0, 0, 0, 0, 0.35, 0.35],
    "scared": [0, 0, 0, 0.45, 0, 0, 0.2, 0.3],
    "sad": [0, 0, 0.35, 0, 0, 0.25, 0, 0.4],
    "cross": [0.1, 0.35, 0, 0, 0, 0, 0.2, 0.25],
    "sleepy": [0.15, 0, 0, 0, 0, 0.05, 0, 0.75],
    "joyful": [0.7, 0, 0, 0, 0, 0, 0.1, 0.15],
}
MOOD_WORDS = [  # first match wins, checked on the lower-cased sentence
    ("scared", r"\b(scar|afraid|frighten|trembl|shiver|gulp|wolf|growl|dark wood|creep|shook with fear|hid )"),
    ("sad", r"\b(sad|cried|crying|tears|lonely|alone|sorry|lost|sniff|weep|sob)"),
    ("cross", r"\b(angry|cross|grumpy|stomp|roar|troll|huff|grumbl|shout)"),
    ("sleepy", r"\b(sleep|asleep|snuggl|goodnight|good night|yawn|quiet|whisper|tiptoe|softly|dream|nestled|nap)"),
    ("joyful", r"\b(giggl|laugh|cheer|hooray|hurray|danc|party|best of friends|best friends|happy|hug|we did it)"),
]


def mood(sentence):
    s = sentence.lower()
    if LANG != "en":
        if re.search(r"\b[A-ZА-ЯЁ]{3,}\b!", sentence):
            return "surprised"
        for name, rx in LG.LANGS[LANG]["moods"]:
            if re.search(rx, s):
                return name
        quoted = re.findall(r"[«“„]([^»”“]*)[»”“]", sentence)
        if quoted and any("!" in q for q in quoted):
            return "excited"
        if quoted and any("?" in q for q in quoted):
            return "curious"
        return "warm"
    if re.search(r"\b[A-Z]{3,}\b!", sentence) or re.search(r"\b(CRACK|POP|BANG|SPLASH|WHOOSH|BOOM)\b", sentence):
        return "surprised"
    for name, rx in MOOD_WORDS:
        if re.search(rx, s):
            return name
    quoted = re.findall(r"“([^”]*)”", sentence)
    if quoted and any("!" in q for q in quoted):
        return "excited"
    if quoted and any("?" in q for q in quoted):
        return "curious"
    return "warm"


# ------------------------------------------------------------------ stories (server_code/Stories.py, anvil stubbed)
def stories():
    sys.modules.setdefault("anvil", types.ModuleType("anvil"))
    srv = types.ModuleType("anvil.server")
    srv.callable = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda f: f))
    sys.modules["anvil.server"] = srv
    sys.modules["anvil"].server = srv
    sys.path.insert(0, str(REPO / "server_code"))
    import Stories  # noqa: E402  (as a plain module its relative import of StoriesMore fails, so add them here)
    out = list(Stories.STORIES)
    try:
        import StoriesMore  # noqa: E402  (stories added after the first nineteen, tools/stories/build.py)
        out += [s for s in StoriesMore.STORIES_MORE if s["key"] not in {x["key"] for x in out}]
    except ImportError:
        pass
    return out


def speakable(t):
    """Same as LH.speakable in lh-book.js (the 1823 poem's spellings), without joining lines."""
    if LANG != "en":   # "consolé·e", "заблудился(-ась)": the they form's written variants, said as the first form
        t = re.sub(r"·\w+", "", t)
        t = re.sub(r"\(-\w+\)", "", t)
        t = re.sub(r"[\s\u00a0\u202f]+([!?;:»])", r"\1", t)      # French spacing: « Trop chaud ! » -> «Trop chaud!»
        t = re.sub(r"«[\s\u00a0\u202f]+", "«", t)
        return t.replace("…", "...").replace("—", ", ")
    t = re.sub(r"\bthro’", "through", t)
    t = re.sub(r"([A-Za-z])’d\b", r"\1ed", t)
    t = t.replace("rein-deer", "reindeer")
    t = re.sub(r"\bjirk\b", "jerk", t)
    t = re.sub(r"\bSt\. ", "Saint ", t)
    t = re.sub(r"’(Twas|kerchief)", r"\1", t)
    return t.replace("…", "...").replace("—", ", ")


def fill(text, pron):
    p = PRON[pron]
    gi = {"he": 0, "she": 1}.get(pron, 2)   # same as LH.fill: {g:boy|girl|they}, ~ = the name

    def g(m):
        a = m.group(1).split("|")
        pick = a[gi] if gi < len(a) and a[gi] != "" else a[0]
        return pick.replace("~", STAND_IN)
    text = re.sub(r"\{g:([^{}]*)\}", g, text)
    return re.sub(r"\{(\w+)\}", lambda m: STAND_IN if m.group(1) == "name" else p.get(m.group(1), m.group(0)), text)


def sentences(text, verse=False):
    """[(sentence, pause_after)] for a filled page."""
    if verse or "\n" in text:
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        out = []
        for i in range(0, len(lines), 2):
            out.append((" ".join(lines[i:i + 2]).strip(), VERSE_GAP))
        return out
    if LANG == "en":
        parts = re.split(r"(?:(?<=[.!?…])|(?<=[.!?…][”’]))\s+(?=[“A-Z])", text.strip())
    else:
        parts = re.split(r"(?:(?<=[.!?…])|(?<=[.!?…][»”\"]))\s+", text.strip())
    merged = []
    for p in parts:
        if merged and (len(p.split()) < 3 or p[:1].islower() or p[:1] in "»”,"):
            merged[-1] += " " + p
        else:
            merged.append(p)
    return [(m, GAP) for m in merged]


def units():
    """Everything to record: {id: {"text": filled text with STAND_IN, "verse": bool}} and the manifest skeleton."""
    out, man = {}, {"stories": {}, "lines": {}}
    tr = translated()
    for st in stories():
        key = st["key"]
        verse = bool(st.get("verse"))
        if tr is not None:
            if key not in tr or len(tr[key].get("pages", [])) != len(st["pages"]):
                continue
            st = dict(st, title=tr[key]["title"], pages=tr[key]["pages"])
        entry = {"title": {}, "pages": []}
        for pron in PRON:
            t = fill(st["title"], pron)
            uid = uid_of(t, False)
            out.setdefault(uid, {"text": t, "verse": False})
            entry["title"][pron] = uid
        for page in st["pages"]:
            per = {}
            for pron in PRON:
                t = speakable(fill(page, pron))
                uid = uid_of(t, verse)
                out.setdefault(uid, {"text": t, "verse": verse})
                per[pron] = uid
            entry["pages"].append(per)
        man["stories"][key] = entry
    lines = LG.LANGS[LANG]["lines"] if LANG != "en" else {
        "belongs": "This book belongs to {name}.",
        "dedication": "For {name}, the hero of this story, with all our love.",
        "dedication_generic": "For our little hero, with all our love.",
        "end": "The End.",
        "goodnight": "Goodnight, {name}. Sleep tight, little hero.",
    }
    for k, t in lines.items():
        t = fill(t, "they")
        uid = uid_of(t, False)
        out.setdefault(uid, {"text": t, "verse": False})
        man["lines"][k] = uid
    return out, man


def translated():
    """{key: {title, pages}} in LANG, None for English."""
    if LANG == "en":
        return None
    stories()  # puts server_code on sys.path
    import importlib
    return importlib.import_module("StoryText_" + LANG).TEXT


def set_lang(lang):
    global LANG, STAND_IN, VOICE_ID, VOICE
    if lang == "en":
        return
    if lang not in LG.LANGS:
        raise SystemExit("no settings for %r in langs.py (have: en, %s)" % (lang, ", ".join(LG.LANGS)))
    LANG = lang
    STAND_IN = LG.LANGS[lang]["stand_in"]
    VOICE = HERE / LG.LANGS[lang]["voice"]
    VOICE_ID = "cbx-%s-v%d-%s" % (VOICE.stem, LG.LANGS[lang].get("take", 1), lang)


def suffix():
    return "" if LANG == "en" else "." + LANG


def uid_of(text, verse):
    return hashlib.sha1(("%s|%s|%s" % (VOICE_ID, int(verse), text)).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ pause / stop / progress (the tray app, tray.pyw)
CONTROL = Path(os.environ.get("LHB_CONTROL", str(OUT / "control.json")))     # {"state": "run" | "pause" | "stop"}: from the tray
PROGRESS = Path(os.environ.get("LHB_PROGRESS", str(OUT / "progress.json")))  # what the tray shows (one file per tray slot)


def control():
    """Wait while paused; leave (exit code 3) when stopped. Checked before every sentence, so a pause takes effect
    within a few seconds."""
    import time
    waited = False
    while True:
        try:
            state = json.loads(CONTROL.read_text(encoding="utf-8")).get("state", "run")
        except Exception:
            state = "run"
        if state == "stop":
            progress(status="stopped")
            raise SystemExit(3)
        if state != "pause":
            if waited:
                progress(status="running")
            return
        if not waited:
            progress(status="paused")
            waited = True
        time.sleep(2)


_prog = {}


def progress(**kw):
    import time
    _prog.update(kw)
    _prog["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        tmp = PROGRESS.with_suffix(".tmp")
        tmp.write_text(json.dumps(_prog, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, PROGRESS)
    except OSError:
        pass


# ------------------------------------------------------------------ TTS
_tts = None


def tts():
    global _tts
    if _tts is None:
        sys.path.insert(0, "C:/Users/arkvi/Documents/CLAUDE/actor-troop/tools/audio/engines")
        import indextts_worker as W  # noqa: E402  (loads IndexTTS-2.5, w2v on CPU for the 8 GB card)
        _tts = W
    return _tts


_cbx = None
_said = 0
FRESH_AFTER = 120   # sentences per process: Chatterbox slows down the longer one process runs (20 -> 3 tokens/s over
                    # a night, 2026-12-19), so narrate.py leaves with exit code 4 and the tray starts it again at once


def say_cbx(text, mood_name, seed, tmp):
    """Chatterbox Multilingual (other languages)."""
    global _cbx, _said
    import torch
    import soundfile as sf
    if _said >= FRESH_AFTER:
        progress(status="restarting")
        raise SystemExit(4)
    _said += 1
    if _cbx is None:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        _cbx = ChatterboxMultilingualTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
        _cbx.prepare_conditionals(str(VOICE), exaggeration=0.5)   # the reference voice once, not per sentence
    ex, cfg, temp = LG.CBX_MOODS[mood_name]
    cap = LG.LANGS[LANG].get("calm")
    if cap:
        ex, temp = min(ex, cap[0]), min(temp, cap[1])
    torch.manual_seed(seed)
    with torch.inference_mode():
        wav = _cbx.generate(text, language_id=LANG, exaggeration=ex, cfg_weight=cfg, temperature=temp)
    sf.write(str(tmp), wav.squeeze(0).detach().cpu().numpy(), _cbx.sr, subtype="PCM_16", format="WAV")


def say(text, mood_name, seed, path):
    """One sentence -> wav at path (cached)."""
    if path.exists():
        return
    control()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.wav")
    if LANG != "en":
        say_cbx(text, mood_name, seed, tmp)
        os.replace(tmp, path)
        return
    W = tts()
    W.run({"text": text, "ref": str(VOICE), "out": str(tmp), "emo_vector": MOODS[mood_name], "emo_alpha": EMO_ALPHA,
           "seed": seed, "max_tokens": 60 * max(4, len(text.split())) // 2 + 200})
    os.replace(tmp, path)


def load(path):
    import soundfile as sf
    a, sr = sf.read(str(path), dtype="float32", always_2d=True)
    a = a.mean(axis=1)
    if sr != SR:
        import torch, torchaudio
        a = torchaudio.functional.resample(torch.from_numpy(a), sr, SR).numpy()
    return a


def trim(a, thresh=0.01):
    """Cut leading/trailing silence (keep 40 ms)."""
    env = np.abs(a)
    loud = np.nonzero(env > max(1e-4, env.max() * thresh))[0]
    if len(loud) < 2:
        return a
    pad = int(0.04 * SR)
    return a[max(0, loud[0] - pad): min(len(a), loud[-1] + pad)]


# ------------------------------------------------------------------ forced alignment (torchaudio MMS_FA)
_fa = None


def aligner():
    global _fa
    if _fa is None:
        import torch
        from torchaudio.pipelines import MMS_FA as B
        model = B.get_model(with_star=False).to("cpu")  # CPU: on the 8 GB card it pushes IndexTTS into shared memory (4x slower)
        _fa = (B, model, B.get_tokenizer(), B.get_aligner())
    return _fa


def norm_words(text):
    t = unicodedata.normalize("NFKD", LG.roman(text.replace("’", "'")))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z' ]+", " ", t.replace("-", " "))
    return [w.strip("'") for w in t.split() if w.strip("'")]


def align(audio, words):
    """[(start_s, end_s)] per word."""
    import torch, torchaudio
    B, model, tok, al = aligner()
    dev = next(model.parameters()).device
    wav = torchaudio.functional.resample(torch.from_numpy(audio).float(), SR, int(B.sample_rate)).unsqueeze(0).to(dev)
    with torch.inference_mode():
        em, _ = model(wav)
        spans = al(em[0], tok(words))
    ratio = wav.shape[1] / em.shape[1] / B.sample_rate
    return [(s[0].start * ratio, s[-1].end * ratio) for s in spans]


def quiet_point(a, lo, hi):
    """Sample index of the quietest 10 ms in [lo, hi] (seconds)."""
    lo_i, hi_i = max(0, int(lo * SR)), min(len(a), int(hi * SR))
    if hi_i - lo_i < int(0.012 * SR):
        return (lo_i + hi_i) // 2
    win = int(0.01 * SR)
    e = np.convolve(a[lo_i:hi_i] ** 2, np.ones(win), "valid")
    return lo_i + int(np.argmin(e)) + win // 2


def name_spans(audio, text, name_words):
    """Cut points around each occurrence of the name: [(cut_before, cut_after, kind)] in samples.
    kind: m (more words follow), p (possessive), f (end of a sentence or clause before a stop)."""
    words = norm_words(text)
    if not words:
        return []
    times = align(audio, words)
    n = len(name_words)
    # what follows each name in the written text decides the clip kind
    kinds = ["p" if m.group(1) else ("f" if re.match(r"[.!?]", m.group(2) or "") else "m")
             for m in re.finditer(r"\b%s\b([’']s)?([^\w\s]?)" % re.escape(STAND_IN), text)]
    out, i = [], 0
    while i <= len(words) - n:
        w = words[i:i + n]
        if not (w[:-1] == name_words[:-1] and w[-1] in (name_words[-1], name_words[-1] + "'s")):
            i += 1
            continue
        kind = kinds[len(out)] if len(out) < len(kinds) else "m"
        start, end = times[i][0], times[i + n - 1][1]
        prev_end = times[i - 1][1] if i > 0 else max(0.0, start - 0.25)
        next_start = times[i + n][0] if i + n < len(words) else min(len(audio) / SR, end + 0.25)
        # outside English the aligner tends to start the name late (a "t" of "Тим" was left behind): look further back
        lo = min(prev_end, start) - 0.01
        if LANG != "en" and i > 0:   # but never into the first half of the word before ("и Тим": keep the "и")
            lo = max(min(lo, start - 0.08), (times[i - 1][0] + times[i - 1][1]) / 2)
        cb = quiet_point(audio, lo, start + 0.015)
        ca = quiet_point(audio, end - 0.015, max(next_start, end) + 0.01)
        out.append((cb, ca, kind))
        i += n
    return out


def level(a):
    """Gain for TARGET_RMS_DB over the voiced frames."""
    win = int(0.02 * SR)
    frames = a[: len(a) // win * win].reshape(-1, win)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    voiced = rms[rms > rms.max() * 0.1]
    cur = 20 * np.log10(np.sqrt((voiced ** 2).mean()) + 1e-9) if len(voiced) else -30
    return 10 ** ((TARGET_RMS_DB - cur) / 20)


def mp3(a, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-c:a", "libmp3lame", "-b:a", "48k", str(path)], input=pcm, check=True)


def seeds():
    p = OUT / "reseed.json"          # check.py writes sentence-hash -> seed for takes that came out wrong
    return json.loads(p.read_text()) if p.exists() else {}


# ------------------------------------------------------------------ pages
def record_unit(uid, u, log):
    """One page/title/line -> pieces list for the manifest (cached in OUT/units/<uid>.json)."""
    done = OUT / "units" / (uid + ".json")
    if done.exists():
        return json.loads(done.read_text(encoding="utf-8"))
    rs = seeds()
    chunks, sent_meta = [], []
    for s, gap in sentences(u["text"], u["verse"]):
        m = mood(s)
        sh = hashlib.sha1(("%s|%s|%s" % (VOICE_ID, m, s)).encode()).hexdigest()[:16]
        seed = int(rs.get(sh, 7))
        wav = OUT / "sent" / ("%s-%d.wav" % (sh, seed))
        say(s, m, seed, wav)
        a = trim(load(wav))
        chunks.append((a, s, gap))
        sent_meta.append({"h": sh, "seed": seed, "mood": m, "text": s, "wav": wav.name})
    # one page array + name cut points
    stand = norm_words(STAND_IN)
    full, cuts, pos = [], [], 0
    for a, s, gap in chunks:
        if STAND_IN in s:
            for cb, ca, kind in name_spans(a, s, stand):
                cuts.append((pos + cb, pos + ca, kind))
        full.append(a)
        pos += len(a)
        sil = np.zeros(int(gap * SR), dtype=np.float32)
        full.append(sil)
        pos += len(sil)
    page = np.concatenate(full[:-1]) if len(full) > 1 else full[0]
    page = page * level(page)
    page = np.clip(page, -0.95, 0.95)
    pieces, last = [], 0
    for cb, ca, kind in cuts:
        pieces.append(page[last:cb])
        pieces.append(kind)
        last = ca
    pieces.append(page[last:])
    out = []
    for p in pieces:
        if isinstance(p, str):
            out.append(p)
            continue
        if len(p) < int(0.02 * SR):
            out.append("")              # nothing between two names / at the start
            continue
        h = hashlib.sha1(p.tobytes()).hexdigest()[:16]
        f = OUT / "pieces" / (h + ".mp3")
        if not f.exists():
            mp3(p, f)
        out.append(h)
    out = [x for x in out if x != ""]
    rec = {"pieces": out, "secs": round(len(page) / SR, 2), "sentences": sent_meta, "text": u["text"]}
    done.parent.mkdir(parents=True, exist_ok=True)
    done.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    log("  %s  %5.1fs  %d names  %s" % (uid, rec["secs"], len(cuts), u["text"][:60].replace("\n", " ")))
    return rec


def cmd_pages(args):
    us, man = units()
    only = set(filter(None, (args.only or "").split(",")))
    want = []
    for key, st in man["stories"].items():
        if only and key not in only:
            continue
        for uid in list(st["title"].values()) + [v for p in st["pages"] for v in p.values()]:
            if uid not in want:
                want.append(uid)
    if not only:
        want += [v for v in man["lines"].values() if v not in want]
    if args.limit:
        want = want[: args.limit]
    log = lambda s: print(s, flush=True)
    done0 = sum((OUT / "units" / (u + ".json")).exists() for u in want)
    log("%d units to make (%d already done)" % (len(want), done0))
    where = {u: k for k, st in man["stories"].items() for u in list(st["title"].values()) + [v for p in st["pages"] for v in p.values()]}
    import time
    t0, made = time.time(), 0
    for n, uid in enumerate(want, 1):
        have = (OUT / "units" / (uid + ".json")).exists()
        left = sum(1 for u in want[n - 1:] if not (OUT / "units" / (u + ".json")).exists())
        rate = (time.time() - t0) / made if made else None
        progress(phase="pages", lang=LANG, status="running", done=n - 1, total=len(want), story=where.get(uid, "lines"),
                 eta_min=round(left * rate / 60) if rate else None)
        try:
            record_unit(uid, us[uid], log)
            made += 0 if have else 1
        except Exception as e:
            log("  FAILED %s: %s: %s" % (uid, type(e).__name__, str(e)[:300]))
        if n % 20 == 0:
            log("[%d/%d]" % (n, len(want)))
    mf = OUT / ("manifest%s.json" % suffix())
    mf.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    log("manifest written: %s" % mf)
    progress(phase="pages", status="done", done=len(want), total=len(want), eta_min=0)


# ------------------------------------------------------------------ names
CARRIER = "Then {n} went home with {n}’s puppy, and everyone loved {n}."


def name_key(name):
    """Same as LH.narrator.nameKey in lh-book.js: sha1 of 'lhb:' + NFC, trimmed, single-spaced, lower-cased name."""
    n = re.sub(r"\s+", " ", unicodedata.normalize("NFC", name).strip()).lower()
    return hashlib.sha1(("lhb:" + n).encode("utf-8")).hexdigest()[:16]


def record_name(name, index, log):
    k = name_key(name)
    if k in index:
        return
    nw = norm_words(name)
    if not nw:
        log("  skip %r (no letters the aligner knows)" % name)
        return
    carrier = CARRIER if LANG == "en" else LG.LANGS[LANG]["carrier"]
    kinds = "mpf" if LANG == "en" else "mf"
    text = carrier.format(n=name)
    seed = int(seeds().get("name:" + LANG + ":" + k if LANG != "en" else "name:" + k, 7))
    wav = OUT / ("namewav" if LANG == "en" else "namewav-" + LANG) / ("%s-%d.wav" % (k, seed))
    say(text, "warm", seed, wav)
    a = trim(load(wav))
    a = a * level(a)
    words = norm_words(text)
    times = align(a, words)
    n = len(nw)
    # occurrences: after "then" (medial), before "puppy" (possessive), after "loved" (final)
    idx = [i for i in range(len(words) - n + 1) if words[i:i + n - 1] == nw[:-1] and words[i + n - 1] in (nw[-1], nw[-1] + "'s", nw[-1] + "s")]
    if len(idx) < len(kinds):
        log("  FAILED %r: found the name %d times" % (name, len(idx)))
        return
    clips = {}
    for kind, i in zip(kinds, idx[:len(kinds)]):
        start, end = times[i][0], times[i + n - 1][1]
        prev_end = times[i - 1][1]
        next_start = times[i + n][0] if i + n < len(words) else min(len(a) / SR, end + 0.3)
        cb = quiet_point(a, min(prev_end, start) - 0.01, start + 0.015)
        ca = quiet_point(a, end - 0.015, max(next_start, end) + 0.01) if kind != "f" else min(len(a), int((end + 0.06) * SR))
        clips[kind] = a[cb:ca]
    clips.setdefault("p", clips["m"])   # no possessive clip outside English (the translations never use one)
    # one file: m, 0.3 s silence, p, 0.3 s, f; offsets in seconds
    sil = np.zeros(int(0.3 * SR), dtype=np.float32)
    body, offs, pos = [], {}, 0
    for kind in "mpf":
        c = np.clip(clips[kind], -0.95, 0.95)
        offs[kind] = [round(pos / SR, 4), round((pos + len(c)) / SR, 4)]
        body += [c, sil]
        pos += len(c) + len(sil)
    mp3(np.concatenate(body), OUT / ("names" if LANG == "en" else "names-" + LANG) / (k + ".mp3"))
    index[k] = {"name": name, "clips": offs}
    log("  %-16s %s  m %.2fs  p %.2fs  f %.2fs" % (name, k, *(offs[x][1] - offs[x][0] for x in "mpf")))


def cmd_names(args):
    names = list(args.names)
    if args.file:
        names += [l.strip() for l in Path(args.file).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    if not names:
        f = HERE / ("names_%s.txt" % LANG)
        f = f if f.exists() else HERE / "names.txt"
        names = [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    p = OUT / ("names%s.json" % suffix())
    index = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    log = lambda s: print(s, flush=True)
    todo = [n for n in dict.fromkeys(names) if name_key(n) not in index]
    log("%d names to record (%d already done)" % (len(todo), len(names) - len(todo)))
    import time
    t0 = time.time()
    for i, n in enumerate(todo, 1):
        rate = (time.time() - t0) / (i - 1) if i > 1 else None
        progress(phase="names", lang=LANG, status="running", done=i - 1, total=len(todo), story=n,
                 eta_min=round((len(todo) - i + 1) * rate / 60) if rate else None)
        try:
            record_name(n, index, log)
        except SystemExit:
            p.write_text(json.dumps(index, ensure_ascii=False, indent=0), encoding="utf-8")
            raise
        except Exception as e:
            log("  FAILED %r: %s: %s" % (n, type(e).__name__, str(e)[:300]))
        if i % 10 == 0:
            p.write_text(json.dumps(index, ensure_ascii=False, indent=0), encoding="utf-8")
    p.write_text(json.dumps(index, ensure_ascii=False, indent=0), encoding="utf-8")
    progress(phase="names", status="done", done=len(todo), total=len(todo), eta_min=0)


def cmd_plan(args):
    us, man = units()
    n_sent = sum(len(sentences(u["text"], u["verse"])) for u in us.values())
    words = sum(len(u["text"].split()) for u in us.values())
    print("%d units, %d sentences, %d words (~%d min of audio)" % (len(us), n_sent, words, words / 150))
    moods = {}
    for u in us.values():
        for s, _ in sentences(u["text"], u["verse"]):
            moods[mood(s)] = moods.get(mood(s), 0) + 1
    print("moods:", moods)
    if args.show:
        for u in list(us.values())[: args.show]:
            for s, _ in sentences(u["text"], u["verse"]):
                print("  [%s] %s" % (mood(s), s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("pages"); a.add_argument("--only"); a.add_argument("--limit", type=int)
    b = sub.add_parser("names"); b.add_argument("names", nargs="*"); b.add_argument("--file")
    c = sub.add_parser("plan"); c.add_argument("--show", type=int, default=0)
    args = ap.parse_args()
    set_lang(args.lang)
    OUT.mkdir(parents=True, exist_ok=True)
    {"pages": cmd_pages, "names": cmd_names, "plan": cmd_plan}[args.cmd](args)


if __name__ == "__main__":
    main()
