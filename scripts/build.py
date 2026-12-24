#!/usr/bin/env python3
"""Build Direction 2 (editorial monograph) of sohaibali.me into dist/.

Reads the canonical content, read-only:
  /root/hobby/sohaibali-site/data/profile.yaml
  /root/hobby/sohaibali-site/content/notes/*.md
Copies public/ (fonts, avatar, prepared plates, styles.css, app.js) and writes every page,
shortlink stub, and deploy file. Plain Python 3; PyYAML is used when installed.
"""

import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import mdlite  # noqa: E402
import yamlite  # noqa: E402

try:
    import yaml

    load_yaml = yaml.safe_load
except ImportError:
    load_yaml = yamlite.load

CANON = os.environ.get("SITE_CANON", ROOT)
DIST = os.path.join(ROOT, "dist")
PUBLIC = os.path.join(ROOT, "public")
FORBIDDEN = ("\u2013", "\u2014")

# Words that stay capitalised when a label is put into sentence case.
PROPER = ("Open Quantum Problems", "Kourovka Notebook", "Kourovka", "Palomar Registry", "Palomar",
          "Terence Tao", "Unitary Foundation", "HiGHS", "MILP", "CPM", "qLDPC", "LiftCert",
          "Lean 4", "Official MCP Registry", "Olympus Labs", "Strategic Systems International",
          "Gaia", "Zenodo", "Lindegren", "Shapley",
          "Word", "PDF", "Python", "NumPy", "SciPy")


# ---- Data -------------------------------------------------------------------------------------

def tidy(value):
    if isinstance(value, dict):
        return {k: tidy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [tidy(v) for v in value]
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()[:10]
    return value


def load_profile():
    with open(os.path.join(CANON, "data", "profile.yaml"), encoding="utf-8") as fh:
        return tidy(load_yaml(fh.read()))


def load_notes():
    folder = os.path.join(CANON, "content", "notes")
    notes = []
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            text = fh.read()
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
        if not match:
            raise SystemExit("note %s is missing frontmatter" % name)
        meta = tidy(load_yaml(match.group(1))) or {}
        meta.setdefault("slug", name[:-3])
        meta.setdefault("tags", [])
        meta["date"] = str(meta.get("date", ""))
        meta["html"] = mdlite.render(match.group(2))
        meta["words"] = len(re.findall(r"\w+", match.group(2)))
        notes.append(meta)
    notes.sort(key=lambda n: n["date"], reverse=True)
    return notes


# ---- Text helpers -----------------------------------------------------------------------------

def esc(value):
    return html.escape(str(value), quote=True)


def typo(text):
    """Escape, then set plain-ASCII math and arrows as proper glyphs."""
    t = esc(text)
    t = re.sub(r"(?<=\w) ?&gt;= ?", " \u2265 ", t)
    t = re.sub(r"(?<=\w) ?&lt;= ?", " \u2264 ", t)
    t = t.replace(" -&gt; ", " \u2192 ").replace("-&gt;", "\u2192")
    t = re.sub(r"(\d)\.\.(\d)", "\\1\u2026\\2", t)
    t = re.sub(r"\^3\b", "\u00b3", t)
    t = t.replace("&lt;100 ms", "under 100 ms")
    return re.sub(r"\b(Lean|Problem|Problems|Entry|Kourovka) (\d)", "\\1\u00a0\\2", t)


def sentence(label):
    """'Live Product' -> 'Live product', keeping acronyms and the proper names in PROPER."""
    keep = {}
    for i, name in enumerate(PROPER):
        token = "\x00%d\x00" % i
        if name in label:
            keep[token] = name
            label = label.replace(name, token)
    words = label.split(" ")
    out = []
    for i, w in enumerate(words):
        core = w.strip("(),.:;")
        if i and core and all(re.fullmatch(r"[A-Z]?[a-z]*", part) for part in core.split("-")):
            w = w.lower()
        out.append(w)
    label = " ".join(out)
    for token, name in keep.items():
        label = label.replace(token, name)
    return label


def segments(label):
    """Split a 'A · B · C' data string into sentence-case parts (never rendered with dots)."""
    parts = [p.strip() for p in label.split("\u00b7") if p.strip()]
    return [sentence(p) if i == 0 else sentence("x " + p)[2:] for i, p in enumerate(parts)]


def joined(label):
    parts = segments(label)
    if not parts:
        return ""
    def lower_part(p):
        if any(p.startswith(name) for name in PROPER):
            return p
        return p[:1].lower() + p[1:] if re.match(r"[A-Z][a-z]+\b", p) else p
    return ", ".join([parts[0]] + [lower_part(p) for p in parts[1:]])


def inline_md(text):
    """Render safe inline markdown ([label](url) and `code`) + typographic math glyphs."""
    tokens = []

    def stash(html_snippet):
        key = "\x01%d\x01" % len(tokens)
        tokens.append(html_snippet)
        return key

    s = re.sub(r"`([^`]+)`", lambda m: stash("<code>%s</code>" % esc(m.group(1))), str(text))
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*|mailto:[^)\s]+)\)",
               lambda m: stash('<a href="%s">%s</a>' % (esc(m.group(2)), typo(m.group(1)))), s)
    s = typo(s)
    for i, html_snippet in enumerate(tokens):
        s = s.replace("\x01%d\x01" % i, html_snippet)
    return s


def rfc822_date(iso):
    d = dt.date.fromisoformat(iso)
    return d.strftime("%a, %d %b %Y 00:00:00 +0000")


def first_clause(text):
    m = re.match(r"(.+?[.;])(\s|$)", text)
    return m.group(1).rstrip(";") + ("" if m.group(1).endswith(".") else ".") if m else text


def host(url):
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


def human_date(iso):
    d = dt.date.fromisoformat(iso)
    return "%d %s %d" % (d.day, d.strftime("%B"), d.year)


def short_date(iso):
    d = dt.date.fromisoformat(iso)
    return "%s %02d" % (d.strftime("%b"), d.day)


