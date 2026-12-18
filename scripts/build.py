#!/usr/bin/env python3
"""Build sohaibali.me into dist/ and the GitHub profile README into dist/GITHUB_README.md.

Single source of truth: data/profile.yaml and content/notes/*.md.
Runs on plain Python 3 (PyYAML is used when installed, scripts/yamlite.py otherwise).
"""

import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import mdlite  # noqa: E402
import visuals  # noqa: E402
import yamlite  # noqa: E402

try:
    if os.environ.get("SITE_NO_PYYAML"):
        raise ImportError
    import yaml

    def load_yaml(text):
        return yaml.safe_load(text)

    YAML_ENGINE = "PyYAML"
except ImportError:
    load_yaml = yamlite.load
    YAML_ENGINE = "yamlite"

DIST = os.path.join(ROOT, "dist")
PUBLIC = os.path.join(ROOT, "public")
FORBIDDEN_DASHES = ("\u2013", "\u2014")
FONTS = ("https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wdth,wght@12..96,75..100,400..800"
         "&family=Instrument+Sans:ital,wght@0,400..600;1,400&family=JetBrains+Mono:wght@400;500&display=swap")


# ---- Data -------------------------------------------------------------------------------------

def tidy(value):
    """Normalize YAML output: strip block-scalar newlines, turn dates into ISO strings."""
    if isinstance(value, dict):
        return {k: tidy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [tidy(v) for v in value]
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()[:10]
    return value


def load_profile():
    with open(os.path.join(ROOT, "data", "profile.yaml"), encoding="utf-8") as fh:
        return tidy(load_yaml(fh.read()))


def load_notes():
    folder = os.path.join(ROOT, "content", "notes")
    notes = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            text = fh.read()
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
        if not match:
            raise SystemExit("note %s is missing YAML frontmatter" % name)
        meta = tidy(load_yaml(match.group(1))) or {}
        meta.setdefault("slug", name[:-3])
        meta.setdefault("tags", [])
        meta["date"] = str(meta.get("date", ""))
        meta["html"] = mdlite.render(match.group(2))
        meta["words"] = len(re.findall(r"\w+", match.group(2)))
        notes.append(meta)
    notes.sort(key=lambda n: n["date"], reverse=True)
    return notes


# ---- Helpers ----------------------------------------------------------------------------------

def esc(value):
    return html.escape(str(value), quote=True)


def human_date(iso):
    d = dt.date.fromisoformat(iso)
    return "%d %s" % (d.day, d.strftime("%b %Y"))


def short_host(url):
    parsed = urlparse(url)
    host = parsed.netloc.replace("www.", "")
    if host == "github.com":
        parts = [p for p in parsed.path.split("/") if p]
        return "github / %s" % parts[-1] if parts else host
    return host + (parsed.path.rstrip("/") if parsed.path not in ("", "/") else "")


def is_external(url):
    return url.startswith(("http://", "https://", "mailto:"))


def all_projects(profile):
    return {p["slug"]: p for p in profile.get("engineering", []) + profile.get("research", [])}


def icon(name):
    paths = {
        "arrow": '<path d="M4 12h15M13 6l6 6-6 6"/>',
        "prev": '<path d="M20 12H5M11 6l-6 6 6 6"/>',
        "next": '<path d="M4 12h15M13 6l6 6-6 6"/>',
        "pause": '<path d="M9 6v12M15 6v12"/>',
        "play": '<path d="M8 5.5v13l11-6.5z"/>',
        "out": '<path d="M8 16L16 8M9 8h7v7"/>',
    }
    return ('<svg class="i i-%s" viewBox="0 0 24 24" aria-hidden="true" focusable="false">%s</svg>'
            % (name, paths[name]))


class Site:
    def __init__(self, profile, notes):
        self.p = profile
        self.person = profile["person"]
        self.notes = notes
        self.projects = all_projects(profile)
        self.today = dt.date.today()
        self.pages = []  # (path, lastmod)
        self.asset_version = ""
        self.has_og = os.path.exists(os.path.join(PUBLIC, "img", "og.png"))

    # -- shared chrome --------------------------------------------------------------------------

    def url(self, path):
        return self.person["url"].rstrip("/") + path

    def json_ld(self, extra=None):
        person, links = self.person, self.person["links"]
        graph = [
            {
                "@type": "Person",
                "@id": self.url("/#person"),
                "name": person["name"],
                "url": person["url"],
                "image": self.url(person["avatar"]),
                "jobTitle": "AI Systems Engineer and Independent Researcher",
                "description": person["bio"],
                "email": "mailto:%s" % links["email"],
                "address": {"@type": "PostalAddress", "addressLocality": person["city"],
                            "addressCountry": "PK"},
                "worksFor": {"@type": "Organization", "name": "Olympus Labs", "url": links["company"]},
                "sameAs": [links[k] for k in ("github", "linkedin", "orcid", "company") if links.get(k)],
                "knowsAbout": ["Applied AI systems", "Model Context Protocol", "Document intelligence",
                               "Lean 4", "Formal verification", "QAOA", "Quantum error correction",
                               "qLDPC codes"],
            },
            {
                "@type": "WebSite",
                "@id": self.url("/#website"),
                "name": person["name"],
                "url": person["url"],
                "inLanguage": "en",
                "author": {"@id": self.url("/#person")},
                "publisher": {"@id": self.url("/#person")},
            },
        ]
        if extra:
            graph.append(extra)
        data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)
        return data.replace("</", "<\\/")

    def head(self, title, description, path, og_type="website", extra_ld=None, extra_meta=""):
        canonical = self.url(path)
        if self.has_og:
            image, image_alt, card = self.url("/img/og.png"), "Sohaib Ali, AI systems and research", "summary_large_image"
            image_meta = ('<meta property="og:image:width" content="1200">\n'
                          '<meta property="og:image:height" content="630">\n')
        else:
            image, image_alt, card = self.url(self.person["avatar"]), "Portrait of Sohaib Ali", "summary"
            image_meta = ""
        v = self.asset_version
        return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="author" content="{name}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#121316">
