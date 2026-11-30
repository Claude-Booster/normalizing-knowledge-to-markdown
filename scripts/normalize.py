"""Reference normaliser for normalizing-knowledge-to-markdown.

Deterministic, stdlib only, read-only. Detection patterns live in
data/patterns.json. Usage: python -B normalize.py <path> [--report]
Prints normalized Markdown (default) or the JSON run report (--report).
The skill itself runs without a shell; this helper is the executable
specification that the test suite checks the rules against.
"""
import hashlib
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "0.1.0"
PATTERNS = json.loads((ROOT / "data" / "patterns.json").read_text(encoding="utf-8"))

BLOCK_TAGS = {"p", "div", "section", "article", "header", "footer", "main", "aside", "figure", "tr_"}
END_KIND = {"h1": "h", "h2": "h", "h3": "h", "h4": "h", "h5": "h", "h6": "h", "li": "li", "a": "a",
            "strong": "b", "b": "b", "em": "i", "i": "i", "code": "code", "pre": "pre",
            "blockquote": "bq", "td": "cell", "th": "cell"}


class GuardError(Exception):
    """Input rejected (fail closed)."""


def decode_bytes(raw):
    """Return (text, notes). Binary input is rejected; bad UTF-8 is replaced and noted."""
    if len(raw) > PATTERNS["max_bytes"]:
        raise GuardError("input exceeds size cap of %d bytes" % PATTERNS["max_bytes"])
    if b"\x00" in raw[:8192]:
        raise GuardError("binary content (NUL bytes); convert to text first")
    try:
        return raw.decode("utf-8-sig"), []
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace"), ["decoded_lossy"]


def detect_type(name, text):
    ext = Path(name).suffix.lower()
    if ext in (".html", ".htm", ".xhtml"):
        return "html"
    if ext in (".md", ".markdown"):
        return "markdown"
    if ext == ".txt":
        return "text"
    head = text[:2000].lower()
    if re.search(r"<(html|body|div|p|h[1-6]|table|ul|ol)[\s>]", head):
        return "html"
    return "markdown" if re.search(r"^#{1,6}\s", text, flags=re.M) else "text"


def blocked_scheme(url):
    """Return the blocked URL scheme of url (case, entity, hidden and control chars ignored), else ''."""
    probe = re.sub(PATTERNS["hidden_chars_class"], "", html.unescape(url))
    probe = re.sub(r"[\x00-\x20]", "", probe).lstrip("<").lower()
    m = re.match(r"^([a-z][a-z0-9+.-]*):", probe)
    return m.group(1) if m and m.group(1) in PATTERNS["blocked_url_schemes"] else ""


def strip_hidden(text, stats):
    n = len(re.findall(PATTERNS["hidden_chars_class"], text))
    if n:
        stats["hidden_chars_removed"] += n
        text = re.sub(PATTERNS["hidden_chars_class"], "", text)
    return text


