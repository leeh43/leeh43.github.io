#!/usr/bin/env python3
"""Build the site: content/ + theme/ -> dist/. The contract is docs/SPEC.md.

    python tools/build.py [--content DIR] [--out DIR] [--drafts]
    python tools/build.py --new-post "Post title"

The build runs in four steps: load and validate the content, lay out the pages, render every
output in memory, then replace the output directory. Content problems are collected and reported
together, each with the file, the entry and the field. Nothing is written when there are any.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import html
import math
import os
import posixpath
import re
import shutil
import struct
import sys
import time
import traceback
import unicodedata
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    import jinja2
    import markdown
    import yaml
    from markdown.extensions import Extension
    from markdown.extensions.toc import slugify as toc_slugify
    from markdown.preprocessors import Preprocessor
    from markdown.treeprocessors import Treeprocessor
    from markupsafe import Markup
except ImportError as exc:  # pragma: no cover
    sys.exit(f"build: missing dependency ({exc.name}). Run `make setup` first.")

ROOT = Path(__file__).resolve().parent.parent

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
ICONS = ("scholar", "github", "linkedin", "x", "email", "cv", "rss", "link")
PUB_TYPES = ("conference", "journal", "workshop", "preprint", "thesis")
WORDS_PER_MINUTE = 230
RASTER = (".png", ".jpg", ".jpeg", ".gif", ".webp")  # formats that work as a social preview image
# What the build itself writes besides one page per post and the copied assets (SPEC 4).
GENERATED = ("index.html", "blog/index.html", "publications/index.html", "news/index.html", "cv/index.html",
             "404.html", "feed.xml", "sitemap.xml", "robots.txt", "favicon.svg")

# The one third-party request the spec allows (SPEC 2): KaTeX, on posts with `math: true`.
# The hashes are the sha384 digests of the files at these URLs. Change all of it together.
KATEX = {
    "css": "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.css",
    "css_sri": "sha384-WwGtaC6ywCHxA5cstpj/3+xIZvTez8dq2IcBQaXRkenHZ7FVVq1ZROtURwfbtTlG",
    "js": "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.js",
    "js_sri": "sha384-a1WQdjRj162i159OYq041X6I4K8NenkrI09LlPmiHg0YOb7CR+wJOraXwK9abpnE",
}

# Internal URLs travel through Markdown and the templates as "<path from the site root>".
# They become page-relative only when the page they sit on is known (see Build.localize), so a
# macro or a piece of content can be placed on any page without knowing its depth.
URL_OPEN, URL_CLOSE = "", ""
_MARKED = re.compile(f"{URL_OPEN}([^{URL_OPEN}{URL_CLOSE}]*){URL_CLOSE}")
_SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:")
_XML_UNSAFE = re.compile("[^\x09\x0a\x0d\x20-퟿-�\U00010000-\U0010ffff]")


# --------------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------------

def show(path: Path) -> str:
    """A path as the reader of an error message knows it: relative to where they stand."""
    path = Path(path).resolve()
    for base in (Path.cwd().resolve(), ROOT):
        try:
            return path.relative_to(base).as_posix()
        except ValueError:
            continue
    return str(path)


def mark(path: str) -> str:
    """Wraps a path from the site root so that Build.localize can make it relative later."""
    return f"{URL_OPEN}{path}{URL_CLOSE}"


def internal_path(url: str) -> Optional[str]:
    """The path from the site root for an address written in content, or None when the address
    does not point into the site: it has a scheme, is protocol-relative, or is only a fragment.

    SPEC 7.5: an address with a scheme is always external, even when it starts with site.url.
    Other sites can share the origin (project pages on the same GitHub Pages domain), so such an
    address is never rewritten and never checked against this site."""
    url = url.strip()
    if url.startswith("#") or url.startswith("//") or _SCHEME.match(url):
        return None
    while url.startswith("./"):
        url = url[2:]
    return url.lstrip("/")


def split_tail(target: str) -> Tuple[str, str]:
    """Splits "path?query#fragment" into the path and the rest."""
    cut = min((i for i in (target.find("#"), target.find("?")) if i != -1), default=len(target))
    return target[:cut], target[cut:]


def relative_url(target: str, page_dir: str) -> str:
    """The URL of `target` (a path from the site root) as seen from a page inside `page_dir`."""
    path, tail = split_tail(target)
    rel = posixpath.relpath("/" + path, "/" + page_dir)
    if path == "" or path.endswith("/"):
        rel = "./" if rel == "." else rel + "/"
    return rel + tail


def slugify(text: str, limit: int = 60) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) > limit:
        slug = slug[:limit].rsplit("-", 1)[0]
    return slug


def plural(count: int, singular: str, many: Optional[str] = None) -> str:
    return f"{count} {singular if count == 1 else (many or singular + 's')}"


def kind_of(value: Any) -> str:
    """Describes a wrong value in an error message."""
    if value is None:
        return "nothing"
    if isinstance(value, bool):
        return f"the boolean {str(value).lower()} (YAML reads yes, no, on and off as booleans)"
    if isinstance(value, (int, float)):
        return f"the number {value}"
    if isinstance(value, (dt.date, dt.datetime)):
        return f"the date {value}"
    if isinstance(value, str):
        return "the text " + (repr(value) if len(value) <= 60 else repr(value[:57] + "..."))
    if isinstance(value, list):
        return "a list"
    if isinstance(value, dict):
        return "a mapping"
    return type(value).__name__


def label(index: int, title: Any) -> str:
    """Names one entry of a list: its position and, when it has one, its title."""
    if isinstance(title, str) and title.strip():
        title = " ".join(title.split())
        return f'entry {index + 1} ("{title if len(title) <= 60 else title[:57] + "..."}")'
    return f"entry {index + 1}"


class Day:
    """A calendar date known to the day, to the month or only to the year."""

    def __init__(self, year: int, month: Optional[int] = None, day: Optional[int] = None) -> None:
        self.year, self.month, self.day = year, month, day

    @property
    def iso(self) -> str:  # "2026", "2026-09" or "2026-09-25": all valid in <time datetime>
        parts = [f"{self.year:04d}"] + [f"{p:02d}" for p in (self.month, self.day) if p is not None]
        return "-".join(parts)

    @property
    def display(self) -> str:  # "2026", "Sep 2026" or "Sep 25, 2026" (SPEC 5.2)
        if self.month is None:
            return str(self.year)
        if self.day is None:
            return f"{MONTHS[self.month - 1]} {self.year}"
        return f"{MONTHS[self.month - 1]} {self.day}, {self.year}"

    @property
    def key(self) -> Tuple[int, int, int]:
        return (self.year, self.month or 0, self.day or 0)

    def __str__(self) -> str:
        return self.display


_DATE = re.compile(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?\Z")


def parse_day(value: Any, allowed: Sequence[str]) -> Optional[Day]:
    """Reads a date. `allowed` lists the accepted precisions among "year", "month" and "day"."""
    if isinstance(value, dt.datetime):
        value = value.date()
    if isinstance(value, dt.date):
        day = Day(value.year, value.month, value.day)
    elif isinstance(value, int) and not isinstance(value, bool) and 1000 <= value <= 9999:
        day = Day(value)
    elif isinstance(value, str):
        match = _DATE.match(value.strip())
        if not match:
            return None
        year, month, dom = (int(g) if g else None for g in match.groups())
        try:
            dt.date(year, month or 1, dom or 1)
        except ValueError:
            return None
        day = Day(year, month, dom)
    else:
        return None
    precision = "day" if day.day else "month" if day.month else "year"
    return day if precision in allowed else None


# --------------------------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------------------------

class Problems:
    """Collects what is wrong with the content, so that one build reports all of it."""

    def __init__(self) -> None:
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.notes: List[str] = []

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def warn(self, where: str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")

    def note(self, where: str, message: str) -> None:
        self.notes.append(f"{where}: {message}")


class Reader:
    """Typed access to the fields of one YAML mapping. A wrong or missing value is recorded as a
    problem and read as None, so loading continues and every problem is found in one run."""

    def __init__(self, problems: Problems, where: str, data: Any) -> None:
        self.problems, self.where = problems, where
        self.valid = isinstance(data, dict)
        self.data: Dict[Any, Any] = data if self.valid else {}
        self.known: List[str] = []
        if not self.valid:
            problems.error(where, f"expected a mapping of fields, found {kind_of(data)}")

    def error(self, key: str, message: str) -> None:
        self.problems.error(self.where, f'field "{key}": {message}')

    def _value(self, key: str, required: bool, expect: str) -> Any:
        self.known.append(key)
        value = self.data.get(key)
        if isinstance(value, str):
            value = value.strip()
        if value is None or value == "":
            if required and self.valid:
                self.problems.error(self.where, f'missing required field "{key}" (expected {expect})')
            return None
        return value

    def text(self, key: str, expect: str, required: bool = True, max_len: Optional[int] = None,
             choices: Optional[Sequence[str]] = None) -> Optional[str]:
        value = self._value(key, required, expect)
        if value is None:
            return None
        if not isinstance(value, str):
            self.error(key, f"expected {expect}, found {kind_of(value)}. Put the value in quotes")
            return None
        if choices and value not in choices:
            self.error(key, f"expected one of {', '.join(choices)}, found {value!r}")
            return None
        if max_len and len(value) > max_len:
            self.error(key, f"is {len(value)} characters long, at most {max_len} are allowed")
        return value

    def integer(self, key: str, expect: str, required: bool = True, low: int = 0,
                high: Optional[int] = None) -> Optional[int]:
        value = self._value(key, required, expect)
        if value is None:
            return None
        if isinstance(value, str) and value.isdigit():
            value = int(value)
        if isinstance(value, bool) or not isinstance(value, int) or value < low or (high is not None and value > high):
            self.error(key, f"expected {expect}, found {kind_of(value)}")
            return None
        return value

    def flag(self, key: str) -> bool:
        value = self._value(key, False, "true or false")
        if value is None:
            return False
        if not isinstance(value, bool):
            self.error(key, f"expected true or false, found {kind_of(value)}")
            return False
        return value

    def day(self, key: str, expect: str, allowed: Sequence[str], required: bool = True) -> Optional[Day]:
        value = self._value(key, required, expect)
        if value is None:
            return None
        day = parse_day(value, allowed)
        if day is None:
            self.error(key, f"expected {expect}, found {kind_of(value)}")
        return day

    def items(self, key: str, expect: str, required: bool = True, low: int = 0,
              high: Optional[int] = None) -> List[Any]:
        self.known.append(key)
        value = self.data.get(key)
        if value is None:
            if required and self.valid:
                self.problems.error(self.where, f'missing required field "{key}" (expected {expect})')
            return []
        if not isinstance(value, list):
            self.error(key, f"expected {expect}, found {kind_of(value)}")
            return []
        if len(value) < low or (high is not None and len(value) > high):
            self.error(key, f"expected {expect}, found {plural(len(value), 'entry', 'entries')}")
        return value

    def texts(self, key: str, expect: str, required: bool = True, low: int = 0) -> List[str]:
        out = []
        for index, value in enumerate(self.items(key, expect, required, low)):
            if isinstance(value, str) and value.strip():
                out.append(value.strip())
            else:
                self.error(key, f"entry {index + 1}: expected text, found {kind_of(value)}")
        return out

    def mapping(self, key: str, expect: str, required: bool = True) -> Optional["Reader"]:
        self.known.append(key)
        value = self.data.get(key)
        if value is None:
            if required and self.valid:
                self.problems.error(self.where, f'missing required field "{key}" (expected {expect})')
            return None
        joined = f"{self.where}.{key}" if self.where.rsplit(": ", 1)[-1].isidentifier() else f"{self.where}: {key}"
        return Reader(self.problems, joined, value)

    def finish(self) -> None:
        """Reports fields the schema does not know: usually a typing mistake in a field name."""
        for key in self.data:
            if key not in self.known:
                close = difflib.get_close_matches(str(key), self.known, n=1)
                hint = f'did you mean "{close[0]}"?' if close else "allowed: " + ", ".join(self.known)
                self.problems.error(self.where, f'unknown field "{key}" ({hint})')


class _UniqueKeyLoader(yaml.SafeLoader):
    """yaml.safe_load, except that a repeated key is an error instead of a silent overwrite."""


def _mapping(loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False) -> Dict[Any, Any]:
    seen = set()
    for key_node, _ in node.value:
        if isinstance(key_node, yaml.ScalarNode):
            if key_node.value in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f'the key "{key_node.value}" appears twice', key_node.start_mark)
            seen.add(key_node.value)
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)

MISSING = object()


def parse_yaml(text: str, name: str, problems: Problems, first_line: int = 1) -> Any:
    try:
        return yaml.load(text, Loader=_UniqueKeyLoader)
    except yaml.YAMLError as exc:
        mark_ = getattr(exc, "problem_mark", None)
        at = f"line {mark_.line + first_line}, column {mark_.column + 1}: " if mark_ else ""
        problems.error(name, f"{at}invalid YAML: {getattr(exc, 'problem', None) or exc}")
        return MISSING


def read_text(path: Path, problems: Problems) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    except FileNotFoundError:
        problems.error(show(path), "file not found")
    except UnicodeDecodeError as exc:
        problems.error(show(path), f"not valid UTF-8 (byte {exc.start})")
    return None


# --------------------------------------------------------------------------------------------
# Images
# --------------------------------------------------------------------------------------------

def _exif_quarter_turn(tiff: bytes) -> bool:
    """True when the EXIF orientation turns the picture by 90 degrees (values 5 to 8)."""
    if len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return False
    order = "<" if tiff[:2] == b"II" else ">"
    offset = struct.unpack(order + "I", tiff[4:8])[0]
    if offset + 2 > len(tiff):
        return False
    for index in range(struct.unpack(order + "H", tiff[offset:offset + 2])[0]):
        entry = tiff[offset + 2 + 12 * index:offset + 14 + 12 * index]
        if len(entry) == 12 and struct.unpack(order + "H", entry[:2])[0] == 0x0112:
            return struct.unpack(order + "H", entry[8:10])[0] in (5, 6, 7, 8)
    return False


def _jpeg_size(data: bytes) -> Optional[Tuple[int, int]]:
    position, turned = 2, False
    while position + 4 <= len(data):
        if data[position] != 0xFF:
            return None
        marker = data[position + 1]
        if marker == 0xFF:  # fill byte
            position += 1
            continue
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:  # markers without a length
            position += 2
            continue
        length = struct.unpack(">H", data[position + 2:position + 4])[0]
        if marker == 0xE1 and data[position + 4:position + 10] == b"Exif\x00\x00":
            turned = _exif_quarter_turn(data[position + 10:position + 2 + length])
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):  # a start-of-frame marker
            height, width = struct.unpack(">HH", data[position + 5:position + 9])
            return (height, width) if turned else (width, height)
        position += 2 + length
    return None


def _svg_size(data: bytes) -> Optional[Tuple[int, int]]:
    tag = re.search(r"<svg\b[^>]*>", data[:16384].decode("utf-8", "replace"), re.S)
    if not tag:
        return None

    def length(name: str) -> Optional[float]:
        found = re.search(rf'(?<![\w-]){name}\s*=\s*["\']\s*([0-9.]+)(?:px)?\s*["\']', tag.group(0))
        return float(found.group(1)) if found else None

    width, height = length("width"), length("height")
    box = re.search(r'viewBox\s*=\s*["\']\s*[-\d.eE]+[\s,]+[-\d.eE]+[\s,]+([\d.eE]+)[\s,]+([\d.eE]+)', tag.group(0))
    box_w, box_h = (float(box.group(1)), float(box.group(2))) if box else (0.0, 0.0)
    if width and height:
        return round(width), round(height)
    if box_w and box_h:
        if width:
            return round(width), round(width * box_h / box_w)
        if height:
            return round(height * box_w / box_h), round(height)
        return round(box_w), round(box_h)
    return None


def image_size(path: Path) -> Optional[Tuple[int, int]]:
    """Pixel width and height of a PNG, JPEG, GIF, WebP or SVG file, or None."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", data[16:24])
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return struct.unpack("<HH", data[6:10])
        if data[:2] == b"\xff\xd8":
            return _jpeg_size(data)
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            if data[12:16] == b"VP8 ":
                width, height = struct.unpack("<HH", data[26:30])
                return width & 0x3FFF, height & 0x3FFF
            if data[12:16] == b"VP8L":
                bits = struct.unpack("<I", data[21:25])[0]
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            if data[12:16] == b"VP8X":
                return int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1
        if path.suffix.lower() == ".svg" or b"<svg" in data[:16384]:
            return _svg_size(data)
    except struct.error:
        return None
    return None


