#!/usr/bin/env python3
"""Draws the site's mark, a Moebius strip, and writes every file that carries it.

    python tools/make_logo.py          # logo.svg, contours.svg, favicon.svg and the mark in macros.html
    python tools/make_logo.py --png    # also apple-touch-icon.png and social-card.png (needs Chrome)

The mark is a band with one half-twist, joined into a loop: a surface with a single side and a
single edge. It is drawn as a shaded ribbon seen from above at an angle. The page script
(theme/static/js/site.js) draws the same strip on a canvas and turns it when the pointer comes
near, with the same formulas, so the numbers below are written into the mark's tag as data
attributes and read from there. docs/DESIGN.md section 7 describes the mark and its rules.
"""

from __future__ import annotations

import argparse
import html
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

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

# Shadow, light and edge of the ribbon.
ON_PAPER = ("#263881", "#94adff", "#1d2a76")
ON_ACCENT = ("#c4d0ff", "#ffffff", "#ebefff")   # on the favicon's accent tile
ACCENT = "#4054c7"         # --accent in theme/static/css/site.css
PAPER = "#ffffff"          # --paper
INK = "#19223a"            # --ink

Corner = Tuple[float, float]
Quad = Tuple[float, Tuple[Corner, Corner, Corner, Corner], float]   # depth, corners on the page, light 0..1


def projection(yaw: float, elev: float) -> Callable[[float, float], Tuple[float, float, float]]:
    """The same surface for the small solid mark and the larger line drawing."""
    cy, sy, ce, se = math.cos(yaw), math.sin(yaw), math.cos(elev), math.sin(elev)

    def view(u: float, v: float) -> Tuple[float, float, float]:
        half_twist = u / 2
        r = RADIUS + v * math.cos(half_twist)
        x, y, z = r * math.cos(u), v * math.sin(half_twist), r * math.sin(u)
        x1, z1 = x * cy + z * sy, -x * sy + z * cy
        return x1, y * ce - z1 * se, y * se + z1 * ce          # right, up, towards the reader

    return view


def quads(yaw: float = YAW, elev: float = ELEV, n: int = SEGMENTS) -> List[Quad]:
    """The band as pieces, farthest first. site.js has the same function."""
    view = projection(yaw, elev)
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


def contours(yaw: float = YAW, elev: float = ELEV, roll: float = -0.32) -> str:
    """Follow the strip lengthwise. A half twist joins each line to its opposite."""
    view = projection(yaw, elev)
    cr, sr = math.cos(roll), math.sin(roll)
    step = 2 * math.pi / 12

    def point(u: float, v: float) -> complex:
        x, y, _ = view(u, v)
        return complex(x, -y) * complex(cr, sr)

    extent = [point(i * math.pi / 90, v) for i in range(180) for v in (-HALF, HALF)]
    xs, ys = [p.real for p in extent], [p.imag for p in extent]
    centre = complex(max(xs) + min(xs), max(ys) + min(ys)) / 2
    scale = min(448 / (max(xs) - min(xs)), 306 / (max(ys) - min(ys)))

    def xy(p: complex) -> str:
        p = complex(250, 170) + scale * (p - centre)
        return f"{p.real:.1f} {p.imag:.1f}"

    paths = []
    for k in range(-21, 22):
        v = HALF * k / 21
        # Cubic segments with matching tangents keep the curves smooth at any scale.
        path = "M" + xy(point(0, v)) + "C"
        for i in range(13):
            u = step * i
            p = point(u, v)
            tangent = (point(u + 0.001, v) - point(u - 0.001, v)) * (step / 0.006)
            if i:
                path += xy(p - tangent) + " " + xy(p) + " "
            if i < 12:
                path += xy(p + tangent) + " "
        paths.append(f'<path d="{path.strip()}"/>')
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 340" fill="none">
<style>
@media (max-width: 350px) { path:nth-child(even) { display: none } path { stroke-width: 1.6 } }
@media (max-width: 205px) { path:not(:nth-child(3n+1)) { display: none } path:nth-child(3n+1) { display: inline; stroke-width: 2 } }
</style>
<defs>
<linearGradient id="ink" x2=".85" y2=".55">
<stop stop-color="#24347b"/><stop offset=".55" stop-color="#576fe6"/><stop offset="1" stop-color="#2a388a"/>
</linearGradient>
</defs>
<g stroke="url(#ink)" stroke-width="1.1" stroke-linecap="round">
""" + "\n".join(paths) + "\n</g>\n</svg>\n"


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
    role = "<br>".join(html.escape(part) for part in (person.get("role"), person.get("org")) if part)
    head = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
    shoot(head + "<style>html, body { margin: 0; } svg { display: block; }</style>" + favicon(corner=0, size=180),
          "touch", 180, "svg", IMG / "apple-touch-icon.png")
    font = (ROOT / "theme" / "static" / "fonts" / "source-sans-3-latin-wght-normal.woff2").as_uri()
    card = f"""{head}<style>
@font-face {{ font-family: "Source Sans 3"; src: url("{font}") format("woff2"); font-weight: 200 900; }}
html, body {{ margin: 0; }}
.card {{ width: 1200px; height: 630px; padding: 56px 64px; box-sizing: border-box; background: {PAPER}; color: {INK}; }}
.spread {{ height: 100%; display: grid; grid-template-columns: 60% 40%; align-items: center; }}
.name {{ margin: 0; font: 600 76px/1.12 "Source Sans 3", sans-serif; letter-spacing: -0.032em; }}
.role {{ margin: 28px 0 0; color: {ACCENT}; font: 500 36px/1.25 "Source Sans 3", sans-serif; }}
.spread svg {{ width: 100%; }}
</style><div class="card"><div class="spread"><div><p class="name">{html.escape(person["name"])}</p>
<p class="role">{role}</p></div>{contours()}</div></div>"""
    shoot(card, "social-card", 1200, ".card", IMG / "social-card.png")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Draw the site's mark and write the files that carry it.")
    parser.add_argument("--png", action="store_true", help="also render apple-touch-icon.png and social-card.png (needs Chrome)")
    args = parser.parse_args(argv)
    width, height = box()
    (IMG / "logo.svg").write_text(svg() + "\n", encoding="utf-8")
    (IMG / "contours.svg").write_text(contours(), encoding="utf-8")
    (IMG / "favicon.svg").write_text(favicon(), encoding="utf-8")
    write_macro()
    print(f"logo: {width} x {height} units, {SEGMENTS} pieces -> logo.svg, contours.svg, favicon.svg, macros.html")
    if args.png:
        write_pngs()
        print("logo: apple-touch-icon.png and social-card.png rendered")
    return 0


if __name__ == "__main__":
    sys.exit(main())
