"""Collect every English text the app shows into tools/i18n/strings.json (2026-12-18), for translating.

    python tools/i18n/extract.py

Sources: the Forms' HTML (text and placeholder/aria-label/title/alt/prop:text/prop:placeholder/prop:tooltip), the client
Python's string literals that read like words (%s/%d become {0} {1}), the server's messages people see (C.fail, toast
words, "error"/"note"/"label" values), the words the reader and cartoon scripts write (T('...'), >Text<,
aria-label), and "{0} pages"-style counts from state.plural. The Admin pages are left out (owner only).
Then translate (tools/i18n/<lang>.json, same keys) and run tools/i18n/build.py.
"""
import ast
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "tools" / "i18n" / "strings.json"
SKIP_DIRS = {"Admin"}
WORDY = re.compile(r"[A-Za-z]{2,}")


def wordy(s):
    s = s.strip()
    if not s or not WORDY.search(s):
        return False
    if s.startswith("{") and re.match(r"\{\d\} [A-Za-z]", s):  # "{0} books", "{0} ago": counts and names in front
        return True
    if s.startswith(("#", "_/", "http", "ic-", "btn", "anvil", "lh-", "{", "<", "data:")) or s.endswith((".png", ".js", ".css", ".svg")):
        return False
    if re.fullmatch(r"[a-z0-9_\-:./]+", s):  # identifiers, keys, roles, css classes
        return False
    if re.fullmatch(r"[A-Z0-9_]+", s):
        return False
    return " " in s or s[0].isupper()


def fmt(s):
    """%s %d %(x)s %.1f -> {0} {1} ..."""
    n = [0]

    def rep(m):
        k = "{%d}" % n[0]
        n[0] += 1
        return k
    return re.sub(r"%(\([a-z_]+\))?[-+ #0]*\d*(\.\d+)?[sdfi]", rep, s)


def from_html(found):
    for f in (ROOT / "client_code").rglob("form_template.html"):
        if SKIP_DIRS & set(f.parts):
            continue
        src = f.read_text(encoding="utf-8")
        if src.startswith("---"):
            src = src.split("---", 2)[-1]
        for m in re.finditer(r'(?:prop:(?:text|placeholder|tooltip)|placeholder|aria-label|title|alt)="([^"]*)"', src):
            add(found, html.unescape(m.group(1)), f)
        for m in re.finditer(r"prop:(?:text|placeholder|tooltip)='([^']*)'", src):
            add(found, html.unescape(m.group(1)), f)
        for m in re.finditer(r">([^<>]+)<", src):
            add(found, html.unescape(m.group(1)), f)


def from_python(found, folder, server=False):
    for f in (ROOT / folder).rglob("*.py"):
        if SKIP_DIRS & set(f.parts) or f.name.startswith(("StoryText_", "StoriesMore", "story_index")):
            continue
        if server and f.name in ("Stories.py", "AppStatus.py", "SchemaCheck.py", "DemoData.py", "AdminAccess.py"):
            continue
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        docs = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)) and node.body and isinstance(node.body[0], ast.Expr) \
                    and isinstance(getattr(node.body[0], "value", None), ast.Constant):
                docs.add(id(node.body[0].value))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                if fn == "plural" and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                    one = node.args[1].value
                    many = node.args[2].value if len(node.args) > 2 and isinstance(node.args[2], ast.Constant) else one + "s"
                    add(found, "{0} " + one, f)
                    add(found, "{0} " + many, f)
            if not server:
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                    add(found, fmt(node.value), f)
            else:
                if isinstance(node, ast.Call):
                    fn = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                    if fn in ("fail", "toast") and node.args and isinstance(node.args[0], ast.Constant):
                        add(found, fmt(str(node.args[0].value)), f)
                    for kw in node.keywords:
                        if kw.arg in ("error", "note", "label", "message", "title") and isinstance(kw.value, ast.Constant):
                            add(found, fmt(str(kw.value.value)), f)
                if isinstance(node, ast.Dict):
                    for k, v in zip(node.keys, node.values):
                        if isinstance(k, ast.Constant) and k.value in ("error", "note", "label", "message", "blurb") \
                                and isinstance(v, ast.Constant) and isinstance(v.value, str):
                            add(found, fmt(v.value), f)
                if isinstance(node, ast.Assign) and any(getattr(t, "id", "") in ("WAITING",) for t in node.targets) \
                        and isinstance(node.value, ast.Constant):
                    add(found, node.value.value, f)


def from_js(found):
    for name in ("lh-book.js", "lh-toon.js", "lh-kit.js", "lh-3d-boot.js", "lh-avatar.js"):
        src = (ROOT / "theme" / "assets" / name).read_text(encoding="utf-8")
        for m in re.finditer(r"\bT\('((?:[^'\\]|\\.)*)'\)", src):
            add(found, m.group(1).replace("\\'", "'"), name)
        for m in re.finditer(r"'([^'\n]*?)'", src):
            s = m.group(1)
            for t in re.findall(r">([^<>]{2,})<", s):
                add(found, html.unescape(t), name)
            for t in re.findall(r'(?:aria-label|title|placeholder|alt)="([^"+]{2,})"', s):
                add(found, html.unescape(t), name)
        for m in re.finditer(r"(?:textContent|innerText)\s*=\s*'([^']+)'", src):
            add(found, m.group(1), name)
        if name == "lh-avatar.js":  # the hero studio's choices: ['curly', 'Curly']
            for m in re.finditer(r"\['[a-z0-9]+', '([A-Z][^']*)'", src):
                add(found, m.group(1), name)


def add(found, s, where):
    if not isinstance(s, str):
        return
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > 600 or not wordy(s):
        return
    found.setdefault(s, set()).add(str(where).replace(str(ROOT), "").lstrip("\\/"))


def main():
    found = {}
    from_html(found)
    from_python(found, "client_code")
    from_python(found, "server_code", server=True)
    from_js(found)
    out = [{"en": k, "where": sorted(v)[:3]} for k, v in sorted(found.items(), key=lambda kv: kv[0].lower())]
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("%d strings, %d words -> %s" % (len(out), sum(len(x["en"].split()) for x in out), OUT))


if __name__ == "__main__":
    main()