# ---- Site -------------------------------------------------------------------------------------

class Site:
    def __init__(self, profile, notes):
        self.p = profile
        self.me = profile["person"]
        self.links = self.me["links"]
        self.notes = notes
        self.items = {x["slug"]: x for x in profile["engineering"] + profile["research"]}
        self.today = dt.date.today()
        self.pages = []
        self.v = ""

    def url(self, path):
        return self.me["url"].rstrip("/") + path

    # -- chrome ---------------------------------------------------------------------------------

    def json_ld(self, extra=None):
        me, links = self.me, self.links
        graph = [
            {
                "@type": "Person", "@id": self.url("/#person"), "name": me["name"], "url": me["url"],
                "image": self.url(me["avatar"]), "jobTitle": "AI Systems Engineer and Independent Researcher",
                "description": me["bio"], "email": "mailto:" + links["email"],
                "address": {"@type": "PostalAddress", "addressLocality": me["city"], "addressCountry": "PK"},
                "worksFor": {"@type": "Organization", "name": "Olympus Labs", "url": links["company"]},
                "sameAs": [links[k] for k in ("github", "linkedin", "orcid", "company")],
            },
            {"@type": "WebSite", "@id": self.url("/#website"), "name": me["name"], "url": me["url"],
             "inLanguage": "en", "author": {"@id": self.url("/#person")}},
        ]
        if extra:
            graph.append(extra)
        return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")

    def palette_data(self):
        """Everything the quick-jump palette can open, as compact JSON embedded in each page."""
        rows = [
            ("Home", "/", "Page"), ("Research", "/research/", "Page"),
            ("Engineering", "/engineering/", "Page"), ("Notes", "/notes/", "Page"),
            ("Hire / Proof of work", "/hire/", "Page"), ("llms.txt", "/llms.txt", "Data"),
        ]
        for r in self.p["research"]:
            rows.append((r.get("exhibit_title", r["title"]), "/research/#" + r["slug"], "Research"))
        for e in self.p["engineering"]:
            rows.append((e.get("exhibit_title", e["title"]), "/engineering/#" + e["slug"], "Engineering"))
        for n in self.notes:
            rows.append((n["title"], "/notes/%s/" % n["slug"], "Note"))
        for label, key in (("Email", "email"), ("GitHub", "github"), ("LinkedIn", "linkedin"),
                           ("ORCID", "orcid"), ("Olympus Labs", "company"), ("Resume", "resume")):
            href = ("mailto:" if key == "email" else "") + self.links[key]
            rows.append((label, href, "Contact"))
        data = [{"t": t, "h": h, "k": k} for t, h, k in rows]
        return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    def head(self, title, desc, path, og_type="website", extra_ld=None, extra_meta=""):
        canonical = self.url(path)
        image = self.url("/img/og.png") if os.path.exists(os.path.join(PUBLIC, "img", "og.png")) else self.url(self.me["avatar"])
        card = "summary_large_image" if image.endswith("og.png") else "summary"
        return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="author" content="{name}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#F6F3EC">
<meta name="color-scheme" content="light">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{avatar}">
<link rel="alternate" type="application/rss+xml" title="Notes | {name}" href="/feed.xml">
<link rel="alternate" type="text/plain" title="LLM profile | {name}" href="/llms.txt">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{name}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{image}">
<meta name="twitter:card" content="{card}">
{extra_meta}<link rel="preload" href="/fonts/newsreader.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/geist.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/styles.css?v={v}">
<script>document.documentElement.className+=" js"</script>
<script type="application/ld+json">{ld}</script>
<script src="/app.js?v={v}" defer></script>
</head>
""".format(title=esc(title), desc=esc(desc), name=esc(self.me["name"]), canonical=esc(canonical),
           avatar=esc(self.me["avatar"]), og_type=og_type, image=esc(image), card=card,
           extra_meta=extra_meta, v=self.v, ld=self.json_ld(extra_ld))

    def masthead(self, active):
        nav = [("Research", "/research/", "research"), ("Engineering", "/engineering/", "engineering"),
               ("Notes", "/notes/", "notes"), ("Hire", "/hire/", "hire"), ("GitHub", self.links["github"], None)]
        items = "".join('<a href="%s"%s>%s</a>' % (esc(h), ' aria-current="page"' if k and k == active else "", l)
                        for l, h, k in nav)
        return """<a class="skip" href="#main">Skip to content</a>
<header class="mast">
  <div class="mast-id">
    <a class="mast-home" href="/"><img src="{avatar}" alt="" width="28" height="28"><span>{name}</span></a>
    <p class="clock" data-clock data-tz="{tz}"><span>{city}</span> <time data-clock-time>UTC+5</time></p>
  </div>
  <nav class="mast-nav" aria-label="Primary">{nav}</nav>
  <button type="button" class="kbd-btn" data-palette-open aria-haspopup="dialog" aria-label="Quick jump"><kbd data-kbd>\u2318K</kbd></button>
</header>
""".format(avatar=esc(self.me["avatar"]), name=esc(self.me["name"]), tz=esc(self.me["timezone"]),
           city=esc(self.me["city"]), nav=items)

    def colophon(self):
        links = [("Hire", "/hire/"), ("Email", "mailto:" + self.links["email"]), ("GitHub", self.links["github"]),
                 ("LinkedIn", self.links["linkedin"]), ("ORCID", self.links["orcid"]),
                 ("Olympus Labs", self.links["company"]), ("Resume", self.links["resume"]),
                 ("llms.txt", "/llms.txt")]
        return """<footer class="colophon">
  <p class="colo-name">{name}, {city}, {year}.</p>
  <ul class="colo-links">{links}</ul>
  <p class="colo-set">Set in Newsreader, Geist and JetBrains Mono.</p>
