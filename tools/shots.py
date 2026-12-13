#!/usr/bin/env python3
"""Full-page screenshots of the built site, or of any web page, at several widths.

    python tools/shots.py                          every page type of dist/ at 1440, 820 and 390 px
    python tools/shots.py --only home,post         some of the standard pages ("drafts": the draft posts)
    python tools/shots.py --path blog/my-post/     another page of the built site
    python tools/shots.py --url URL --out DIR      any page on the web, for example a reference
    python tools/shots.py --only home --selector ".hero" --scale 2    one element, enlarged
    python tools/shots.py --no-js                  the pages as they are without JavaScript
    python tools/shots.py --widths 390 --click "[data-nav-toggle]"    after a click: the open menu

Writes <name>-<width>.png into .shots/ (or --out). A tall page is also cut into screen-sized
parts under parts/, because a 390 x 9000 px image is unreadable once it is scaled to fit a
screen or a model's input.

The post that is shot is the newest published one. A site built with DRAFTS=1 also gets one set
per draft post, named draft-<slug>, so `make shots DRAFTS=1` shows a post before it is published.

Chrome is driven over the DevTools pipe with an isolated, temporary profile. The viewport is set
with device-metrics emulation, so 390 means a layout 390 CSS px wide: a headless window can be
clamped to a larger minimum, the emulated viewport cannot. Each shot is checked for it.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
WIDTHS = (1440, 820, 390)
VIEWPORT_HEIGHTS = {1440: 900, 820: 1180, 390: 844}   # what 100vh means at each width
STANDARD = ("home", "blog", "post", "publications", "news", "cv", "404")
MAX_HEIGHT = 16000          # Chrome cannot paint one image taller than about 16384 px
PART_PIXELS = 1_150_000     # a part is at most this many pixels: it survives downscaling legibly
PART_MAX_HEIGHT = 1560

# Runs in the page: loads lazy images, then lets fonts and images settle.
SETTLE = """
(async () => {
  const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
  const settle = async () => {
    document.querySelectorAll('img[loading="lazy"]').forEach((img) => { img.loading = "eager"; });
    const full = () => Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0);
    for (let y = 0; y < full(); y += window.innerHeight) { window.scrollTo(0, y); await sleep(40); }
    window.scrollTo(0, 0);
    if (document.fonts && document.fonts.ready) { await document.fonts.ready; }
    await Promise.all(Array.from(document.images).map((img) => img.complete ? null :
      new Promise((done) => { img.addEventListener("load", done); img.addEventListener("error", done); })));
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  };
  await Promise.race([settle(), sleep(15000)]);
  return true;
})()
"""


class ChromeError(RuntimeError):
    pass


class Chrome:
    """A headless Chrome with a throwaway profile, spoken to over --remote-debugging-pipe."""

    def __init__(self, binary: str) -> None:
        if not Path(binary).exists():
            raise ChromeError(f"Chrome not found at {binary}. Set the CHROME environment variable to its path.")
        self.profile = tempfile.mkdtemp(prefix="shots-chrome-")
        to_chrome, write_end = os.pipe()
        read_end, from_chrome = os.pipe()

        def wire() -> None:  # in the child: Chrome reads commands on fd 3 and answers on fd 4
            a, b = os.dup(to_chrome), os.dup(from_chrome)
            os.dup2(a, 3)
            os.dup2(b, 4)
            os.close(a)
            os.close(b)

        self.process = subprocess.Popen(
            [binary, "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={self.profile}",
             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
             "--disable-background-networking", "--disable-component-update", "--hide-scrollbars",
             "--mute-audio", "--force-color-profile=srgb", "about:blank"],
            preexec_fn=wire, close_fds=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(to_chrome)
        os.close(from_chrome)
        self._write, self._read = write_end, read_end
        self._buffer = b""
        self._next = 0
        self._events: List[Dict[str, Any]] = []

    def _message(self, deadline: float) -> Dict[str, Any]:
        while b"\0" not in self._buffer:
            ready, _, _ = select.select([self._read], [], [], max(0.0, deadline - time.time()))
            if not ready:
                raise ChromeError("Chrome did not answer in time")
            chunk = os.read(self._read, 1 << 20)
            if not chunk:
                raise ChromeError("Chrome closed the connection")
            self._buffer += chunk
        raw, self._buffer = self._buffer.split(b"\0", 1)
        return json.loads(raw)

    def call(self, method: str, params: Optional[Dict[str, Any]] = None, session: Optional[str] = None,
             timeout: float = 60) -> Dict[str, Any]:
        self._next += 1
        message: Dict[str, Any] = {"id": self._next, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        os.write(self._write, json.dumps(message).encode("utf-8") + b"\0")
        deadline = time.time() + timeout
        while True:
            reply = self._message(deadline)
            if reply.get("id") == self._next:
                if "error" in reply:
                    raise ChromeError(f'{method}: {reply["error"].get("message")}')
                return reply.get("result", {})
            if "method" in reply:
                self._events.append(reply)

    def wait(self, event: str, session: str, timeout: float) -> bool:
        """Waits for an event of this session. False when it does not come in time."""
        deadline = time.time() + timeout
        while True:
            for index, seen in enumerate(self._events):
                if seen.get("method") == event and seen.get("sessionId") == session:
                    del self._events[:index + 1]
                    return True
            try:
                reply = self._message(deadline)
            except ChromeError:
                return False
            if "method" in reply:
                self._events.append(reply)

    def close(self) -> None:
        try:
            self.call("Browser.close", timeout=5)
        except (ChromeError, OSError):
            pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        for fd in (self._write, self._read):
            try:
                os.close(fd)
            except OSError:
                pass
        shutil.rmtree(self.profile, ignore_errors=True)


def png_size(data: bytes) -> Tuple[int, int]:
    return struct.unpack(">II", data[16:24])


class Camera:
    def __init__(self, chrome: Chrome, out: Path, scale: float, parts: bool, scripts: bool = True,
                 click: Optional[str] = None, strict: bool = True) -> None:
        self.chrome, self.out, self.scale, self.parts, self.click = chrome, out, scale, parts, click
        self.scripts, self.strict = scripts, strict
        target = chrome.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.session = chrome.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        chrome.call("Page.enable", session=self.session)
        chrome.call("Emulation.setEmulatedMedia",
                    {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}, self.session)
        if not scripts:
            chrome.call("Emulation.setScriptExecutionDisabled", {"value": True}, self.session)
        self.problems: List[str] = []

    def _capture(self, clip: Dict[str, float]) -> bytes:
        reply = self.chrome.call("Page.captureScreenshot", {
            "format": "png", "captureBeyondViewport": True, "clip": dict(clip, scale=1)}, self.session, timeout=120)
        return base64.b64decode(reply["data"])

    def shoot(self, name: str, url: str, width: int, selector: Optional[str]) -> None:
        chrome, session = self.chrome, self.session
        file = f"{name}-{width}.png"
        for stale in [self.out / file, *(self.out / "parts").glob(f"{name}-{width}-*.png")]:
            stale.unlink(missing_ok=True)
        chrome.call("Emulation.setDeviceMetricsOverride", {
            "width": width, "height": VIEWPORT_HEIGHTS.get(width, 900), "deviceScaleFactor": self.scale,
            "mobile": width < 600}, session)
        chrome._events.clear()
        reply = chrome.call("Page.navigate", {"url": url}, session)
        if reply.get("errorText"):
            self.problems.append(f'{file}: {url} did not load: {reply["errorText"]}')
            return
        if not chrome.wait("Page.loadEventFired", session, 45):
            print(f"  note: {url} was still loading after 45 s; taking the shot anyway")
        if self.scripts:
            if self.click:
                clicked = chrome.call("Runtime.evaluate", {"returnByValue": True, "expression": (
                    "(() => { const el = document.querySelector(%s); if (el) { el.click(); } return Boolean(el); })()"
                    % json.dumps(self.click))}, session)["result"].get("value")
                if not clicked:
                    self.problems.append(f"{file}: nothing matches the selector {self.click}")
                    return
            chrome.call("Runtime.evaluate", {"expression": SETTLE, "awaitPromise": True}, session, timeout=60)
        else:
            time.sleep(0.5)  # nothing can be awaited in a page whose scripts are off
        # Measured by the browser, not by a script in the page, so it also works without JavaScript.
        metrics = chrome.call("Page.getLayoutMetrics", session=session)
        page = {"layout": round(metrics["cssLayoutViewport"]["clientWidth"]),
                "width": math.ceil(metrics["cssContentSize"]["width"]),
                "height": math.ceil(metrics["cssContentSize"]["height"])}
        notes = []
        if page["layout"] != width:
            wrong = f'the page was laid out {page["layout"]} CSS px wide, not {width}'
            if self.strict:
                self.problems.append(f"{file}: {wrong}")
            else:  # a page on the web without a viewport meta tag really is this wide on a phone
                notes.append(wrong)
        if page["width"] > page["layout"]:
            notes.append(f'content overflows the viewport by {page["width"] - page["layout"]} px')

        if selector:
            found = chrome.call("Runtime.evaluate", {"returnByValue": True, "expression": (
                "(() => { const el = document.querySelector(%s); if (!el) { return null; } const r = el.getBoundingClientRect();"
                " return JSON.stringify({x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height}); })()"
                % json.dumps(selector))}, session)["result"].get("value")
            if not found:
                self.problems.append(f"{file}: nothing matches the selector {selector}")
                return
            clip = json.loads(found)
            clip["height"] = min(clip["height"], MAX_HEIGHT)
        else:
            clip = {"x": 0, "y": 0, "width": width, "height": min(page["height"], MAX_HEIGHT)}
            if page["height"] > MAX_HEIGHT:
                notes.append(f'the page is {page["height"]} px tall; the full image stops at {MAX_HEIGHT} px, the parts cover all of it')
        data = self._capture(clip)
        (self.out / file).write_bytes(data)
        pixels = png_size(data)

        count = 0
        part_height = min(PART_MAX_HEIGHT, PART_PIXELS // width)
        if self.parts and not selector and page["height"] > part_height * 1.25:
            (self.out / "parts").mkdir(exist_ok=True)
            count = math.ceil(page["height"] / part_height)
            part_height = math.ceil(page["height"] / count)  # equal parts: no sliver at the end
            for index in range(count):
                top = index * part_height
                piece = self._capture({"x": 0, "y": top, "width": width, "height": min(part_height, page["height"] - top)})
                (self.out / "parts" / f"{name}-{width}-{index + 1:02d}.png").write_bytes(piece)
        if count:
            notes.insert(0, f"{count} parts in parts/")
        print(f"  {file:<26} {pixels[0]} x {pixels[1]} px, layout {page['layout']} CSS px wide"
              + (f"  [{'; '.join(notes)}]" if notes else ""))


def feed_posts(dist: Path) -> List[str]:
    """The paths of the posts, read from the feed, whose entries are newest first."""
    atom = "{http://www.w3.org/2005/Atom}"
    try:
        root = ET.parse(dist / "feed.xml").getroot()
    except (OSError, ET.ParseError):
        return []
    home = next((link.get("href", "") for link in root.findall(f"{atom}link") if link.get("rel") == "alternate"), "")
    links = [entry.get("href", "") for entry in root.findall(f"{atom}entry/{atom}link")]
    return [link[len(home):] for link in links if home and link.startswith(home)]


def draft_posts(dist: Path) -> List[str]:
    """The paths of the posts that only a DRAFTS=1 build contains. tools/build.py marks such a
    page in its JSON-LD, so this does not depend on how the templates show a draft."""
    found = []
    for page in sorted(dist.glob("blog/*/index.html")):
        try:
            text = page.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if re.search(r'"creativeWorkStatus":\s*"Draft"', text):
            found.append(f"blog/{page.parent.name}/")
    return found


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Full-page screenshots of the built site or of any web page.")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist", metavar="DIR", help="the built site (default: dist/)")
    parser.add_argument("--out", type=Path, metavar="DIR", help="where the PNG files go (default: .shots/; required with --url)")
    parser.add_argument("--widths", default=",".join(map(str, WIDTHS)), help="viewport widths in CSS px (default: 1440,820,390)")
    parser.add_argument("--only", default="", help="some of the standard pages: " + ",".join(STANDARD)
                        + ', or "drafts" for the draft posts of a DRAFTS=1 build')
    parser.add_argument("--path", action="append", default=[], metavar="PATH", help='a page of the built site, such as "blog/my-post/"')
    parser.add_argument("--url", action="append", default=[], metavar="URL", help="a page on the web; the built site is not used")
    parser.add_argument("--selector", metavar="CSS", help="capture only the first element that matches")
    parser.add_argument("--scale", type=float, default=1, help="device pixel ratio; 2 gives sharper detail (default: 1)")
    parser.add_argument("--no-js", action="store_true", help='shoot with JavaScript off; the files get "-nojs" in their names')
    parser.add_argument("--click", metavar="CSS", help="click the first element that matches before the shot")
    parser.add_argument("--no-parts", action="store_true", help="do not cut tall pages into parts")
    args = parser.parse_args(argv)
    try:
        widths = [int(value) for value in args.widths.split(",") if value.strip()]
    except ValueError:
        parser.error("--widths takes whole numbers separated by commas")

    shots: List[Tuple[str, str]] = []   # name, URL
    server = None
    full_run = False   # the whole standard set of the built site
    if args.click and args.no_js:
        parser.error("--click needs JavaScript, so it cannot be combined with --no-js")
    if args.url and args.out is None:  # .shots/ holds this site's pages and nothing else
        parser.error("--url needs --out DIR: pictures of other sites do not go into .shots/")
    args.out = args.out or ROOT / ".shots"
    if args.url:
        for url in args.url:
            parts = urlsplit(url)
            shots.append((re.sub(r"[^a-z0-9]+", "-", (parts.netloc + parts.path).lower()).strip("-") or "page", url))
    else:
        if not (args.dist / "index.html").is_file():
            print(f"shots: no built site in {args.dist}. Run `make build` first.", file=sys.stderr)
            return 2
        wanted = [name.strip() for name in args.only.split(",") if name.strip()] or (
            [] if args.path else list(STANDARD) + ["drafts"])
        for name in wanted:
            if name not in STANDARD and name != "drafts":
                parser.error(f"--only: unknown page {name!r}. Choose from {', '.join(STANDARD)}, drafts")
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from serve import base_path, make_server
        server = make_server(args.dist)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_port}{base_path(args.dist)}/"
        posts, drafts = feed_posts(args.dist), draft_posts(args.dist)
        post = next((path for path in posts if path not in drafts), posts[0] if posts else None)
        # The 404 page is requested at a nested address that does not exist, as a visitor would meet it.
        standard = {"home": "", "blog": "blog/", "post": post, "publications": "publications/", "news": "news/",
                    "cv": "cv/", "404": "no-such-section/no-such-page/"}
        for name in wanted:
            if name == "drafts":  # nothing to do in an ordinary build
                shots += [(f"draft-{path.split('/')[-2]}", origin + path) for path in drafts if path != post or "post" not in wanted]
                continue
            if standard[name] is None:
                print("  note: the site has no posts, so there is no post page to shoot")
                continue
            shots.append((name, origin + standard[name]))
        full_run = not args.only and not args.path
        if full_run:
            # Every other published post as well: the only table, figure or "Updated" line of the
            # site may be in one of them, and a page that is never shot is never looked at.
            shots += [(f"post-{path.split('/')[-2]}", origin + path) for path in posts if path != post and path not in drafts]
        for path in args.path:
            shots.append((re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-") or "home", origin + path.lstrip("/")))

    args.out.mkdir(parents=True, exist_ok=True)
    if full_run and not args.no_js and not args.selector:
        # A full run replaces the set, so that an old picture cannot pass for a current one.
        # Sub-folders other than parts/ (a reviewer's own shots, a reference site) are left alone.
        for old in [*args.out.glob("*.png"), *(args.out / "parts").glob("*.png")]:
            old.unlink()
    chrome = None
    try:
        chrome = Chrome(CHROME)
        if args.no_js:
            shots = [(name + "-nojs", url) for name, url in shots]
        camera = Camera(chrome, args.out, args.scale, not args.no_parts, scripts=not args.no_js, click=args.click,
                        strict=not args.url)
        print(f"shots: {len(shots)} pages at {', '.join(map(str, widths))} px -> {args.out}")
        for name, url in shots:
            for width in widths:
                camera.shoot(name, url, width, args.selector)
        problems = camera.problems
    except ChromeError as exc:
        print(f"shots: {exc}", file=sys.stderr)
        return 1
    finally:
        if chrome:
            chrome.close()
        if server:
            server.shutdown()
            server.server_close()
    for problem in problems:
        print(f"shots: FAILED - {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
