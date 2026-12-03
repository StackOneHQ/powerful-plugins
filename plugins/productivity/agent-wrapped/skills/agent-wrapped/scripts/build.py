#!/usr/bin/env python3
"""Build the Wrapped story deck: inject slides JSON, brand and used meme templates into the template.

Usage:
  python3 build.py slides.json out.html [--logo logo.svg] [--logo-dark logo-white.svg]

Before writing anything it scans every slide string for things that should never be in a
shareable deck (email addresses, tokens, keys, private keys, long secrets) and stops with
the slide number and kind of match, never the value. Local files only, no network.
"""
import argparse
import base64
import html as html_lib
import json
import os
import re
import sys

HERE = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets"))
MAX_LOGO_BYTES = 300_000
LOGO_TYPES = {  # extension -> (mime, magic-byte check)
    ".svg": ("image/svg+xml", lambda b: b"<svg" in b[:2048].lower()),
    ".png": ("image/png", lambda b: b.startswith(b"\x89PNG\r\n\x1a\n")),
    ".jpg": ("image/jpeg", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("image/jpeg", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".webp": ("image/webp", lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP"),
}
# Things a year-in-review deck never needs. Matching is case-insensitive where it helps.
SENSITIVE = [
    ("email address", re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,24}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JWT or bearer token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("API key or token", re.compile(
        r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
        r"|xox[abposr]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|glpat-[A-Za-z0-9_-]{20,}"
        r"|lin_api_[A-Za-z0-9]{20,}|ntn_[A-Za-z0-9]{20,}|secret_[A-Za-z0-9]{20,})")),
    ("URL with credentials", re.compile(r"https?://[^\s/@]+:[^\s/@]+@|[?&](?:token|key|sig|signature|secret|code)=[^\s&]{8,}", re.I)),
    ("long secret-like string", re.compile(r"(?<![A-Za-z0-9+/_])(?=[A-Za-z0-9+/_]{0,200}\d)(?=[A-Za-z0-9+/_]{0,200}[A-Za-z])[A-Za-z0-9+/_]{40,}")),
]
MAX_STRING = 2000  # no slide needs more; also keeps the scan fast
SAFE_KEY = re.compile(r"[A-Za-z0-9_-]{1,24}")
NUMERIC_LISTS = ("values",)  # chart data must be numbers


def strings(node, path=""):
    """Yield (path, text) for every string in the deck, keys included. Unusual keys show as <key>."""
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            k = str(k)
            looks_safe = SAFE_KEY.fullmatch(k) and not any(rx.search(k) for _, rx in SENSITIVE)
            label = k if looks_safe else "<key>"
            sub = f"{path}.{label}" if path else label
            yield sub + " (key)", k
            yield from strings(v, sub)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from strings(v, f"{path}[{i}]")


def scan_for_secrets(data):
    """Return [(field path, kind)] for every string that looks sensitive. Values are never returned."""
    hits = []
    for path, text in strings(data):
        if len(text) > MAX_STRING:
            hits.append((path, f"text over {MAX_STRING} characters"))
            continue
        for kind, rx in SENSITIVE:
            if rx.search(text):
                hits.append((path, kind))
    for i, slide in enumerate(data.get("slides") or []):
        for field in NUMERIC_LISTS:
            vals = slide.get(field) if isinstance(slide, dict) else None
            if vals is not None and not (isinstance(vals, list) and all(
                    isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf") for v in vals)):
                hits.append((f"slides[{i}].{field}", "non-numeric chart data"))
    return hits


def data_uri(path, mime):
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def asset_uri(path, mime):
    target = os.path.realpath(path)
    if os.path.commonpath([HERE, target]) != HERE:
        raise ValueError(f"Asset path escapes assets directory: {path}")
    return data_uri(target, mime)


def logo_uri(path):
    """Inline a user-supplied logo, accepting only small image files that really are images."""
    if not path:
        return None
    target = os.path.realpath(os.path.expanduser(path))
    ext = os.path.splitext(target)[1].lower()
    if ext not in LOGO_TYPES:
        sys.exit(f"logo must be one of {sorted(LOGO_TYPES)}: {path}")
    if not os.path.isfile(target) or os.path.getsize(target) > MAX_LOGO_BYTES:
        sys.exit(f"logo must be an existing file under {MAX_LOGO_BYTES // 1000} KB: {path}")
    mime, looks_right = LOGO_TYPES[ext]
    with open(target, "rb") as f:
        head = f.read(4096)
    if not looks_right(head):
        sys.exit(f"logo content does not match its {ext} extension: {path}")
    with open(target, "rb") as f:
        text = f.read().decode("latin-1")  # metadata and SVG text ride along in the HTML, so scan them too
    # SVG is text, so it gets every check. Binary formats skip the long-random-string check,
    # which compressed image bytes would trip by chance.
    checks = SENSITIVE if ext == ".svg" else SENSITIVE[:-1]
    hits = sorted({kind for kind, rx in checks if rx.search(text)})
    if hits:
        sys.exit(f"logo file contains text that looks like {', '.join(hits)}; export a clean copy: {path}")
    return data_uri(target, mime)


def clean_brand(data):
    brand = data.get("brand") if isinstance(data.get("brand"), dict) else {}
    out = {"name": str(brand.get("name", ""))[:40]}
    accent = str(brand.get("accent", ""))
    if re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        out["accent"] = accent
    data["brand"] = out
    return out


def assets(data, logo=None, logo_dark=None):
    used = {s.get("template") for s in data.get("slides", []) if s.get("type") == "meme"}
    memes_dir = os.path.join(HERE, "memes")
    available = {f[:-4] for f in os.listdir(memes_dir) if f.endswith(".jpg")}
    missing = sorted(str(t) for t in used if t not in available)
    if missing:
        sys.exit(f"unknown meme templates: {missing}. Available: {sorted(available)}")
    out = {"memes": {t: asset_uri(os.path.join(memes_dir, t + ".jpg"), "image/jpeg") for t in used}}
    if logo:
        out["logo"] = logo_uri(logo)
    if logo_dark:
        out["logoDark"] = logo_uri(logo_dark)
    return out


def render(tpl, data, extra_css=""):
    # Escape every "<" so no string can close the inline <script> (the end tag is
    # case-insensitive, so escaping only "</" would miss "</SCRIPT") or open a comment.
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    title = html_lib.escape(str(data.get("title", "Wrapped")))
    out = tpl.replace("/*__DATA__*/null", payload).replace("__TITLE__", title)
    return out.replace("</style>", "</style>" + extra_css, 1) if extra_css else out


# Only what the template draws reaches the HTML, so stray notes, raw tool output, fields meant
# for another slide type or a sixth top-5 item never end up readable in the page source.
TOP_KEYS = ("title", "brand", "slides", "themeOffset")
SCALAR = (str, int, float, bool)


def _scalar(v):
    return v if isinstance(v, SCALAR) else None


def _scalars(cap=None):
    return lambda v: [x for x in v if isinstance(x, SCALAR)][:cap] if isinstance(v, list) else None


def _obj(*keys):
    return lambda v: {k: v[k] for k in keys if isinstance(v.get(k), SCALAR)} if isinstance(v, dict) else None


def _objs(*keys, cap=None):
    one = _obj(*keys)
    return lambda v: [one(x) or {} for x in v[:cap]] if isinstance(v, list) else None


def _top(v):
    if not isinstance(v, dict):
        return None
    out = {k: f(v[k]) for k, f in (("title", _scalar), ("items", _scalars())) if k in v}
    return {k: x for k, x in out.items() if x is not None}


S = _scalar
COMMON = {"type": S, "theme": S, "kicker": S, "duration": S}
TYPE_FIELDS = {
    "cover": {"title": S, "sub": S},
    "stat": {"prefix": S, "value": S, "suffix": S, "label": S, "joke": S},
    "top5": {"title": S, "items": _objs("name", "value", "note", cap=5), "joke": S},
    "suspense": {"setup": S, "reveal": S, "label": S, "joke": S},
    "bars": {"title": S, "values": _scalars(), "labels": _scalars(), "axis": _scalars(), "highlight": S, "joke": S},
    "quote": {"quote": S, "meta": S, "joke": S},
    "feed": {"title": S, "posts": _objs("text", "meta", cap=4), "joke": S},
    "persona": {"monogram": S, "name": S, "tagline": S, "traits": _scalars(), "joke": S},
    "meme": {"title": S, "template": S, "texts": _scalars(), "fontScale": S, "joke": S},
    "versus": {"title": S, "left": _obj("value", "label"), "right": _obj("value", "label"), "joke": S},
    "summary": {"title": S, "stats": _objs("value", "label"), "top": _top, "footer": S},
}
DEFAULT_FIELDS = {"title": S, "joke": S}


def project_slide(s):
    fields = {**COMMON, **TYPE_FIELDS.get(s.get("type"), DEFAULT_FIELDS)}
    out = {}
    for k, f in fields.items():
        v = f(s[k]) if k in s else None
        if v is not None:
            out[k] = v
    return out


def project(data):
    out = {k: data[k] for k in TOP_KEYS if k in data}
    slides = out.get("slides")
    if isinstance(slides, list):
        out["slides"] = [project_slide(s) for s in slides if isinstance(s, dict)]
    return out


def load_checked(src):
    with open(src, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        sys.exit("slides.json must be a JSON object")
    data.pop("_assets", None)  # assets come from build.py only, never from the input file
    slides = data.get("slides", [])
    if not isinstance(slides, list) or not all(isinstance(x, dict) for x in slides):
        sys.exit("slides must be a list of objects, one per slide")
    bad = [i + 1 for i, x in enumerate(slides) if x.get("type") == "meme" and not isinstance(x.get("template"), str)]
    if bad:
        sys.exit(f"meme slides need a template name (string): slide(s) {bad}")
    clean_brand(data)
    hits = scan_for_secrets(data)
    if hits:
        lines = "\n".join(f"  {p}: looks like {k}" for p, k in hits)
        sys.exit(f"refusing to build: {len(hits)} field(s) look sensitive or invalid. Rewrite or remove them:\n{lines}")
    return project(data)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("slides_json")
    p.add_argument("out_html")
    p.add_argument("--logo", help="optional logo for light slides (.svg/.png/.jpg/.webp, under 300 KB)")
    p.add_argument("--logo-dark", help="optional logo for dark slides; without it the light logo sits on a small chip")
    a = p.parse_args()
    data = load_checked(a.slides_json)
    data["_assets"] = assets(data, a.logo, a.logo_dark)
    with open(os.path.join(HERE, "template.html"), encoding="utf-8") as f:
        tpl = f.read()
    out_dir = os.path.dirname(os.path.abspath(a.out_html))
    os.makedirs(out_dir, exist_ok=True)
    with open(a.out_html, "w", encoding="utf-8") as f:
        f.write(render(tpl, data))
    memes = sorted(data["_assets"]["memes"])
    print(f"wrote {a.out_html} ({len(data.get('slides', []))} slides, memes: {memes})")


if __name__ == "__main__":
    main()