</footer>
<dialog class="palette" data-palette aria-label="Quick jump">
  <form method="dialog" class="pal-form" role="search">
    <label class="vh" for="pal-q">Jump to a page, project, or note</label>
    <input id="pal-q" class="pal-q" type="text" autocomplete="off" spellcheck="false" placeholder="Jump to a page, project, or note" role="combobox" aria-expanded="true" aria-controls="pal-list" aria-autocomplete="list">
    <ul id="pal-list" class="pal-list" role="listbox" aria-label="Results"></ul>
    <p class="pal-foot"><span><kbd>\u2191</kbd><kbd>\u2193</kbd> move</span><span><kbd>\u21b5</kbd> open</span><span><kbd>esc</kbd> close</span></p>
  </form>
</dialog>
<script type="application/json" id="palette-data">{data}</script>
</body>
</html>
""".format(name=esc(self.me["name"]), city=esc(self.me["city"]), year=self.today.year,
           links="".join('<li><a href="%s">%s</a></li>' % (esc(h), l) for l, h in links),
           data=self.palette_data())

    def page(self, path, active, title, desc, main, body_class="", og_type="website", extra_ld=None,
             extra_meta="", lastmod=None, sitemap=True):
        doc = (self.head(title, desc, path, og_type, extra_ld, extra_meta)
               + '<body class="%s">\n' % body_class + self.masthead(active)
               + '<main id="main">\n' + main + "\n</main>\n" + self.colophon())
        rel = path.strip("/")
        target = os.path.join(DIST, rel) if rel.endswith(".html") else os.path.join(DIST, rel, "index.html")
        write(target, doc)
        if sitemap:
            self.pages.append((path, lastmod or self.today.isoformat()))

    # -- components -----------------------------------------------------------------------------

    def opening_parts(self):
        """Render the opening statement and margin sidenotes from data/profile.yaml."""
        op = self.p.get("opening") or {}
        raw_stmt = op.get("statement", self.me["bio"])
        raw_notes = op.get("sidenotes") or []

        def replace_clause(match):
            idx = int(match.group(1))
            phrase = typo(match.group(2))
            btn = ('<button type="button" class="fn-ref" data-fn="{i}" aria-controls="fn-{i}" '
                   'aria-expanded="false" aria-label="Note {i}">[{i}]</button>').format(i=idx)
            # Keep trailing comma/period cleanly before the footnote marker if present right after the brace
            return '<span class="fn-clause" data-fn="{i}">{p}</span>\x02{b}\x02'.format(i=idx, p=phrase, b=btn)

        rendered = re.sub(r"\{(\d+):([^}]+)\}", replace_clause, raw_stmt)
        # Escape any remaining text outside our stashed spans/buttons
        parts = re.split(r"(<span class=\"fn-clause\" data-fn=\"\d+\">.*?</span>\x02.*?\x02)", rendered)
        out = []
        for part in parts:
            if part.startswith('<span class="fn-clause"'):
                out.append(part)
            else:
                out.append(typo(part))
        stmt_html = "".join(out)
        # Tuck immediate punctuation (comma/period) before the [n] button for clean print typography
        stmt_html = re.sub(r"\x02(<button[^>]+>\[\d+\]</button>)\x02([.,;:])", r"\2\1", stmt_html)
        stmt_html = stmt_html.replace("\x02", "")

        notes = []
        for sn in raw_notes:
            cmds = [(c["cmd"], c["url"]) for c in (sn.get("commands") or [])]
            notes.append((sn.get("lead", ""), inline_md(sn.get("text", "")), cmds))
        return stmt_html, notes

    def plate(self, number, slug, size, kind):
        item = self.items[slug]
        title = item.get("exhibit_title", item["title"])
        src = host(item["url"])
        dims = ""
        alt = ("First page of the manuscript, %s" % item["title"]) if kind == "paper" else (
            "%s, captured from the live site" % title)
        return """<figure class="plate plate-{size} plate-{kind}">
  <a class="mat" href="{url}" aria-label="{title}, open {src}">
    <img src="/img/plates/{slug}.webp" alt="{alt}"{dims} loading="{loading}" decoding="async">
  </a>
  <figcaption><span class="plate-no">Plate {n}.</span> <span class="plate-title">{title}.</span> {blurb} <span class="plate-src">{src}</span></figcaption>
</figure>""".format(size=size, kind=kind, url=esc(item["url"]), title=esc(title), src=esc(src), slug=esc(slug),
                    alt=esc(alt), dims=dims, loading="eager" if number <= 2 else "lazy", n=number,
                    blurb=typo(item["blurb"]))

    def plates(self, which=None, size=None):
        raw = [p for p in self.p.get("plates", []) if p["slug"] in self.items]
        chosen = [p for p in raw if which is None or p["slug"] in which]
        # Auto-assign balanced shapes when omitted, and avoid orphan half/wide trailing cards
        resolved = []
        for i, pl in enumerate(chosen):
            kind = pl.get("kind", "app")
            shape = size or pl.get("shape") or ("narrow" if kind == "paper" else "half")
            resolved.append([pl["slug"], shape, kind])
        if size is None and len(resolved) % 2 == 1:
            resolved[-1][1] = "full"
        figs = [self.plate(i + 1, slug, shape, kind) for i, (slug, shape, kind) in enumerate(resolved)]
        return '<div class="plates">\n%s\n</div>' % "\n".join(figs)

    def facts(self, metrics):
        return '<ul class="facts">%s</ul>' % "".join("<li>%s</li>" % typo(s) for s in segments(metrics))

    def entry(self, item, margin, links, heading="h3", brief=False, title=None, commands=None):
        link_html = "".join('<li><a href="%s">%s</a></li>' % (esc(h), esc(l)) for l, h in links)
        body = typo(item["blurb"] if brief else item["summary"])
        cmd_html = ""
        if commands:
            cmd_target = item.get("repo") or item["url"]
            cmd_html = ('\n    <ul class="entry-cmds" aria-label="Verification commands">%s</ul>' % "".join(
                '<li><a href="%s"><code>%s</code></a></li>' % (esc(cmd_target), esc(c)) for c in commands))
        return """<article class="entry" id="{slug}">
  <div class="entry-main">
    <{h} class="entry-title"><a href="{url}">{title}</a></{h}>
    <p class="entry-text">{body}</p>
    {facts}{cmds}
  </div>
  <aside class="entry-margin">
    {margin}
    <ul class="entry-links">{links}</ul>
  </aside>
