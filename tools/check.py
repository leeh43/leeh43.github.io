#!/usr/bin/env python3
"""Quality gates for the built site (docs/SPEC.md section 8).

    python tools/check.py [DIR] [--external] [--patterns FILE]

Reads the output directory (default dist/) and nothing else, and exits non-zero on any failure:

  1 links       an internal href or src without a file behind it, or a #fragment without its id
  2 structure   a page without exactly one h1, a title, a meta description or a canonical link;
                a duplicate id
  3 leftovers   template syntax or placeholder text. Braces are allowed inside pre and code
  4 privacy     a phone number, a plain email address, a mailto: link, job-search or
                under-review wording, and the patterns in sources/private_patterns.txt.
                Not in the spec's list, in its spirit: a photo that carries a GPS position
  5 feeds       feed.xml or sitemap.xml that does not parse, or that lacks a post
  6 images      an img without alt, width or height

An address with a scheme is external, also when it starts with the site's own address: another
site can share the origin (SPEC 7.5). Such a link is never checked against the files here.

It also holds the output to three rules the spec states elsewhere and that can be checked by
machine: no third-party request at view time except the pinned KaTeX build (SPEC 2), no link
that starts at the domain root instead of the page (SPEC 4), and no skipped heading level
(SPEC 7.2).

--external requests every external link once and reports the ones that fail as warnings.
"""

from __future__ import annotations

import argparse
import html
import json
import posixpath
import re
import struct
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
VERBATIM = {"pre", "code", "kbd", "samp", "textarea"}  # text shown as written: code, not prose
TEXT_SUFFIXES = {".html", ".htm", ".xml", ".txt", ".css", ".js", ".mjs", ".json", ".svg", ".md", ".csv",
                 ".bib", ".webmanifest", ".map", ".yml", ".yaml", ""}
REQUIRED = ("index.html", "blog/index.html", "publications/index.html", "news/index.html", "cv/index.html",
            "404.html", "feed.xml", "sitemap.xml", "robots.txt")
# Attributes that hold numbers or code rather than words: no phone number can hide in them.
NOT_PROSE = {"d", "points", "viewbox", "transform", "style", "integrity", "srcset", "sizes", "class"}
# rel values of <link> that make the browser fetch the target while the page loads.
FETCHING_RELS = {"stylesheet", "preload", "modulepreload", "prefetch", "preconnect", "dns-prefetch", "prerender",
                 "icon", "apple-touch-icon", "manifest"}
KATEX = re.compile(r"https://cdn\.jsdelivr\.net/npm/katex@\d+\.\d+\.\d+/dist/[\w./-]+\Z")  # a pinned version