class _Conv(HTMLParser):
    """Minimal HTML to Markdown converter. Drops active and head content."""

    def __init__(self, stats, warnings):
        super().__init__(convert_charrefs=True)
        self.stats = stats
        self.warnings = warnings
        self.bufs = [[]]
        self.marks = []
        self.lists = []
        self.skip_tag = None
        self.skip_depth = 0
        self.pre = False
        self.row = []
        self.first_row = True
        self.in_title = False
        self.title = ""

    def emit(self, s):
        self.bufs[-1].append(s)

    def push(self, kind, extra=None):
        self.marks.append((kind, extra))
        self.bufs.append([])

    def pop(self):
        kind, extra = self.marks.pop()
        return kind, extra, "".join(self.bufs.pop())

    def handle_comment(self, data):
        self.stats["comments_removed"] += 1

    def handle_data(self, data):
        if self.in_title:
            self.title += data
            return
        if self.skip_tag:
            return
        if self.pre:
            self.emit(data)
            return
        data = re.sub(r"\s+", " ", data)
        tail = self.bufs[-1][-1] if self.bufs[-1] else "\n"
        self.emit(data.lstrip() if tail.endswith("\n") else data)

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
            return
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth += 1
            return
        attrs = dict(attrs)
        self.stats["event_handlers_removed"] += sum(1 for k in attrs if k.startswith("on"))
        if tag in PATTERNS["dropped_elements"]:
            self.skip_tag, self.skip_depth = tag, 1
            self.stats["elements_removed"] += 1
            return
        if len(tag) == 2 and tag[0] == "h" and tag[1] in "123456":
            self.push("h", int(tag[1]))
        elif tag in BLOCK_TAGS:
            self.emit("\n\n")
        elif tag == "br":
            self.emit("\n")
        elif tag == "hr":
            self.emit("\n\n---\n\n")
        elif tag in ("ul", "ol"):
            if not self.lists:
                self.emit("\n")
            self.lists.append([tag, 0])
        elif tag == "li":
            self.push("li", max(len(self.lists) - 1, 0))
        elif tag == "a":
            self.push("a", attrs.get("href"))
        elif tag == "img":
            src, alt = attrs.get("src") or "", attrs.get("alt") or ""
            if src and blocked_scheme(src):
                self.stats["links_unsafe_removed"] += 1
                self.warnings.append({"code": "link_blocked", "detail": "scheme " + blocked_scheme(src)})
            elif src:
                self.emit("![%s](%s)" % (alt, src))
        elif tag in ("strong", "b"):
            self.push("b")
        elif tag in ("em", "i"):
            self.push("i")
        elif tag == "code" and not self.pre:
            self.push("code")
        elif tag == "pre":
            self.push("pre")
            self.pre = True
        elif tag == "blockquote":
            self.push("bq")
        elif tag == "table":
            self.emit("\n\n")
            self.first_row = True
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.push("cell")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
            return
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth == 0:
                    self.skip_tag = None
            return
        if tag in BLOCK_TAGS or tag == "table":
            if tag == "table":
                self.flush_row()
            self.emit("\n\n")
        elif tag in ("ul", "ol") and self.lists:
            self.lists.pop()
            if not self.lists:
                self.emit("\n\n")
        elif tag == "tr":
            self.flush_row()
        elif tag in END_KIND and any(m[0] == END_KIND[tag] for m in self.marks):
            while self.marks[-1][0] != END_KIND[tag]:
                self.close_mark()
            self.close_mark()

    def close_mark(self):
        kind, extra, text = self.pop()
        t = text.strip()
        if kind == "h":
            if t:
                self.emit("\n\n%s %s\n\n" % ("#" * extra, re.sub(r"\s+", " ", t)))
        elif kind == "li":
            if t:
                ordered = self.lists and self.lists[-1][0] == "ol"
                if self.lists:
                    self.lists[-1][1] += 1
                prefix = ("%d. " % self.lists[-1][1]) if ordered else "- "
                self.emit("\n" + "  " * extra + prefix + t)
        elif kind == "a":
            href = (extra or "").strip()
            scheme = blocked_scheme(href)
            if scheme:
                self.stats["links_unsafe_removed"] += 1
                self.warnings.append({"code": "link_blocked", "detail": "scheme " + scheme})
            elif extra is not None and not href:
                self.warnings.append({"code": "link_empty_target", "detail": t[:40]})
            if href and not scheme:
                href = href.replace(" ", "%20").replace("(", "%28").replace(")", "%29")
                self.emit("[%s](%s)" % (t, href))
            else:
                self.emit(text)
        elif kind == "b":
            self.emit("**%s**" % t if t else "")
        elif kind == "i":
            self.emit("*%s*" % t if t else "")
        elif kind == "code":
            self.emit("`%s`" % t if t else "")
        elif kind == "pre":
            self.pre = False
            self.emit("\n\n```\n%s\n```\n\n" % text.strip("\n"))
        elif kind == "bq":
            self.emit("\n\n" + "\n".join("> " + ln for ln in t.splitlines()) + "\n\n")
        elif kind == "cell":
            self.row.append(re.sub(r"\s+", " ", t).replace("|", "\\|"))

    def flush_row(self):
        if self.row:
            self.emit("\n| " + " | ".join(self.row) + " |")
            if self.first_row:
                self.emit("\n|" + " --- |" * len(self.row))
                self.first_row = False
            self.row = []

    def result(self):
        while self.marks:
            self.close_mark()
        self.flush_row()
        return "".join(self.bufs[0])


def html_to_md(text, stats, warnings):
    conv = _Conv(stats, warnings)
    conv.feed(text)
    conv.close()
    return conv.result(), re.sub(r"\s+", " ", conv.title).strip()


def split_fences(text):
    """Return [(is_fence, chunk)] so rules never touch fenced code."""
    out, cur, fenced, marker = [], [], False, ""
    for line in text.split("\n"):
        m = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if m and not fenced:
            if cur:
                out.append((False, "\n".join(cur)))
            cur, fenced, marker = [line], True, m.group(1)[0] * 3
        elif fenced and line.strip().startswith(marker):
            cur.append(line)
            out.append((True, "\n".join(cur)))
            cur, fenced = [], False
        else:
            cur.append(line)
    if cur:
        out.append((fenced, "\n".join(cur)))
    return out