</article>""".format(slug=esc(item["slug"]), h=heading, url=esc(item["url"]), title=esc(item["title"]),
                     body=body, facts=self.facts(item["metrics"]), cmds=cmd_html, margin=margin, links=link_html)

    def eng_entry(self, e, heading="h3", brief=False, commands=None):
        links = []
        if "github.com" not in e["url"]:
            links.append((host(e["url"]), e["url"]))
        if e.get("repo"):
            links.append(("Dataset" if e["repo"].endswith("-data") else "Source", e["repo"]))
        if e.get("mcp_repo"):
            links.append(("MCP server", e["mcp_repo"]))
        live = "github.com" not in e["url"]
        margin = '<p class="m-kind">{kind}</p><p class="m-year">{year}{live}</p>'.format(
            kind=esc(joined(e["kind"])), year=esc(e["year"]),
            live='<span class="live"><i aria-hidden="true"></i>Live now</span>' if live else "")
        return self.entry(e, margin, links, heading, brief, commands=commands)

    def res_entry(self, r, heading="h3", brief=False, commands=None):
        links = []
        if r.get("repo"):
            links.append(("Repository", r["repo"]))
        upstream = r.get("upstream_links") or []
        for u in upstream:
            links.append((u["label"], u["url"]))
        if r.get("url") and r["url"] != r.get("repo") and not any(u["url"] == r["url"] for u in upstream):
            links.append(("Read the exhibit", r["url"]))
        margin = '<p class="m-venue">{venue}</p><p class="m-status">{status}</p><p class="m-year">{year}</p>'.format(
            venue=esc(joined(r["venue"])), status=esc(sentence(r["status"])), year=esc(r["year"]))
        return self.entry(dict(r, title=sentence(r["title"])), margin, links, heading, brief, commands=commands)

    def record(self, full):
        rows = []
        for h in self.p.get("production_highlights", []):
            area = h["area"]
            m = re.match(r"(.*?) \((.*)\)$", area)
            name, aside = (m.group(1), m.group(2)) if m else (area, "")
            detail = h["detail"] if full else first_clause(h["detail"])
            rows.append('<div class="rec"><dt>{name}{aside}</dt><dd>{detail}</dd></div>'.format(
                name=esc(sentence(name.replace(" & ", " and "))),
                aside='<span>%s</span>' % esc(aside) if aside else "", detail=typo(detail)))
        return '<dl class="record">%s</dl>' % "".join(rows)

    def note_rows(self, notes):
        rows = []
        for n in notes:
            rows.append("""<li><a class="note-row" href="/notes/{slug}/">
  <time datetime="{date}">{short}</time>
  <span class="nr-title">{title}</span>
  <span class="nr-sum">{summary}</span>
</a></li>""".format(slug=esc(n["slug"]), date=esc(n["date"]), short=short_date(n["date"]),
                    title=esc(n["title"]), summary=typo(n.get("summary", ""))))
        return '<ol class="note-rows" reversed>%s</ol>' % "\n".join(rows)

    def section_head(self, hid, title, aside="", more=None):
        more_html = '<a class="sec-more" href="%s">%s</a>' % (esc(more[1]), esc(more[0])) if more else ""
        return """<header class="sec-head">
  <h2 id="{hid}">{title}</h2>
  <p class="sec-aside">{aside}{more}</p>
</header>""".format(hid=hid, title=esc(title), aside=aside, more=more_html)

    # -- pages ----------------------------------------------------------------------------------

    def home(self):
        me = self.me
        statement, notes = self.opening_parts()
        side = []
        for i, (lead, text, cmds) in enumerate(notes, 1):
            cmd_html = ('<ul class="sn-cmds" aria-label="Verify it yourself">%s</ul>' % "".join(
                '<li><a href="%s"><code>%s</code></a></li>' % (esc(h), esc(c)) for c, h in cmds)) if cmds else ""
            side.append("""<li class="sn" id="fn-{i}" data-fn="{i}">
  <div class="sn-inner"><span class="sn-no">{i}</span><p><strong>{lead}</strong> {text}</p>{cmds}</div>
</li>""".format(i=i, lead=esc(lead), text=text, cmds=cmd_html))
        tagline_parts = [p.strip() for p in me["tagline"].split("\u00b7")]
        role = tagline_parts[0].replace("Olympus Labs", '<a href="%s">Olympus Labs</a>' % esc(self.links["company"]))
        role += "".join(", " + p.lower() for p in tagline_parts[1:])
        eng = [e for e in self.p["engineering"] if e.get("featured")]
        main = """<section class="opening" aria-labelledby="opening-h">
  <h1 id="opening-h" class="vh">{name}</h1>
  <div class="opening-text">
    <p class="statement">{statement}</p>
    <p class="byline">{name}. {role}. <a href="mailto:{email}">Write to me</a>, view the <a href="/hire/">proof of work</a>, or read the <a href="{resume}">resume</a>.</p>
  </div>
  <ol class="sidenotes" aria-label="Notes on the statement">
{side}
  </ol>
</section>

<section class="sec sec-plates" aria-labelledby="plates-h">
{plates_head}
{plates}
</section>

<section class="sec" aria-labelledby="research-h">
{res_head}
{research}
</section>

<section class="sec" aria-labelledby="eng-h">
{eng_head}
{engineering}
  <h3 class="sub-h">Production record</h3>
{record}
</section>

