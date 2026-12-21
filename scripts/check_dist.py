#!/usr/bin/env python3
"""Audit dist/: no en/em dashes in any text file, and every internal href/src resolves (fragments too)."""

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urldefrag, urlparse

DIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        for key in ("href", "src"):
            if a.get(key):
                self.refs.append(a[key])


def target(path):
    full = os.path.join(DIST, path.lstrip("/"))
    if path.endswith("/"):
        full = os.path.join(full, "index.html")
    return full if os.path.isfile(full) else None


def main():
    pages, problems, dash_hits, checked = {}, [], [], 0
    for base, _d, files in os.walk(DIST):
        for name in files:
            path = os.path.join(base, name)
            try:
                text = open(path, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            for no, line in enumerate(text.splitlines(), 1):
                if "\u2013" in line or "\u2014" in line:
                    dash_hits.append("%s:%d" % (os.path.relpath(path, DIST), no))
            if name.endswith(".html"):
                parser = Page()
                parser.feed(text)
                pages["/" + os.path.relpath(path, DIST)] = parser
    for page, parser in pages.items():
        for ref in parser.refs:
            url, frag = urldefrag(ref)
            parsed = urlparse(url)
            if parsed.scheme or parsed.netloc or ref.startswith(("mailto:", "data:")):
                continue
            checked += 1
            path = parsed.path or page
            if not path.startswith("/"):
                path = os.path.join(os.path.dirname(page), path)
            file = target(path)
            if not file:
                problems.append("%s -> %s (missing)" % (page, ref))
                continue
            if frag and file.endswith(".html"):
                key = "/" + os.path.relpath(file, DIST)
                if frag not in pages[key].ids:
                    problems.append("%s -> %s (no #%s)" % (page, ref, frag))
    # Quick-jump palette targets live in embedded JSON; check the internal ones the same way.
    home = open(os.path.join(DIST, "index.html"), encoding="utf-8").read()
    data = re.search(r'<script type="application/json" id="palette-data">(.*?)</script>', home, re.S)
    for item in json.loads(data.group(1)) if data else []:
        url, frag = urldefrag(item["h"])
        if urlparse(url).scheme:
            continue
        checked += 1
        file = target(url)
        if not file or (frag and frag not in pages["/" + os.path.relpath(file, DIST)].ids):
            problems.append("palette -> %s" % item["h"])
    for xml_rel in ("sitemap.xml", "feed.xml", "favicon.svg"):
        xml_path = os.path.join(DIST, xml_rel)
        if not os.path.isfile(xml_path):
            problems.append("missing %s" % xml_rel)
        else:
            try:
                ET.parse(xml_path)
            except ET.ParseError as exc:
                problems.append("%s invalid XML: %s" % (xml_rel, exc))
    llms_path = os.path.join(DIST, "llms.txt")
    if not os.path.isfile(llms_path) or not open(llms_path, encoding="utf-8").read().strip():
        problems.append("missing or empty llms.txt")
    print("pages: %d, internal refs checked: %d, dash hits: %d, broken: %d"
          % (len(pages), checked, len(dash_hits), len(problems)))
    for line in dash_hits + problems:
        print("  " + line)
    return 1 if dash_hits or problems else 0


if __name__ == "__main__":
    sys.exit(main())