def map_plain(text, fn):
    return "\n".join(fn(c) if not f else c for f, c in split_fences(text))


def strip_active(text, stats):
    text = strip_hidden(text, stats)

    def plain(chunk):
        chunk, c = re.subn(PATTERNS["html_comment"], "", chunk)
        stats["comments_removed"] += c
        for tag in PATTERNS["dropped_elements"]:
            chunk, c = re.subn(r"<%s\b[^>]*>[\s\S]*?</%s\s*>" % (tag, tag), "", chunk, flags=re.I)
            stats["elements_removed"] += c
            chunk, c = re.subn(r"</?%s\b[^>]*>" % tag, "", chunk, flags=re.I)
            stats["elements_removed"] += c
        chunk, c = re.subn(PATTERNS["event_handler_attr"], "", chunk, flags=re.I)
        stats["event_handlers_removed"] += c
        return chunk

    return map_plain(text, plain)


def prep_text(text, stats):
    """Wiki headings, wiki links, slide markers (plain-text and wiki exports)."""
    def plain(chunk):
        lines = []
        for ln in chunk.split("\n"):
            m = re.match(PATTERNS["wiki_heading"], ln)
            if m:
                ln = "#" * len(m.group(1)) + " " + m.group(2)
            else:
                m = re.match(PATTERNS["slide_marker"], ln.strip())
                if m:
                    title = m.group(2).strip()
                    ln = "## Slide %s%s" % (m.group(1), (": " + title) if title else "")
            lines.append(ln)
        chunk = "\n".join(lines)

        def wl(m):
            stats["wiki_links_converted"] += 1
            target = m.group(1).strip().replace(" ", "-") + ".md"
            return "[%s](%s)" % ((m.group(2) or m.group(1)).strip(), target)

        return re.sub(PATTERNS["wiki_link"], wl, chunk)

    return map_plain(text, plain)


def fix_links(text, stats, warnings):
    # No "[" inside the label, so a run of brackets fails fast (linear time); nested-bracket
    # labels are handled by strip_targets below.
    start = r"(!?)\[([^\[\]\n]{0,500})\]\("
    max_url = 2000

    def block(scheme):
        stats["links_unsafe_removed"] += 1
        warnings.append({"code": "link_blocked", "detail": "scheme " + scheme})

    def decide(m, inner):
        bang, label = m.group(1), m.group(2)
        parts = inner.strip().split(None, 1)
        url = parts[0] if parts else ""
        scheme = blocked_scheme(inner)
        if scheme:
            block(scheme)
            return label if not bang else ""
        if not url:
            warnings.append({"code": "link_empty_target", "detail": label[:40]})
            return label
        if not label.strip() and not bang:
            warnings.append({"code": "link_empty_text", "detail": url[:60]})
        sm = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):", url)
        if sm and sm.group(1).lower() in PATTERNS["insecure_url_schemes"]:
            warnings.append({"code": "link_insecure_scheme", "detail": url[:60]})
        return None

    def inline(chunk):
        out, pos = [], 0
        for m in re.finditer(start, chunk):
            if m.start() < pos:
                continue
            i, depth = m.end(), 1
            while i < len(chunk) and i - m.end() < max_url and chunk[i] != "\n":
                if chunk[i] == "(":
                    depth += 1
                elif chunk[i] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            if depth != 0:
                # Unclosed: still never leave a blocked-scheme target behind.
                rest = chunk[m.end():].split("\n", 1)[0]
                scheme = blocked_scheme(rest)
                if scheme:
                    block(scheme)
                    tok = re.match(r"\S*", rest.lstrip()).group(0)
                    out.append(chunk[pos:m.start()])
                    out.append("" if m.group(1) else m.group(2))
                    pos = m.end() + len(rest) - len(rest.lstrip()) + len(tok)
                continue
            new = decide(m, chunk[m.end():i])
            out.append(chunk[pos:m.start()])
            out.append(new if new is not None else chunk[m.start():i + 1])
            pos = i + 1
        out.append(chunk[pos:])
        return "".join(out)

    def refdef(m):
        scheme = blocked_scheme(m.group(2))
        if scheme:
            block(scheme)
            return ""
        return m.group(0)

    def attr(m):
        scheme = blocked_scheme(m.group(2).strip("\"'"))
        if scheme:
            block(scheme)
            return ""
        return m.group(0)

    def strip_targets(chunk):
        """Class-wide rule: a link-target opener followed by a blocked scheme is cut, wherever the
        link text started (nested or escaped brackets, text over several lines, any container)."""
        out, pos = [], 0
        for m in re.finditer(r"\]\(", chunk):
            if m.start() < pos:
                continue
            if not blocked_scheme(chunk[m.end():m.end() + 300]):
                continue
            rest = chunk[m.end():m.end() + max_url]
            scheme = blocked_scheme(rest)
            if not scheme:
                continue
            depth, i = 1, 0
            while i < len(rest):
                c = rest[i]
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        break
                elif c == "\n" and rest[i + 1:i + 2] == "\n":
                    break
                i += 1
            if depth == 0:
                end = m.end() + i + 1
            else:
                lead = len(rest) - len(rest.lstrip())
                end = m.end() + lead + len(re.match(r"\S*", rest[lead:]).group(0))
            seg = chunk[pos:m.start()]
            opener, depth_b = -1, 0
            for k in range(len(seg) - 1, max(len(seg) - 501, -1), -1):
                backslashes = len(seg[:k]) - len(seg[:k].rstrip("\\"))
                if backslashes % 2:
                    continue
                if seg[k] == "]":
                    depth_b += 1
                elif seg[k] == "[":
                    if depth_b == 0:
                        opener = k
                        break
                    depth_b -= 1
            if opener >= 0:
                cut = opener - 1 if opener > 0 and seg[opener - 1] == "!" else opener
                seg = seg[:cut] + seg[opener + 1:]
            else:
                seg += "]"
            out.append(seg)
            pos = end
            block(scheme)
        out.append(chunk[pos:])
        return "".join(out)

    def refdef_any(m):
        scheme = blocked_scheme(m.group(1))
        if scheme:
            block(scheme)
            return "]"
        return m.group(0)

    def attr_any(m):
        val = m.group(2).strip("\"'")
        parts = [val] + [p.strip() for p in val.split(",")]
        parts += [p.split(None, 1)[0] for p in parts[1:] if p.split()]
        for p in parts:
            scheme = blocked_scheme(p)
            if scheme:
                block(scheme)
                return ""
        return m.group(0)

    def plain(chunk):
        chunk = strip_targets(chunk)
        chunk = re.sub(r"\]:\s*(<?[^\s>]+)", refdef_any, chunk)
        chunk = inline(chunk)
        chunk = re.sub(r"(?m)^(\s{0,3}\[[^\]\n]{1,200}\]:\s*)(\S+)(.*)$", refdef, chunk)
        chunk = re.sub(r"(?i)\b(href|src|srcset|action|formaction|poster|xlink:href|data)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)",
                       attr_any, chunk)
        blocked = "|".join(PATTERNS["blocked_url_schemes"])
        chunk, c = re.subn(r"(?i)<(?:%s):[^>\n]*>" % blocked, "", chunk)
        if c:
            stats["links_unsafe_removed"] += c
            warnings.extend({"code": "link_blocked", "detail": "autolink"} for _ in range(c))
        return chunk

    return map_plain(text, plain)


