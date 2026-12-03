#!/usr/bin/env python3
"""Export selected slides from a Wrapped slides.json as 2x PNG share cards via local headless Chrome.

Usage:
  python3 export_cards.py slides.json out_dir --slides 3:01-meetings,9:02-summary [--logo logo.svg] [--logo-dark logo-white.svg]

Runs the same sensitive-content check as build.py. Local files only, no network.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    shutil.which("google-chrome") or "",
    shutil.which("google-chrome-stable") or "",
    shutil.which("chromium") or "",
    shutil.which("chromium-browser") or "",
]

# Static share-card overrides: full-bleed canvas, no nav or progress chrome, suspense revealed, animations settled.
CARD_CSS = """
<style>
  *, *::before, *::after { animation: none !important; transition: none !important; }
  html, body { margin: 0; padding: 0; width: 460px; height: 860px; overflow: hidden; background: transparent; }
  .stage { padding: 0 !important; width: 460px; height: 860px; }
  .phone { width: 460px !important; height: 860px !important; border-radius: 0 !important; box-shadow: none !important; }
  .bars, .nav, #pause { display: none !important; }
  .topbar { top: 24px !important; left: 26px !important; right: 26px !important; }
  .topbar img { height: 20px !important; }
  .slide { padding: 68px 28px 44px !important; }
  .t-suspense .drum, .t-suspense .tapme { display: none !important; }
  .t-suspense .reveal { visibility: visible !important; }
</style>
"""


def find_chrome():
    for c in CHROME_CANDIDATES:
        if c and os.path.exists(c):
            return c
    sys.exit("Chrome/Chromium not found. Install Chrome or pass --chrome /path/to/chrome.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("slides_json")
    p.add_argument("out_dir")
    p.add_argument("--slides", required=True, help="comma-separated 1-based index:filename pairs, e.g. 3:01-meetings")
    p.add_argument("--chrome", default="")
    p.add_argument("--logo")
    p.add_argument("--logo-dark")
    a = p.parse_args()

    chrome = a.chrome or find_chrome()
    data = build.load_checked(a.slides_json)
    slides = data.get("slides", [])
    base_offset = data.get("themeOffset") if isinstance(data.get("themeOffset"), int) and data.get("themeOffset") > 0 else 0
    with open(os.path.join(build.HERE, "template.html"), encoding="utf-8") as f:
        tpl = f.read()
    os.makedirs(a.out_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for spec in (x.strip() for x in a.slides.split(",") if x.strip()):
            idx_s, name = spec.split(":", 1)
            name = os.path.basename(name)
            idx = int(idx_s) - 1
            if idx < 0 or idx >= len(slides):
                sys.exit(f"slide index {idx_s} out of range (1..{len(slides)})")
            # themeOffset keeps the colour the slide has in the full deck when it has no explicit theme
            single = {"title": "Wrapped card", "brand": data["brand"], "themeOffset": idx + base_offset, "slides": [slides[idx]]}
            single["_assets"] = build.assets(single, a.logo, a.logo_dark)
            html_path = os.path.join(tmp, f"{name}.html")
            png_path = os.path.join(a.out_dir, f"{name}.png")
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(build.render(tpl, single, CARD_CSS))
            cmd = [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                   "--window-size=460,860", "--virtual-time-budget=4000", f"--screenshot={png_path}", f"file://{html_path}"]
            if hasattr(os, "geteuid") and os.geteuid() == 0:
                cmd.insert(1, "--no-sandbox")  # Chrome refuses to start as root otherwise (containers)
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"wrote {png_path}")


if __name__ == "__main__":
    main()
