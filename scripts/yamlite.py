"""Tiny YAML-subset loader used when PyYAML is not installed.

Covers what data/profile.yaml and note frontmatter use: nested block mappings,
block sequences (including sequences of mappings), folded (>) and literal (|)
block scalars, flow sequences ([a, b]), single/double quoted scalars, comments,
null, booleans and integers. Anything fancier should go through PyYAML.
"""

import re

_INT = re.compile(r"^[-+]?\d+$")


class YamlLiteError(ValueError):
    pass


def _strip_comment(text):
    quote = None
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i].rstrip()
    return text.rstrip()


def _scalar(raw):
    raw = raw.strip()
    if raw == "":
        return None
    if raw[0] == '"' and raw[-1] == '"' and len(raw) >= 2:
        body = raw[1:-1]
        return (body.replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t")
                .replace("\\\\", "\\"))
    if raw[0] == "'" and raw[-1] == "'" and len(raw) >= 2:
        return raw[1:-1].replace("''", "'")
    if raw[0] == "[" and raw[-1] == "]":
        inner = raw[1:-1].strip()
        return [] if not inner else [_scalar(p) for p in _split_flow(inner)]
    if raw in ("~", "null", "Null", "NULL"):
        return None
    if raw in ("true", "True", "TRUE"):
        return True
    if raw in ("false", "False", "FALSE"):
        return False
    if _INT.match(raw):
        return int(raw)
    return raw


def _split_flow(inner):
    parts, buf, quote = [], "", None
    for ch in inner:
        if quote:
            buf += ch
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf += ch
        elif ch == ",":
            parts.append(buf)
            buf = ""
        else:
            buf += ch
    parts.append(buf)
    return [p.strip() for p in parts]


def _split_key(text):
    quote = None
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == ":" and (i + 1 == len(text) or text[i + 1] in " \t"):
            return _scalar(text[:i]), text[i + 1:].strip()
    return None, None


class _Parser:
    def __init__(self, source):
        self.raw = source.replace("\t", "    ").split("\n")
        # Structural lines: (raw_index, indent, text) with comments and blanks removed.
        self.lines = []
        for idx, line in enumerate(self.raw):
            text = _strip_comment(line)
            if text.strip() == "" or text.strip() == "---":
                continue
            indent = len(text) - len(text.lstrip(" "))
            self.lines.append([idx, indent, text.strip()])
        self.pos = 0

    def peek(self):
        return self.lines[self.pos] if self.pos < len(self.lines) else None

    def parse(self):
        first = self.peek()
        if first is None:
            return None
        value = self.block(first[1])
        if self.peek() is not None:
            raise YamlLiteError("unexpected content at line %d" % (self.peek()[0] + 1))
        return value

    def block(self, indent):
        line = self.peek()
        if line[2] == "-" or line[2].startswith("- "):
            return self.sequence(indent)
        return self.mapping(indent)

    def sequence(self, indent):
        items = []
        while True:
            line = self.peek()
            if line is None or line[1] != indent or not (line[2] == "-" or line[2].startswith("- ")):
                return items
            rest = line[2][1:].strip()
            if rest == "":
                self.pos += 1
                nxt = self.peek()
                items.append(self.block(nxt[1]) if nxt and nxt[1] > indent else None)
                continue
            key, _ = _split_key(rest)
            if key is not None and not rest.startswith(("'", '"', "[")):
                # "- key: value" opens a mapping whose column is where "key" starts.
                line[1] = indent + (len(line[2]) - len(rest))
                line[2] = rest
                items.append(self.mapping(line[1]))
            else:
                self.pos += 1
                items.append(_scalar(rest))

    def mapping(self, indent):
        result = {}
        while True:
            line = self.peek()
            if line is None or line[1] != indent:
                return result
            if line[2].startswith("- "):
                raise YamlLiteError("sequence item in mapping at line %d" % (line[0] + 1))
            key, rest = _split_key(line[2])
            if key is None:
                raise YamlLiteError("expected 'key: value' at line %d" % (line[0] + 1))
            self.pos += 1
            if rest and rest[0] in ">|":
                result[key] = self.block_scalar(line[0], indent, rest)
            elif rest:
                result[key] = _scalar(rest)
            else:
                nxt = self.peek()
                if nxt and nxt[1] > indent:
                    result[key] = self.block(nxt[1])
                elif nxt and nxt[1] == indent and (nxt[2] == "-" or nxt[2].startswith("- ")):
                    result[key] = self.sequence(indent)
                else:
                    result[key] = None

    def block_scalar(self, raw_index, parent_indent, header):
        style, chomp = header[0], header[1:2]
        body, j = [], raw_index + 1
        while j < len(self.raw):
            line = self.raw[j].replace("\t", "    ")
            if line.strip() and len(line) - len(line.lstrip(" ")) <= parent_indent:
                break
            body.append(line)
            j += 1
        while self.pos < len(self.lines) and self.lines[self.pos][0] < j:
            self.pos += 1
        while body and not body[-1].strip():
            body.pop()
        if not body:
            return ""
        cut = min(len(l) - len(l.lstrip(" ")) for l in body if l.strip())
        body = [l[cut:] if l.strip() else "" for l in body]
        if style == "|":
            text = "\n".join(body)
        else:
            paragraphs, current = [], []
            for l in body:
                if l == "":
                    paragraphs.append(" ".join(current))
                    current = []
                else:
                    current.append(l)
            paragraphs.append(" ".join(current))
            text = "\n".join(paragraphs)
        return text if chomp == "-" else text + "\n"


def load(source):
    return _Parser(source).parse()