<section class="sec" aria-labelledby="notes-h">
{notes_head}
{notes}
</section>""".format(
            name=esc(me["name"]), statement=statement, role=role, email=esc(self.links["email"]),
            resume=esc(self.links["resume"]), side="\n".join(side),
            plates_head=self.section_head("plates-h", "Selected plates and proofs",
                                          "Live apps as they run today, and page one of two manuscripts."),
            plates=self.plates(),
            res_head=self.section_head("research-h", "Research", "Independent and unrefereed unless noted. ",
                                       ("All research", "/research/")),
            research="\n".join(self.res_entry(r, brief=True) for r in self.p["research"]),
            eng_head=self.section_head("eng-h", "Engineering", "Live products, open data, and the harnesses that check them. ",
                                       ("All engineering", "/engineering/")),
            engineering="\n".join(self.eng_entry(e, brief=True) for e in eng),
            record=self.record(full=False),
            notes_head=self.section_head("notes-h", "Notes", "Short write-ups. ", ("All notes", "/notes/")),
            notes=self.note_rows(self.notes[:4]))
        self.page("/", "home", "%s, AI systems engineer and researcher" % me["name"], me["bio"], main, "is-home")

    def research(self):
        pill = self.p["pillars"]["research"]
        main = """<header class="page-head">
  <div>
    <h1>Research</h1>
    <p class="lede">{sub} Every result ships a verifier you can run offline, and states exactly where its proof stops.</p>
  </div>
  <p class="page-aside">Independent and unrefereed unless noted. Identifiers on <a href="{orcid}">ORCID</a>.</p>
</header>
<section class="sec sec-plates" aria-label="Manuscripts">
{plates}
</section>
<section class="sec" aria-labelledby="res-h">
{head}
{entries}
</section>""".format(sub=esc(pill["subtitle"]), orcid=esc(self.links["orcid"]),
                     plates=self.plates({"a59-qaoa-finite-size", "math-research"}, "half"),
                     head=self.section_head("res-h", "Results and tools"),
                     entries="\n".join(self.res_entry(r, "h3") for r in self.p["research"]))
        self.page("/research/", "research", "Research | %s" % self.me["name"],
                  "Independent research by %s: %s" % (self.me["name"], pill["subtitle"]), main, "is-research")

    def engineering(self):
        pill = self.p["pillars"]["engineering"]
        eng = self.p["engineering"]
        main = """<header class="page-head">
  <div>
    <h1>Engineering</h1>
    <p class="lede">{sub} Each one keeps the model away from the final number: code checks it first.</p>
  </div>
  <p class="page-aside">Client systems ship through <a href="{company}">Olympus Labs</a>.</p>
</header>
<section class="sec" aria-labelledby="sel-h">
{sel_head}
{featured}
</section>
<section class="sec" aria-labelledby="more-h">
{more_head}
{rest}
</section>
<section class="sec" aria-labelledby="rec-h">
{rec_head}
{record}
</section>""".format(sub=esc(pill["subtitle"]), company=esc(self.links["company"]),
                     sel_head=self.section_head("sel-h", "Selected work"),
                     featured="\n".join(self.eng_entry(e) for e in eng if e.get("featured")),
                     more_head=self.section_head("more-h", "More work"),
                     rest="\n".join(self.eng_entry(e) for e in eng if not e.get("featured")),
                     rec_head=self.section_head("rec-h", "Production record",
                                                "Client systems through Olympus Labs, and earlier industrial work."),
                     record=self.record(full=True))
        self.page("/engineering/", "engineering", "Engineering | %s" % self.me["name"],
                  "Live products, open datasets, MCP servers, and evaluation harnesses by %s." % self.me["name"],
                  main, "is-engineering")

    def notes_pages(self):
        main = """<header class="page-head">
  <div>
    <h1>Notes</h1>
    <p class="lede">Short write-ups on building verified AI systems and checking research results.</p>
  </div>
</header>
<section class="sec" aria-label="All notes">
{rows}
</section>""".format(rows=self.note_rows(self.notes))
        self.page("/notes/", "notes", "Notes | %s" % self.me["name"],
                  "Notes by %s on verified AI systems, MCP servers, Lean 4, and quantum research." % self.me["name"],
                  main, "is-notes")
        for n in self.notes:
            path = "/notes/%s/" % n["slug"]
            minutes = max(1, round(n["words"] / 220))
            tags = "".join("<li>%s</li>" % esc(t) for t in n.get("tags", []))
            main = """<article class="note">
  <header class="note-head">
    <p class="back"><a href="/notes/">Notes</a></p>
    <h1>{title}</h1>
    <p class="lede">{summary}</p>
  </header>
  <div class="note-body">
    <div class="prose">
{body}
      <p class="sign">Written by <a href="/">{name}</a> in {city}. Replies welcome at <a href="mailto:{email}">{email}</a>.</p>
    </div>
    <aside class="note-margin" aria-label="About this note">
      <p><time datetime="{date}">{human}</time></p>
      <p>{minutes} min read</p>
      <ul class="tags" aria-label="Tags">{tags}</ul>
      <p><button type="button" class="copy" data-copy="{url}">Copy link</button><span class="copy-status" role="status" aria-live="polite"></span></p>
    </aside>
  </div>