# --------------------------------------------------------------------------------------------
# HTML fragments
# --------------------------------------------------------------------------------------------

class _StartTags(HTMLParser):
    """Finds the start tags of an HTML fragment and where each one sits in the text."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=False)
        self.found: List[Tuple[int, int, str, Dict[str, Optional[str]]]] = []
        self._text = text
        self._lines = [0] + [m.end() for m in re.finditer("\n", text)]
        self.feed(text)
        self.close()

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        line, column = self.getpos()
        raw = self.get_starttag_text() or ""
        start = self._lines[line - 1] + column
        if raw and self._text.startswith(raw, start):
            self.found.append((start, start + len(raw), tag, dict(attrs)))


def rewrite_tags(text: str, change: Callable[[str, str, Dict[str, Optional[str]]], str]) -> str:
    """Passes every start tag through `change(raw_tag, name, attributes)` and leaves text, code
    and comments exactly as they are. Safer than a regular expression over the whole fragment."""
    out, position = [], 0
    for start, end, tag, attrs in _StartTags(text).found:
        out.append(text[position:start])
        out.append(change(text[start:end], tag, attrs))
        position = end
    out.append(text[position:])
    return "".join(out)


def add_attributes(raw_tag: str, extra: str) -> str:
    close = "/>" if raw_tag.endswith("/>") else ">"
    return raw_tag[:-len(close)].rstrip() + extra + (" />" if close == "/>" else ">")


def board_cover(body: Markup) -> Optional[Dict[str, Any]]:
    """Reuse the first table of an opted-in lead board, without its figure id or caption links."""
    if "data-cover" not in body:
        return None
    tags = _StartTags(str(body)).found
    if not tags or tags[0][2] != "figure" or tags[0][3].get("data-figure") != "board":
        return None
    if "poster--lead" not in (tags[0][3].get("class") or "").split():
        return None
    for start, _, tag, attrs in tags:
        if tag == "table":
            end = body.find("</table>", start)
            if attrs.get("data-cover") and 0 < end < body.find("</figure>"):
                return {"table": body[start:end + len("</table>")], "unit": tags[0][3].get("data-unit") or ""}
            break
    return None


_URL_ATTR = re.compile(
    r"""(?P<lead>\s)(?P<name>href|src|poster)\s*=\s*(?:"(?P<dq>[^"]*)"|'(?P<sq>[^']*)'|(?P<bare>[^\s"'>]+))""",
    re.I)