<meta name="color-scheme" content="dark">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{avatar}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{name}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{image}">
{image_meta}<meta property="og:image:alt" content="{image_alt}">
<meta name="twitter:card" content="{card}">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{image}">
<meta name="twitter:image:alt" content="{image_alt}">
{extra_meta}<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{fonts}">
<link rel="stylesheet" href="/styles.css?v={v}">
<script type="application/ld+json">
{ld}
</script>
<script src="/app.js?v={v}" defer></script>
</head>
""".format(title=esc(title), desc=esc(description), name=esc(self.person["name"]), canonical=esc(canonical),
           avatar=esc(self.person["avatar"]), og_type=og_type, image=esc(image), image_meta=image_meta,
           image_alt=esc(image_alt), card=card, extra_meta=extra_meta, fonts=esc(FONTS), v=v,
           ld=self.json_ld(extra_ld))

    def topbar(self, active):
        person, links = self.person, self.person["links"]
        nav = [("Engineering", "/engineering/", "engineering"), ("Research", "/research/", "research"),
               ("Notes", "/notes/", "notes"), ("GitHub", links["github"], None)]
        items = []
        for label, href, key in nav:
            current = ' aria-current="page"' if key and key == active else ""
            items.append('<a href="%s"%s>%s</a>' % (esc(href), current, label))
        return """<a class="skip" href="#main">Skip to content</a>
<header class="topbar wrap">
  <a class="me" href="/" aria-label="{name}, home"><img src="{avatar}" alt="" width="36" height="36"></a>
  <p class="clock" data-clock data-tz="{tz}">
    <svg class="clock-face" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9.25"/><line data-hand="h" x1="12" y1="12" x2="12" y2="7.6"/><line data-hand="m" x1="12" y1="12" x2="12" y2="5.2"/></svg>
    <span class="clock-city">{city}</span> <time data-clock-time>UTC+5</time>
  </p>
  <nav class="nav" aria-label="Primary">{nav}</nav>
