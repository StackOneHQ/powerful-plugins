#!/usr/bin/env python3
"""Export selected slides from a slides.json deck as crisp 2x PNG share cards via headless Chrome.

Usage:
  python3 export_cards.py slides.json out_dir --slides 4:01-tokens,7:02-pi-models
"""
import argparse, base64, json, os, shutil, subprocess, sys, tempfile

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
]

def find_chrome():
    for c in CHROME_CANDIDATES:
        if c and os.path.exists(c):
            return c
    sys.exit("Chrome/Chromium not found. Install Chrome or pass --chrome /path/to/chrome.")

def uri(path, mime, base_dir):
    base_real = os.path.realpath(base_dir)
    target_real = os.path.realpath(path)
    if os.path.commonpath([base_real, target_real]) != base_real:
        raise ValueError(f"Asset path escapes assets directory: {path}")
    with open(target_real, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()

def build_single_slide_html(slide, assets, tpl):
    single = {"title": "Wrapped Card", "slides": [slide], "_assets": assets}
    payload = json.dumps(single, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("/*__DATA__*/null", payload).replace("__TITLE__", "Wrapped Card")
    # Static share-card overrides: full-bleed phone canvas, no nav/pause/progress chrome,
    # suspense slides immediately revealed, animations settled at final keyframe.
    override_css = """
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
    return html.replace("</style>", "</style>" + override_css, 1)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("slides_json")
    p.add_argument("out_dir")
    p.add_argument("--slides", required=True, help="Comma-separated 1-based index:filename pairs, e.g. 4:01-tokens,7:02-pi-models")
    p.add_argument("--chrome", default="")
    p.add_argument("--assets-dir", default="")
    a = p.parse_args()

    chrome = a.chrome or find_chrome()
    here = a.assets_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
    data = json.load(open(a.slides_json))
    slides = data.get("slides", [])
    tpl = open(os.path.join(here, "template.html")).read()

    used_memes = {s["template"] for s in slides if s.get("type") == "meme"}
    memes_dir = os.path.join(here, "memes")
    available_memes = {f[:-4] for f in os.listdir(memes_dir) if f.endswith(".jpg")}
    assets = {
        "logo": uri(os.path.join(here, "logo.svg"), "image/svg+xml", here),
        "logoWhite": uri(os.path.join(here, "logo-white.svg"), "image/svg+xml", here),
        "memes": {
            t: uri(os.path.join(memes_dir, t + ".jpg"), "image/jpeg", here)
            for t in used_memes
            if t in available_memes
        },
    }

    os.makedirs(a.out_dir, exist_ok=True)
    specs = [x.strip() for x in a.slides.split(",") if x.strip()]
    with tempfile.TemporaryDirectory() as tmp:
        for spec in specs:
            idx_s, name = spec.split(":", 1)
            idx = int(idx_s) - 1
            if idx < 0 or idx >= len(slides):
                sys.exit(f"Slide index {idx_s} out of range (1..{len(slides)})")
            html_path = os.path.join(tmp, f"{name}.html")
            png_path = os.path.join(a.out_dir, f"{name}.png")
            open(html_path, "w").write(build_single_slide_html(slides[idx], assets, tpl))
            cmd = [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                "--window-size=460,860",
                "--virtual-time-budget=4000",
                f"--screenshot={png_path}",
                f"file://{html_path}",
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"wrote {png_path}")

if __name__ == "__main__":
    main()
