#!/usr/bin/env python3
"""Serve a built site locally, the way the production host serves it.

    python tools/serve.py [DIR] [--port 8000]

Two things differ from `python -m http.server`. A missing page is answered with the site's own
404.html and status 404, as GitHub Pages does. And when site.url carries a base path
(https://name.github.io/repo), the site also answers under that path, so that the links of
404.html, which start at the base path, work here too.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import re
import sys
from pathlib import Path
from typing import Optional, Sequence
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
TEXT_TYPES = ("text/", "application/javascript", "application/json", "application/xml", "image/svg+xml")


class Handler(http.server.SimpleHTTPRequestHandler):
    base_path = ""   # the path part of site.url, for example "/repo"
    quiet = False
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map,
                          **{".woff2": "font/woff2", ".webmanifest": "application/manifest+json"})

    def translate_path(self, path: str) -> str:
        base = self.base_path
        if base and re.match(re.escape(base) + r"(?:[/?#]|\Z)", path):
            path = path[len(base):] or "/"
        return super().translate_path(path)

    def guess_type(self, path: str) -> str:
        kind = super().guess_type(path)
        return f"{kind}; charset=utf-8" if kind.startswith(TEXT_TYPES) else kind

    def send_error(self, code: int, message: Optional[str] = None, explain: Optional[str] = None) -> None:
        page = Path(self.directory) / "404.html"
        if code != 404 or not page.is_file():
            super().send_error(code, message, explain)
            return
        body = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")  # always show the latest build
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - the base class names it
        if not self.quiet:
            super().log_message(format, *args)


def base_path(directory: Path) -> str:
    """The path under which the site is deployed, read from the home page's canonical link."""
    try:
        home = (directory / "index.html").read_text(encoding="utf-8")
    except OSError:
        return ""
    found = re.search(r'<link rel="canonical" href="([^"]+)"', home)
    return urlsplit(found.group(1)).path.rstrip("/") if found else ""


def make_server(directory: Path, port: int = 0, quiet: bool = True) -> http.server.ThreadingHTTPServer:
    """A server for `directory` on 127.0.0.1. Port 0 picks a free port: see server.server_port."""
    handler = type("SiteHandler", (Handler,), {"base_path": base_path(directory), "quiet": quiet})
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(handler, directory=str(directory)))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Serve a built site on this computer only.")
    parser.add_argument("directory", nargs="?", type=Path, default=ROOT / "dist", help="the built site (default: dist/)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if not (args.directory / "index.html").is_file():
        print(f"serve: no built site in {args.directory}. Run `make build` first.", file=sys.stderr)
        return 2
    try:
        server = make_server(args.directory, args.port, quiet=False)
    except OSError as exc:
        print(f"serve: cannot listen on port {args.port}: {exc.strerror or exc}", file=sys.stderr)
        return 1
    print(f"Serving {args.directory} at http://localhost:{server.server_port}{base_path(args.directory)}/ (Ctrl+C stops it)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