</article>""".format(title=esc(n["title"]), summary=typo(n.get("summary", "")), body=n["html"],
                     name=esc(self.me["name"]), city=esc(self.me["city"]), email=esc(self.links["email"]),
                     date=esc(n["date"]), human=human_date(n["date"]), minutes=minutes, tags=tags,
                     url=esc(self.url(path)))
            ld = {"@type": "BlogPosting", "headline": n["title"], "description": n.get("summary", ""),
                  "datePublished": n["date"], "url": self.url(path), "author": {"@id": self.url("/#person")}}
            meta = '<meta property="article:published_time" content="%s">\n' % esc(n["date"])
            self.page(path, "notes", "%s | %s" % (n["title"], self.me["name"]), n.get("summary", n["title"]),
                      main, "is-note", "article", ld, meta, n["date"])

    def hire(self):
        h = self.p.get("hire") or {}
        eng_slugs = {e["slug"] for e in self.p["engineering"]}
        cmds_map = h.get("verification_commands") or {}
        overrides = h.get("hire_summaries") or {}

        def render_proof_list(slugs):
            blocks = []
            for slug in slugs:
                item = self.items.get(slug)
                if not item:
                    continue
                if slug in overrides:
                    item = dict(item, summary=overrides[slug])
                cmds = cmds_map.get(slug) or []
                if slug in eng_slugs:
                    blocks.append(self.eng_entry(item, "h3", brief=False, commands=cmds))
                else:
                    blocks.append(self.res_entry(item, "h3", brief=False, commands=cmds))
            return "\n".join(blocks)

        rubric_rows = "".join(
            '<div class="rec"><dt>{label}</dt><dd>{detail}</dd></div>'.format(
                label=esc(r["label"]), detail=typo(r["detail"])
            )
            for r in h.get("rubric", [])
        )
        prod_rows = "".join(
            '<div class="rec"><dt>{label}{aside}</dt><dd>{detail}</dd></div>'.format(
                label=esc(r["label"]),
                aside=('<span>%s</span>' % esc(r["aside"])) if r.get("aside") else "",
                detail=typo(r["detail"]),
            )
            for r in h.get("production_lead", [])
        )
        formal = h.get("formal_rigor") or {}
        formal_rows = "".join(
            '<div class="rec"><dt>{label}{aside}</dt><dd>{detail}</dd></div>'.format(
                label=esc(r["label"]),
                aside=('<span>%s</span>' % esc(r["aside"])) if r.get("aside") else "",
                detail=inline_md(r["detail"]),
            )
            for r in formal.get("items", [])
        )
        contact_rows = (
            '<div class="rec"><dt>Email</dt><dd><a href="mailto:{email}">{email}</a> '
            '<button type="button" class="copy hire-copy" data-copy="{email}">Copy email</button>'
            '<span class="copy-status" role="status" aria-live="polite"></span></dd></div>'
            '<div class="rec"><dt>Resume</dt><dd><a href="{resume}">Download PDF ({resume_host})</a></dd></div>'
            '<div class="rec"><dt>Profiles</dt><dd><ul class="hire-inline-links">'
            '<li><a href="{github}">GitHub</a></li>'
            '<li><a href="{linkedin}">LinkedIn</a></li>'
            '<li><a href="{orcid}">ORCID</a></li>'
            '<li><a href="{company}">Olympus Labs</a></li>'
            '</ul></dd></div>'
            '<div class="rec"><dt>Machine-readable</dt><dd><a href="/llms.txt">sohaibali.me/llms.txt</a> '
            'lists target roles, verified metrics, public repo URLs, and offline verification commands in plain text.</dd></div>'
        ).format(
            email=esc(self.links["email"]),
            resume=esc(self.links["resume"]),
            resume_host=esc(host(self.links["resume"])),
            github=esc(self.links["github"]),
            linkedin=esc(self.links["linkedin"]),
            orcid=esc(self.links["orcid"]),
            company=esc(self.links["company"]),
        )

        main = """<header class="page-head hire-head">
  <div>
    <h1>{title}</h1>
    <p class="lede">{lede}</p>
  </div>
  <aside class="page-aside hire-aside" aria-label="Availability and direct links">
    <p class="hire-status"><i aria-hidden="true"></i>{badge}</p>
    <p class="hire-note">{note}</p>
    <ul class="hire-links">
      <li><a href="mailto:{email}">{email}</a></li>
      <li><a href="{resume}">Resume PDF</a></li>
      <li><a href="{github}">GitHub</a></li>
      <li><a href="{linkedin}">LinkedIn</a></li>
      <li><a href="{orcid}">ORCID</a></li>
      <li><a href="/llms.txt">llms.txt</a></li>
    </ul>
  </aside>
</header>

<section class="sec" aria-labelledby="rubric-h">
{rubric_head}
<dl class="record">{rubric_rows}</dl>
</section>

<section class="sec" aria-labelledby="prod-h">
{prod_head}
<dl class="record">{prod_rows}</dl>
</section>

<section class="sec" aria-labelledby="flagship-h">
{flagship_head}
{flagship_entries}
</section>

<section class="sec" aria-labelledby="products-h">
{products_head}
{product_entries}
</section>

<section class="sec" aria-labelledby="formal-h">
{formal_head}
<dl class="record">{formal_rows}</dl>
</section>

