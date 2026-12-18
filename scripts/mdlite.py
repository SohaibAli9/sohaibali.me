"""Small, dependency-free Markdown renderer for content/notes.

Supports: ATX headings, paragraphs, **bold**, *italic*, [links](url), ![images](src),
`inline code`, fenced code blocks, ordered/unordered (nested) lists, blockquotes,
and horizontal rules. Output is escaped HTML.
"""

import html
import re

_FENCE = re.compile(r"^(```|~~~)\s*([\w+-]*)\s*$")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_UL = re.compile(r"^( {0,3})([-*+])\s+(.*)$")
_OL = re.compile(r"^( {0,3})(\d{1,9})[.)]\s+(.*)$")
_HR = re.compile(r"^ {0,3}([-*_])( *\1){2,}\s*$")


def slugify(text):
    text = re.sub(r"<[^>]+>", "", text).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "section"


def _attr(value):
    return html.escape(value, quote=True)


def inline(text):
    codes = []

    def keep_code(match):
        codes.append("<code>%s</code>" % html.escape(match.group(2)))
        return "\x00%d\x00" % (len(codes) - 1)

    text = re.sub(r"(`+)(.+?)\1", keep_code, text)
    text = html.escape(text, quote=False)

    def image(match):
        return '<img src="%s" alt="%s" loading="lazy">' % (_attr(html.unescape(match.group(2))),
                                                           _attr(html.unescape(match.group(1))))

    def link(match):
        href = html.unescape(match.group(2))
        external = href.startswith(("http://", "https://"))
        rel = ' rel="noopener"' if external else ""
        return '<a href="%s"%s>%s</a>' % (_attr(href), rel, match.group(1))

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", image, text)
    text = re.sub(r"\[((?:[^\[\]]|\x00\d+\x00)+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"&lt;(https?://[^\s&]+)&gt;",
                  lambda m: '<a href="%s" rel="noopener">%s</a>' % (m.group(1), m.group(1)), text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w_])__(.+?)__(?![\w_])", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\*\w])\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


def _indent_of(line):
    return len(line) - len(line.lstrip(" "))


def _blocks(lines, heading_offset):
    out, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue

        fence = _FENCE.match(line.strip())
        if fence:
            marker, lang = fence.group(1), fence.group(2)
            body, i = [], i + 1
            while i < n and lines[i].strip() != marker:
                body.append(lines[i])
                i += 1
            i += 1
            cls = ' class="language-%s"' % _attr(lang) if lang else ""
            out.append("<pre><code%s>%s</code></pre>" % (cls, html.escape("\n".join(body))))
            continue

        heading = _HEADING.match(line)
        if heading:
            level = min(6, len(heading.group(1)) + heading_offset)
            content = inline(heading.group(2))
            out.append('<h%d id="%s">%s</h%d>' % (level, slugify(content), content, level))
            i += 1
            continue

        if _HR.match(line):
            out.append("<hr>")
            i += 1
            continue

        if line.lstrip().startswith(">"):
            quoted = []
            while i < n and lines[i].lstrip().startswith(">"):
                stripped = lines[i].lstrip()[1:]
                quoted.append(stripped[1:] if stripped.startswith(" ") else stripped)
                i += 1
            out.append("<blockquote>%s</blockquote>" % "\n".join(_blocks(quoted, heading_offset)))
            continue

        if _UL.match(line) or _OL.match(line):
            html_list, i = _list(lines, i, heading_offset)
            out.append(html_list)
            continue

        para = []
        while i < n and lines[i].strip() and not (
            _FENCE.match(lines[i].strip()) or _HEADING.match(lines[i]) or _HR.match(lines[i])
            or lines[i].lstrip().startswith(">") or _UL.match(lines[i]) or _OL.match(lines[i])
        ):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(para)))
    return out


def _list(lines, i, heading_offset):
    first = _UL.match(lines[i]) or _OL.match(lines[i])
    ordered = first.re is _OL
    pattern = _OL if ordered else _UL
    base = _indent_of(lines[i])
    start = int(first.group(2)) if ordered else 1
    items, n, loose = [], len(lines), False
    while i < n:
        match = pattern.match(lines[i])
        if not match or _indent_of(lines[i]) != base:
            break
        content_col = len(lines[i]) - len(match.group(3))
        body, i = [match.group(3)], i + 1
        while i < n:
            line = lines[i]
            if not line.strip():
                if i + 1 < n and lines[i + 1].strip() and _indent_of(lines[i + 1]) > base:
                    body.append("")
                    loose = True
                    i += 1
                    continue
                break
            if _indent_of(line) <= base and (pattern.match(line) or _UL.match(line) or _OL.match(line)):
                break
            if _indent_of(line) <= base and not body[-1]:
                break
            body.append(line[content_col:] if _indent_of(line) >= content_col else line.strip())
            i += 1
        items.append(body)
        if i < n and not lines[i].strip() and i + 1 < n and pattern.match(lines[i + 1]) \
                and _indent_of(lines[i + 1]) == base:
            loose = True
            i += 1
    rendered = []
    for body in items:
        blocks = _blocks(body, heading_offset)
        if not loose and blocks and blocks[0].startswith("<p>"):
            blocks[0] = blocks[0][3:-4]
        rendered.append("<li>%s</li>" % "\n".join(blocks))
    tag = "ol" if ordered else "ul"
    start_attr = ' start="%d"' % start if ordered and start != 1 else ""
    return "<%s%s>\n%s\n</%s>" % (tag, start_attr, "\n".join(rendered), tag), i


def render(source, heading_offset=1):
    """Render Markdown to HTML. heading_offset=1 turns '#' into <h2> under a page <h1>."""
    lines = source.replace("\r\n", "\n").replace("\t", "    ").split("\n")
    return "\n".join(_blocks(lines, heading_offset))
