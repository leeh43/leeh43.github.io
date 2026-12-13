#!/usr/bin/env python3
"""Draws the site's mark, a Moebius strip, and writes every file that carries it.

    python tools/make_logo.py          # logo.svg, favicon.svg and the mark's tag in macros.html
    python tools/make_logo.py --png    # also apple-touch-icon.png and social-card.png (needs Chrome)

The mark is a band with one half-twist, joined into a loop: a surface with a single side and a
single edge. It is drawn as a shaded ribbon seen from above at an angle. The page script
(theme/static/js/site.js) draws the same strip on a canvas and turns it when the pointer comes
near, with the same formulas, so the numbers below are written into the mark's tag as data
attributes and read from there. docs/DESIGN.md section 7 describes the mark and its rules.
"""

from __future__ import annotations

import argparse
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "theme" / "static" / "img"
MACROS = ROOT / "theme" / "templates" / "macros.html"

RADIUS = 10.0              # of the band's centre line
HALF = 4.8                 # half the band's width
SEGMENTS = 60              # pieces the band is cut into for drawing
YAW = -1.48                # rest pose: turned about the vertical axis, in radians
ELEV = 0.62                # rest pose: how far above the band's plane the eye is, in radians
SWAY = 0.2                 # how far the page script may change the elevation
LIGHT_FROM = (-0.38, 0.62, 0.69)   # towards the light: left, up, towards the reader
PAD = 1.0

# Shadow, light and edge of the ribbon. On paper: --accent-strong, a mint, a darker edge.
ON_PAPER = ("#084c3f", "#6cc4ae", "#063b31")
ON_ACCENT = ("#bfe6da", "#ffffff", "#e9f6f1")   # on the favicon's accent tile
ACCENT = "#0c6b58"         # --accent in theme/static/css/site.css
SURFACE = "#f2f5f4"        # --surface
INK = "#161c1a"            # --ink

Corner = Tuple[float, float]
Quad = Tuple[float, Tuple[Corner, Corner, Corner, Corner], float]   # depth, corners on the page, light 0..1


def quads(yaw: float = YAW, elev: float = ELEV, n: int = SEGMENTS) -> List[Quad]:
    """The band as pieces, farthest first. site.js has the same function."""
    cy, sy, ce, se = math.cos(yaw), math.sin(yaw), math.cos(elev), math.sin(elev)

    def view(u: float, v: float) -> Tuple[float, float, float]:
        half_twist = u / 2
        r = RADIUS + v * math.cos(half_twist)
        x, y, z = r * math.cos(u), v * math.sin(half_twist), r * math.sin(u)
        x1, z1 = x * cy + z * sy, -x * sy + z * cy
        return x1, y * ce - z1 * se, y * se + z1 * ce          # right, up, towards the reader

    pieces: List[Quad] = []
    for i in range(n):
        u0, u1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        um = (u0 + u1) / 2
        a, b, c, d = view(u0, -HALF), view(u0, HALF), view(u1, HALF), view(u1, -HALF)
        p, q, e, f = view(u0, 0), view(u1, 0), view(um, -HALF), view(um, HALF)
        t1 = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        t2 = (f[0] - e[0], f[1] - e[1], f[2] - e[2])
        nx, ny, nz = t1[1] * t2[2] - t1[2] * t2[1], t1[2] * t2[0] - t1[0] * t2[2], t1[0] * t2[1] - t1[1] * t2[0]
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        lit = abs(nx * LIGHT_FROM[0] + ny * LIGHT_FROM[1] + nz * LIGHT_FROM[2]) / length
        light = min(1.0, max(0.0, 0.08 + 0.95 * lit ** 0.9))
        corners = tuple((point[0], -point[1]) for point in (a, b, c, d))
        pieces.append(((a[2] + b[2] + c[2] + d[2]) / 4, corners, light))   # type: ignore[arg-type]
    pieces.sort(key=lambda piece: piece[0])
    return pieces


def box() -> Tuple[float, float]:
    """A frame that holds the strip in every pose the page script can reach."""
    half_width = RADIUS + HALF + PAD
    reach = 0.0
    for step in range(72):
        for elev in (ELEV - SWAY, ELEV, ELEV + SWAY):
            for _, corners, _ in quads(2 * math.pi * step / 72, elev, 36):
                reach = max(reach, max(abs(y) for _, y in corners))
    return round(2 * half_width, 1), round(2 * (reach + PAD), 1)