<section class="sec" aria-labelledby="contact-h">
{contact_head}
<dl class="record">{contact_rows}</dl>
</section>""".format(
            title=esc(h.get("title", "Hire and proof of work")),
            lede=typo(h.get("lede", self.me["bio"])),
            badge=esc(h.get("availability_badge", "Immediately available")),
            note=typo(h.get("availability_note", "")),
            email=esc(self.links["email"]),
            resume=esc(self.links["resume"]),
            github=esc(self.links["github"]),
            linkedin=esc(self.links["linkedin"]),
            orcid=esc(self.links["orcid"]),
            rubric_head=self.section_head("rubric-h", "What I am looking for",
                                          "Clear scope for recruiting teams, founders, and hiring managers."),
            rubric_rows=rubric_rows,
            prod_head=self.section_head("prod-h", "Production systems run at scale",
                                        "Distributed backends and live AI extraction run in production."),
            prod_rows=prod_rows,
            flagship_head=self.section_head("flagship-h", "Evaluations and checked pipelines",
                                            "Lead public exhibits: cost-aware routing, LLM judge audits, and zero-error OCR."),
            flagship_entries=render_proof_list(h.get("flagship_proof") or []),
            products_head=self.section_head("products-h", "Live products and open tooling",
                                            "Production web apps, Official MCP Registry servers, and client-side tools."),
            product_entries=render_proof_list(h.get("product_proof") or []),
            formal_head=self.section_head("formal-h", "Formal verification and rigor",
                                          inline_md(formal.get("aside", ""))),
            formal_rows=formal_rows,
            contact_head=self.section_head("contact-h", "Direct contact",
                                           "Based in %s (%s). Replies within one business day." % (
                                               esc(self.me["city"]), esc(self.me["timezone"]))),
            contact_rows=contact_rows,
        )
        desc = "%s: %s" % (self.me["name"], h.get("lede", self.me["bio"]))
        self.page("/hire/", "hire", "Hire | %s" % self.me["name"], desc, main, "is-hire")

    def llms_txt(self):
        me, links = self.me, self.links
        h = self.p.get("hire") or {}
        cmds_map = h.get("verification_commands") or {}

        lines = [
            "# %s" % me["name"],
            "",
            "> %s" % h.get("lede", me["bio"]),
            "",
            "Canonical website: %s" % me["url"],
            "Hire / proof-of-work dossier: %s" % self.url("/hire/"),
            "Location: %s (%s)" % (me["city"], me["timezone"]),
            "Updated: %s" % self.today.isoformat(),
            "",
            "## Target Roles and Availability",
            "",
        ]
        if h.get("target_roles"):
            lines.append("- Target role titles: %s" % ", ".join(h["target_roles"]))
        for r in h.get("rubric", []):
            if r["label"].lower() == "target roles":
                continue
            lines.append("- %s: %s" % (r["label"], r["detail"]))

        lines += [
            "",
            "## Key URLs and Contact",
            "",
            "- Website: %s" % links["website"],
            "- Proof of work and hiring dossier: %s" % self.url("/hire/"),
            "- Resume PDF: %s" % links["resume"],
            "- Email: %s" % links["email"],
            "- GitHub: %s" % links["github"],
            "- LinkedIn: %s" % links["linkedin"],
            "- ORCID: %s" % links["orcid"],
            "- Company (Olympus Labs): %s" % links["company"],
            "- Engineering index: %s" % self.url("/engineering/"),
            "- Research index: %s" % self.url("/research/"),
            "- Notes RSS feed: %s" % self.url("/feed.xml"),
            "",
            "## Verified Engineering Proof of Work",
            "",
        ]
        for e in self.p["engineering"]:
            extras = []
            if e.get("repo") and e["repo"] != e["url"]:
                extras.append("repo: %s" % e["repo"])
            if e.get("mcp_repo"):
                extras.append("mcp_repo: %s" % e["mcp_repo"])
            extra_str = (" (%s)" % "; ".join(extras)) if extras else ""
            lines.append("- [%s](%s)%s: %s Metrics: %s." % (
                e["title"], e["url"], extra_str, e["summary"], e["metrics"].replace(" \u00b7 ", "; ")
            ))

        lines += [
            "",
            "## Independent Research and Reproducible Verification",
            "",
        ]
        for r in self.p["research"]:
            cmds = cmds_map.get(r["slug"]) or []
            cmd_str = (" Offline verification: `%s`." % "`, `".join(cmds)) if cmds else ""
            upstream = r.get("upstream_links") or []
            up_str = (" Upstream: %s." % ", ".join("[%s](%s)" % (u["label"], u["url"]) for u in upstream)) if upstream else ""
            lines.append("- [%s](%s) (%s, %s): %s Metrics: %s.%s%s" % (
                r["title"], r["url"], r["venue"].replace(" \u00b7 ", ", "), r["status"],
                r["summary"], r["metrics"].replace(" \u00b7 ", "; "), up_str, cmd_str
            ))

        lines += [
            "",
            "## Offline Verification Commands",
            "",
        ]
        for slug, cmds in cmds_map.items():
            item = self.items.get(slug)
            if not item or not cmds:
                continue
            repo_url = item.get("repo") or item["url"]
            lines.append("- %s (%s): %s" % (
                item["title"], repo_url, ", ".join("`%s`" % c for c in cmds)
            ))

        lines += [
            "",
            "## Production and Open-Source Record",
            "",
            "- Timeline clarity: Senior Software Engineer at Strategic Systems International (Jul 2023 to Sep 2026); Olympus Labs client contracts ran alongside SSI from Apr 2024 and full-time from Sep 2026.",
        ]
        for item in self.p.get("production_highlights", []):
            lines.append("- %s: %s" % (item["area"], item["detail"]))

        lines += [
            "",
            "## Notes",
            "",
        ]
        for n in self.notes:
            lines.append("- [%s](%s) (%s): %s" % (
                n["title"], self.url("/notes/%s/" % n["slug"]), n["date"], n.get("summary", "")
            ))

        write(os.path.join(DIST, "llms.txt"), "\n".join(lines) + "\n")

    def not_found(self):
        main = """<section class="lost">
  <h1>This page is not in the index.</h1>
  <p class="lede">The address may be mistyped, or a short link may have been retired. Press <kbd>/</kbd> to search, or start from one of these.</p>
  <ul class="lost-links"><li><a href="/">Home</a></li><li><a href="/research/">Research</a></li><li><a href="/engineering/">Engineering</a></li><li><a href="/notes/">Notes</a></li><li><a href="/hire/">Hire</a></li></ul>
