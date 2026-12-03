#!/usr/bin/env python3
"""Inject a slides JSON plus logos and used meme templates into the Wrapped template.
Usage: build.py slides.json out.html"""
import base64, html as html_lib, json, os, sys

src, out = sys.argv[1], sys.argv[2]
here = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets"))
data = json.load(open(src))

def uri(path, mime):
    target = os.path.realpath(path)
    if os.path.commonpath([here, target]) != here:
        raise ValueError(f"Asset path escapes assets directory: {path}")
    with open(target, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()

used = {s["template"] for s in data.get("slides", []) if s.get("type") == "meme"}
memes_dir = os.path.join(here, "memes")
available = {f[:-4] for f in os.listdir(memes_dir) if f.endswith(".jpg")}
missing = sorted(t for t in used if t not in available)
if missing:
    sys.exit(f"unknown meme templates: {missing}. Available: {sorted(available)}")
data["_assets"] = {
    "logo": uri(os.path.join(here, "logo.svg"), "image/svg+xml"),
    "logoWhite": uri(os.path.join(here, "logo-white.svg"), "image/svg+xml"),
    "memes": {t: uri(os.path.join(memes_dir, t + ".jpg"), "image/jpeg") for t in used},
}
with open(os.path.join(here, "template.html"), encoding="utf-8") as f:
    tpl = f.read()
payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
safe_title = html_lib.escape(str(data.get("title", "Agent Wrapped")))
rendered = tpl.replace("/*__DATA__*/null", payload).replace("__TITLE__", safe_title)
out_dir = os.path.dirname(os.path.abspath(out))
if out_dir:
    os.makedirs(out_dir, exist_ok=True)
with open(out, "w", encoding="utf-8") as f:
    f.write(rendered)
print(f"wrote {out} ({len(data.get('slides', []))} slides, memes: {sorted(used)})")