def mix(dark: str, light: str, t: float) -> str:
    a = [int(dark[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(light[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a[k] + (b[k] - a[k]) * t):02x}" for k in range(3))


def drawing(palette: Sequence[str] = ON_PAPER) -> str:
    """The rest pose as SVG shapes, inside the frame of box()."""
    width, height = box()
    dark, light, edge = palette
    num = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    shapes = []
    for _, (a, b, c, d), lit in quads():
        at = lambda p: f"{num(p[0] + width / 2)} {num(p[1] + height / 2)}"
        colour = mix(dark, light, lit)
        shapes.append(f'<path d="M{at(a)}L{at(b)}L{at(c)}L{at(d)}Z" fill="{colour}" stroke="{colour}" stroke-width=".35"/>'
                      f'<path d="M{at(a)}L{at(d)}M{at(b)}L{at(c)}" fill="none" stroke="{edge}" stroke-width=".55" stroke-linecap="round"/>')
    return "".join(shapes)


def svg(palette: Sequence[str] = ON_PAPER, attrs: str = "") -> str:
    width, height = box()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" stroke-linejoin="round"{attrs}>'
            f"{drawing(palette)}</svg>")


def favicon(corner: int = 14, size: Optional[int] = None) -> str:
    """The strip in light tones on an accent tile."""
    width, height = box()
    scale = 64 * 0.86 / width
    dx, dy = (64 - width * scale) / 2, (64 - height * scale) / 2
    dims = f' width="{size}" height="{size}"' if size else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"{dims}>\n<rect width="64" height="64" rx="{corner}" fill="{ACCENT}"/>\n'
            f'<g transform="translate({dx:.2f} {dy:.2f}) scale({scale:.4f})" stroke-linejoin="round">{drawing(ON_ACCENT)}</g>\n</svg>\n')


def write_macro() -> None:
    """Replaces the mark's tag in macros.html, between its two marker comments."""
    width, height = box()
    text = MACROS.read_text(encoding="utf-8")
    dark, light, edge = ON_PAPER
    tag = (f'<img class="logo{{{{ " " ~ class if class }}}}" src="{{{{ src }}}}" alt="" width="{round(width * 2)}" height="{round(height * 2)}" '
           f'data-logo data-radius="{RADIUS}" data-half="{HALF}" data-yaw="{YAW}" data-elev="{ELEV}" data-sway="{SWAY}" '
           f'data-box="{width} {height}" data-light-from="{" ".join(str(v) for v in LIGHT_FROM)}" '
           f'data-dark="{dark}" data-light="{light}" data-edge="{edge}">')
    pattern = re.compile(r"(\{#- logo:begin.*?-#\}\n).*?(\n\{#- logo:end -#\})", re.S)
    if not pattern.search(text):
        sys.exit(f"{MACROS}: the logo:begin and logo:end markers are missing")
    MACROS.write_text(pattern.sub(lambda match: match.group(1) + tag + match.group(2), text), encoding="utf-8")


def shoot(html: str, name: str, width: int, selector: str, target: Path) -> None:
    """Renders a snippet with tools/shots.py and copies the PNG to `target`."""
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / f"{name}.html"
        page.write_text(html, encoding="utf-8")
        out = Path(tmp) / "out"
        subprocess.run([sys.executable, str(ROOT / "tools" / "shots.py"), "--url", page.as_uri(), "--out", str(out),
                        "--widths", str(width), "--selector", selector], check=True, stdout=subprocess.DEVNULL)
        shutil.copyfile(next(out.glob("*.png")), target)


def write_pngs() -> None:
    import yaml  # only needed here

    site = yaml.safe_load((ROOT / "content" / "site.yml").read_text(encoding="utf-8"))
    person = site["person"]
    role = ", ".join(part for part in (person.get("role"), person.get("org")) if part)
    head = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
    shoot(head + "<style>html, body { margin: 0; } svg { display: block; }</style>" + favicon(corner=0, size=180),
          "touch", 180, "svg", IMG / "apple-touch-icon.png")
    font = (ROOT / "theme" / "static" / "fonts" / "source-sans-3-latin-wght-normal.woff2").as_uri()
    card = f"""{head}<style>
@font-face {{ font-family: "Source Sans 3"; src: url("{font}") format("woff2"); font-weight: 200 900; }}
html, body {{ margin: 0; }}
.card {{ display: flex; flex-direction: column; justify-content: space-between; box-sizing: border-box; width: 1200px; height: 630px; padding: 64px 80px 76px; background: {SURFACE}; color: {INK}; font-family: "Source Sans 3", Arial, sans-serif; }}
.card svg {{ display: block; width: auto; height: 132px; align-self: flex-start; margin-left: -8px; }}
.name {{ margin: 0; font-size: 104px; font-weight: 600; line-height: 1.05; letter-spacing: -0.02em; }}
.role {{ margin: 18px 0 0; color: {ACCENT}; font-size: 42px; font-weight: 500; line-height: 1.25; }}
</style><div class="card">{svg()}<div><p class="name">{person["name"]}</p><p class="role">{role}</p></div></div>"""
    shoot(card, "social-card", 1200, ".card", IMG / "social-card.png")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Draw the site's mark and write the files that carry it.")
    parser.add_argument("--png", action="store_true", help="also render apple-touch-icon.png and social-card.png (needs Chrome)")
    args = parser.parse_args(argv)
    width, height = box()
    (IMG / "logo.svg").write_text(svg() + "\n", encoding="utf-8")
    (IMG / "favicon.svg").write_text(favicon(), encoding="utf-8")
    write_macro()
    print(f"logo: {width} x {height} units, {SEGMENTS} pieces -> logo.svg, favicon.svg, macros.html")
    if args.png:
        write_pngs()
        print("logo: apple-touch-icon.png and social-card.png rendered")
    return 0


if __name__ == "__main__":
    sys.exit(main())
