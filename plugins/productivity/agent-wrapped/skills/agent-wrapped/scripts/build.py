#!/usr/bin/env python3
"""Inject a slides JSON plus logos and used meme templates into the Wrapped template.
Usage: build.py slides.json out.html"""
import base64, json, os, sys

src, out = sys.argv[1], sys.argv[2]
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
data = json.load(open(src))

def uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()

used = {s["template"] for s in data.get("slides", []) if s.get("type") == "meme"}
missing = [t for t in used if not os.path.exists(os.path.join(here, "memes", t + ".jpg"))]
if missing:
    sys.exit(f"unknown meme templates: {missing}. Available: {sorted(f[:-4] for f in os.listdir(os.path.join(here, 'memes')))}")
data["_assets"] = {
    "logo": uri(os.path.join(here, "logo.svg"), "image/svg+xml"),
    "logoWhite": uri(os.path.join(here, "logo-white.svg"), "image/svg+xml"),
    "memes": {t: uri(os.path.join(here, "memes", t + ".jpg"), "image/jpeg") for t in used},
}
tpl = open(os.path.join(here, "template.html")).read()
payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
html = tpl.replace("/*__DATA__*/null", payload).replace("__TITLE__", data.get("title", "StackOne Wrapped"))
open(out, "w").write(html)
print(f"wrote {out} ({len(data.get('slides', []))} slides, memes: {sorted(used)})")