LEFTOVER_SYNTAX = [("{{", re.compile(r"\{\{")), ("{%", re.compile(r"\{%"))]
LEFTOVER_WORDS = [
    ("lorem ipsum", re.compile(r"lorem\s+ipsum", re.I)),
    ("TODO", re.compile(r"\bTODO\b")),
    ("TBD", re.compile(r"\bTBD\b")),
    ("example.com", re.compile(r"example\.com", re.I)),
]
PHOTO_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".heic", ".avif")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}")
PRIVACY = [
    ("mailto: link", re.compile(r"mailto:", re.I)),
    ('the phrase "open to work"', re.compile(r"\bopen\s+to\s+work\b", re.I)),
    ('the phrase "in submission"', re.compile(r"\bin\s+submission\b", re.I)),
    ('the phrase "under review"', re.compile(r"\bunder\s+review\b", re.I)),
]
# Phone numbers (gate 4). A phone number stands alone. The digits of a DOI, an ISBN, a post id or
# a version are glued to what is around them or belong to a longer run of digits, and an address
# is taken out of the text before the search, so none of those can look like one (SPEC 8).
URL_IN_TEXT = re.compile(r"""(?:https?://|www\.)[^\s<>"'`]+""", re.I)
URL_ATTRIBUTES = {"href", "src", "srcset", "poster", "action", "formaction", "cite", "data", "ping", "xlink:href"}
PHONE_LINK = re.compile(r"\s*(?:tel|sms|callto):", re.I)   # such a link is a phone number, whatever it shows
_NOT_GLUED_BEFORE = r"(?<![\w.+\-/=#])"                   # "s41591-", "10.5555/", "id=": part of something longer
_NOT_GLUED_AFTER = r"(?![\w\-/]|\.\d)"                     # "0123." may end a sentence, "0123.5" and "0123-8" do not
# +1 615 555 0123 and the like: a plus sign, then 8 to 15 digits with optional separators. A
# longer run of digits fails the count in phones().
PHONE_INTERNATIONAL = re.compile(r"(?<![\w+])\+[1-9][\d\s().‑-]{6,20}\d")
# (615) 555-0123, 615-555-0123, 615.555.0123, also with a leading 1.
PHONE_NATIONAL = re.compile(_NOT_GLUED_BEFORE + r"(?:1[-.\s])?(?:\(\d{3}\)\s?|\d{3}[-.])\d{3}[-.]\d{4}" + _NOT_GLUED_AFTER)
# 615 555 0123 and 615 555-0123. Only looked for in prose: runs of bare numbers are common in
# code, formulas and style sheets.
PHONE_SPACED = re.compile(_NOT_GLUED_BEFORE + r"(?:1\s)?\d{3}\s\d{3}[-.\s]\d{4}" + _NOT_GLUED_AFTER)


def phones(text: str, prose: bool) -> List[str]:
    text = URL_IN_TEXT.sub("\0", text)  # SPEC 8: the pattern must not fire inside a URL
    found = [m.group() for m in PHONE_NATIONAL.finditer(text)]
    if prose:
        found += [m.group() for m in PHONE_SPACED.finditer(text)]
    for match in PHONE_INTERNATIONAL.finditer(text):
        number = match.group()
        groups = re.findall(r"\d+", number)
        digits = sum(len(group) for group in groups)
        # A phone number has few one-digit groups, a row of figures such as "+1.5 2.5 3.5 4.5"
        # has many, and one dot alone means a decimal such as +1.2345678.
        if ((8 if len(groups) > 1 else 10) <= digits <= 15 and number.count(".") != 1
                and sum(len(group) == 1 for group in groups) <= 2):
            found.append(number)
    return found


def _exif_has_position(tiff: bytes) -> bool:
    """True when EXIF data, which is a TIFF structure, holds a GPS latitude or longitude."""
    if len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return False
    order = "<" if tiff[:2] == b"II" else ">"

    def tags(offset: int) -> Dict[int, int]:  # tag -> its value, or where its value is
        found: Dict[int, int] = {}
        if offset + 2 <= len(tiff):
            for index in range(struct.unpack(order + "H", tiff[offset:offset + 2])[0]):
                entry = tiff[offset + 2 + 12 * index:offset + 14 + 12 * index]
                if len(entry) < 12:
                    break
                found[struct.unpack(order + "H", entry[:2])[0]] = struct.unpack(order + "I", entry[8:12])[0]
        return found

    first = tags(struct.unpack(order + "I", tiff[4:8])[0])
    gps = tags(first[0x8825]) if 0x8825 in first else {}  # 0x8825 points to the GPS block
    return 0x0002 in gps or 0x0004 in gps                 # latitude, longitude