</header>
""".format(name=esc(person["name"]), avatar=esc(person["avatar"]), tz=esc(person["timezone"]),
           city=esc(person["city"]), nav="".join(items))

    def footer(self):
        links = self.person["links"]
        shorts = " ".join('<a href="/%s">/%s</a>' % (esc(k), esc(k)) for k in self.p.get("shortlinks", {}))
        contact = [("Email", "mailto:" + links["email"]), ("GitHub", links["github"]),
                   ("LinkedIn", links["linkedin"]), ("ORCID", links["orcid"]), ("Olympus Labs", links["company"])]
        contact_html = "".join('<li><a href="%s">%s</a></li>' % (esc(h), l) for l, h in contact)
        return """<footer class="foot wrap">
  <div class="foot-row">
    <p class="foot-name">&#169; {year} {name}, {city}</p>
    <ul class="foot-contact" aria-label="Contact">{contact}</ul>
  </div>
  <p class="foot-short"><span>Short links on {domain}:</span> {shorts}</p>
</footer>
</body>
</html>
""".format(year=self.today.year, name=esc(self.person["name"]), city=esc(self.person["city"]),
           contact=contact_html, domain=esc(self.person["domain"]), shorts=shorts)

    def page(self, path, active, title, description, main, body_class="", og_type="website",
             extra_ld=None, extra_meta="", lastmod=None):
        doc = (self.head(title, description, path, og_type, extra_ld, extra_meta)
               + '<body class="%s">\n' % body_class + self.topbar(active)
               + '<main id="main" class="wrap">\n' + main + "\n</main>\n" + self.footer())
        rel = path.strip("/")
        target = os.path.join(DIST, rel, "index.html") if not rel.endswith(".html") else os.path.join(DIST, rel)
        write(target, doc)
        if path != "/404.html":
            self.pages.append((path, lastmod or self.today.isoformat()))

    # -- components -----------------------------------------------------------------------------

    def exhibit_card(self, slug, heading="h3"):
        item = self.projects[slug]
        return """<li class="ex">
  <a class="ex-link" href="{url}">
    <div class="ex-media" style="--accent:{accent}">{svg}</div>
    <div class="ex-cap">
      <{h} class="ex-title">{title}</{h}>
      <p class="ex-blurb">{blurb}</p>
      <span class="ex-host">{host}{out}</span>
    </div>
  </a>
</li>""".format(url=esc(item["url"]), accent=esc(item.get("accent", "#9aa")), h=heading,
                svg=visuals.exhibit_svg(slug, item.get("accent", "#9aa")), title=esc(item["title"]),
                blurb=esc(item.get("blurb") or item.get("metrics", "")), host=esc(short_host(item["url"])),
                out=icon("out"))

    def entry(self, item, meta_html, links):
        visual = ""
        if visuals.has_visual(item["slug"]):
            visual = ('<a class="entry-visual" href="%s" tabindex="-1" aria-hidden="true" style="--accent:%s">%s</a>'
                      % (esc(item["url"]), esc(item.get("accent", "#9aa")),
                         visuals.exhibit_svg(item["slug"], item.get("accent", "#9aa"))))
        link_html = "".join('<li><a href="%s">%s</a></li>' % (esc(h), l) for l, h in links)
        return """<article class="entry{vis}" id="{slug}" style="--accent:{accent}">
  <div class="entry-text">
    <p class="entry-meta">{meta}</p>
    <h3 class="entry-title"><a href="{url}">{title}</a></h3>
    <p class="entry-summary">{summary}</p>
    <p class="entry-metrics">{metrics}</p>
    <ul class="entry-links">{links}</ul>
  </div>
  {visual}
</article>""".format(vis=" has-visual" if visual else "", slug=esc(item["slug"]),
                     accent=esc(item.get("accent", "#9aa")), meta=meta_html, url=esc(item["url"]),
                     title=esc(item["title"]), summary=esc(item["summary"]), metrics=esc(item.get("metrics", "")),
                     links=link_html, visual=visual)

    def note_rows(self, notes):
        rows = []
        for n in notes:
            rows.append("""<li class="note-row">
  <a href="/notes/{slug}/">
    <time datetime="{date}">{human}</time>
    <span class="note-row-title">{title}</span>
    <span class="note-row-sum">{summary}</span>
  </a>
