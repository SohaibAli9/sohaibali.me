#!/usr/bin/env python3
"""Verify dist/ after a build: required files, HTML structure, metadata, links, and no en/em dashes.

Usage: python3 scripts/check_dist.py   (exit code 1 on any failure)
"""

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr",
        "circle", "line", "path", "rect", "stop", "polyline", "polygon", "ellipse", "use"}
REQUIRED = ["index.html", "engineering/index.html", "research/index.html", "notes/index.html", "exhibits/index.html",
            "404.html", "_redirects", "CNAME", ".nojekyll", "robots.txt", "sitemap.xml", "favicon.svg", "styles.css",
            "app.js", "img/avatar.jpg", "img/wave.svg", "img/og.png", "fonts/geist.woff2",
            "fonts/jetbrains-mono.woff2", "GITHUB_README.md"]
REQUIRED_META = ["og:title", "og:description", "og:url", "og:image", "og:type", "twitter:card", "twitter:title",
                 "twitter:description", "twitter:image"]


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors, self.ids, self.links, self.meta = [], [], [], [], {}
        self.h1 = 0
        self.imgs_without_alt = 0
        self.ld, self._in_ld, self.title = [], False, ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "h1":
            self.h1 += 1
        if tag == "img" and "alt" not in a:
            self.imgs_without_alt += 1
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "link" and a.get("href"):
            self.links.append(a["href"])
        if tag == "script" and a.get("src"):
            self.links.append(a["src"])
        if tag == "img" and a.get("src"):
            self.links.append(a["src"])
        if tag == "meta":
            key = a.get("property") or a.get("name")
            if key:
                self.meta[key] = a.get("content", "")
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True
        if tag == "title":
            self._in_title = True
        if tag not in VOID:
            self.stack.append((tag, self.getpos()))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append("stray </%s> at %s" % (tag, self.getpos()))
            return
        open_tag, pos = self.stack.pop()
        if open_tag != tag:
            self.errors.append("<%s> opened at %s closed by </%s> at %s" % (open_tag, pos, tag, self.getpos()))
        if tag == "script":
            self._in_ld = False
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_ld:
            self.ld.append(data)
        if self._in_title:
            self.title += data


def resolve(href, redirects):
    path = href.split("#")[0].split("?")[0]
    if not path or path.startswith(("http://", "https://", "mailto:", "data:")):
        return True
    if path.rstrip("/") in redirects:
        return True
    target = os.path.join(DIST, path.lstrip("/"))
    return os.path.isfile(target) or os.path.isfile(os.path.join(target, "index.html"))


def main():
    failures = []
    for rel in REQUIRED:
        if not os.path.isfile(os.path.join(DIST, rel)):
            failures.append("missing dist/%s" % rel)

    redirects = set()
    with open(os.path.join(DIST, "_redirects"), encoding="utf-8") as fh:
        for line in fh:
            if line.strip() and not line.startswith("#"):
                parts = line.split()
                if len(parts) != 3 or parts[2] != "302" or not parts[1].startswith("https://"):
                    failures.append("_redirects: bad line %r" % line.strip())
                redirects.add(parts[0].rstrip("/"))

    html_files, checked = [], 0
    for base, _dirs, files in os.walk(DIST):
        for name in files:
            path = os.path.join(base, name)
            rel = os.path.relpath(path, DIST)
            if name.endswith((".html", ".css", ".js", ".md", ".svg", ".xml", ".txt")) or name == "_redirects":
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                checked += 1
                for ch, label in (("\u2013", "en dash"), ("\u2014", "em dash")):
                    if ch in text:
                        failures.append("%s contains an %s" % (rel, label))
            if name.endswith(".html"):
                html_files.append((rel, text))

    for rel, text in html_files:
        if not text.startswith("<!doctype html>"):
            failures.append("%s: missing doctype" % rel)
        page = Page()
        page.feed(text)
        page.close()
        failures += ["%s: %s" % (rel, e) for e in page.errors]
        if page.stack:
            failures.append("%s: unclosed %s" % (rel, [t for t, _ in page.stack]))
        if page.h1 != 1:
            failures.append("%s: expected one <h1>, found %d" % (rel, page.h1))
        dupes = {i for i in page.ids if page.ids.count(i) > 1}
        if dupes:
            failures.append("%s: duplicate ids %s" % (rel, sorted(dupes)))
        if page.imgs_without_alt:
            failures.append("%s: %d <img> without alt" % (rel, page.imgs_without_alt))
        if not page.title.strip():
            failures.append("%s: empty <title>" % rel)
        for key in REQUIRED_META + ["description"]:
            if not page.meta.get(key):
                failures.append("%s: missing meta %s" % (rel, key))
        try:
            graph = json.loads("".join(page.ld).replace("<\\/", "</"))["@graph"]
            types = {g["@type"] for g in graph}
            if not {"Person", "WebSite"} <= types:
                failures.append("%s: JSON-LD lacks Person/WebSite (%s)" % (rel, types))
        except (ValueError, KeyError) as exc:
            failures.append("%s: JSON-LD invalid (%s)" % (rel, exc))
        for href in page.links:
            if not resolve(href, redirects):
                failures.append("%s: broken internal link %s" % (rel, href))

    ET.parse(os.path.join(DIST, "sitemap.xml"))
    ET.parse(os.path.join(DIST, "favicon.svg"))
    ET.parse(os.path.join(DIST, "img", "wave.svg"))
    readme = open(os.path.join(DIST, "GITHUB_README.md"), encoding="utf-8").read()
    for needle in ("### About me", "sohaibali.me"):
        if needle not in readme:
            failures.append("GITHUB_README.md: missing %r" % needle)
    if re.search(r"\]\((?!https://|mailto:)", readme):
        failures.append("GITHUB_README.md: relative link found")

    if failures:
        print("FAIL (%d)" % len(failures))
        for f in failures:
            print("  " + f)
        sys.exit(1)
    print("OK: %d HTML pages structurally valid, %d text files dash-free, metadata, JSON-LD and links resolved"
          % (len(html_files), checked))


if __name__ == "__main__":
    main()