def image_position(data: bytes) -> bool:
    """True when an image file says where it was taken: EXIF in a JPEG, PNG, WebP or TIFF
    file, or XMP, which is text, in any file. A phone writes this into every photo, and a
    portrait published with it gives away an address."""
    try:
        if b"GPSLatitude" in data or b"GPSLongitude" in data:
            return True
        if data[:2] == b"\xff\xd8":  # JPEG: the APP1 segment that starts with "Exif"
            position = 2
            while position + 4 <= len(data) and data[position] == 0xFF:
                marker = data[position + 1]
                if marker == 0xFF:
                    position += 1
                elif marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
                    position += 2
                elif marker == 0xDA:  # the picture itself starts here
                    break
                else:
                    length = struct.unpack(">H", data[position + 2:position + 4])[0]
                    segment = data[position + 4:position + 2 + length]
                    if marker == 0xE1 and segment[:6] == b"Exif\x00\x00" and _exif_has_position(segment[6:]):
                        return True
                    position += 2 + length
        elif data[:8] == b"\x89PNG\r\n\x1a\n":  # PNG: the eXIf chunk
            position = 8
            while position + 8 <= len(data):
                length, kind = struct.unpack(">I4s", data[position:position + 8])
                if kind == b"eXIf":
                    return _exif_has_position(data[position + 8:position + 8 + length])
                position += 12 + length
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":  # WebP: the EXIF chunk
            position = 12
            while position + 8 <= len(data):
                kind, length = struct.unpack("<4sI", data[position:position + 8])
                if kind == b"EXIF":
                    chunk = data[position + 8:position + 8 + length]
                    return _exif_has_position(chunk[6:] if chunk[:6] == b"Exif\x00\x00" else chunk)
                position += 8 + length + (length & 1)
        elif data[:4] in (b"II*\x00", b"MM\x00*"):
            return _exif_has_position(data)
    except struct.error:
        pass  # a damaged file: nothing can be said about it
    return False


def emails(text: str) -> List[str]:
    out = []
    for match in EMAIL.finditer(text):
        address = match.group()
        if re.search(r"@[0-9.]+x\.[a-z0-9]+\Z", address, re.I):  # logo@2x.png is a file name
            continue
        if address.split("@")[0] == "git":  # git@host:owner/repo is an SSH remote
            continue
        out.append(address)
    return out


def excerpt(text: str, start: int, end: int, margin: int = 30) -> str:
    piece = text[max(0, start - margin):end + margin]
    return " ".join(piece.split())


class Report:
    def __init__(self) -> None:
        self.failures: List[Tuple[str, str, str]] = []
        self.warnings: List[str] = []

    def fail(self, gate: str, file: str, message: str) -> None:
        entry = (gate, file, message)
        if entry not in self.failures:
            self.failures.append(entry)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)