def fix_headings(lines, title_hint, stats):
    """Setext to ATX, single H1, no skipped levels. Returns (lines, title)."""
    work, fenced, i = [], False, 0
    while i < len(lines):
        ln = lines[i]
        if re.match(r"^\s{0,3}(`{3,}|~{3,})", ln):
            fenced = not fenced
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if (not fenced and ln.strip() and not re.match(r"^\s*([#>|*+-]|\d+\.)", ln)
                and (i == 0 or not lines[i - 1].strip())
                and re.match(r"^(=+|-+)\s*$", nxt) and len(nxt.strip()) >= 2):
            work.append(("#" if nxt.strip()[0] == "=" else "##") + " " + ln.strip())
            stats["setext_converted"] += 1
            i += 2
            continue
        work.append(ln)
        i += 1
    idx, fenced = [], False
    for n, ln in enumerate(work):
        if re.match(r"^\s{0,3}(`{3,}|~{3,})", ln):
            fenced = not fenced
        m = None if fenced else re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", ln)
        if m and m.group(2):
            idx.append((n, len(m.group(1)), m.group(2)))
    first_is_h1 = bool(idx) and idx[0][1] == 1
    title = idx[0][2] if first_is_h1 else title_hint
    # Parent of a heading is the nearest earlier heading with a smaller original level.
    stack = [(0, 1)]
    for k, (n, lvl, txt) in enumerate(idx):
        if k == 0 and first_is_h1:
            continue
        while len(stack) > 1 and stack[-1][0] >= lvl:
            stack.pop()
        new = min(stack[-1][1] + 1, 6)
        stack.append((lvl, new))
        if new != lvl:
            stats["headings_adjusted"] += 1
        work[n] = "#" * new + " " + txt
    if not first_is_h1:
        work = ["# " + title, ""] + work
    return work, title