_SRCSET_ATTR = re.compile(r"""(?P<lead>\s)srcset\s*=\s*(?:"(?P<dq>[^"]*)"|'(?P<sq>[^']*)')""", re.I)
_PROTECTED = re.compile(
    r"(<pre\b.*?</pre>|<textarea\b.*?</textarea>|<script\b.*?</script>|<style\b.*?</style>)", re.S | re.I)


def tidy(page: str) -> str:
    """Drops trailing spaces and blank lines from a rendered page, except inside pre, textarea,
    script and style, where whitespace is content."""
    parts = _PROTECTED.split(page)
    for index in range(0, len(parts), 2):
        parts[index] = re.sub(r"\n{2,}", "\n", re.sub(r"[ \t]+\n", "\n", parts[index]))
    return "".join(parts)


def plain_text(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment))


# --------------------------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------------------------

_TICKS = re.compile(r"\\.|`+", re.S)
_DOLLAR = re.compile(r"\\.|\$", re.S)
# The title of a Markdown image: ![alt](path "title"). Group 1 runs up to the opening quote.
_IMAGE_TITLE = re.compile(
    r"""(!\[(?:[^\]\\]|\\.)*\]\(\s*<?[^\s<>()]+>?\s+)(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')(\s*\))""")


def code_spans(text: str) -> List[Tuple[bool, str]]:
    """Splits Markdown source into (is_code, text) pieces, so that a later step can leave
    inline code alone. Fenced blocks are already stashed when this runs."""
    pieces: List[Tuple[bool, str]] = []
    done = position = 0
    while True:
        found = _TICKS.search(text, position)
        if not found:
            pieces.append((False, text[done:]))
            return pieces
        position = found.end()
        if found.group().startswith("\\"):
            continue
        limit = text.find("\n\n", position)  # a code span does not cross a blank line
        closing = next((run for run in re.finditer(r"`+", text[position:len(text) if limit == -1 else limit])
                        if len(run.group()) == len(found.group())), None)
        if closing is None:
            continue
        position += closing.end()
        pieces += [(False, text[done:found.start()]), (True, text[found.start():position])]
        done = position


def _closing_dollar(text: str, start: int, display: bool) -> int:
    """Index of the delimiter that closes the math opened just before `start`, or -1.
    Inline math follows Pandoc: no space after the opening "$", none before the closing one,
    and no digit right after it, so that "$5 and $10" stays text."""
    limit = text.find("\n\n", start)
    limit = len(text) if limit == -1 else limit
    if display:
        end = text.find("$$", start, limit)
        return end if end != -1 and text[start:end].strip() else -1
    if start >= limit or text[start].isspace() or text[start] == "$":
        return -1
    position = start
    while True:
        end = text.find("$", position, limit)
        if end == -1:
            return -1
        if text[end - 1] == "\\":
            position = end + 1
            continue
        return -1 if text[end - 1].isspace() or text[end + 1:end + 2].isdigit() else end


def protect_math(text: str, stash: Callable[[str], str]) -> str:
    """Replaces $...$ and $$...$$ with stashed HTML, so that Markdown never sees the TeX. Without
    JavaScript the reader sees the TeX itself."""
    out: List[str] = []
    done = position = 0
    while True:
        found = _DOLLAR.search(text, position)
        if not found:
            out.append(text[done:])
            return "".join(out)
        position = found.end()
        if found.group() != "$":
            continue  # a backslash escape: "\$" is a dollar sign, not a delimiter
        display = text.startswith("$$", found.start())
        width = 2 if display else 1
        close = _closing_dollar(text, found.start() + width, display)
        if close == -1:
            position = found.start() + width
            continue
        tex = html.escape(text[found.start() + width:close].strip(), quote=False)
        kind = "display" if display else "inline"
        out += [text[done:found.start()], stash(f'<span class="math math--{kind}" data-math="{kind}">{tex}</span>')]
        done = position = close + width


class _Protect(Preprocessor):
    """Takes image captions and, on math posts, TeX out of the text before Markdown reads it.
    A caption is parked under a token: Markdown would otherwise flatten the links and the code
    inside an image title. Inline code and fenced code are left alone. A code block made by
    indenting is not recognised at this point, so write code that contains "$" in a fence."""

    def __init__(self, md: markdown.Markdown, captions: Dict[str, str], use_math: bool) -> None:
        super().__init__(md)
        self.captions, self.use_math = captions, use_math

    def _park(self, match: "re.Match[str]") -> str:
        raw = match.group(2) if match.group(2) is not None else match.group(3)
        token = f"sitecaption{len(self.captions)}token"
        self.captions[token] = re.sub(r"\\([\"'])", r"\1", raw)
        return f'{match.group(1)}"{token}"{match.group(4)}'

    def run(self, lines: List[str]) -> List[str]:
        out = []
        for is_code, piece in code_spans("\n".join(lines)):
            if not is_code:
                piece = _IMAGE_TITLE.sub(self._park, piece)
                if self.use_math:
                    piece = protect_math(piece, self.md.htmlStash.store)
            out.append(piece)
        return "".join(out).split("\n")


class _Blocks(Treeprocessor):
    """A paragraph that holds only an image becomes a figure, with the image title as its
    caption (SPEC 5.5). A table gets a wrapper that can scroll sideways on a narrow screen."""

    def __init__(self, md: markdown.Markdown, captions: Dict[str, str], inline: Callable[[str], str]) -> None:
        super().__init__(md)
        self.captions, self.inline = captions, inline

    @staticmethod
    def _lone_image(p: ET.Element) -> Optional[ET.Element]:
        if (p.text or "").strip() or len(p) != 1 or (p[0].tail or "").strip():
            return None
        child = p[0]
        if child.tag == "a" and len(child) == 1 and not (child.text or "").strip() and not (child[0].tail or "").strip():
            child = child[0]
        return child if child.tag == "img" else None

    def run(self, root: ET.Element) -> None:
        for parent in list(root.iter()):
            for index, child in enumerate(list(parent)):
                if child.tag == "table":
                    # The wrapper scrolls sideways on narrow screens, so it is a named region that the keyboard can reach.
                    wrap = ET.Element("div", {"class": "table-wrap", "tabindex": "0", "role": "region", "aria-label": "Table"})
                    wrap.text, wrap.tail, child.tail = "\n", child.tail, "\n"
                    parent[index] = wrap
                    wrap.append(child)
                elif child.tag == "p":
                    image = self._lone_image(child)
                    if image is None:
                        continue
                    figure = ET.Element("figure", {"class": "figure"})
                    figure.text, figure.tail = "\n", child.tail
                    child[0].tail = "\n"
                    figure.append(child[0])
                    title = image.attrib.pop("title", "")
                    title = self.captions.get(title, title).strip()
                    if title:
                        caption = ET.SubElement(figure, "figcaption")
                        caption.text, caption.tail = self.md.htmlStash.store(self.inline(title)), "\n"
                    parent[index] = figure
        for image in root.iter("img"):  # an image inside a sentence keeps its title as plain text
            if image.get("title") in self.captions:
                image.set("title", self.captions[image.get("title")])


class _SiteMarkdown(Extension):
    def __init__(self, use_math: bool, inline: Callable[[str], str]) -> None:
        super().__init__()
        self.use_math, self.inline = use_math, inline

    def extendMarkdown(self, md: markdown.Markdown) -> None:
        captions: Dict[str, str] = {}
        # After fenced code (25) has been stashed, before raw HTML blocks (20).
        md.preprocessors.register(_Protect(md, captions, self.use_math), "site_protect", 22)
        # After inline parsing (20) and attribute lists (8).
        md.treeprocessors.register(_Blocks(md, captions, self.inline), "site_blocks", 2)


def inline_markdown() -> markdown.Markdown:
    """Markdown cut down to what SPEC 5 calls inline Markdown: links, emphasis and code.
    Raw HTML is not recognised, so it comes out escaped."""
    md = markdown.Markdown(extensions=["smarty"], output_format="html")
    md.preprocessors.deregister("html_block", strict=False)
    for name in ("empty", "indent", "code", "hashheader", "setextheader", "hr", "olist", "ulist", "quote", "reference"):
        md.parser.blockprocessors.deregister(name, strict=False)
    for name in ("reference", "image_link", "image_reference", "short_reference", "short_image_ref",
                 "automail", "linebreak", "html"):
        md.inlinePatterns.deregister(name, strict=False)
    return md


def template_ids(folder: Path) -> set:
    """The fixed ids the templates use. A heading in a post must not produce one of them."""
    ids = set()
    for template in sorted(folder.glob("*.html")):
        ids.update(re.findall(r'\bid="([A-Za-z][\w:.-]*)"', template.read_text(encoding="utf-8")))
    return ids


# --------------------------------------------------------------------------------------------
# The build
# --------------------------------------------------------------------------------------------