class Document(HTMLParser):
    """Everything the gates need to know about one HTML or SVG file."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: List[str] = []
        self.refs: List[Tuple[str, str, str, int, Dict[str, str]]] = []   # tag, attribute, value, line, attributes
        self.headings: List[Tuple[int, int]] = []                        # level, line
        self.images: List[Tuple[Dict[str, Optional[str]], int]] = []
        self.texts: List[Tuple[str, str]] = []      # kind, text: kind is "prose", "verbatim", "data" or "code"
        self.attributes: List[Tuple[str, str, str]] = []                 # tag, attribute, value
        self.metas: Dict[str, str] = {}
        self.title: Optional[str] = None
        self.canonical: Optional[str] = None
        self.json_ld: List[str] = []
        self._stack: List[Tuple[str, str]] = []                          # tag, kind of text inside it
        self._in_title = False
        self.feed(text)
        self.close()

    def _kind(self) -> str:
        return self._stack[-1][1] if self._stack else "prose"

    def _open(self, tag: str, raw: Sequence[Tuple[str, Optional[str]]], push: bool) -> None:
        attrs = {name: (value or "") for name, value in raw}
        line = self.getpos()[0]
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a" and attrs.get("name"):
            self.ids.append(attrs["name"])
        for name in ("href", "src", "poster", "xlink:href") + (("data",) if tag == "object" else ()):
            if name in attrs:
                self.refs.append((tag, name, attrs[name], line, attrs))
        for candidate in attrs.get("srcset", "").split(","):
            if candidate.split():
                self.refs.append((tag, "srcset", candidate.split()[0], line, attrs))
        for name, value in attrs.items():
            self.attributes.append((tag, name, value))
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append((int(tag[1]), line))
        elif tag == "img":
            self.images.append(({name: value for name, value in raw}, line))
        elif tag == "meta":
            key = attrs.get("name") or attrs.get("property")
            if key:
                self.metas[key.lower()] = attrs.get("content", "")
        elif tag == "link" and "canonical" in attrs.get("rel", "").lower().split():
            self.canonical = attrs.get("href", "")
        elif tag == "title" and not self._stack_has("svg"):
            self._in_title, self.title = True, ""
        if push:
            kind = self._kind()
            if tag == "script":
                kind = "data" if "json" in attrs.get("type", "").lower() else "code"
                if kind == "data" and "ld+json" in attrs.get("type", "").lower():
                    self.json_ld.append("")
            elif tag == "style":
                kind = "code"
            elif kind == "prose" and (tag in VERBATIM or "math" in attrs.get("class", "").split() or "data-math" in attrs):
                kind = "verbatim"
            self._stack.append((tag, kind))

    def _stack_has(self, tag: str) -> bool:
        return any(name == tag for name, _ in self._stack)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self._open(tag, attrs, tag not in VOID)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self._open(tag, attrs, False)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                del self._stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title = (self.title or "") + data
        if self._stack and self._stack[-1][0] == "script" and self._stack[-1][1] == "data" and self.json_ld:
            self.json_ld[-1] += data
        if data.strip():
            self.texts.append((self._kind(), data))

    def prose(self) -> str:
        """The text a visitor reads, on one line. Words split by inline tags come together."""
        return " ".join(" ".join(text for kind, text in self.texts if kind in ("prose", "verbatim")).split())


class Site:
    """The files of a built site, and how its URLs map to them."""

    def __init__(self, root: Path) -> None:
        self.root = root
        # os-level names, compared as strings: a link must match in case, as it must on the server.
        self.files: Set[str] = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
        self.pages = sorted(name for name in self.files if name.endswith(".html") and not name.startswith("assets/"))
        self.texts: Dict[str, str] = {}
        self.unread: List[str] = []
        for name in sorted(self.files):
            path = root / name
            if path.suffix.lower() not in TEXT_SUFFIXES:
                self.unread.append(name)
                continue
            try:
                self.texts[name] = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                self.unread.append(name)
        self.docs: Dict[str, Document] = {name: Document(text) for name, text in self.texts.items()
                                          if name.endswith((".html", ".htm", ".svg"))}
        home = self.docs.get("index.html")
        self.url = (home.canonical or "").rstrip("/") if home else ""
        self.base_path = urlsplit(self.url).path.rstrip("/") if self.url else ""

    def locate(self, page: str, url: str, own: bool = False) -> Tuple[str, str, str]:
        """Classifies a URL found on `page`. Returns (kind, path, fragment), where kind is
        "fragment" (this page), "relative", "rooted" (starts with /), "external" (any address
        with a scheme, by SPEC 7.5), "other" (data:, tel: and so on) or "outside".

        own=True is for the places where the build itself writes the site's full address: the
        canonical link, the Open Graph tags, the feed and the sitemap (SPEC 4). There, and only
        there, such an address is "absolute" and its path is looked up in the site."""
        url = url.strip()
        if url.startswith("#"):
            return "fragment", page, unquote(url[1:])
        parts = urlsplit(url)
        fragment = unquote(parts.fragment)
        if parts.scheme in ("http", "https") or url.startswith("//"):
            if own and self.url and (url == self.url or url.startswith(self.url + "/")):
                return "absolute", unquote(urlsplit(url[len(self.url):]).path).lstrip("/"), fragment
            return "external", url, fragment
        if parts.scheme:
            return "other", url, fragment
        path = unquote(parts.path)
        if path.startswith("/"):
            if self.base_path and not (path + "/").startswith(self.base_path + "/"):
                return "outside", path, fragment
            return "rooted", path[len(self.base_path):].lstrip("/"), fragment
        if not path:
            return "fragment" if fragment else "relative", page, fragment
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(page), path))
        if joined.startswith(".."):
            return "outside", path, fragment
        joined = "" if joined == "." else joined
        return "relative", joined + ("/" if path.endswith("/") and joined else ""), fragment

    def file_for(self, path: str) -> Tuple[Optional[str], str]:
        """The file a path from the site root is served from, or None and the reason."""
        if path == "" or path.endswith("/"):
            file = path + "index.html"
            return (file, "") if file in self.files else (None, "there is no such page")
        if path in self.files:
            return path, ""
        if path + "/index.html" in self.files:
            return None, "it is a page and needs a trailing slash"
        return None, "there is no such file"


# --------------------------------------------------------------------------------------------
# The gates
# --------------------------------------------------------------------------------------------

def gate_links(site: Site, report: Report, externals: Dict[str, Set[str]]) -> int:
    checked = 0
    for name, doc in site.docs.items():
        if name.endswith(".svg"):
            continue
        ids = set(doc.ids)
        for tag, attr, value, line, attrs in doc.refs:
            where = f'line {line}: {attr}="{value}"'
            rels = set(attrs.get("rel", "").lower().split())
            canonical = tag == "link" and "canonical" in rels
            kind, path, fragment = site.locate(name, value, own=canonical)
            fetches = attr in ("src", "srcset", "poster", "data") or (tag == "link" and rels & FETCHING_RELS)
            if kind == "external":
                if canonical:
                    report.fail("1 links", name, f"{where} is not an address of this site")
                    continue
                externals.setdefault(path, set()).add(name)
                if fetches and not KATEX.match(path):
                    report.fail("spec 2 requests", name, f"{where} is a third-party request at view time. "
                                                         "Only the pinned KaTeX files are allowed")
                elif fetches and not attrs.get("integrity"):
                    report.fail("spec 2 requests", name, f"{where} must carry an integrity attribute")
                continue
            if kind == "other":
                continue
            checked += 1
            if kind == "outside":
                report.fail("1 links", name, f"{where} points outside the site")
                continue
            if kind == "fragment":
                if fragment and fragment.lower() != "top" and fragment not in ids:
                    report.fail("1 links", name, f'{where}: there is no id "{fragment}" on this page')
                continue
            if kind == "rooted" and name != "404.html":
                # Such a link works at one address only. 404.html is exempt: it is served at any
                # depth and so cannot use relative links.
                report.fail("spec 4 relative", name, f"{where} must be relative to the page, so that the site works under any path")
            file, reason = site.file_for(path)
            if file is None:
                report.fail("1 links", name, f"{where}: {reason}")
            elif fragment and file in site.docs and fragment.lower() != "top" and fragment not in site.docs[file].ids:
                report.fail("1 links", name, f'{where}: there is no id "{fragment}" in {file}')
        for key in ("og:url", "og:image", "twitter:image"):
            value = doc.metas.get(key)
            if value:
                kind, path, _ = site.locate(name, value, own=True)
                if kind == "absolute" and site.file_for(path)[0] is None:
                    report.fail("1 links", name, f'meta {key} "{value}": {site.file_for(path)[1]}')
                elif kind != "absolute" and key == "og:url":
                    report.fail("1 links", name, f'meta {key} "{value}" is not an address of this site')
    for name, text in site.texts.items():
        if not name.endswith(".css"):
            continue
        for match in re.finditer(r"""url\(\s*(['"]?)(.*?)\1\s*\)|@import\s+(['"])(.*?)\3""", text):
            value = match.group(2) if match.group(2) is not None else match.group(4)
            kind, path, _ = site.locate(name, value)
            if kind == "external":
                report.fail("spec 2 requests", name, f'url("{value}") is a third-party request at view time')
            elif kind in ("relative", "rooted"):
                checked += 1
                if site.file_for(path)[0] is None:
                    report.fail("1 links", name, f'url("{value}"): {site.file_for(path)[1]}')
            elif kind == "outside":
                report.fail("1 links", name, f'url("{value}") points outside the site')
    return checked


def gate_structure(site: Site, report: Report) -> None:
    for name in REQUIRED:
        if name not in site.files:
            report.fail("2 structure", name, "this output of SPEC 4 is missing")
    for name in site.pages:
        doc = site.docs[name]
        h1 = sum(1 for level, _ in doc.headings if level == 1)
        if h1 != 1:
            report.fail("2 structure", name, f"has {h1} h1 elements, expected exactly one")
        if not (doc.title or "").strip():
            report.fail("2 structure", name, "has no <title>")
        if not doc.metas.get("description", "").strip():
            report.fail("2 structure", name, "has no meta description")
        if not (doc.canonical or "").strip():
            report.fail("2 structure", name, "has no canonical link")
        elif not re.match(r"https?://", doc.canonical or ""):
            report.fail("2 structure", name, f'canonical link "{doc.canonical}" is not a full address')
        for value, count in sorted(Counter(doc.ids).items()):
            if count > 1:
                report.fail("2 structure", name, f'the id "{value}" is used {count} times')
        previous = 0
        for level, line in doc.headings:
            if previous and level > previous + 1:
                report.fail("spec 7.2 headings", name, f"line {line}: h{level} follows h{previous}, a level is skipped")
            previous = level
        for block in doc.json_ld:
            try:
                json.loads(block)
            except ValueError as exc:
                report.fail("2 structure", name, f"JSON-LD does not parse: {exc}")


def gate_leftovers(site: Site, report: Report) -> None:
    def scan(name: str, text: str, patterns: Iterable[Tuple[str, "re.Pattern[str]"]], where: str = "") -> None:
        for title, pattern in patterns:
            match = pattern.search(text)
            if match:
                report.fail("3 leftovers", name, f'{title} in {where or "the text"}: "{excerpt(text, match.start(), match.end())}"')

    everything = LEFTOVER_SYNTAX + LEFTOVER_WORDS

    def scan_document(name: str, doc: Document) -> None:
        # SPEC 8, gate 3: text inside pre and code is exempt from the brace patterns, because
        # BibTeX, code and formulas use braces. The placeholder words count there as anywhere.
        scan(name, " ".join(t for kind, t in doc.texts if kind in ("prose", "data")), everything)
        scan(name, " ".join(t for kind, t in doc.texts if kind in ("verbatim", "code")), LEFTOVER_WORDS, "code")

    for name, text in site.texts.items():
        if name in site.docs:
            scan_document(name, site.docs[name])
            for tag, attr, value in site.docs[name].attributes:
                if attr not in NOT_PROSE:
                    scan(name, value, everything, f"the {attr} attribute of <{tag}>")
        elif name == "feed.xml":
            try:
                root = ET.fromstring(text)
            except ET.ParseError:
                continue  # reported by the feeds gate
            for element in root.iter():
                if element.tag.endswith("}content"):  # the post as HTML
                    scan_document(name, Document(element.text or ""))
                else:
                    scan(name, " ".join([element.text or "", *element.attrib.values()]), everything)
        elif name.endswith((".css", ".js", ".mjs")):
            scan(name, text, LEFTOVER_WORDS)
        else:
            scan(name, text, everything)


def gate_privacy(site: Site, report: Report, extra: List[Tuple[str, "re.Pattern[str]"]]) -> None:
    for name, raw in site.texts.items():
        decoded = raw
        for _ in range(3):  # entities, and entities inside the escaped HTML of the feed
            decoded = html.unescape(decoded)
        doc = site.docs.get(name)
        # The text as a visitor reads it comes first: its excerpt is the one that gets reported.
        views = ([doc.prose()] if doc else []) + [decoded, raw]
        # Third-party licence texts under assets/fonts/ carry their authors' addresses.
        licence = name.startswith("assets/fonts/")
        found: Dict[str, str] = {}  # what was found -> its message: one message per finding and file
        for view in views:
            if not licence:
                for address in emails(view):
                    found.setdefault(address, f"plain email address: {address}")
            for title, pattern in PRIVACY + extra:
                match = pattern.search(view)
                if match:
                    found.setdefault(title, f'{title}: "{excerpt(view, match.start(), match.end())}"')
        if doc or name == "feed.xml":
            parsed = doc or Document(decoded)
            pieces = [(text, kind == "prose") for kind, text in parsed.texts]
            for _, attr, value in parsed.attributes:
                if attr in URL_ATTRIBUTES:  # SPEC 8: the phone pattern must not fire inside a URL
                    if PHONE_LINK.match(value):
                        found.setdefault(value, f'phone link: "{value.strip()}"')
                elif attr not in NOT_PROSE:
                    pieces.append((value, True))
        else:
            prose = not name.endswith((".css", ".js", ".mjs", ".map"))
            pieces = [(line, prose) for line in raw.splitlines()]
        for piece, prose in pieces:
            for number in phones(piece, prose):
                found.setdefault(number, f'phone number: "{number.strip()}"')
        for message in found.values():
            report.fail("4 privacy", name, message)
    for name in site.unread:
        if name.lower().endswith(".pdf"):
            report.warn(f"{name}: a PDF cannot be searched here. Read it for private details before it is published")
        elif name.lower().endswith(PHOTO_SUFFIXES):
            try:
                data = (site.root / name).read_bytes()
            except OSError:
                continue
            if image_position(data):
                report.fail("4 privacy", name, "the image carries a GPS position in its metadata. Export it again "
                                               "without location data")


def gate_feeds(site: Site, report: Report) -> None:
    listed: Dict[str, Set[str]] = {}
    for name, tag in (("feed.xml", "{http://www.w3.org/2005/Atom}entry/{http://www.w3.org/2005/Atom}link"),
                      ("sitemap.xml", "{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")):
        if name not in site.texts:
            continue  # reported by the structure gate
        try:
            root = ET.fromstring(site.texts[name])
        except ET.ParseError as exc:
            report.fail("5 feeds", name, f"is not well-formed XML: {exc}")
            continue
        urls = {(element.get("href") or element.text or "").strip() for element in root.findall(tag)}
        listed[name] = urls
        for url in sorted(urls):
            kind, path, _ = site.locate(name, url, own=True)
            if kind != "absolute":
                report.fail("5 feeds", name, f'"{url}" is not an address of this site')
            elif site.file_for(path)[0] is None:
                report.fail("5 feeds", name, f'"{url}": {site.file_for(path)[1]}')
    for page in site.pages:
        if re.fullmatch(r"blog/[^/]+/index\.html", page):
            url = site.docs[page].canonical or f"{site.url}/{page[:-len('index.html')]}"
            for name, urls in listed.items():
                if url not in urls:
                    report.fail("5 feeds", name, f"the post {page} is missing ({url})")


def gate_images(site: Site, report: Report) -> None:
    for name in site.pages:
        for attrs, line in site.docs[name].images:
            source = attrs.get("src") or "?"
            if "alt" not in attrs or attrs["alt"] is None:
                report.fail("6 images", name, f'line {line}: img "{source}" has no alt attribute (use alt="" for decoration)')
            for side in ("width", "height"):
                if not (attrs.get(side) or "").strip().isdigit():
                    report.fail("6 images", name, f'line {line}: img "{source}" has no {side} in pixels')


def is_draft(doc: Document) -> bool:
    """True for a post that only a DRAFTS=1 build contains. build.py marks it in its JSON-LD."""
    for block in doc.json_ld:
        try:
            data = json.loads(block)
        except ValueError:
            continue  # reported by the structure gate
        if isinstance(data, dict) and data.get("creativeWorkStatus") == "Draft":
            return True
    return False


def check_external(externals: Dict[str, Set[str]], report: Report) -> None:
    agent = {"User-Agent": "Mozilla/5.0 (compatible; link-check)", "Accept": "*/*"}

    def probe(url: str) -> Optional[str]:
        problem: Optional[str] = None
        for method in ("HEAD", "GET"):  # some servers refuse HEAD
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=agent, method=method), timeout=20) as reply:
                    if reply.status < 400:
                        return None
                    problem = f"HTTP {reply.status}"
            except urllib.error.HTTPError as exc:
                problem = f"HTTP {exc.code}"
            except Exception as exc:  # noqa: BLE001 - DNS, TLS, timeouts: all are a warning here
                problem = str(getattr(exc, "reason", exc)) or type(exc).__name__
        return problem

    urls = sorted(externals)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for url, problem in zip(urls, pool.map(probe, urls)):
            if problem:
                pages = sorted(externals[url])
                more = f" and {len(pages) - 1} more" if len(pages) > 1 else ""
                report.warn(f"external link {url}: {problem} (on {pages[0]}{more})")