</li>""".format(slug=esc(n["slug"]), date=esc(n["date"]), human=human_date(n["date"]),
                title=esc(n["title"]), summary=esc(n.get("summary", ""))))
        return '<ol class="note-list" reversed>%s</ol>' % "\n".join(rows)

    # -- pages ----------------------------------------------------------------------------------

    def home(self):
        person, pillars = self.person, self.p["pillars"]
        tagline = '<span class="dot" aria-hidden="true"></span>'.join(
            "<span>%s</span>" % esc(part.strip()) for part in person["tagline"].split("·"))
        sub = esc(person.get("subtagline", "")).replace(
            "Olympus Labs", '<a href="%s">Olympus Labs</a>' % esc(person["links"]["company"]))
        sub = sub.replace(" · ", ", ")
        exhibits = [s for s in self.p.get("exhibits", []) if s in self.projects]
        cards = "\n".join(self.exhibit_card(s) for s in exhibits)
        focus = "".join("<li>%s</li>" % esc(f) for f in self.p.get("focus_areas", []))
        main = """<section class="hero" aria-labelledby="hero-name">
  <h1 class="name" id="hero-name">{name}</h1>
  <p class="tagline">{tagline}</p>
  <p class="subline">{sub}</p>
</section>

<div class="wave" data-wave aria-hidden="true">
  <img class="wave-still" src="/img/wave.svg" alt="" width="1200" height="240" decoding="async">
  <canvas class="wave-live"></canvas>
</div>

<section class="split" aria-label="Areas of work">
  <a class="pillar pillar-eng" href="{eng_href}">
    <h2 class="pillar-title">{eng_title}</h2>
    <p class="pillar-sub">{eng_sub}</p>
    {arrow}
  </a>
  <a class="pillar pillar-res" href="{res_href}">
    <h2 class="pillar-title">{res_title}</h2>
    <p class="pillar-sub">{res_sub}</p>
    {arrow}
  </a>
</section>

<section class="exhibits" data-carousel aria-roledescription="carousel" aria-labelledby="ex-heading">
  <div class="sec-head">
    <h2 id="ex-heading">Exhibits</h2>
    <div class="ex-controls">
      <button type="button" class="ctl" data-prev aria-label="Previous exhibit">{prev}</button>
      <button type="button" class="ctl" data-pause aria-pressed="false" aria-label="Pause exhibits">{pause}{play}</button>
      <button type="button" class="ctl" data-next aria-label="Next exhibit">{next}</button>
      <a class="all" href="/exhibits/">All {count}{out}</a>
    </div>
  </div>
  <ul class="ex-track" data-track tabindex="0" aria-label="Exhibits. Use left and right arrow keys to scroll.">
{cards}
  </ul>
</section>

<section class="about" aria-labelledby="about-heading">
  <h2 id="about-heading" class="about-heading">About</h2>
  <p class="about-lede">{bio}</p>
  <ul class="focus">{focus}</ul>
</section>

<section class="recent" aria-labelledby="notes-heading">
  <div class="sec-head">
    <h2 id="notes-heading">Notes</h2>
    <a class="all" href="/notes/">All notes{out}</a>
  </div>
  {notes}
</section>""".format(
            name=esc(person["name"]), tagline=tagline, sub=sub,
            eng_href=pillars["engineering"]["href"], eng_title=esc(pillars["engineering"]["title"]),
            eng_sub=esc(pillars["engineering"]["subtitle"]), res_href=pillars["research"]["href"],
            res_title=esc(pillars["research"]["title"]), res_sub=esc(pillars["research"]["subtitle"]),
            arrow=icon("arrow"), prev=icon("prev"), pause=icon("pause"), play=icon("play"), next=icon("next"),
            out=icon("out"), count=len(exhibits), cards=cards, bio=esc(person["bio"]), focus=focus,
            notes=self.note_rows(self.notes[:5]))
        description = "%s. %s" % (person["tagline"].replace(" · ", ", "), person["bio"])
        self.page("/", "home", "%s, AI systems engineer and researcher" % person["name"],
                  description[:300].rsplit(" ", 1)[0] if len(description) > 300 else description,
                  main, "is-home")

    def engineering(self):
        eng, pill = self.p["engineering"], self.p["pillars"]["engineering"]

        def links(item):
            out = []
            if item.get("url") and "github.com" not in item["url"]:
                out.append(("Live site", item["url"]))
            if item.get("repo"):
                out.append(("Dataset" if item["repo"].rstrip("/").endswith("-data") else "Source", item["repo"]))
            if item.get("mcp_repo"):
                out.append(("MCP server", item["mcp_repo"]))
            return out

        def meta(item):
            return "<span>%s</span><span>%s</span>" % (esc(item["kind"]), esc(item["year"]))

        featured = [e for e in eng if e.get("featured")]
        rest = [e for e in eng if not e.get("featured")]
        highlights = "".join("<div class=\"hl\"><dt>%s</dt><dd>%s</dd></div>" % (esc(h["area"]), esc(h["detail"]))
                             for h in self.p.get("production_highlights", []))
        main = """<header class="page-head page-eng">
  <h1>{title}</h1>
  <p>{sub}</p>
