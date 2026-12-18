#!/usr/bin/env python3
"""Prepare archival plates in public/img/plates/ from data/profile.yaml.

Reads the `plates:` list in data/profile.yaml and generates clean .webp plates:
  - kind: paper -> renders page 1 of `source_pdf` at 200 DPI via pdftoppm,
    auto-trims excessive white margins so the title starts crisply at the top,
    and warms pure white to archival leaf tone (252, 250, 245).
  - kind: app -> captures live `source_url` (or item url) at 1280x800 in headless
    Playwright Chromium and saves as crisp WebP (no dark box frame).

Usage:
  python3 scripts/prepare_plates.py                      # regenerate all plates
  python3 scripts/prepare_plates.py a59-qaoa-finite-size # regenerate one plate
  python3 scripts/prepare_plates.py --papers-only        # only PDF paper plates

Needs Pillow + poppler's pdftoppm (and Playwright for live app captures).
build.py does NOT depend on this script; committed WebP plates are static assets.
"""

import argparse
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import yamlite  # noqa: E402

try:
    import yaml

    load_yaml = yaml.safe_load
except ImportError:
    load_yaml = yamlite.load

OUT = os.path.join(ROOT, "public", "img", "plates")
DPI = 200
LEAF = (252, 250, 245)  # warm archival leaf replacing pure white


def load_profile():
    with open(os.path.join(ROOT, "data", "profile.yaml"), encoding="utf-8") as fh:
        return load_yaml(fh.read())


def save_webp(im, slug):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, slug + ".webp")
    im.save(path, "WEBP", quality=90, method=6)
    print("wrote %s (%dx%d, %d KB)" % (os.path.relpath(path, ROOT), im.width, im.height, os.path.getsize(path) // 1024))


def render_paper(slug, pdf_path):
    if not pdf_path or not os.path.exists(pdf_path):
        raise SystemExit("paper plate %s: PDF not found at %s" % (slug, pdf_path))
    with tempfile.TemporaryDirectory() as tmp:
        stem = os.path.join(tmp, slug)
        subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-r", str(DPI), "-png", "-singlefile", pdf_path, stem],
                       check=True)
        page = Image.open(stem + ".png").convert("RGB")
        # Auto-detect ink bounding box against pure white so top margins never leave dead space
        bg = Image.new("RGB", page.size, (255, 255, 255))
        diff = ImageChops.difference(page, bg).convert("L")
        mask = diff.point(lambda p: 255 if p > 12 else 0)
        bbox = mask.getbbox()
        if bbox:
            x0, y0, x1, y1 = bbox
            pad_x = int(0.45 * DPI)   # ~0.45 in clean print side margin
            pad_top = int(0.32 * DPI) # ~0.32 in crisp header margin so title sits high above fold
            pad_bot = int(0.55 * DPI)
            box = (
                max(0, x0 - pad_x),
                max(0, y0 - pad_top),
                min(page.width, x1 + pad_x),
                min(page.height, y1 + pad_bot),
            )
            page = page.crop(box)
        # Keep portrait monograph proportion (max width 1380px)
        if page.width > 1380:
            h = round(page.height * (1380 / page.width))
            page = page.resize((1380, h), Image.Resampling.LANCZOS)
        warmed = ImageChops.multiply(page, Image.new("RGB", page.size, LEAF))
        save_webp(warmed, slug)


def render_app(slug, url):
    if not url:
        raise SystemExit("app plate %s: missing source_url" % slug)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit(
            "app plate %s needs playwright; run with: uv run --no-project --with playwright --with pillow python3 scripts/prepare_plates.py %s"
            % (slug, slug)
        )
    with tempfile.TemporaryDirectory() as tmp:
        raw = os.path.join(tmp, slug + ".png")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox", "--disable-gpu"])
            page = browser.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5)
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(1800)
            page.screenshot(path=raw, full_page=False)
            browser.close()
        im = Image.open(raw).convert("RGB")
        # Resize cleanly to 1200x750 (16:10 crisp retina plate)
        im = im.resize((1200, 750), Image.Resampling.LANCZOS)
        save_webp(im, slug)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slugs", nargs="*", help="specific plate slugs to regenerate (default: all)")
    parser.add_argument("--papers-only", action="store_true", help="only regenerate kind=paper plates")
    parser.add_argument("--apps-only", action="store_true", help="only regenerate kind=app plates")
    args = parser.parse_args()

    profile = load_profile()
    items = {x["slug"]: x for x in profile.get("engineering", []) + profile.get("research", [])}
    plates = profile.get("plates", [])
    wanted = set(args.slugs)

    ran = 0
    for pl in plates:
        slug = pl["slug"]
        kind = pl.get("kind", "app")
        if wanted and slug not in wanted:
            continue
        if args.papers_only and kind != "paper":
            continue
        if args.apps_only and kind != "app":
            continue
        if kind == "paper":
            render_paper(slug, pl.get("source_pdf"))
            ran += 1
        elif kind == "app":
            url = pl.get("source_url") or (items.get(slug) or {}).get("url")
            render_app(slug, url)
            ran += 1
    if ran == 0:
        print("No matching plates regenerated.")


if __name__ == "__main__":
    main()