def load_patterns(path: Path) -> List[Tuple[str, "re.Pattern[str]"]]:
    """One regular expression per line, case-insensitive. Lines that start with # are comments.
    A match is reported by its line number: the pattern itself may be private."""
    patterns = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            patterns.append((f"private pattern on line {number} of {path.name}", re.compile(line, re.I)))
        except re.error as exc:
            sys.exit(f"check: {path}: line {number} is not a valid regular expression: {exc}")
    return patterns


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check a built site against the quality gates of docs/SPEC.md section 8.")
    parser.add_argument("dist", nargs="?", type=Path, default=ROOT / "dist", help="the built site (default: dist/)")
    parser.add_argument("--external", action="store_true", help="also request every external link; failures are warnings")
    parser.add_argument("--patterns", type=Path, default=ROOT / "sources" / "private_patterns.txt", metavar="FILE",
                        help="extra privacy patterns, one regular expression per line (default: sources/private_patterns.txt)")
    args = parser.parse_args(argv)
    if not (args.dist / "index.html").is_file():
        print(f"check: no built site in {args.dist}. Run `make build` first.", file=sys.stderr)
        return 2

    site, report = Site(args.dist), Report()
    extra = load_patterns(args.patterns) if args.patterns.is_file() else []
    externals: Dict[str, Set[str]] = {}
    links = gate_links(site, report, externals)
    gate_structure(site, report)
    gate_leftovers(site, report)
    gate_privacy(site, report, extra)
    gate_feeds(site, report)
    gate_images(site, report)
    if args.external:
        check_external(externals, report)

    for gate, name, message in sorted(report.failures):
        print(f"FAIL [{gate}] {name}: {message}")
    for message in report.warnings:
        print(f"warning: {message}")
    # A build made with DRAFTS=1 can be checked, and says so: it is not the one to publish.
    drafts = sum(1 for name in site.pages if is_draft(site.docs[name]))
    with_drafts = f" ({drafts} draft{'' if drafts == 1 else 's'})" if drafts else ""
    counts = (f"{len(site.pages)} pages{with_drafts}, {len(site.files)} files, {links} internal links, "
              f"{len(externals)} external links{' requested' if args.external else ''}, "
              f"{len(extra)} private patterns, {len(report.warnings)} warnings")
    if report.failures:
        files = len({name for _, name, _ in report.failures})
        print(f"check: FAILED - {len(report.failures)} problems in {files} files ({counts})")
        return 1
    print(f"check: OK - {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