</header>
<section class="entries" aria-labelledby="sel-heading">
  <h2 id="sel-heading" class="list-heading">Selected work</h2>
  {featured}
</section>
<section class="entries" aria-labelledby="more-heading">
  <h2 id="more-heading" class="list-heading">More work</h2>
  {rest}
</section>
<section class="production" aria-labelledby="prod-heading">
  <h2 id="prod-heading" class="list-heading">Production work</h2>
  <p class="list-intro">Client systems shipped through <a href="{company}">Olympus Labs</a>, and earlier industrial work as a senior engineer at Strategic Systems International.</p>
  <dl class="highlights">{highlights}</dl>
</section>""".format(title=esc(pill["title"]), sub=esc(pill["subtitle"]),
                     featured="\n".join(self.entry(e, meta(e), links(e)) for e in featured),
                     rest="\n".join(self.entry(e, meta(e), links(e)) for e in rest),
                     company=esc(self.person["links"]["company"]), highlights=highlights)
        self.page("/engineering/", "engineering", "Engineering | %s" % self.person["name"],
                  "Live products, open datasets, MCP servers, and evaluation harnesses built by %s. %s"
                  % (self.person["name"], pill["subtitle"]), main, "is-eng")

    def research(self):
        items, pill = self.p["research"], self.p["pillars"]["research"]

        def links(item):
            out = []
            if item.get("repo"):
                out.append(("Repository", item["repo"]))
            if item.get("url") and item.get("url") != item.get("repo"):
                out.append(("Read the exhibit", item["url"]))
            return out

        def meta(item):
            return '<span>%s</span><span class="status">%s</span>' % (esc(item["venue"]), esc(item["status"]))

        main = """<header class="page-head page-res">
  <h1>{title}</h1>
  <p>{sub}</p>
  <p class="page-aside">Independent and unrefereed unless noted. Every result ships a verifier you can run offline. Publications and identifiers on <a href="{orcid}">ORCID</a>.</p>
</header>
<section class="entries" aria-labelledby="res-heading">
  <h2 id="res-heading" class="list-heading">Results and tools</h2>
  {entries}
</section>""".format(title=esc(pill["title"]), sub=esc(pill["subtitle"]), orcid=esc(self.person["links"]["orcid"]),
                     entries="\n".join(self.entry(r, meta(r), links(r)) for r in items))
        self.page("/research/", "research", "Research | %s" % self.person["name"],
                  "Independent research by %s: %s" % (self.person["name"], pill["subtitle"]), main, "is-res")

    def exhibits_page(self):
        exhibits = [s for s in self.p.get("exhibits", []) if s in self.projects]
        main = """<header class="page-head">
  <h1>Exhibits</h1>
  <p>Shipped products and research results. Each one opens the live site or its repository.</p>
</header>
<ul class="ex-grid">
{cards}
</ul>""".format(cards="\n".join(self.exhibit_card(s, "h2") for s in exhibits))
        self.page("/exhibits/", None, "Exhibits | %s" % self.person["name"],
                  "Shipped products and research results by %s." % self.person["name"], main)

    def notes_pages(self):
        main = """<header class="page-head">
  <h1>Notes</h1>
  <p>Short write-ups on building verified AI systems and checking research results.</p>