def dedupe_blocks(lines, stats):
    blocks, cur, fenced = [], [], False
    for ln in lines:
        if re.match(r"^\s{0,3}(`{3,}|~{3,})", ln):
            fenced = not fenced
        if not ln.strip() and not fenced:
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    seen, kept = set(), []
    for b in blocks:
        first = b[0].lstrip()
        key = re.sub(r"\s+", " ", " ".join(b)).strip().lower()
        plain = not first.startswith(("#", "```", "~~~", "|", "- ", "* ", "> ")) and not re.match(r"\d+\. ", first)
        if plain and len(key) >= PATTERNS["min_dedupe_chars"]:
            if key in seen:
                stats["duplicates_removed"] += 1
                continue
            seen.add(key)
        kept.append(b)
    return kept


def clean_markdown(text, name, stats, warnings, hint=""):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    title_hint = hint
    extras = {}
    fm = re.match(r"^---\n([\s\S]*?)\n---\n", text)
    if fm:
        t = re.search(r"^title:\s*(.+)$", fm.group(1), flags=re.M)
        title_hint = t.group(1).strip().strip("\"'") if t else ""
        for key in ("owner", "updated"):
            k = re.search(r"^%s:\s*(.+)$" % key, fm.group(1), flags=re.M)
            if k and k.group(1).strip().strip("\"'"):
                extras[key] = strip_hidden(k.group(1).strip().strip("\"'"), stats)
        text = text[fm.end():]
        warnings.append({"code": "front_matter_replaced", "detail": "existing block rebuilt"})
    title_hint = strip_hidden(title_hint, stats)
    text = strip_active(text, stats)
    text = fix_links(text, stats, warnings)
    text = map_plain(text, lambda c: c.replace("\t", "    "))
    lines = [ln.rstrip() for ln in text.split("\n")]
    fallback = title_hint or Path(name).stem.replace("-", " ").replace("_", " ") or "Untitled"
    lines, title = fix_headings(lines, fallback, stats)
    blocks = dedupe_blocks(lines, stats)
    body = "\n\n".join("\n".join(b) for b in blocks).strip() + "\n"
    return body, title, extras


def scan_injection(body, warnings):
    for n, ln in enumerate(body.split("\n"), 1):
        for pat in PATTERNS["injection_phrases"]:
            if re.search(pat, ln):
                warnings.append({"code": "instruction_like_text", "detail": "line %d kept as data" % n})
                break


def normalize(raw, name):
    """Return (markdown_with_front_matter, report). Raises GuardError on bad input."""
    text, notes = decode_bytes(raw)
    stats = {k: 0 for k in ("comments_removed", "elements_removed", "event_handlers_removed",
                            "hidden_chars_removed", "links_unsafe_removed", "setext_converted",
                            "headings_adjusted", "duplicates_removed", "wiki_links_converted")}
    warnings = [{"code": n, "detail": "input was not valid UTF-8"} for n in notes]
    stype = detect_type(name, text)
    if stype == "html":
        text, hint = html_to_md(text, stats, warnings)
    else:
        text, hint = prep_text(text, stats), ""
    body, title, extras = clean_markdown(text, name, stats, warnings, hint)
    scan_injection(body, warnings)
    words = len(body.split())
    sha = hashlib.sha256(raw).hexdigest()[:12]
    fm = ["---", "title: " + json.dumps(title, ensure_ascii=False),
          "source: " + json.dumps(Path(name).name, ensure_ascii=False),
          "source_type: " + stype,
          "source_sha256: " + sha,
          "normalized_with: normalizing-knowledge-to-markdown " + VERSION,
          "word_count: %d" % words,
          "warnings: %d" % len(warnings)]
    fm += ["%s: %s" % (k, json.dumps(v, ensure_ascii=False)) for k, v in extras.items()]
    fm += ["---", ""]
    report = {"source": Path(name).name, "source_type": stype, "source_sha256": sha,
              "title": title, "word_count": words, "stats": stats, "warnings": warnings}
    return "\n".join(fm) + "\n" + body, report


def main(argv):
    args = argv[1:]
    want_report = "--report" in args
    args = [a for a in args if a != "--report"]
    if len(args) != 1:
        sys.stderr.write("usage: normalize.py <path> [--report]\n")
        return 2
    path = Path(args[0])
    if not path.is_file():
        sys.stderr.write("guard: not a readable file\n")
        return 2
    try:
        md, report = normalize(path.read_bytes(), path.name)
    except (GuardError, OSError) as exc:
        sys.stderr.write("guard: %s\n" % exc)
        return 2
    sys.stdout.buffer.write((json.dumps(report, indent=2) + "\n" if want_report else md).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