class Build:
    def __init__(self, content: Path, theme: Path, drafts: bool = False) -> None:
        self.content, self.theme, self.drafts = content, theme, drafts
        self.problems = Problems()
        self.assets: Dict[str, Path] = {}          # path in the site -> source file
        self.refs: List[Tuple[str, str]] = []      # (where it was written, path in the site)
        self.reserved_ids = template_ids(theme / "templates")
        self.drafts_skipped = 0
        self._inline = inline_markdown()
        self._hashes: Dict[str, str] = {}

    # ---- assets ---------------------------------------------------------------------------

    def collect_assets(self) -> None:
        """theme/static/** and content/assets/** are both served under assets/ (SPEC 4)."""
        folded: Dict[str, Path] = {}
        for base in (self.theme / "static", self.content / "assets"):
            if not base.is_dir():
                continue
            for path in sorted(base.rglob("*")):
                rel = path.relative_to(base)
                if not path.is_file() or any(part.startswith(".") for part in rel.parts):
                    continue
                site_path = "assets/" + rel.as_posix()
                other = folded.get(site_path.lower())
                if other is not None:
                    self.problems.error(show(path), f"name clash: {show(other)} is also served as {site_path}")
                    continue
                folded[site_path.lower()] = path
                self.assets[site_path] = path

    def asset_file(self, target: str) -> Optional[Path]:
        return self.assets.get(split_tail(target)[0])

    # ---- urls -----------------------------------------------------------------------------

    def internal(self, path: str, where: str) -> str:
        """Records a link into the site so that it can be verified once all pages are known."""
        if ".." in split_tail(path)[0].split("/"):
            self.problems.error(where, f'"{path}" climbs out of the site with "..". Write paths from the site '
                                       'root, for example "blog/" or "assets/posts/my-post/figure.png"')
        else:
            self.refs.append((where, path))
        return mark(path)

    def link(self, reader: Reader, key: str = "url") -> Optional[Dict[str, Any]]:
        """Reads a URL field: an http(s) address or a path inside the site."""
        expect = 'an https:// address, or a path inside the site such as "blog/" or "assets/cv.pdf"'
        value = reader.text(key, expect)
        if value is None:
            return None
        path = internal_path(value)
        if path is not None:
            return {"url": self.internal(path, f'{reader.where}: field "{key}"'), "path": path, "external": False}
        if not re.match(r"https?://[^\s/]+", value):
            reader.error(key, f"expected {expect}, found {value!r}")
            return None
        return {"url": value, "path": None, "external": True}

    def links(self, reader: Reader, key: str = "links") -> List[Dict[str, Any]]:
        out = []
        for index, raw in enumerate(reader.items(key, "a list of {label, url}", required=False)):
            item = Reader(self.problems, f"{reader.where}: {key}[{index + 1}]", raw)
            text = item.text("label", 'a short link text such as "Paper"')
            target = self.link(item)
            item.finish()
            if text and target:
                out.append(dict(target, label=text))
        return out

    # ---- markdown -------------------------------------------------------------------------

    def _polish(self, where: str) -> Callable[[str, str, Dict[str, Optional[str]]], str]:
        def one_url(match: "re.Match[str]") -> str:
            value = next(g for g in match.group("dq", "sq", "bare") if g is not None)
            path = internal_path(html.unescape(value))
            if path is None:
                return match.group(0)
            return f'{match.group("lead")}{match.group("name")}="{html.escape(self.internal(path, where))}"'

        def srcset(match: "re.Match[str]") -> str:
            value = match.group("dq") if match.group("dq") is not None else match.group("sq")
            out = []
            for candidate in value.split(","):
                parts = candidate.split()
                if parts:
                    path = internal_path(html.unescape(parts[0]))
                    if path is not None:
                        parts[0] = html.escape(self.internal(path, where))
                    out.append(" ".join(parts))
            return f'{match.group("lead")}srcset="{", ".join(out)}"'

        def change(raw: str, tag: str, attrs: Dict[str, Optional[str]]) -> str:
            raw = _SRCSET_ATTR.sub(srcset, _URL_ATTR.sub(one_url, raw))
            extra = ""
            if tag == "img":
                path = internal_path(attrs.get("src") or "")
                file = self.asset_file(path) if path is not None else None
                if file is not None:
                    size = image_size(file)
                    width, height = attrs.get("width") or "", attrs.get("height") or ""
                    if size is None or not all(size):
                        self.problems.error(where, f'cannot read the pixel size of "{path}" '
                                                   "(PNG, JPEG, GIF, WebP and SVG are supported)")
                    elif not width and not height:
                        extra += f' width="{size[0]}" height="{size[1]}"'
                    elif width.isdigit() and not height:
                        extra += f' height="{round(int(width) * size[1] / size[0])}"'
                    elif height.isdigit() and not width:
                        extra += f' width="{round(int(height) * size[0] / size[1])}"'
                if "loading" not in attrs:
                    extra += ' loading="lazy"'
                if "decoding" not in attrs:
                    extra += ' decoding="async"'
            elif tag == "pre" and "tabindex" not in attrs:
                extra += ' tabindex="0"'  # a block that scrolls sideways must be reachable by keyboard
            return add_attributes(raw, extra) if extra else raw

        return change

    def finalize(self, fragment: str, where: str) -> Markup:
        """Last step for every piece of HTML that comes from content: internal URLs are marked,
        images get their size and lazy loading, code blocks become focusable."""
        return Markup(rewrite_tags(fragment, self._polish(where)))

    def _inline_html(self, text: str) -> str:
        self._inline.reset()
        out = self._inline.convert(" ".join(text.split()))
        return out[3:-4] if out.startswith("<p>") and out.endswith("</p>") else out

    def inline(self, text: str, where: str) -> Markup:
        """Inline Markdown (SPEC 5): links, emphasis and code on one line."""
        return self.finalize(self._inline_html(text), where)

    def _heading_slug(self, value: str, separator: str) -> str:
        slug = toc_slugify(value, separator) or "section"
        return f"section-{slug}" if slug in self.reserved_ids else slug

    def block(self, text: str, where: str, use_math: bool = False,
              headings: bool = True) -> Tuple[Markup, List[Dict[str, Any]]]:
        """Full Markdown for post bodies, the bio and the callout. Returns the HTML and the
        headings in document order."""
        md = markdown.Markdown(
            extensions=["extra", "sane_lists", "smarty", "codehilite", "toc",
                        _SiteMarkdown(use_math, self._inline_html)],
            extension_configs={
                "extra": {"footnotes": {"BACKLINK_TEXT": "&#8617;&#xFE0E;"}},  # arrow as text, not emoji
                "codehilite": {"guess_lang": False, "css_class": "highlight"},
                "toc": {"slugify": self._heading_slug},
            },
            output_format="html",
        )
        md.ESCAPED_CHARS.append("$")  # "\$" is a literal dollar sign in every post
        body = md.convert(text)

        found: List[Dict[str, Any]] = []

        def walk(tokens: List[Dict[str, Any]]) -> None:
            for token in tokens:
                found.append({"level": token["level"], "id": token["id"], "title": Markup(token["name"])})
                walk(token["children"])

        walk(md.toc_tokens)
        if found and not headings:
            self.problems.error(where, f'headings are not allowed here (found "{found[0]["title"]}")')
        elif found:
            previous = 1
            for heading in found:
                title = html.unescape(heading["title"])
                if heading["level"] == 1:
                    self.problems.error(where, f'"# {title}" is a level-1 heading. The post title is the only one: '
                                               "use ## and ### in the body")
                elif heading["level"] > previous + 1:
                    self.problems.error(where, f'heading "{title}" is level {heading["level"]} right after level '
                                               f"{previous}. Do not skip heading levels")
                previous = heading["level"]
        return self.finalize(body, where), found

    # ---- content: site.yml ----------------------------------------------------------------

    def yaml_file(self, name: str) -> Tuple[str, Any]:
        path = self.content / name
        text = read_text(path, self.problems)
        return show(path), (MISSING if text is None else parse_yaml(text, show(path), self.problems))

    def load_site(self) -> None:
        name, data = self.yaml_file("site.yml")
        self.site: Dict[str, Any] = {"url": "", "base_path": "", "title": "", "description": "", "language": "en"}
        self.person: Dict[str, Any] = {}
        self.home: Dict[str, Any] = {}
        self.nav: List[Dict[str, Any]] = []
        if data is MISSING:
            return
        top = Reader(self.problems, name, data)
        site = top.mapping("site", "the site section: url, title, description, language")
        person = top.mapping("person", "the person section")
        home = top.mapping("home", "the home section: posts_featured, posts_listed, publications, news")
        nav = top.items("nav", "the header navigation, a list of {label, href}", low=1)
        top.finish()

        if site:
            url = site.text("url", 'the public address without a trailing slash, such as "https://name.github.io"')
            if url and not re.match(r"https?://[^\s/?#]+[^\s?#]*\Z", url):
                site.error("url", f"expected an http(s) address without query or fragment, found {url!r}")
                url = None
            url = (url or "").rstrip("/")
            language = site.text("language", 'a language tag such as "en"')
            if language and not re.match(r"[A-Za-z]{2,3}(-[A-Za-z0-9]+)*\Z", language):
                site.error("language", f'expected a language tag such as "en", found {language!r}')
            self.site = {
                "url": url,
                "base_path": re.sub(r"https?://[^/]+", "", url),
                "title": site.text("title", "the site title shown in the header and in every <title>"),
                "description": site.text("description", "one or two sentences, at most 160 characters", max_len=160),
                "language": language or "en",
            }
            site.finish()
        if person:
            self.person = self._person(person, name)
            person.finish()
        if home:
            # Checked against the posts once they are loaded: see check_featured.
            featured = home.texts("featured", "a list of post slugs, such as [my-post, another-post]", required=False)
            numbers = {key: home.integer(key, "a whole number, 0 or more")
                       for key in ("posts_featured", "posts_listed", "publications", "news")}
            callout = home.mapping("callout", "a box with title, body and links", required=False)
            box = None
            if callout:
                body = callout.text("body", "Markdown text")
                box = {
                    "title": callout.text("title", "a short heading for the box"),
                    "body_html": self.block(body, f"{callout.where}.body", headings=False)[0] if body else "",
                    "links": self.links(callout),
                }
                callout.finish()
            self.home = dict(numbers, callout=box, featured=featured)
            home.finish()
        for index, raw in enumerate(nav):
            item = Reader(self.problems, f"{name}: nav[{index + 1}]", raw)
            text = item.text("label", "the text of the navigation item")
            item.known.append("href")
            href = item.data.get("href")
            if not isinstance(href, str):
                item.problems.error(item.where, 'missing required field "href" (expected a path from the site root: '
                                                '"" for the home page, "blog/" for the blog)')
                href = None
            cta = item.flag("cta")
            item.finish()
            if text is None or href is None:
                continue
            path = internal_path(href)
            if path is None and not re.match(r"https?://", href.strip()):
                item.error("href", f'expected a path from the site root such as "blog/", found {href!r}')
                continue
            self.nav.append({
                "label": text, "cta": cta, "path": path, "external": path is None,
                "url": href.strip() if path is None else self.internal(path, f'{item.where}: field "href"'),
            })
        if sum(1 for item in self.nav if item["cta"]) > 1:
            self.problems.error(f"{name}: nav", "more than one item has cta: true. Choose at most one featured link")

    def _person(self, person: Reader, name: str) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "name": person.text("name", "the full name for the home page heading"),
            "short_name": person.text("short_name", "the name as used in running text"),
            "monogram": person.text("monogram", "one to four letters, shown when there is no portrait", max_len=4),
            "role": person.text("role", 'the job title, such as "Research Scientist"'),
            "org": person.text("org", "the organisation"),
            "location": person.text("location", "a place name", required=False),
            "focus": person.text("focus", "a sentence on current work", required=False),
            "email": None,
            "avatar": None,
            "pub_names": person.texts("pub_names", 'the name forms used in author lists, such as ["A. B. Lee"]'),
            "interests": person.texts("interests", "a list of short labels", required=False),
            "affiliations": [],
            "links": [],
        }
        email = person.text("email", "an email address", required=False)
        if email:
            if re.match(r"[^@\s]+@[^@\s]+\.[^@\s.]+\Z", email):
                out["email"] = dict(zip(("user", "domain"), email.split("@")))
            else:
                person.error("email", f"expected an email address, found {email!r}")
        avatar = person.text("avatar", 'a path under content/, such as "assets/avatar.jpg"', required=False)
        if avatar:
            path = internal_path(avatar)
            if path is None or not path.startswith("assets/"):
                person.error("avatar", f'expected a path under content/ such as "assets/avatar.jpg", found {avatar!r}')
            elif path not in self.assets:
                self.problems.note(person.where, f'avatar "{path}" does not exist, so the monogram is shown')
            else:
                size = image_size(self.assets[path])
                if size is None or not all(size):
                    person.error("avatar", f'cannot read the pixel size of "{path}" (PNG, JPEG, GIF, WebP and SVG are supported)')
                else:
                    out["avatar"] = {"src": mark(path), "path": path, "width": size[0], "height": size[1]}
        intro = person.text("intro", "a short introduction in Markdown", required=False)
        out["intro_html"] = self.block(intro, f"{person.where}.intro", headings=False)[0] if intro else ""
        bio = person.text("bio", "additional background in Markdown")
        out["bio_html"] = self.block(bio, f"{person.where}.bio", headings=False)[0] if bio else ""

        rows = person.items("affiliations", "one to three rows of {name, detail, url}",
                            required=not intro, low=1, high=3)
        for index, raw in enumerate(rows):
            row = Reader(self.problems, f"{person.where}.affiliations[{index + 1}]", raw)
            entry = {
                "name": row.text("name", "the name of the institution"),
                "detail": row.text("detail", 'the role there, such as "Research Scientist"'),
                "url": None,
                "external": True,
            }
            if row.data.get("url") is not None:
                target = self.link(row)
                if target:
                    entry.update(url=target["url"], external=target["external"])
            else:
                row.known.append("url")
            row.finish()
            out["affiliations"].append(entry)

        for index, raw in enumerate(person.items("links", "the profile links, a list of {label, icon, url}")):
            row = Reader(self.problems, f"{person.where}.links[{index + 1}]", raw)
            text = row.text("label", 'the name of the profile, such as "Google Scholar"')
            icon = row.text("icon", "one of " + ", ".join(ICONS), choices=ICONS)
            is_email = icon == "email" or row.data.get("url") == "email"
            if is_email:
                row.known.append("url")
                if icon != "email" or row.data.get("url") != "email":
                    row.error("url", 'the literal value "email" goes together with icon: email (SPEC 5.1)')
                elif out["email"] is None:
                    row.error("url", "is \"email\", but person.email is not set")
                target: Optional[Dict[str, Any]] = {"url": "", "path": None, "external": False}
            else:
                target = self.link(row)
            row.finish()
            if text and icon and target:
                out["links"].append(dict(target, label=text, icon=icon, email=is_email))
        return out

    # ---- content: news, publications, cv -------------------------------------------------

    def load_news(self) -> None:
        name, data = self.yaml_file("news.yml")
        self.news: List[Dict[str, Any]] = []
        if data is MISSING or data is None:
            return
        if not isinstance(data, list):
            self.problems.error(name, f"expected a list of news items, found {kind_of(data)}")
            return
        for index, raw in enumerate(data):
            where = f"{name}: {label(index, None)}"
            item = Reader(self.problems, where, raw)
            day = item.day("date", '"YYYY-MM" or "YYYY-MM-DD" in quotes', ("month", "day"))
            text = item.text("text", "one sentence of inline Markdown")
            details = item.text("details", "additional inline Markdown", required=False)
            item.finish()
            if day and text:
                self.news.append({"date": day, "html": self.inline(text, f'{where}: field "text"'),
                                  "details_html": self.inline(details, f'{where}: field "details"') if details else None})
        self.news.sort(key=lambda entry: entry["date"].key, reverse=True)  # stable: ties keep file order

    def load_publications(self) -> None:
        name, data = self.yaml_file("publications.yml")
        self.publications: List[Dict[str, Any]] = []
        if data is MISSING or data is None:
            return
        if not isinstance(data, list):
            self.problems.error(name, f"expected a list of publications, found {kind_of(data)}")
            return

        def fold(author: str) -> str:  # "H. H. Lee*" and "HH Lee" are the same person
            return re.sub(r"[\s.]+", "", author.rstrip("*†‡§¶#^ ")).casefold()

        mine = {fold(form) for form in self.person.get("pub_names", [])}
        for index, raw in enumerate(data):
            where = f"{name}: {label(index, raw.get('title') if isinstance(raw, dict) else None)}"
            item = Reader(self.problems, where, raw)
            authors = item.texts("authors", 'the author names in order, such as ["A. Lee", "B. Wu"]', low=1)
            summary = item.text("summary", "one sentence of inline Markdown", required=False)
            entry = {
                "title": item.text("title", "the paper title in its published form"),
                "authors": [{"name": author, "me": fold(author) in mine} for author in authors],
                "et_al": item.flag("et_al"),
                "venue": item.text("venue", 'a short venue label such as "NeurIPS"'),
                "year": item.integer("year", "a four-digit year", low=1900, high=2100),
                "type": item.text("type", "one of " + ", ".join(PUB_TYPES), choices=PUB_TYPES),
                "note": item.text("note", 'a short distinction such as "Oral"', required=False),
                "selected": item.flag("selected"),
                "summary_html": self.inline(summary, f'{where}: field "summary"') if summary else "",
                "links": self.links(item),
            }
            item.finish()
            if mine and authors and not entry["et_al"] and not any(a["me"] for a in entry["authors"]):
                self.problems.warn(where, "no author matches person.pub_names, so no name is emphasised")
            self.publications.append(entry)

    def load_cv(self) -> None:
        name, data = self.yaml_file("cv.yml")
        self.cv: Dict[str, Any] = {key: [] for key in ("experience", "appointments", "education", "service", "talks", "awards")}
        self.cv["pdf"] = None
        if data is MISSING:
            return
        top = Reader(self.problems, name, data)
        dates = ("year", "month")

        def jobs(key: str) -> List[Dict[str, Any]]:
            out = []
            for index, raw in enumerate(top.items(key, f'a list of positions. Write "{key}: []" when there are none')):
                where = f"{name}: {key}[{index + 1}]"
                item = Reader(self.problems, where, raw)
                start = item.day("start", '"YYYY-MM" in quotes', dates)
                item.known.append("end")
                end_raw = item.data.get("end")
                present = isinstance(end_raw, str) and end_raw.strip().lower() == "present"
                end = None if present else parse_day(end_raw, dates)  # None stands for "present"
                if end_raw is None:
                    self.problems.error(where, 'missing required field "end" (expected "YYYY-MM" in quotes, or present)')
                elif end is None and not present:
                    item.error("end", f'expected "YYYY-MM" in quotes, or present, found {kind_of(end_raw)}')
                elif start and end and end.key < start.key:
                    item.error("end", f"{end.iso} is before the start, {start.iso}")
                highlights = item.texts("highlights", "a list of one-line highlights", required=False)
                out.append({
                    "role": item.text("role", "the job title"),
                    "org": item.text("org", "the organisation"),
                    "location": item.text("location", "a place name", required=False),
                    "start": start, "end": end,
                    "highlights": [self.inline(text, f"{where}: highlights[{n + 1}]") for n, text in enumerate(highlights)],
                })
                item.finish()
            return out

        self.cv["experience"] = jobs("experience")
        self.cv["appointments"] = jobs("appointments")
        for index, raw in enumerate(top.items("education", 'a list of degrees. Write "education: []" when there are none')):
            where = f"{name}: education[{index + 1}]"
            item = Reader(self.problems, where, raw)
            detail = item.text("detail", "inline Markdown", required=False)
            self.cv["education"].append({
                "degree": item.text("degree", 'the degree, such as "Ph.D., Computer Science"'),
                "school": item.text("school", "the institution"),
                "date": item.day("date", '"YYYY-MM" in quotes', dates),
                "detail_html": self.inline(detail, f'{where}: field "detail"') if detail else "",
            })
            item.finish()
        for index, raw in enumerate(top.items("service", "a list of {label, text}", required=False)):
            where = f"{name}: service[{index + 1}]"
            item = Reader(self.problems, where, raw)
            text = item.text("text", "inline Markdown")
            self.cv["service"].append({
                "label": item.text("label", 'what kind of service, such as "Reviewer"'),
                "html": self.inline(text, f'{where}: field "text"') if text else "",
            })
            item.finish()
        for key in ("talks", "awards"):
            self.cv[key] = [self.inline(text, f"{name}: {key}[{n + 1}]")
                            for n, text in enumerate(top.texts(key, "a list of inline Markdown lines", required=False))]
        pdf = top.text("pdf", 'a path under content/, such as "assets/cv.pdf"', required=False)
        if pdf:
            path = internal_path(pdf)
            if path is None or not path.startswith("assets/"):
                top.error("pdf", f'expected a path under content/ such as "assets/cv.pdf", found {pdf!r}')
            elif path in self.assets:
                self.cv["pdf"] = {"url": mark(path), "path": path}
            else:
                self.problems.note(name, f'pdf "{path}" does not exist, so the CV page has no download link')
        top.finish()

    # ---- content: posts --------------------------------------------------------------------

    def load_posts(self) -> None:
        self.posts: List[Dict[str, Any]] = []
        self.skipped_drafts: List[str] = []        # slugs of the drafts this build leaves out
        folder = self.content / "posts"
        slugs: Dict[str, str] = {}
        for file in sorted(folder.iterdir()) if folder.is_dir() else []:
            if file.name.startswith(".") or file.suffix != ".md" or not file.is_file():
                continue
            name = show(file)
            named = re.match(r"(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md\Z", file.name)
            if not named:
                self.problems.error(name, 'the file name must look like "2026-05-11-post-slug.md": a date, then '
                                          "lowercase letters, digits and hyphens")
                continue
            text = read_text(file, self.problems)
            if text is None:
                continue
            lines = text.split("\n")
            close = next((n for n in range(1, len(lines)) if lines[n].rstrip() == "---"), None)
            if lines[0].rstrip() != "---" or close is None:
                self.problems.error(name, 'the file must start with YAML front matter between two "---" lines')
                continue
            meta = parse_yaml("\n".join(lines[1:close]), name, self.problems, first_line=2)
            if meta is MISSING:
                continue
            front = Reader(self.problems, f"{name}: front matter", meta)
            slug = named.group(2)
            if front.flag("draft") and not self.drafts:
                self.drafts_skipped += 1
                self.skipped_drafts.append(slug)
                continue
            if slug in slugs:
                self.problems.error(name, f'the slug "{slug}" is already used by {slugs[slug]}')
                continue
            slugs[slug] = name
            post = self._post(front, name, slug, "\n".join(lines[close + 1:]))
            front.finish()
            if post["date"] and post["date"].iso != named.group(1):
                self.problems.warn(name, f'the date in the file name differs from the front matter date, {post["date"].iso}')
            self.posts.append(post)

        self.posts.sort(key=lambda post: (post["date"].key if post["date"] else (0, 0, 0), post["slug"]), reverse=True)
        for index, post in enumerate(self.posts):  # newest first: "next" is newer, "prev" is older
            newer = self.posts[index - 1] if index else None
            older = self.posts[index + 1] if index + 1 < len(self.posts) else None
            post["next"] = {"title": newer["title"], "url": newer["url"]} if newer else None
            post["prev"] = {"title": older["title"], "url": older["url"]} if older else None

    def check_featured(self) -> None:
        """home.featured (SPEC 5.1) names the posts of the home page cards by slug, in order.
        Every slug must be a post. A draft that this build leaves out is skipped with a note, so
        that a post can be put on the list before it is published."""
        wanted = self.home.get("featured") or []
        if not wanted:
            return
        where = f'{show(self.content / "site.yml")}: home: field "featured"'
        slugs = [post["slug"] for post in self.posts]
        kept: List[str] = []
        for index, slug in enumerate(wanted):
            entry = f"{where}: entry {index + 1}"
            if slug in wanted[:index]:
                self.problems.error(entry, f'"{slug}" is listed twice')
            elif slug in slugs:
                kept.append(slug)
            elif slug in self.skipped_drafts:
                self.problems.note(entry, f'"{slug}" is a draft, so it gets no card. DRAFTS=1 builds drafts')
            else:
                close = difflib.get_close_matches(slug, slugs + self.skipped_drafts, n=1)
                hint = f'did you mean "{close[0]}"?' if close else (
                    "the posts are: " + ", ".join(slugs) if slugs else "there are no posts")
                self.problems.error(entry, f'"{slug}" is not the slug of a post ({hint}). The slug is the file '
                                           'name in content/posts/ without the date and ".md"')
        self.home["featured"] = kept

    def _post(self, front: Reader, name: str, slug: str, body: str) -> Dict[str, Any]:
        path = f"blog/{slug}/"
        post: Dict[str, Any] = {
            "slug": slug,
            "path": path,
            "url": mark(path),
            "title": front.text("title", "the post title"),
            "date": front.day("date", "a date such as 2026-05-11", ("day",)),
            "updated": front.day("updated", "a date such as 2026-12-10", ("day",), required=False),
            "description": front.text("description", "the standfirst: one or two sentences"),
            "tags": front.texts("tags", "a list of short tags", required=False),
            "featured": front.flag("featured"),
            "draft": bool(front.data.get("draft")),
            "cover": None,
            "links": self.links(front),
            "math": front.flag("math"),
            "bibtex": front.text("bibtex", "a BibTeX entry", required=False),
        }
        front.items("sources", "a list of source references", required=False)  # for the fact-checker, never rendered
        if post["date"] and post["updated"] and post["updated"].key < post["date"].key:
            front.error("updated", f'{post["updated"].iso} is before the post date, {post["date"].iso}')

        cover = front.text("cover", 'a path under content/, such as "assets/posts/my-post/cover.svg"', required=False)
        alt = front.text("cover_alt", "what the cover shows", required=False)
        if cover:
            target = internal_path(cover)
            if target is None or not target.startswith("assets/"):
                front.error("cover", f'expected a path under content/ such as "assets/posts/{slug}/cover.svg", found {cover!r}')
            elif target not in self.assets:
                front.error("cover", f'"{target}" does not exist under content/')
            else:
                size = image_size(self.assets[target])
                if size is None or not all(size):
                    front.error("cover", f'cannot read the pixel size of "{target}" (PNG, JPEG, GIF, WebP and SVG are supported)')
                else:
                    post["cover"] = {"src": mark(target), "path": target, "alt": alt or "", "width": size[0], "height": size[1]}
            if not alt:
                self.problems.error(front.where, 'missing required field "cover_alt" (expected what the cover shows; '
                                                 "required when cover is set)")
        elif alt:
            front.error("cover_alt", "is set, but there is no cover")

        post["html"], headings = self.block(body, f"{name}: body", use_math=post["math"])
        post["board_cover"] = board_cover(post["html"]) if post["cover"] else None
        # SPEC 6: the contents list is built from the ## headings and shows from three up.
        sections = [heading for heading in headings if heading["level"] == 2]
        post["toc"] = sections if len(sections) >= 3 else []
        words = len(re.findall(r"\w+", plain_text(re.sub(r"<pre\b.*?</pre>", " ", post["html"], flags=re.S))))
        post["minutes"] = max(1, math.ceil(words / WORDS_PER_MINUTE))
        return post

    # ---- pages -----------------------------------------------------------------------------

    def page(self, path: str, template: str, kind: str, title: Optional[str], description: Optional[str],
             **extra: Any) -> Dict[str, Any]:
        """One HTML page. `path` is its URL from the site root: "" for the home page, "blog/"."""
        is_dir = path == "" or path.endswith("/")
        page = {
            "path": path,
            "file": path + "index.html" if is_dir else path,
            "dir": path if is_dir else posixpath.dirname(path),
            "template": template,
            "kind": kind,
            "title": title,
            "full_title": f'{title} | {self.site["title"]}' if title else self.site["title"],
            "description": description or self.site["description"],
            "canonical": f'{self.site["url"]}/{path}',
            "og_type": "website",
            "image": self.preview_image(None),
            "noindex": False,
            "absolute_links": False,
            "math": False,
            "lede": "",
            "post": None,
        }
        page.update(extra)
        return page

    def preview_image(self, cover: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """The social preview image: a raster cover, else the theme's card, else a raster portrait.

        SVG does not work as a preview. The card is theme/static/img/social-card.png, the 1200 x 630
        image of the mark, the name and the role (docs/DESIGN.md section 7). A link preview shows
        it large, which a square portrait cannot be, so the portrait is only the last resort.
        """
        def raster(image: Optional[Dict[str, Any]], alt: str, large: bool) -> Optional[Dict[str, Any]]:
            if image and image["path"].lower().endswith(RASTER):
                return {"url": f'{self.site["url"]}/{image["path"]}', "alt": alt, "width": image["width"],
                        "height": image["height"], "large": large}
            return None

        found = raster(cover, cover["alt"] if cover else "", True)
        if found:
            return found
        card = "assets/img/social-card.png"
        size = image_size(self.assets[card]) if card in self.assets else None
        if size:
            alt = ", ".join(part for part in (self.person.get("name"), self.person.get("role"),
                                              self.person.get("org")) if part)
            return {"url": f'{self.site["url"]}/{card}', "alt": alt, "width": size[0], "height": size[1],
                    "large": True}
        return raster(self.person.get("avatar"), f'Portrait of {self.person.get("short_name")}', False)

    def lay_out(self) -> None:
        """Decides which pages exist and what each one shows."""
        name = self.person["name"]
        years = sorted({pub["year"] for pub in self.publications}, reverse=True)
        self.pub_years = [{"year": year, "entries": [pub for pub in self.publications if pub["year"] == year]}
                          for year in years]
        cv_parts = [title for key, title in (
            ("experience", "experience"), ("appointments", "academic appointments"), ("education", "education"),
            ("service", "service"), ("talks", "talks"), ("awards", "awards")) if self.cv[key]]
        cv_lede = ((", ".join(cv_parts[:-1]) + " and " + cv_parts[-1]) if len(cv_parts) > 1 else "".join(cv_parts))
        # SPEC 6 asks for a one-line lede on these pages and the schema has no field for it, so
        # each lede is derived from the data and says nothing the content does not say.
        self.pages = [
            self.page("", "home.html", "home", None, None),
            self.page("blog/", "blog_index.html", "blog", "Blog", f"Blog posts by {name}.",
                      lede=f"{plural(len(self.posts), 'post')}, newest first." if self.posts else ""),
            self.page("publications/", "publications.html", "publications", "Publications", f"Publications by {name}.",
                      lede=(f"{plural(len(self.publications), 'publication')}"
                            + (f" from {years[-1]} to {years[0]}" if len(years) > 1 else f" from {years[0]}")
                            + ", newest first.") if self.publications else ""),
            self.page("news/", "news.html", "news", "News", f"News and updates from {name}.",
                      lede=f"{plural(len(self.news), 'update')}, newest first." if self.news else ""),
            self.page("cv/", "cv.html", "cv", "CV", f"Curriculum vitae of {name}.",
                      lede=(cv_lede[:1].upper() + cv_lede[1:] + ".") if cv_lede else ""),
            self.page("404.html", "404.html", "error", "Page not found", "This page does not exist.",
                      noindex=True, absolute_links=True, image=None),
        ]
        for post in self.posts:
            image = self.preview_image(post["cover"])
            self.pages.append(self.page(post["path"], "post.html", "post", post["title"], post["description"],
                                        og_type="article", image=image, math=post["math"], post=post))

        # SPEC 5.1: the cards are the posts named in home.featured, in that order. Without that
        # list they are the posts marked featured: true, newest first, then the newest others.
        # Either way there are at most home.posts_featured of them, and the first is the lead.
        if self.home["featured"]:
            by_slug = {post["slug"]: post for post in self.posts}
            cards = [by_slug[slug] for slug in self.home["featured"]]
        else:
            cards = ([post for post in self.posts if post["featured"]]
                     + [post for post in self.posts if not post["featured"]])
        cards = cards[:self.home["posts_featured"]]
        self.home.update(  # SPEC 6, Home: cards, then rows for the posts that are not already a card
            cards=cards,
            rows=[post for post in self.posts if post not in cards][:self.home["posts_listed"]],
            selected=[pub for pub in self.publications if pub["selected"]][:self.home["publications"]],
            latest_news=self.news[:self.home["news"]],
        )

        self.outputs: Dict[str, bytes] = {}
        if self.favicon_path() == "favicon.svg":
            self.outputs["favicon.svg"] = self.favicon().encode("utf-8")
        self.site["favicon"] = mark(self.favicon_path())

    def favicon_path(self) -> str:
        """The designer's mark when theme/static/img/favicon.svg exists, else one made from the monogram."""
        return "assets/img/favicon.svg" if "assets/img/favicon.svg" in self.assets else "favicon.svg"

    def verify_links(self) -> None:
        """Every link into the site that was written in content must lead to a page or a file."""
        known = set(self.assets) | set(GENERATED) | {post["path"] + "index.html" for post in self.posts}
        if self.favicon_path() != "favicon.svg":
            known.discard("favicon.svg")  # not written when the theme brings its own
        for where, target in dict.fromkeys(self.refs):
            path = split_tail(target)[0]
            file = path + "index.html" if path == "" or path.endswith("/") else path
            if file in known:
                continue
            if path + "/index.html" in known:
                self.problems.error(where, f'"{target}" is a page: write it with a trailing slash, "{path}/"')
            else:
                first = path.split("/", 1)[0]
                if path in {f"blog/{slug}/" for slug in self.skipped_drafts}:
                    hint = " (that post is a draft: it is only there in a build with DRAFTS=1)"
                elif first.startswith("www.") or ("/" in path and "." in first):  # "arxiv.org/abs/..."
                    hint = f' (an address on another site needs its scheme: "https://{target}")'
                elif "." in posixpath.basename(path):
                    hint = " (image and file paths are relative to content/)"
                else:
                    hint = ""
                self.problems.error(where, f'"{target}" does not exist in the site{hint}')

    def favicon(self) -> str:
        mono = html.escape(self.person["monogram"])
        size = {1: 40, 2: 30, 3: 22}.get(len(self.person["monogram"]), 17)
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect width="64" height="64" rx="14" fill="#16181d"/>'
            f'<text x="32" y="33" fill="#fff" font-family="-apple-system, \'Segoe UI\', Helvetica, Arial, sans-serif" '
            f'font-size="{size}" font-weight="700" text-anchor="middle" dominant-baseline="central">{mono}</text>'
            "</svg>\n"
        )

    # ---- rendering -------------------------------------------------------------------------

    def localize(self, text: str, page: Dict[str, Any]) -> str:
        """Turns marked internal URLs into URLs relative to `page` (SPEC 4). The 404 page is
        served at any depth, so its links start at the site's base path instead."""
        if page["absolute_links"]:
            return _MARKED.sub(lambda m: f'{self.site["base_path"]}/{m.group(1)}', text)
        return _MARKED.sub(lambda m: relative_url(m.group(1), page["dir"]), text)

    def asset(self, path: str) -> str:
        """A marked asset URL with a content hash, so that browsers refetch a changed file."""
        file = self.assets.get(path)
        if file is None:
            raise jinja2.TemplateError(f'asset("{path}"): no such file under theme/static/ or content/assets/')
        if path not in self._hashes:
            self._hashes[path] = hashlib.sha256(file.read_bytes()).hexdigest()[:10]
        return mark(f"{path}?v={self._hashes[path]}")

    def nav_for(self, page: Dict[str, Any]) -> List[Dict[str, Any]]:
        out = []
        for item in self.nav:
            current = ""
            if not item["external"] and page["kind"] != "error":
                if item["path"] == page["path"]:
                    current = "page"
                elif item["path"] and page["path"].startswith(item["path"]):
                    current = "true"  # a page inside this section, for example a post under blog/
            out.append(dict(item, current=current))
        return out

    def json_ld(self, page: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        person, site = self.person, self.site
        me = {"@type": "Person", "name": person["name"], "url": site["url"] + "/"}
        if page["kind"] == "home":
            data = dict(me, **{"@context": "https://schema.org", "jobTitle": person["role"],
                               "worksFor": {"@type": "Organization", "name": person["org"]}})
            same = [link["url"] for link in person["links"]
                    if link["external"] and link["icon"] in ("scholar", "github", "linkedin", "x")]
            if same:
                data["sameAs"] = same
            if person["avatar"]:
                data["image"] = f'{site["url"]}/{person["avatar"]["path"]}'
            return data  # no email, by SPEC 7.1
        if page["kind"] == "post":
            post = page["post"]
            data = {
                "@context": "https://schema.org", "@type": "BlogPosting", "headline": post["title"],
                "description": post["description"], "datePublished": post["date"].iso,
                "dateModified": (post["updated"] or post["date"]).iso, "author": me,
                "url": page["canonical"], "mainEntityOfPage": page["canonical"], "inLanguage": site["language"],
            }
            if post["tags"]:
                data["keywords"] = post["tags"]
            if page["image"] and page["image"]["large"]:
                data["image"] = page["image"]["url"]
            if post["draft"]:  # only in a DRAFTS=1 build. check.py and shots.py find drafts by it
                data["creativeWorkStatus"] = "Draft"
            return data
        return None

    def render(self) -> None:
        env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(self.theme / "templates")),
            autoescape=True, undefined=jinja2.StrictUndefined,
            trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True,
        )
        env.globals.update(url=mark, asset=self.asset, plural=plural, katex=KATEX)
        shared = {
            "site": self.site, "person": self.person, "home": self.home, "posts": self.posts,
            "publications": self.publications, "pub_years": self.pub_years, "news": self.news, "cv": self.cv,
        }
        for page in self.pages:
            text = env.get_template(page["template"]).render(
                shared, page=page, nav=self.nav_for(page), json_ld=self.json_ld(page), post=page["post"])
            text = tidy(self.localize(text, page))
            if URL_OPEN in text or URL_CLOSE in text:
                raise RuntimeError(f'{page["file"]}: an internal URL was left unresolved')
            self.outputs[page["file"]] = text.encode("utf-8")
        self.outputs["feed.xml"] = self.feed().encode("utf-8")
        self.outputs["sitemap.xml"] = self.sitemap().encode("utf-8")
        self.outputs["robots.txt"] = f'User-agent: *\nAllow: /\n\nSitemap: {self.site["url"]}/sitemap.xml\n'.encode("utf-8")

    def feed(self) -> str:
        """Atom feed with the full text of every post. URLs are absolute: a feed is read elsewhere."""
        atom, site = "http://www.w3.org/2005/Atom", self.site
        home = site["url"] + "/"

        def add(parent: ET.Element, tag: str, text: Optional[str] = None, **attrs: str) -> ET.Element:
            child = ET.SubElement(parent, f"{{{atom}}}{tag}", attrs)
            if text is not None:
                child.text = _XML_UNSAFE.sub("", text)
            return child

        def stamp(day: Day) -> str:
            return f"{day.iso}T00:00:00Z"

        ET.register_namespace("", atom)
        root = ET.Element(f"{{{atom}}}feed", {"{http://www.w3.org/XML/1998/namespace}lang": site["language"]})
        add(root, "title", site["title"])
        add(root, "subtitle", site["description"])
        add(root, "link", href=home + "feed.xml", rel="self", type="application/atom+xml")
        add(root, "link", href=home, rel="alternate", type="text/html")
        add(root, "id", home)
        if self.posts:  # the newest change in the content, so that the same input gives the same feed
            add(root, "updated", stamp(max((post["updated"] or post["date"] for post in self.posts), key=lambda d: d.key)))
        else:
            epoch = int(os.environ.get("SOURCE_DATE_EPOCH", time.time()))
            add(root, "updated", dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        author = add(root, "author")
        add(author, "name", self.person["name"])
        add(author, "uri", home)
        for post in self.posts:
            link = home + post["path"]

            def absolute(raw: str, tag: str, attrs: Dict[str, Optional[str]], link: str = link) -> str:
                # In-page links such as footnotes must point at the post once they leave the page.
                return re.sub(r'(\shref=")#', lambda m: m.group(1) + link + "#", raw) if tag == "a" else raw

            body = rewrite_tags(_MARKED.sub(lambda m: home + m.group(1), post["html"]), absolute)
            entry = add(root, "entry")
            add(entry, "title", post["title"])
            add(entry, "link", href=link, rel="alternate", type="text/html")
            add(entry, "id", link)
            add(entry, "published", stamp(post["date"]))
            add(entry, "updated", stamp(post["updated"] or post["date"]))
            add(entry, "summary", post["description"])
            for tag in post["tags"]:
                add(entry, "category", term=tag)
            add(entry, "content", body, type="html")
        ET.indent(root)
        return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"

    def sitemap(self) -> str:
        ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
        ET.register_namespace("", ns)
        root = ET.Element(f"{{{ns}}}urlset")
        newest = max((post["updated"] or post["date"] for post in self.posts), key=lambda d: d.key, default=None)
        for page in self.pages:
            if page["noindex"]:
                continue
            entry = ET.SubElement(root, f"{{{ns}}}url")
            ET.SubElement(entry, f"{{{ns}}}loc").text = page["canonical"]
            # A date is given only where the content states one: posts, and the list of posts.
            changed = (page["post"]["updated"] or page["post"]["date"]) if page["kind"] == "post" else (
                newest if page["kind"] == "blog" else None)
            if changed:
                ET.SubElement(entry, f"{{{ns}}}lastmod").text = changed.iso
        ET.indent(root)
        return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"

    # ---- writing ---------------------------------------------------------------------------

    def write(self, out: Path) -> None:
        clash = sorted(set(self.outputs) & set(self.assets))
        if clash:
            raise RuntimeError(f"an asset and a generated file share a name: {clash[0]}")
        empty_output_dir(out, [self.content, self.theme, ROOT / "tools", ROOT / "sources", Path.cwd(), Path.home()])
        for rel, data in sorted(self.outputs.items()):
            target = out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for rel, source in sorted(self.assets.items()):
            target = out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)

    def run(self, out: Path) -> bool:
        """Builds the site into `out`. Returns False, with the problems recorded, when the
        content is not valid."""
        self.collect_assets()
        self.load_site()
        self.load_news()
        self.load_publications()
        self.load_cv()
        self.load_posts()
        self.check_featured()
        self.verify_links()
        if self.problems.errors:
            return False
        self.lay_out()
        self.render()
        self.write(out)
        return True