</header>
{rows}""".format(rows=self.note_rows(self.notes) if self.notes else "<p>No notes yet.</p>")
        self.page("/notes/", "notes", "Notes | %s" % self.person["name"],
                  "Notes by %s on verified AI systems, MCP servers, Lean 4, and quantum research." % self.person["name"],
                  main)
        for n in self.notes:
            path = "/notes/%s/" % n["slug"]
            tags = "".join("<li>%s</li>" % esc(t) for t in n.get("tags", []))
            minutes = max(1, round(n["words"] / 220))
            main = """<article class="note">
  <a class="back" href="/notes/">{prev}All notes</a>
  <header class="note-head">
    <h1>{title}</h1>
    <p class="note-sum">{summary}</p>
    <div class="note-meta">
      <time datetime="{date}">{human}</time>
      <span>{minutes} min read</span>
      <ul class="tags" aria-label="Tags">{tags}</ul>
      <button type="button" class="copy" data-copy="{url}">Copy link</button>
      <span class="copy-status" role="status" aria-live="polite"></span>
    </div>
  </header>
  <div class="prose">
{body}
  </div>
  <footer class="note-foot">
    <p>Written by <a href="/">{name}</a> in {city}. Replies welcome at <a href="mailto:{email}">{email}</a>.</p>
  </footer>
</article>""".format(prev=icon("prev"), title=esc(n["title"]), summary=esc(n.get("summary", "")), date=esc(n["date"]),
                     human=human_date(n["date"]), minutes=minutes, tags=tags, url=esc(self.url(path)), body=n["html"],
                     name=esc(self.person["name"]), city=esc(self.person["city"]),
                     email=esc(self.person["links"]["email"]))
            ld = {"@type": "BlogPosting", "headline": n["title"], "description": n.get("summary", ""),
                  "datePublished": n["date"], "url": self.url(path), "keywords": n.get("tags", []),
                  "author": {"@id": self.url("/#person")}, "mainEntityOfPage": self.url(path)}
            meta = '<meta property="article:published_time" content="%s">\n' % esc(n["date"])
            meta += "".join('<meta property="article:tag" content="%s">\n' % esc(t) for t in n.get("tags", []))
            self.page(path, "notes", "%s | %s" % (n["title"], self.person["name"]), n.get("summary", n["title"]),
                      main, "is-note", "article", ld, meta, n["date"])

    def not_found(self):
        main = """<section class="lost">
  <h1>404</h1>
  <p>This page does not exist. If you followed a short link, it may have been retired.</p>
  <p class="lost-links"><a href="/">Go to the home page</a> <a href="/engineering/">Engineering</a> <a href="/research/">Research</a> <a href="/notes/">Notes</a></p>
</section>"""
        self.page("/404.html", None, "Page not found | %s" % self.person["name"],
                  "This page does not exist on %s." % self.person["domain"], main, "is-404",
                  extra_meta='<meta name="robots" content="noindex">\n')

    # -- non-HTML outputs -----------------------------------------------------------------------

    def redirects(self):
        lines = ["# Generated from shortlinks: in data/profile.yaml. Cloudflare Pages format."]
        for key, target in self.p.get("shortlinks", {}).items():
            lines.append("/%s %s 302" % (key, target))
            lines.append("/%s/ %s 302" % (key, target))
            # Static redirect stub so shortlinks also work on GitHub Pages and local previews
            path = "/%s/" % key
            meta = (
                '<meta name="robots" content="noindex">\n'
                '<meta http-equiv="refresh" content="0; url=%s">\n' % esc(target)
            )
            main = (
                '<section class="lost">\n'
                '  <h1>Redirecting</h1>\n'
                '  <p>Taking you to <a href="%s">%s</a>.</p>\n'
                '  <script>window.location.replace(%s);</script>\n'
                '</section>'
            ) % (esc(target), esc(target), json.dumps(target))
            self.page(path, None, "Redirecting | %s" % self.person["name"],
                      "Redirecting to %s." % target, main, "is-404", extra_meta=meta)
            # Keep redirect stubs out of sitemap.xml
            if self.pages and self.pages[-1][0] == path:
                self.pages.pop()
        write(os.path.join(DIST, "_redirects"), "\n".join(lines) + "\n")
        write(os.path.join(DIST, "CNAME"), self.person["domain"] + "\n")
        write(os.path.join(DIST, ".nojekyll"), "")

    def robots_and_sitemap(self):
        write(os.path.join(DIST, "robots.txt"),
              "User-agent: *\nAllow: /\n\nSitemap: %s\n" % self.url("/sitemap.xml"))
        urls = "".join("  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (esc(self.url(p)), d)
                       for p, d in self.pages)
        write(os.path.join(DIST, "sitemap.xml"),
              '<?xml version="1.0" encoding="UTF-8"?>\n'
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % urls)

    def github_readme(self):
        person, links = self.person, self.person["links"]
        social = " · ".join([
            "🌐 [website](%s)" % links["website"],
            "💼 [linkedin](%s)" % links["linkedin"],
            "🎓 [orcid](%s)" % links["orcid"],
            "🏛️ [olympus labs](%s)" % links["company"],
            "✉️ [email](mailto:%s)" % links["email"],
        ])

        def line(item, extras):
            more = ", ".join("[%s](%s)" % (label, href) for label, href in extras if href)
            tail = " (%s)" % more if more else ""
            return "- **[%s](%s)**: %s%s" % (item["title"], item["url"], item.get("blurb", item["summary"]), tail)

        eng = [line(e, [("data" if (e.get("repo") or "").endswith("-data") else "code",
                         e.get("repo") if e.get("repo") != e["url"] else None), ("mcp", e.get("mcp_repo"))])
               for e in self.p["engineering"] if e.get("github_readme")]
        res = [line(r, [("code", r.get("repo") if r.get("repo") != r["url"] else None)])
               for r in self.p["research"] if r.get("github_readme")]
        focus = "\n".join("- %s" % f for f in self.p.get("focus_areas", []))
        text = """<!-- Generated by sohaibali-site/scripts/build.py from data/profile.yaml. Edit there, not here. -->