</section>"""
        self.page("/404.html", None, "Page not found | %s" % self.me["name"],
                  "This page does not exist on %s." % self.me["domain"], main, "is-lost",
                  extra_meta='<meta name="robots" content="noindex">\n', sitemap=False)

    def shortlinks(self):
        lines = ["# Generated from shortlinks in data/profile.yaml. Cloudflare Pages format."]
        for key, target in self.p.get("shortlinks", {}).items():
            lines += ["/%s %s 302" % (key, target), "/%s/ %s 302" % (key, target)]
            meta = ('<meta name="robots" content="noindex">\n'
                    '<meta http-equiv="refresh" content="0; url=%s">\n' % esc(target))
            main = ('<section class="lost">\n  <h1>Redirecting</h1>\n'
                    '  <p class="lede">Taking you to <a href="%s">%s</a>.</p>\n'
                    '  <script>location.replace(%s)</script>\n</section>') % (esc(target), esc(host(target)),
                                                                             json.dumps(target))
            self.page("/%s/" % key, None, "Redirecting | %s" % self.me["name"], "Redirecting to %s." % target,
                      main, "is-lost", extra_meta=meta, sitemap=False)
        write(os.path.join(DIST, "_redirects"), "\n".join(lines) + "\n")
        write(os.path.join(DIST, "CNAME"), self.me["domain"] + "\n")
        write(os.path.join(DIST, ".nojekyll"), "")

    def robots_and_sitemap(self):
        write(os.path.join(DIST, "robots.txt"), "User-agent: *\nAllow: /\n\nSitemap: %s\n" % self.url("/sitemap.xml"))
        urls = "".join("  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (esc(self.url(p)), d) for p, d in self.pages)
        write(os.path.join(DIST, "sitemap.xml"), '<?xml version="1.0" encoding="UTF-8"?>\n'
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % urls)

    def rss_feed(self):
        items = []
        for n in self.notes:
            link = self.url("/notes/%s/" % n["slug"])
            items.append(
                "    <item>\n"
                "      <title>%s</title>\n"
                "      <link>%s</link>\n"
                "      <guid>%s</guid>\n"
                "      <pubDate>%s</pubDate>\n"
                "      <description>%s</description>\n"
                "    </item>" % (
                    esc(n["title"]), esc(link), esc(link),
                    rfc822_date(n["date"]), esc(n.get("summary", n["title"]))
                )
            )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
            '  <channel>\n'
            '    <title>%s | Notes</title>\n'
            '    <link>%s</link>\n'
            '    <description>%s</description>\n'
            '    <language>en</language>\n'
            '    <atom:link href="%s" rel="self" type="application/rss+xml"/>\n'
            '%s\n'
            '  </channel>\n'
            '</rss>\n' % (
                esc(self.me["name"]), esc(self.url("/notes/")),
                esc(self.me["bio"]), esc(self.url("/feed.xml")),
                "\n".join(items),
            )
        )
        write(os.path.join(DIST, "feed.xml"), xml)

    def github_readme(self):
        me, links = self.me, self.links
        social = " · ".join(["[website](%s)" % links["website"], "[hire](%s)" % self.url("/hire/"),
                             "[linkedin](%s)" % links["linkedin"], "[orcid](%s)" % links["orcid"],
                             "[olympus labs](%s)" % links["company"], "[email](mailto:%s)" % links["email"]])

        def line(item, extras):
            more = ", ".join("[%s](%s)" % (l, h) for l, h in extras if h)
            return "- **[%s](%s)**: %s%s" % (item["title"], item["url"], item["blurb"], " (%s)" % more if more else "")

        eng = [line(e, [("data" if (e.get("repo") or "").endswith("-data") else "code",
                         e.get("repo") if e.get("repo") != e["url"] else None), ("mcp", e.get("mcp_repo"))])
               for e in self.p["engineering"] if e.get("github_readme")]
        res = [line(r, [("code", r.get("repo") if r.get("repo") != r["url"] else None)]
                    + [(u["label"], u["url"]) for u in (r.get("upstream_links") or []) if u["url"] != r["url"]])
               for r in self.p["research"] if r.get("github_readme")]
        text = """<!-- Generated from data/profile.yaml by the site build. Edit there, not here. -->

### About me

{bio}

{social}

### Research and engineering

{focus}

### Some projects

**Engineering**

{eng}

**Research**

{res}

More work, notes, and live demos at **[{domain}]({url})**.
""".format(bio=me["github_bio"], social=social, focus="\n".join("- %s" % f for f in self.p["focus_areas"]),
           eng="\n".join(eng), res="\n".join(res), domain=me["domain"], url=me["url"])
        write(os.path.join(DIST, "GITHUB_README.md"), text)

    def assets(self):
        shutil.copytree(PUBLIC, DIST, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".DS_Store"))
        write(os.path.join(DIST, "favicon.svg"), FAVICON)
        digest = hashlib.sha1()
        for name in ("styles.css", "app.js"):
            with open(os.path.join(PUBLIC, name), "rb") as fh:
                digest.update(fh.read())
        self.v = digest.hexdigest()[:10]

    def build(self):
        if os.path.isdir(DIST):
            shutil.rmtree(DIST)
        os.makedirs(DIST)
        self.assets()
        self.home()
        self.research()
        self.engineering()
        self.notes_pages()
        self.hire()
        self.not_found()
        self.shortlinks()
        self.robots_and_sitemap()
        self.rss_feed()
        self.llms_txt()
        self.github_readme()


# A serif S set on the paper ground with a vermilion footnote point.
FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" rx="14" fill="#F6F3EC"/>
<text x="29" y="47" text-anchor="middle" font-family="Newsreader, Georgia, 'Times New Roman', serif" font-size="46" fill="#151513">S</text>
<circle cx="49" cy="17" r="5" fill="#B5492B"/>
</svg>
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def check_dashes():
    bad = []
    for base, _dirs, files in os.walk(DIST):
        for name in files:
            path = os.path.join(base, name)
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except UnicodeDecodeError:
                continue
            for no, line in enumerate(text.splitlines(), 1):
                if any(d in line for d in FORBIDDEN):
                    bad.append("%s:%d" % (os.path.relpath(path, ROOT), no))
    if bad:
        raise SystemExit("en/em dash found:\n  " + "\n  ".join(bad))


def main():
    site = Site(load_profile(), load_notes())
    site.build()
    check_dashes()
    count = sum(len(f) for _b, _d, f in os.walk(DIST))
    print("built %d files into dist/ (%d notes, %d pages in sitemap)" % (count, len(site.notes), len(site.pages)))


if __name__ == "__main__":
    main()
