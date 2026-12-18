#!/usr/bin/env python3
"""Render public/img/og.png (1200x630 social card) with headless Chromium.

Optional and run by hand when the name, tagline or wave changes; build.py only copies the PNG.
Usage: python3 scripts/make_og.py [--chromium /usr/bin/chromium]
"""

import argparse
import html
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build  # noqa: E402
import visuals  # noqa: E402


def card_html(profile):
    person = profile["person"]
    tagline = html.escape(person["tagline"])
    return """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="%s">
<style>
html,body{margin:0;width:1200px;height:630px;background:#121316;overflow:hidden}
body{font-family:"Instrument Sans",sans-serif;color:#b8bac0;position:relative}
.name{position:absolute;left:80px;top:92px;margin:0;font:760 148px/0.9 "Bricolage Grotesque",sans-serif;
 font-variation-settings:"opsz" 96,"wdth" 90;letter-spacing:-0.04em;color:#f1efe9}
.tag{position:absolute;left:84px;top:270px;margin:0;font-size:34px;letter-spacing:-0.005em}
.wave{position:absolute;left:0;right:0;top:350px;height:200px}
.wave img{width:100%%;height:100%%}
.dom{position:absolute;left:84px;bottom:46px;font:500 24px "JetBrains Mono",monospace;color:#80838b}
</style></head><body>
<h1 class="name">%s</h1><p class="tag">%s</p>
<div class="wave"><img src="wave.svg" alt=""></div>
<p class="dom">%s</p>
</body></html>""" % (html.escape(build.FONTS), html.escape(person["name"]), tagline, html.escape(person["domain"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", default=shutil.which("chromium") or shutil.which("google-chrome") or "chromium")
    args = parser.parse_args()
    profile = build.load_profile()
    out = os.path.join(ROOT, "public", "img", "og.png")
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "card.html"), "w", encoding="utf-8") as fh:
            fh.write(card_html(profile))
        with open(os.path.join(tmp, "wave.svg"), "w", encoding="utf-8") as fh:
            fh.write(visuals.wave_svg(lines=44, samples=200))
        subprocess.run([args.chromium, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--allow-file-access-from-files", "--virtual-time-budget=5000", "--window-size=1200,630",
                        "--screenshot=%s" % out, "file://%s/card.html" % tmp],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    print("wrote", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