### About me

{bio}

{social}

### Research & engineering

{focus}

### Some projects

**Engineering**

{eng}

**Research**

{res}

More work, notes, and live demos at **[{domain}]({url})**.
""".format(bio=person["github_bio"], social=social, focus=focus, eng="\n".join(eng), res="\n".join(res),
           domain=person["domain"], url=person["url"])
        write(os.path.join(DIST, "GITHUB_README.md"), text)

    # -- assets ---------------------------------------------------------------------------------

    def assets(self):
        for base, _dirs, files in os.walk(PUBLIC):
            for name in files:
                if name == ".DS_Store":
                    continue
                src = os.path.join(base, name)
                dst = os.path.join(DIST, os.path.relpath(src, PUBLIC))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        write(os.path.join(DIST, "favicon.svg"), visuals.favicon_svg())
        write(os.path.join(DIST, "img", "wave.svg"), visuals.wave_svg())
        digest = hashlib.sha1()
        for name in ("styles.css", "app.js"):
            with open(os.path.join(PUBLIC, name), "rb") as fh:
                digest.update(fh.read())
        self.asset_version = digest.hexdigest()[:10]

    def build(self):
        if os.path.isdir(DIST):
            shutil.rmtree(DIST)
        os.makedirs(DIST)
        self.assets()
        self.home()
        self.engineering()
        self.research()
        self.exhibits_page()
        self.notes_pages()
        self.not_found()
        self.redirects()
        self.robots_and_sitemap()
        self.github_readme()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def check_dashes():
    """Fail the build if any text output contains an en dash or em dash."""
    bad = []
    for base, _dirs, files in os.walk(DIST):
        for name in files:
            if not name.endswith((".html", ".css", ".js", ".md", ".svg", ".xml", ".txt")) and name != "_redirects":
                continue
            path = os.path.join(base, name)
            with open(path, encoding="utf-8") as fh:
                for no, text in enumerate(fh, 1):
                    if any(d in text for d in FORBIDDEN_DASHES):
                        bad.append("%s:%d" % (os.path.relpath(path, ROOT), no))
    if bad:
        raise SystemExit("en/em dash found (use plain punctuation):\n  " + "\n  ".join(bad))


def main():
    profile = load_profile()
    notes = load_notes()
    site = Site(profile, notes)
    site.build()
    check_dashes()
    count = sum(len(f) for _b, _d, f in os.walk(DIST))
    print("built %d files into %s (yaml: %s, notes: %d, og image: %s)"
          % (count, os.path.relpath(DIST, os.getcwd()), YAML_ENGINE, len(notes), "yes" if site.has_og else "avatar"))


if __name__ == "__main__":
    main()