def empty_output_dir(out: Path, keep: Sequence[Path]) -> None:
    """Empties the output directory, and refuses when that could destroy something else."""
    out = out.resolve()
    for path in (p.resolve() for p in keep):
        if out == path or out in path.parents:
            sys.exit(f"build: refusing to write to {out}: {path} is inside it")
    for path in (p.resolve() for p in keep[:2]):  # the content and the theme
        if path in out.parents:
            sys.exit(f"build: refusing to write to {out}: it is inside {path}")
    if out.exists() and not out.is_dir():
        sys.exit(f"build: {out} is not a directory")
    if out.is_dir():
        entries = list(out.iterdir())
        if entries and not (out / "index.html").is_file():
            sys.exit(f"build: refusing to empty {out}: it is not empty and has no index.html, so it does not "
                     "look like an earlier build. Remove it yourself or choose another --out.")
        for entry in entries:
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry)
            else:
                entry.unlink()
    out.mkdir(parents=True, exist_ok=True)


def new_post(title: str, content: Path) -> int:
    """Scaffolds content/posts/<today>-<slug>.md. The TODO markers keep an unfinished post from
    being published by mistake: tools/check.py fails on them."""
    slug = slugify(title)
    if not slug:
        print("build: the title needs at least one letter or digit", file=sys.stderr)
        return 2
    today = dt.date.today().isoformat()
    path = content / "posts" / f"{today}-{slug}.md"
    if path.exists():
        print(f"build: {show(path)} already exists", file=sys.stderr)
        return 1
    quoted = '"' + title.strip().replace("\\", "\\\\").replace('"', '\\"') + '"'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "---\n"
        f"title: {quoted}\n"
        f"date: {today}\n"
        'description: "TODO: the standfirst. One or two sentences that state the finding."\n'
        "tags: []\n"
        "draft: true\n"
        "---\n\n"
        "TODO: write the post. Use ## for sections and ### below them.\n",
        encoding="utf-8",
    )
    print(f"Created {show(path)} as a draft. Preview it with: make build DRAFTS=1")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build the site from content/ and theme/ into dist/.")
    parser.add_argument("--content", type=Path, default=ROOT / "content", metavar="DIR", help="content directory (default: content/)")
    parser.add_argument("--out", type=Path, default=ROOT / "dist", metavar="DIR", help="output directory, emptied first (default: dist/)")
    parser.add_argument("--theme", type=Path, default=ROOT / "theme", metavar="DIR", help="theme directory (default: theme/)")
    parser.add_argument("--drafts", action="store_true", help="include posts marked draft: true")
    parser.add_argument("--new-post", metavar="TITLE", help="scaffold a new draft post and exit")
    args = parser.parse_args(argv)

    if args.new_post is not None:
        return new_post(args.new_post, args.content)
    if not args.content.is_dir():
        print(f"build: content directory not found: {args.content}", file=sys.stderr)
        return 2

    started = time.time()
    build = Build(args.content, args.theme, args.drafts)
    try:
        done = build.run(args.out)
    except jinja2.TemplateError as exc:
        where = "a template"
        if getattr(exc, "name", None) and getattr(exc, "lineno", None):
            where = f"{exc.name}:{exc.lineno}"
        else:  # Jinja rewrites the traceback so that its last .html frame is the template line
            for frame in reversed(traceback.extract_tb(exc.__traceback__)):
                if frame.filename.endswith(".html"):
                    where = f"{show(Path(frame.filename))}:{frame.lineno}"
                    break
        print(f"build: template error in {where}: {exc.message or exc}", file=sys.stderr)
        return 1
    problems = build.problems
    for text in problems.warnings:
        print(f"warning: {text}", file=sys.stderr)
    for text in problems.notes:
        print(f"note: {text}", file=sys.stderr)
    if not done:
        print(f"build: {plural(len(problems.errors), 'problem')} in the content, nothing was written\n", file=sys.stderr)
        for text in problems.errors:
            print(f"  {text}", file=sys.stderr)
        return 1
    drafts = f" ({plural(build.drafts_skipped, 'draft')} skipped)" if build.drafts_skipped else ""
    print(f"build: {plural(len(build.pages), 'page')}, {plural(len(build.posts), 'post')}{drafts}, "
          f"{plural(len(build.assets), 'asset')} -> {show(args.out)}/ in {time.time() - started:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
