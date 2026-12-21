"""Tests for the engine. `make test` runs them after building and checking the fixture site.

They use only the fictional site in tools/fixtures/ and temporary directories: content/, dist/
and sources/ are never read or written. Three things are covered: what the build writes, that
the build rejects wrong content with a message that names the place, and that every gate of
tools/check.py fails when its defect is present. A gate that cannot fail protects nothing.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, List, Tuple
from urllib.parse import urljoin

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import build  # noqa: E402
import check  # noqa: E402
import serve  # noqa: E402
import shots  # noqa: E402

FIXTURES = TOOLS / "fixtures" / "content"
EMAIL = "ines@saltmarsh.example"
TIDE = "blog/tide-tables-from-scratch/index.html"
STAFF = "blog/reading-a-wet-staff/index.html"
QUIET = "blog/a-quiet-week-at-the-gauge/index.html"


def run(main: Callable[[List[str]], int], *args: object) -> Tuple[int, str]:
    """Runs a tool in this process. Returns its exit code and everything it printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = main([str(arg) for arg in args])
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
            out.write(str(exc.code))
    return code, out.getvalue()


def run_build(content: Path, out: Path, *flags: str) -> Tuple[int, str]:
    return run(build.main, "--content", content, "--out", out, *flags)


def run_check(site: Path, *flags: object) -> Tuple[int, str]:
    # os.devnull as the pattern file keeps the tests independent of sources/private_patterns.txt.
    return run(check.main, site, *(flags or ("--patterns", os.devnull)))


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"{path.name} does not contain {old!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


class Workspace(unittest.TestCase):
    """A temporary directory per test class, with the fixture site built once into it."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="site-test-"))
        cls.site = cls.tmp / "site"
        cls.code, cls.log = run_build(FIXTURES, cls.site)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self) -> None:
        self.assertEqual(self.code, 0, self.log)
        self.scratch = Path(tempfile.mkdtemp(dir=self.tmp))

    def read(self, name: str, site: Path = None) -> str:
        return ((site or self.site) / name).read_text(encoding="utf-8")

    def fresh(self, name: str) -> Path:
        """A path that does not exist yet, in a directory of its own."""
        return Path(tempfile.mkdtemp(dir=self.scratch)) / name

    def content(self) -> Path:
        """A copy of the fixture content that a test may change."""
        return Path(shutil.copytree(FIXTURES, self.fresh("content")))

    def built(self, content: Path, *flags: str) -> Path:
        out = self.fresh("out")
        code, log = run_build(content, out, *flags)
        self.assertEqual(code, 0, log)
        self.log_of_last_build = log
        return out

    def assertChecks(self, site: Path) -> None:
        code, log = run_check(site)
        self.assertEqual(code, 0, log)


class BuildOutput(Workspace):
    @staticmethod
    def cards(home: str) -> List[str]:
        return re.findall(r'<h3 class="post-card__title"><a href="blog/([\w-]+)/">', home)

    @staticmethod
    def rows(home: str) -> List[str]:
        return re.findall(r'<a class="post-row__title" href="blog/([\w-]+)/">', home)

    def test_fixture_site_passes_every_gate(self) -> None:
        code, log = run_check(self.site)
        self.assertEqual(code, 0, log)
        # The number of files is not written down: it grows with every font, icon or image the
        # theme ships in theme/static/, which is the designer's to change.
        self.assertRegex(log, r"check: OK - 11 pages, \d+ files, \d+ internal links")

    def test_every_output_of_the_spec_is_written(self) -> None:
        for name in ("index.html", "blog/index.html", TIDE, "publications/index.html", "news/index.html",
                     "cv/index.html", "404.html", "feed.xml", "sitemap.xml", "robots.txt",
                     "assets/css/site.css", "assets/js/site.js", "assets/avatar.png", "assets/cv.pdf",
                     "assets/posts/tide-tables-from-scratch/gauge.png"):
            self.assertTrue((self.site / name).is_file(), name)

    def test_same_input_gives_identical_output(self) -> None:
        again = self.built(FIXTURES)
        first = sorted(p.relative_to(self.site).as_posix() for p in self.site.rglob("*") if p.is_file())
        second = sorted(p.relative_to(again).as_posix() for p in again.rglob("*") if p.is_file())
        self.assertEqual(first, second)
        for name in first:
            self.assertEqual((self.site / name).read_bytes(), (again / name).read_bytes(), name)

    def test_links_are_relative_to_the_page(self) -> None:
        home, post = self.read("index.html"), self.read(TIDE)
        for wanted in ('href="blog/"', 'href="./"', 'href="assets/css/site.css?v=', 'src="assets/avatar.png"',
                       'href="blog/tide-tables-from-scratch/"', 'href="feed.xml"'):
            self.assertIn(wanted, home)
        for wanted in ('href="../../"', 'href="../"', 'href="../../cv/"', 'href="../../assets/css/site.css?v=',
                       'src="../../assets/js/site.js?v=', 'href="../calibrating-with-a-bucket/"',
                       'src="../../assets/posts/tide-tables-from-scratch/gauge.png"', 'href="../../feed.xml"',
                       'href="../reading-a-wet-staff/"'):
            self.assertIn(wanted, post)
        for name in ("index.html", TIDE, "blog/index.html", "cv/index.html"):
            self.assertNotRegex(self.read(name), r'(?:href|src)="/', name)

    def test_404_links_start_at_the_site_root(self) -> None:
        page = self.read("404.html")
        for wanted in ('href="/assets/css/site.css?v=', 'src="/assets/js/site.js?v=', 'href="/"', 'href="/blog/"',
                       'href="/feed.xml"', 'href="#main"', '<meta name="robots" content="noindex">'):
            self.assertIn(wanted, page)
        self.assertNotIn("aria-current", page)

    def test_a_base_path_in_site_url_reaches_the_404_page_and_the_absolute_urls(self) -> None:
        content = self.content()
        edit(content / "site.yml", "url: https://ines-marlow.example", "url: https://ines-marlow.example/tides/")
        site = self.built(content)
        self.assertIn('href="/tides/blog/"', self.read("404.html", site))
        self.assertIn('href="/tides/assets/css/site.css?v=', self.read("404.html", site))
        self.assertIn('<link rel="canonical" href="https://ines-marlow.example/tides/blog/">', self.read("blog/index.html", site))
        self.assertIn('href="../"', self.read(TIDE, site))
        self.assertIn("Sitemap: https://ines-marlow.example/tides/sitemap.xml", self.read("robots.txt", site))
        self.assertChecks(site)

    def test_drafts_are_built_only_on_request(self) -> None:
        self.assertIn("1 draft skipped", self.log)
        self.assertFalse((self.site / "blog/notes-for-next-season").exists())
        for name in ("index.html", "blog/index.html", "feed.xml", "sitemap.xml"):
            self.assertNotIn("next-season", self.read(name), name)
        site = self.built(FIXTURES, "--drafts")
        self.assertIn('<span class="draft-flag">Draft</span>', self.read("blog/notes-for-next-season/index.html", site))
        self.assertIn("notes-for-next-season", self.read("feed.xml", site))
        code, log = run_check(site)  # make check DRAFTS=1: the draft is checked like any post
        self.assertEqual(code, 0, log)
        self.assertIn("check: OK - 12 pages (1 draft), ", log)
        self.assertEqual(shots.draft_posts(site), ["blog/notes-for-next-season/"])  # make shots DRAFTS=1
        self.assertEqual(shots.draft_posts(self.site), [])

    def test_the_email_address_is_never_in_the_output(self) -> None:
        for path in self.site.rglob("*"):
            if path.suffix in (".html", ".xml", ".txt", ".js", ".css", ".svg"):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn(EMAIL, text, path)
                self.assertNotIn("mailto:", text.lower(), path)
        home = self.read("index.html")
        self.assertIn('data-email data-user="ines" data-domain="saltmarsh.example">ines [at] saltmarsh.example</span>', home)
        self.assertIn('href="#contact" data-email-link data-user="ines" data-domain="saltmarsh.example"', home)
        self.assertIn('id="contact"', home)
        self.assertNotIn("email", re.search(r'<script type="application/ld\+json">(.*?)</script>', home, re.S).group(1).lower())

    def test_math_is_kept_from_markdown_and_money_and_code_are_not_math(self) -> None:
        post = self.read(TIDE)
        self.assertIn('<span class="math math--inline" data-math="inline">\\omega_k</span>', post)
        self.assertIn('<span class="math math--display" data-math="display">h(t) = h_0 + \\sum_{k=1}^{K} A_k \\cos(\\omega_k t + \\phi_k)</span>', post)
        self.assertIn("costs $5 and a logger that costs $10 are", post)
        self.assertIn("<code>$x$</code>", post)
        self.assertIn("An escaped $ is a dollar sign.", post)
        self.assertEqual(post.count("data-math="), 10)

    def test_katex_is_loaded_only_where_a_post_asks_for_it(self) -> None:
        post = self.read(TIDE)
        self.assertIn(build.KATEX["css"], post)
        self.assertIn(f'integrity="{build.KATEX["js_sri"]}" crossorigin="anonymous" data-katex', post)
        for name in ("index.html", QUIET, "blog/index.html", "404.html"):
            self.assertNotIn("katex", self.read(name).lower(), name)

    def test_one_script_is_loaded_with_defer(self) -> None:
        self.assertEqual(re.findall(r"<script[^>]*\bsrc=[^>]*>", self.read("index.html")),
                         [re.search(r'<script defer src="assets/js/site\.js\?v=\w+">', self.read("index.html")).group()])

    def test_lead_board_shares_only_its_first_table_with_the_featured_card(self) -> None:
        content = self.content()
        path = content / "posts/2026-03-02-tide-tables-from-scratch.md"
        board = """<figure class="poster poster--lead" data-figure="board" id="fig-buoys" data-unit="buoys">
<div class="poster__data">
<table data-cover="Harbour" data-name="East">
<caption>Buoys working</caption>
<thead><tr><th>Day</th><th>Dark</th><th>Lit</th></tr></thead>
<tbody>
<tr data-states="aba"><th>Monday</th><td>2</td><td>1</td></tr>
<tr data-states="abb"><th>Tuesday</th><td>1</td><td>2</td></tr>
</tbody>
</table>
<table data-name="West"><caption>West buoys</caption></table>
</div>
<figcaption>Counts at sunset.</figcaption>
</figure>

"""
        edit(path, "The harbour office", board + "The harbour office")
        site = self.built(content)
        self.assertIn("figures.js?v=", self.read(TIDE, site))
        self.assertNotIn("figures.js", self.read("index.html", site))  # still a side card
        edit(content / "site.yml", "[calibrating-with-a-bucket, tide-tables-from-scratch,",
             "[tide-tables-from-scratch, calibrating-with-a-bucket,")
        site = self.built(content)
        home = self.read("index.html", site)
        self.assertIn('defer src="assets/js/figures.js?v=', home)
        self.assertIn('class="poster poster--preview" data-figure="board" data-unit="buoys" hidden', home)
        self.assertIn('data-states="abb"', home)
        self.assertIn("tide-tables-from-scratch/cover.svg", home)
        for text in ("fig-buoys", "West buoys", "Counts at sunset."):
            self.assertIn(text, self.read(TIDE, site))
            self.assertNotIn(text, home)
        self.assertNotIn("figures.js", self.read("blog/index.html", site))
        self.assertChecks(site)

    def test_kernel_figure_keeps_the_still_and_loads_only_on_its_post(self) -> None:
        content = self.content()
        path = content / "posts/2026-03-02-tide-tables-from-scratch.md"
        figure = ('<figure class="poster kernel" data-rep3d>\n'
                  '<img src="assets/posts/tide-tables-from-scratch/gauge.png" alt="Kernel slice">\n'
                  '<figcaption>A slice through the kernel.</figcaption>\n</figure>\n\n')
        edit(path, "The harbour office", figure + "The harbour office")
        site = self.built(content)
        post = self.read(TIDE, site)
        self.assertIn('defer src="../../assets/js/rep3d.js?v=', post)
        self.assertIn('src="../../assets/posts/tide-tables-from-scratch/gauge.png" alt="Kernel slice"', post)
        self.assertIn("A slice through the kernel.", self.read("feed.xml", site))
        for name in ("index.html", QUIET, STAFF, "blog/index.html", "feed.xml"):
            self.assertNotIn("rep3d.js", self.read(name, site), name)
        self.assertChecks(site)

    def test_short_contents_labels_keep_the_original_heading_and_anchor(self) -> None:
        content = self.content()
        edit(content / "posts/2026-03-02-tide-tables-from-scratch.md", "## The model",
             '## The model {data-toc-label="Tides"}')
        post = self.read(TIDE, self.built(content))
        self.assertIn('<li><a href="#the-model">Tides</a></li>', post)
        self.assertIn('<h2 id="the-model">The model</h2>', post)

    def test_images_get_figures_captions_sizes_and_lazy_loading(self) -> None:
        post = self.read(TIDE)
        self.assertIn('<figure class="figure">\n<img alt="The tide gauge at low water, with the staff exposed down to the two metre mark" '
                      'src="../../assets/posts/tide-tables-from-scratch/gauge.png" width="960" height="540" loading="lazy" decoding="async">', post)
        self.assertIn('<figcaption>The gauge at low water. The staff is read by eye <em>and</em> by a pressure sensor, '
                      '<a href="../reading-a-wet-staff/">as described here</a>.</figcaption>', post)
        self.assertIn('alt="The same gauge, smaller" width="240" height="135" loading="lazy" decoding="async">', post)
        # A cover is for the cards and the link preview. The post itself shows its figures in the text.
        home = self.read("index.html")
        self.assertIn('cover.svg" alt="Three overlapping wave lines of different lengths on a pale background" width="1200" height="630"', home)
        self.assertIn('cover.jpg" alt="A striped measuring staff standing in dark water" width="1200" height="630"', home)
        self.assertNotIn("cover.svg", post)
        self.assertIn('src="assets/avatar.png" alt="Portrait of Ines Marlow" width="400" height="400"', self.read("index.html"))

    def test_code_tables_and_footnotes(self) -> None:
        post = self.read(TIDE)
        self.assertIn('<div class="highlight"><pre tabindex="0"><span></span><code><span class="kn">import</span>', post)
        self.assertIn("{{ constituents }}  {% not a template %}", post)
        self.assertIn('<div aria-label="Table" class="table-wrap" role="region" tabindex="0">\n<table>', post)
        self.assertIn('<sup id="fnref:linear"><a class="footnote-ref" href="#fn:linear">1</a></sup>', post)
        self.assertIn('<li id="fn:linear">', post)
        self.assertIn("title   = {{Tide Tables from a Single Gauge}},", post)
        self.assertIn('data-copy="citation-bibtex"', post)
        self.assertNotIn("Citation", self.read(QUIET))

    def test_the_contents_list_needs_three_sections(self) -> None:
        post = self.read(TIDE)
        self.assertIn('<details class="toc">', post)
        self.assertIn('<summary id="toc-title">Contents</summary>', post)
        self.assertEqual(re.findall(r'<li><a href="#([\w-]+)">', post.split("data-toc")[1].split("</nav>")[0]),
                         ["the-model", "fitting", "results", "what-it-does-not-do"])
        self.assertNotIn("data-toc", self.read(QUIET))
        self.assertIn("data-toc", self.read("blog/calibrating-with-a-bucket/index.html"))

    def test_a_heading_cannot_take_an_id_the_templates_use(self) -> None:
        content = self.content()
        edit(content / "posts/2026-01-18-a-quiet-week-at-the-gauge.md", "## The stuck float", "## Main\n\nText.\n\n## Contact")
        site = self.built(content)
        self.assertIn('<h2 id="section-main">Main</h2>', self.read(QUIET, site))
        self.assertIn('<h2 id="section-contact">Contact</h2>', self.read(QUIET, site))
        self.assertChecks(site)

    def test_post_page_parts(self) -> None:
        post = self.read(TIDE)
        self.assertIn('<time class="post__date" datetime="2026-03-02">Mar 2, 2026</time>', post)
        self.assertIn("2 min read", post)
        self.assertIn('Updated <time datetime="2026-03-20">Mar 20, 2026</time>', post)
        self.assertRegex(post, r'rel="prev">\s*<span class="post-nav__label">Previous</span>\s*<span class="post-nav__title">A quiet week at the gauge</span>')
        self.assertNotIn('rel="next"', post)  # it is the newest post
        oldest = self.read("blog/why-i-log-everything-twice/index.html")
        self.assertIn('rel="next"', oldest)
        self.assertNotIn('rel="prev"', oldest)
        self.assertIn('<a class="site-nav__link" href="../" aria-current="true">Blog</a>', post)
        self.assertNotIn('<ul class="link-row post__links">', self.read(QUIET))  # a post without links has no link row

    def test_home_introduction_and_biography(self) -> None:
        home = self.read("index.html")
        self.assertNotIn('class="hero__focus"', home)
        self.assertIn('<details class="about" id="about">', home)
        self.assertLess(home.index('id="about"'), home.index('id="home-blog-title"'))
        bio = home.split('id="about"')[1].split('</details>')[0]
        for item in ('<summary>About me</summary>', 'I measure tides.', 'Port Aven', 'Tidal harmonics'):
            self.assertIn(item, bio)
        content = self.content()
        edit(content / "site.yml", "  bio: |", "  focus: I study tides & water levels.\n  bio: |")
        home = self.read("index.html", self.built(content))
        self.assertIn('<p class="hero__focus">I study tides &amp; water levels.</p>', home)
        self.assertEqual(home.count("I study tides"), 1)

    def test_home_prose_introduction_replaces_affiliation_rows(self) -> None:
        content = self.content()
        path = content / "site.yml"
        text = re.sub(r"  affiliations:.*?(?=^  links:)", "", path.read_text(encoding="utf-8"), flags=re.S | re.M)
        path.write_text(text.replace("  bio: |", "  intro: |\n    I work at Port Aven.\n\n"
                                    "    I write [field notes](blog/).\n  focus: I study tides.\n  bio: |"),
                        encoding="utf-8")
        site = self.built(content)
        opening, details = self.read("index.html", site).split('<details class="about" id="about">')
        intro = opening.split('<div class="hero__intro">')[1]
        self.assertNotIn('class="affiliations"', intro)
        self.assertEqual(re.findall(r"<p[^>]*>(.*?)</p>", intro),
                         ["I work at Port Aven.", 'I write <a href="blog/">field notes</a>.', "I study tides."])
        self.assertIn("I measure tides.", details)
        self.assertChecks(site)

    def test_home_page_lists(self) -> None:
        home = self.read("index.html")
        # The cards are the posts of home.featured, in that order. Rows are the posts that are not a card.
        self.assertEqual(self.cards(home), ["calibrating-with-a-bucket", "tide-tables-from-scratch", "reading-a-wet-staff"])
        self.assertEqual(self.rows(home), ["a-quiet-week-at-the-gauge", "why-i-log-everything-twice"])
        self.assertEqual(re.findall(r'<article class="post-card( post-card--lead)?">', home), [" post-card--lead", "", ""])
        # The typographic entry leaves the cover empty and gives the heading the full row.
        self.assertIn('<div class="post-card__cover post-card__cover--type" aria-hidden="true"></div>', home)
        self.assertEqual(home.count('<li class="pub pub--selected"'), 4)
        self.assertLess(home.index("Tide Tables from a Single Gauge"), home.index("Logging Everything Twice"))
        dates = re.findall(r'<time class="news-item__date" datetime="([\d-]+)">([^<]+)</time>', home)
        self.assertEqual(len(dates), 8)  # home.news
        self.assertEqual(dates[:3], [("2026-03-20", "Mar 20, 2026"), ("2026-03-02", "Mar 2, 2026"), ("2026-03", "Mar 2026")])
        self.assertEqual(self.read("news/index.html").count('<li class="news-item">'), 11)
        self.assertIn('<aside class="callout"', home)
        self.assertIn('<a class="profile-link" href="cv/">', home)  # a profile link into the site

    def test_expandable_news_preserves_inline_markdown(self) -> None:
        content = self.content()
        edit(content / "news.yml", '- date: "2026-03-20"', '- date: "2026-03-20"\n  details: More *observations* at [the station](cv/).')
        site = self.built(content)
        for path, href in (("index.html", "cv/"), ("news/index.html", "../cv/")):
            page = self.read(path, site)
            self.assertEqual(page.count('<details class="news-item__details">'), 1)
            details = page.split('<details class="news-item__details">')[1].split("</details>")[0]
            self.assertIn('<summary>Details</summary>', details)
            self.assertIn(f'More <em>observations</em> at <a href="{href}">the station</a>.', details)

    def test_latest_writing_follows_publication_order_even_with_featured_posts(self) -> None:
        content = self.content()
        edit(content / "site.yml", "  posts_featured: 3\n  posts_listed: 6",
             "  latest_writing: true\n  posts_featured: 1\n  posts_listed: 3")
        home = self.read("index.html", self.built(content))
        self.assertIn('id="home-blog-title">Latest writing</h2>', home)
        self.assertEqual(self.cards(home), ["tide-tables-from-scratch"])
        self.assertEqual(self.rows(home), ["a-quiet-week-at-the-gauge", "reading-a-wet-staff", "calibrating-with-a-bucket"])

        # Publish the newer, unfeatured draft without touching the homepage.
        edit(content / "posts/2026-04-01-notes-for-next-season.md", "draft: true", "draft: false")
        home = self.read("index.html", self.built(content))
        self.assertEqual(self.cards(home), ["notes-for-next-season"])
        self.assertEqual(self.rows(home), ["tide-tables-from-scratch", "a-quiet-week-at-the-gauge", "reading-a-wet-staff"])

    def test_home_cards_without_a_featured_list(self) -> None:
        content = self.content()
        edit(content / "site.yml", "  featured: [calibrating-with-a-bucket, tide-tables-from-scratch, reading-a-wet-staff]\n", "")
        home = self.read("index.html", self.built(content))
        # Posts marked featured: true first, newest first within each group.
        self.assertEqual(self.cards(home), ["tide-tables-from-scratch", "calibrating-with-a-bucket", "a-quiet-week-at-the-gauge"])
        self.assertEqual(self.rows(home), ["reading-a-wet-staff", "why-i-log-everything-twice"])
        edit(content / "site.yml", "  posts_featured: 3\n", "  featured: []\n  posts_featured: 3\n")  # an empty list is no list
        self.assertEqual(self.cards(self.read("index.html", self.built(content)))[0], "tide-tables-from-scratch")

    def test_the_featured_list_is_cut_to_the_number_of_cards_and_never_filled_up(self) -> None:
        content = self.content()
        edit(content / "site.yml", "posts_featured: 3", "posts_featured: 2")
        home = self.read("index.html", self.built(content))
        self.assertEqual(self.cards(home), ["calibrating-with-a-bucket", "tide-tables-from-scratch"])
        self.assertEqual(self.rows(home), ["a-quiet-week-at-the-gauge", "reading-a-wet-staff", "why-i-log-everything-twice"])
        edit(content / "site.yml", "featured: [calibrating-with-a-bucket, tide-tables-from-scratch, reading-a-wet-staff]",
             "featured: [why-i-log-everything-twice]")
        edit(content / "site.yml", "posts_featured: 2", "posts_featured: 3")
        home = self.read("index.html", self.built(content))
        self.assertEqual(self.cards(home), ["why-i-log-everything-twice"])
        self.assertEqual(len(self.rows(home)), 4)

    def test_a_featured_draft_gets_its_card_only_in_a_drafts_build(self) -> None:
        content = self.content()
        edit(content / "site.yml", "featured: [calibrating-with-a-bucket,", "featured: [notes-for-next-season, calibrating-with-a-bucket,")
        home = self.read("index.html", self.built(content))
        self.assertIn('site.yml: home: field "featured": entry 1: "notes-for-next-season" is a draft, so it gets no card',
                      self.log_of_last_build)
        self.assertEqual(self.cards(home), ["calibrating-with-a-bucket", "tide-tables-from-scratch", "reading-a-wet-staff"])
        home = self.read("index.html", self.built(content, "--drafts"))
        self.assertEqual(self.cards(home), ["notes-for-next-season", "calibrating-with-a-bucket", "tide-tables-from-scratch"])

    def test_news_of_the_same_month_keeps_the_order_of_the_file(self) -> None:
        page = self.read("news/index.html")
        self.assertEqual(page.count('datetime="2025-08">Aug 2025</time>'), 2)
        first, second = page.index("Started a visiting fellowship"), page.index("Same month as the item above")
        self.assertLess(first, second)
        self.assertLess(page.index("2025-09-14"), first)   # newer items above
        self.assertLess(second, page.index("2025-06-10"))  # older items below

    def test_publications(self) -> None:
        page, home = self.read("publications/index.html"), self.read("index.html")
        self.assertEqual(re.findall(r'<h2 class="pub-year__title" id="year-(\d+)">', page), ["2026", "2025", "2024", "2022"])
        self.assertEqual(page.count('<li class="pub'), 7)
        # No-break spaces (U+00A0) inside each name and before "et al.", so a name never splits over two lines.
        self.assertIn('<p class="pub__authors"><strong class="pub__me">I.\u00a0R.\u00a0Marlow</strong>, T.\u00a0Okafor</p>', page)
        self.assertIn('T.\u00a0Okafor, L.\u00a0Brandt, <strong class="pub__me">I.\u00a0R.\u00a0Marlow*</strong>, S.\u00a0Ito,\u00a0et\u00a0al.</p>', page)
        self.assertIn('<p class="pub__authors"><strong class="pub__me">I\u00a0Marlow</strong></p>', page)
        self.assertIn('</span>&nbsp;<span class="pub__year">', page)
        self.assertIn('<span class="pub__note">Oral</span>', page)
        self.assertIn('aria-label="Paper: Tide Tables from a Single Gauge">Paper</a>', page)
        self.assertIn('<a href="../blog/tide-tables-from-scratch/" aria-label="Post: Tide Tables from a Single Gauge">Post</a>', page)
        self.assertIn('<a href="blog/tide-tables-from-scratch/" aria-label="Post: Tide Tables from a Single Gauge">Post</a>', home)
        self.assertNotIn("pub__summary", page)  # summaries belong to the selected items on the home page
        self.assertIn('<p class="pub__summary">Pressure sensors drift, but they drift <em>slowly</em>', home)
        self.assertIn("7 publications from 2022 to 2026, newest first.", page)

    def test_cv_leaves_out_empty_sections(self) -> None:
        page = self.read("cv/index.html")
        self.assertEqual(re.findall(r'<h2 class="cv-section__title" id="cv-\w+">([^<]+)</h2>', page), ["Experience", "Education", "Service"])
        self.assertIn('<time datetime="2024-10">Oct 2024</time> to present', page)
        self.assertIn('<time datetime="2022-07">Jul 2022</time> to <time datetime="2024-09">Sep 2024</time>', page)
        self.assertIn('<time datetime="2017">2017</time>', page)
        self.assertIn('href="../assets/cv.pdf">Download the CV as PDF</a>', page)
        self.assertIn("Experience, education and service.", page)

    def test_head_metadata(self) -> None:
        home, post, blog = self.read("index.html"), self.read(TIDE), self.read("blog/index.html")
        self.assertIn("<title>Ines Marlow</title>", home)
        self.assertIn("<title>Blog | Ines Marlow</title>", blog)
        self.assertIn("<title>Tide tables from scratch | Ines Marlow</title>", post)
        self.assertIn('<link rel="canonical" href="https://ines-marlow.example/">', home)
        self.assertIn('<link rel="canonical" href="https://ines-marlow.example/blog/tide-tables-from-scratch/">', post)
        self.assertIn('<meta name="description" content="A tide table is a short sum of cosines.', post)
        self.assertIn('<link rel="alternate" type="application/atom+xml" title="Ines Marlow" href="../../feed.xml">', post)
        # The theme brings its own mark (theme/static/img/favicon.svg), so the build links that
        # one and does not write the generated favicon.svg (Build.favicon_path).
        self.assertIn('<link rel="icon" href="assets/img/favicon.svg" type="image/svg+xml">', home)
        self.assertIn('<meta property="og:type" content="article">', post)
        self.assertIn('<meta property="article:published_time" content="2026-03-02">', post)
        self.assertIn('"@type": "Person"', home)
        self.assertIn('"@type": "BlogPosting"', post)
        self.assertIn('<html lang="en">', home)
        for page in (home, post, blog):
            self.assertEqual(page.count("<h1"), 1)

    def test_the_preview_image_is_a_raster_cover_or_the_card(self) -> None:
        staff, tide = self.read(STAFF), self.read(TIDE)
        self.assertIn('<meta property="og:image" content="https://ines-marlow.example/assets/posts/reading-a-wet-staff/cover.jpg">', staff)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', staff)
        # An SVG cover cannot be a preview, so the theme's card is used, ahead of the portrait.
        self.assertIn('<meta property="og:image" content="https://ines-marlow.example/assets/img/social-card.png">', tide)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', tide)

    def test_feed_and_sitemap(self) -> None:
        atom = "{http://www.w3.org/2005/Atom}"
        feed = ET.fromstring(self.read("feed.xml"))
        entries = feed.findall(f"{atom}entry")
        self.assertEqual([e.find(f"{atom}link").get("href").split("/")[-2] for e in entries],
                         ["tide-tables-from-scratch", "a-quiet-week-at-the-gauge", "reading-a-wet-staff",
                          "calibrating-with-a-bucket", "why-i-log-everything-twice"])
        self.assertEqual(feed.find(f"{atom}updated").text, "2026-03-20T00:00:00Z")
        body = entries[0].find(f"{atom}content").text
        self.assertIn('src="https://ines-marlow.example/assets/posts/tide-tables-from-scratch/gauge.png"', body)
        self.assertIn('href="https://ines-marlow.example/blog/calibrating-with-a-bucket/"', body)
        self.assertIn('href="https://ines-marlow.example/blog/tide-tables-from-scratch/#fn:linear"', body)
        self.assertNotIn(build.URL_OPEN, body)
        ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        urls = {u.find(f"{ns}loc").text: u.find(f"{ns}lastmod") for u in ET.fromstring(self.read("sitemap.xml"))}
        self.assertEqual(len(urls), 10)
        self.assertNotIn("https://ines-marlow.example/404.html", urls)
        self.assertEqual(urls["https://ines-marlow.example/blog/tide-tables-from-scratch/"].text, "2026-03-20")
        self.assertIsNone(urls["https://ines-marlow.example/cv/"])

    def test_a_very_long_title_is_kept_whole(self) -> None:
        title = ("On the unreasonable difficulty of reading a wet wooden staff at night, in rain, with a torch held in the "
                 "teeth, and why the pressure sensor, for all its drift, wins in the end")
        self.assertIn(f'<h1 class="post__title">{title}</h1>', self.read(STAFF))
        self.assertIn(f"{title}</a>", self.read("index.html"))
        self.assertIn(f"{title}</a></h2>", self.read("blog/index.html"))
        self.assertIn(f'<span class="post-nav__title">{title}</span>', self.read(QUIET))

    def test_new_post_scaffold_is_a_draft_that_cannot_be_published_unfinished(self) -> None:
        content = self.content()
        code, log = run(build.main, "--content", content, "--new-post", 'Hello, "World": a test!')
        self.assertEqual(code, 0, log)
        path = content / "posts" / f"{dt.date.today().isoformat()}-hello-world-a-test.md"
        self.assertIn('title: "Hello, \\"World\\": a test!"', path.read_text(encoding="utf-8"))
        self.assertEqual(run(build.main, "--content", content, "--new-post", 'Hello, "World": a test!')[0], 1)  # no overwrite
        self.built(content)
        self.assertIn("2 drafts skipped", self.log_of_last_build)
        site = self.built(content, "--drafts")
        self.assertIn('Hello, "World": a test!', self.read("blog/hello-world-a-test/index.html", site).replace("&#34;", '"'))
        code, log = run_check(site)  # the placeholders in the scaffold stop an unfinished post at the gate
        self.assertEqual(code, 1, log)
        self.assertIn("[3 leftovers] blog/hello-world-a-test/index.html: TODO", log)


class EdgeCases(Workspace):
    def test_no_portrait_file_means_the_monogram(self) -> None:
        content = self.content()
        (content / "assets/avatar.png").unlink()
        site = self.built(content)
        self.assertIn("does not exist, so the monogram is shown", self.log_of_last_build)
        # The monogram is decoration beside the name, never announced as a portrait.
        home = self.read("index.html", site)
        self.assertIn('<span class="avatar avatar--monogram" aria-hidden="true">IM</span>', home)
        self.assertIn('<span class="avatar avatar--monogram post__avatar" aria-hidden="true">IM</span>', self.read(TIDE, site))
        # Without a portrait the social preview falls back to the theme's card.
        self.assertIn('<meta property="og:image" content="https://ines-marlow.example/assets/img/social-card.png">', home)
        self.assertIn('<meta property="og:image:width" content="1200">', home)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', home)
        self.assertChecks(site)

    def test_optional_person_fields_can_be_left_out(self) -> None:
        content = self.content()
        site_yml = content / "site.yml"
        for line in ("  location: Port Aven\n", "  email: ines@saltmarsh.example\n", "  avatar: assets/avatar.png\n",
                     "  interests: [Tidal harmonics, Low-power sensors, Open data]\n",
                     "    - {label: Email, icon: email, url: email}\n", "      url: https://saltmarsh.example\n"):
            edit(site_yml, line, "")
        site = self.built(content)
        home = self.read("index.html", site)
        # No portrait picture is left. The only picture above the blog is the mark in the header.
        for gone in ("hero__location", "Interests", 'id="contact"', "data-email", '<img class="avatar'):
            self.assertNotIn(gone, home.split("home-blog")[0] + home.split("<footer")[1])
        self.assertEqual((home.split("home-blog")[0] + home.split("<footer")[1]).count("<img"), 1)
        self.assertIn('<span class="affiliation__name">Saltmarsh Institute</span>', home)
        self.assertChecks(site)

    def test_sections_without_content_are_left_out(self) -> None:
        content = self.content()
        (content / "news.yml").write_text("[]\n", encoding="utf-8")
        text = (content / "site.yml").read_text(encoding="utf-8")
        text = re.sub(r"  callout:.*?(?=^nav:)", "", text, flags=re.S | re.M).replace("posts_featured: 3", "posts_featured: 0")
        (content / "site.yml").write_text(text, encoding="utf-8")
        (content / "publications.yml").write_text(
            (content / "publications.yml").read_text(encoding="utf-8").replace("selected: true", "selected: false"), encoding="utf-8")
        site = self.built(content)
        home = self.read("index.html", site)
        for gone in ("home-news", "callout", "Selected publications", "post-cards"):
            self.assertNotIn(gone, home)
        self.assertEqual(home.count('<li class="post-row">'), 5)
        self.assertEqual(re.findall(r"<h2[^>]*>([^<]+)</h2>", home), ["Selected writing"])
        self.assertIn('<summary>About me</summary>', home)
        self.assertIn('<p class="empty">No news yet.</p>', self.read("news/index.html", site))
        self.assertChecks(site)

    def test_a_site_without_posts_or_publications(self) -> None:
        content = self.content()
        shutil.rmtree(content / "posts")
        (content / "news.yml").write_text("", encoding="utf-8")
        (content / "publications.yml").write_text("[]\n", encoding="utf-8")
        text = (content / "site.yml").read_text(encoding="utf-8")
        text = text.replace("(blog/tide-tables-from-scratch/)", "(blog/)").replace("url: blog/tide-tables-from-scratch/", "url: blog/")
        text = re.sub(r"  featured: \[.*\]\n", "", text)
        (content / "site.yml").write_text(text, encoding="utf-8")
        os.environ["SOURCE_DATE_EPOCH"] = "1700000000"
        try:
            site = self.built(content)
        finally:
            del os.environ["SOURCE_DATE_EPOCH"]
        home = self.read("index.html", site)
        self.assertNotIn("home-blog", home)
        self.assertNotIn("Selected publications", home)
        self.assertIn('<p class="empty">No posts yet.</p>', self.read("blog/index.html", site))
        self.assertIn('<p class="empty">No publications listed yet.</p>', self.read("publications/index.html", site))
        self.assertIn("<updated>2023-11-14T22:13:20Z</updated>", self.read("feed.xml", site))
        self.assertNotIn("<entry>", self.read("feed.xml", site))
        self.assertChecks(site)

    def test_a_missing_cv_pdf_only_drops_the_download_link(self) -> None:
        content = self.content()
        (content / "assets/cv.pdf").unlink()
        site = self.built(content)
        self.assertIn("so the CV page has no download link", self.log_of_last_build)
        self.assertNotIn("Download", self.read("cv/index.html", site))
        self.assertChecks(site)

    def test_an_address_with_a_scheme_is_external_even_at_the_sites_own_address(self) -> None:
        # SPEC 7.5. The fixture links to a project site that shares the origin of site.url:
        # from the bio, a news item, a publication, a post's link row and a post's body.
        project = 'href="https://ines-marlow.example/tide-gauge/"'
        for name, count in (("index.html", 3), ("news/index.html", 1), ("publications/index.html", 1),
                            ("blog/index.html", 1), (TIDE, 2)):
            self.assertEqual(self.read(name).count(project), count, name)
        self.assertIn('<a href="https://ines-marlow.example/tide-gauge/live.html">live readings</a>', self.read(TIDE))
        self.assertIn('href="https://ines-marlow.example/tide-gauge/"', self.read("feed.xml"))
        # Not even an address that names a page of this very site is rewritten or looked up.
        content = self.content()
        edit(content / "news.yml", "(blog/tide-tables-from-scratch/)", "(https://ines-marlow.example/blog/no-such-post/)")
        edit(content / "site.yml", "url: cv/", "url: https://ines-marlow.example/cv/")
        site = self.built(content)
        self.assertIn('<a href="https://ines-marlow.example/blog/no-such-post/">Tide tables from scratch</a>', self.read("news/index.html", site))
        self.assertIn('<a class="profile-link" href="https://ines-marlow.example/cv/">', self.read("index.html", site))
        self.assertChecks(site)
        # Under a base path the origin is shared as well.
        edit(content / "site.yml", "url: https://ines-marlow.example\n", "url: https://ines-marlow.example/tides\n")
        site = self.built(content)
        self.assertEqual(self.read(TIDE, site).count('href="https://ines-marlow.example/tide-gauge/"'), 2)
        self.assertChecks(site)

    def test_refuses_to_empty_a_directory_that_is_not_a_build(self) -> None:
        target = self.fresh("precious")
        target.mkdir()
        (target / "notes.txt").write_text("keep me", encoding="utf-8")
        code, log = run_build(FIXTURES, target)
        self.assertNotEqual(code, 0)
        self.assertIn("refusing to empty", log)
        self.assertEqual((target / "notes.txt").read_text(encoding="utf-8"), "keep me")
        code, log = run_build(FIXTURES, FIXTURES.parent)
        self.assertIn("refusing to write", log)

    def test_image_sizes_are_read_from_the_file(self) -> None:
        assets = FIXTURES / "assets"
        self.assertEqual(build.image_size(assets / "avatar.png"), (400, 400))
        self.assertEqual(build.image_size(assets / "posts/reading-a-wet-staff/cover.jpg"), (1200, 630))
        self.assertEqual(build.image_size(assets / "posts/tide-tables-from-scratch/cover.svg"), (1200, 630))
        gif = self.scratch / "a.gif"
        gif.write_bytes(b"GIF89a" + (7).to_bytes(2, "little") + (5).to_bytes(2, "little") + b"\x00" * 8)
        self.assertEqual(build.image_size(gif), (7, 5))
        webp = self.scratch / "a.webp"
        webp.write_bytes(b"RIFF\x00\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00" + (639).to_bytes(3, "little") + (479).to_bytes(3, "little"))
        self.assertEqual(build.image_size(webp), (640, 480))
        turned = self.scratch / "turned.jpg"  # EXIF orientation 6: shown as 30 wide and 40 high
        exif = b"Exif\x00\x00MM\x00\x2a\x00\x00\x00\x08\x00\x01\x01\x12\x00\x03\x00\x00\x00\x01\x00\x06\x00\x00\x00\x00\x00\x00"
        frame = b"\x08" + (30).to_bytes(2, "big") + (40).to_bytes(2, "big") + b"\x03" + b"\x00" * 9
        turned.write_bytes(b"\xff\xd8\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif
                           + b"\xff\xc0" + (len(frame) + 2).to_bytes(2, "big") + frame + b"\xff\xd9")
        self.assertEqual(build.image_size(turned), (30, 40))
        text = self.scratch / "a.txt"
        text.write_text("not an image", encoding="utf-8")
        self.assertIsNone(build.image_size(text))

    def test_relative_urls(self) -> None:
        cases = [("", "", "./"), ("blog/", "", "blog/"), ("", "blog/x/", "../../"), ("blog/", "blog/", "./"),
                 ("blog/x/", "blog/", "x/"), ("blog/y/", "blog/x/", "../y/"), ("feed.xml", "blog/", "../feed.xml"),
                 ("assets/css/site.css?v=1", "blog/x/", "../../assets/css/site.css?v=1"), ("blog/x/#a", "news/", "../blog/x/#a")]
        for target, page_dir, expected in cases:
            self.assertEqual(build.relative_url(target, page_dir), expected, (target, page_dir))

    def test_dates(self) -> None:
        day = build.parse_day("2026-09-25", ("month", "day"))
        self.assertEqual((day.iso, day.display), ("2026-09-25", "Sep 25, 2026"))
        month = build.parse_day("2026-09", ("month", "day"))
        self.assertEqual((month.iso, month.display), ("2026-09", "Sep 2026"))
        self.assertEqual(build.parse_day(dt.date(2026, 5, 11), ("day",)).display, "May 11, 2026")
        self.assertEqual(build.parse_day(2017, ("year", "month")).display, "2017")
        for bad in ("2026-13", "2026-02-30", "Sep 2026", "26-09-01", None, True, 12):
            self.assertIsNone(build.parse_day(bad, ("year", "month", "day")), bad)
        self.assertIsNone(build.parse_day("2026-09-25", ("month",)))


class Validation(Workspace):
    """Wrong content stops the build with a message that names the file, the entry and the field."""

    def rejected(self, change: Callable[[Path], None], *expected: str) -> str:
        content = self.content()
        change(content)
        out = self.fresh("out")
        code, log = run_build(content, out)
        self.assertEqual(code, 1, log)
        self.assertIn("nothing was written", log)
        self.assertFalse(out.exists())
        for text in expected:
            self.assertIn(text, log)
        return log

    def test_missing_required_field(self) -> None:
        self.rejected(lambda c: edit(c / "publications.yml", "  venue: Journal of Coastal Instruments\n", ""),
                      'publications.yml: entry 1 ("Tide Tables from a Single Gauge"): missing required field "venue" '
                      '(expected a short venue label such as "NeurIPS")')

    def test_every_problem_is_reported_in_one_run(self) -> None:
        def change(c: Path) -> None:
            edit(c / "publications.yml", "  venue: Journal of Coastal Instruments\n", "")
            edit(c / "news.yml", 'date: "2025-11"', 'date: "November 2025"')
            edit(c / "site.yml", "  short_name: Ines Marlow\n", "")
        log = self.rejected(change, "build: 3 problems in the content", 'missing required field "venue"',
                            'news.yml: entry 5: field "date": expected "YYYY-MM" or "YYYY-MM-DD" in quotes, found the text \'November 2025\'',
                            'site.yml: person: missing required field "short_name"')
        self.assertEqual(len([line for line in log.splitlines() if line.startswith("  ")]), 3)

    def test_unknown_field_suggests_the_right_one(self) -> None:
        self.rejected(lambda c: edit(c / "publications.yml", "  summary: Two sensors", "  summery: Two sensors"),
                      'entry 4 ("Drift Correction Without a Reference Gauge"): unknown field "summery" (did you mean "summary"?)')

    def test_wrong_types_and_values(self) -> None:
        self.rejected(lambda c: edit(c / "publications.yml", "type: thesis", "type: book"),
                      'field "type": expected one of conference, journal, workshop, preprint, thesis, found \'book\'')
        self.rejected(lambda c: edit(c / "publications.yml", "year: 2024", "year: soon"), 'field "year": expected a four-digit year')
        self.rejected(lambda c: edit(c / "publications.yml", "venue: Preprint", "venue: 2025"),
                      'field "venue": expected a short venue label such as "NeurIPS", found the number 2025. Put the value in quotes')
        self.rejected(lambda c: edit(c / "publications.yml", "et_al: true", "et_al: maybe"), 'field "et_al": expected true or false')
        self.rejected(lambda c: edit(c / "publications.yml", 'authors: ["I Marlow"]', "authors: I Marlow"), 'field "authors": expected the author names in order')
        self.rejected(lambda c: edit(c / "site.yml", "posts_featured: 3", "posts_featured: three"), 'home: field "posts_featured": expected a whole number, 0 or more')
        self.rejected(lambda c: edit(c / "site.yml", "icon: cv", "icon: resume"), 'person.links[6]: field "icon": expected one of scholar, github')
        self.rejected(lambda c: edit(c / "site.yml", "language: en", "language: english language"), 'field "language"')

    def test_site_rules(self) -> None:
        self.rejected(lambda c: edit(c / "site.yml", "description: Field notes", "description: " + "Too long. " * 17 + "Field notes"),
                      'site: field "description": is 297 characters long, at most 160 are allowed')
        self.rejected(lambda c: edit(c / "site.yml", '{label: News, href: "news/"}', '{label: News, href: "news/", cta: true}'),
                      "more than one item has cta: true")
        self.rejected(lambda c: edit(c / "site.yml", "  email: ines@saltmarsh.example\n", ""),
                      'person.links[5]: field "url": is "email", but person.email is not set')
        self.rejected(lambda c: edit(c / "site.yml", "    - name: Port Aven Observatory\n      detail: Visiting fellow\n", ""
                                     ) or edit(c / "site.yml", "    - name: Saltmarsh Institute\n      detail: Field Researcher\n      url: https://saltmarsh.example\n", "    []\n"),
                      'field "affiliations": expected one to three rows')
        self.rejected(lambda c: edit(c / "site.yml", "url: https://ines-marlow.example", "url: ines-marlow.example"), 'site: field "url"')
        self.rejected(lambda c: edit(c / "site.yml", 'url: "https://code.saltmarsh.example/ines"', 'url: "javascript:alert(1)"'),
                      'person.links[2]: field "url": expected an https:// address, or a path inside the site')
        self.rejected(lambda c: edit(c / "site.yml", "url: cv/", "url: cv"), '"cv" is a page: write it with a trailing slash, "cv/"')

    def test_featured_posts_must_exist(self) -> None:
        listed = "featured: [calibrating-with-a-bucket, tide-tables-from-scratch, reading-a-wet-staff]"
        self.rejected(lambda c: edit(c / "site.yml", listed, "featured: [calibrating-with-a-bucket, tide-tables]"),
                      'site.yml: home: field "featured": entry 2: "tide-tables" is not the slug of a post '
                      '(did you mean "tide-tables-from-scratch"?). The slug is the file name in content/posts/ without the date and ".md"')
        self.rejected(lambda c: edit(c / "site.yml", listed, "featured: [2026-03-02-tide-tables-from-scratch.md, zebra]"),
                      'entry 1: "2026-03-02-tide-tables-from-scratch.md" is not the slug of a post (did you mean "tide-tables-from-scratch"?)',
                      'entry 2: "zebra" is not the slug of a post (the posts are: tide-tables-from-scratch, a-quiet-week-at-the-gauge, ')
        self.rejected(lambda c: edit(c / "site.yml", listed, "featured: [tide-tables-from-scratch, tide-tables-from-scratch]"),
                      'field "featured": entry 2: "tide-tables-from-scratch" is listed twice')
        self.rejected(lambda c: edit(c / "site.yml", listed, "featured: tide-tables-from-scratch"),
                      'home: field "featured": expected a list of post slugs, such as [my-post, another-post], found the text')
        self.rejected(lambda c: edit(c / "site.yml", listed, "featured: [tide-tables-from-scratch, 2026]"),
                      'home: field "featured": entry 2: expected text, found the number 2026')

    def test_cv_rules(self) -> None:
        self.rejected(lambda c: edit(c / "cv.yml", "appointments: []\n", ""),
                      'cv.yml: missing required field "appointments" (expected a list of positions. Write "appointments: []" when there are none)')
        self.rejected(lambda c: edit(c / "cv.yml", 'end: "2024-09"', 'end: "2021-01"'), 'experience[2]: field "end": 2021-01 is before the start, 2022-07')
        self.rejected(lambda c: edit(c / "cv.yml", "    end: present\n", ""), 'experience[1]: missing required field "end"')
        self.rejected(lambda c: edit(c / "cv.yml", 'start: "2024-10"', 'start: "October 2024"'), 'experience[1]: field "start": expected "YYYY-MM" in quotes')

    def test_post_rules(self) -> None:
        quiet, staff, bucket = ("posts/2026-01-18-a-quiet-week-at-the-gauge.md", "posts/2025-11-05-reading-a-wet-staff.md",
                                "posts/2025-08-21-calibrating-with-a-bucket.md")
        self.rejected(lambda c: edit(c / quiet, "description: Seven days", "summary: Seven days"),
                      f'{quiet}: front matter: missing required field "description" (expected the standfirst: one or two sentences)',
                      'unknown field "summary"')
        self.rejected(lambda c: edit(c / staff, "cover_alt: A striped measuring staff standing in dark water\n", ""),
                      f'{staff}: front matter: missing required field "cover_alt"')
        self.rejected(lambda c: edit(c / staff, "cover.jpg", "missing.jpg"),
                      'field "cover": "assets/posts/reading-a-wet-staff/missing.jpg" does not exist under content/')
        self.rejected(lambda c: edit(c / quiet, "date: 2026-01-18", "date: January 18"), 'field "date": expected a date such as 2026-05-11')
        self.rejected(lambda c: edit(c / bucket, "## The line", "#### The line"),
                      f'{bucket}: body: heading "The line" is level 4 right after level 2. Do not skip heading levels')
        self.rejected(lambda c: edit(c / bucket, "## The bucket", "# The bucket"), '"# The bucket" is a level-1 heading')
        self.rejected(lambda c: edit(c / quiet, "Nothing happened", "![A figure](assets/posts/nope/fig.png)\n\nNothing happened"),
                      f'{quiet}: body: "assets/posts/nope/fig.png" does not exist in the site (image and file paths are relative to content/)')
        self.rejected(lambda c: edit(c / quiet, "Nothing happened", "See [this](blog/no-such-post/) and [that](../up/). Nothing happened"),
                      '"blog/no-such-post/" does not exist in the site', '"../up/" climbs out of the site')
        self.rejected(lambda c: edit(c / quiet, "Nothing happened", "See [the paper](papers.saltmarsh.example/tide-tables). Nothing happened"),
                      f'{quiet}: body: "papers.saltmarsh.example/tide-tables" does not exist in the site (an address on another '
                      'site needs its scheme: "https://papers.saltmarsh.example/tide-tables")')
        self.rejected(lambda c: edit(c / quiet, "---\ntitle", "title"), "the file must start with YAML front matter")
        self.rejected(lambda c: (c / "posts/Notes.md").write_text("---\ntitle: x\n---\n", encoding="utf-8"),
                      'posts/Notes.md: the file name must look like "2026-05-11-post-slug.md"')
        self.rejected(lambda c: shutil.copy(c / quiet, c / "posts/2025-01-01-a-quiet-week-at-the-gauge.md"),
                      'the slug "a-quiet-week-at-the-gauge" is already used by')
        self.rejected(lambda c: edit(c / "posts/2026-04-01-notes-for-next-season.md", "draft: true", "draft: [true"), "invalid YAML")
        self.rejected(lambda c: edit(c / "news.yml", "(blog/a-quiet-week-at-the-gauge/)", "(blog/notes-for-next-season/)"),
                      'news.yml: entry 4: field "text": "blog/notes-for-next-season/" does not exist in the site '
                      "(that post is a draft: it is only there in a build with DRAFTS=1)")

    def test_yaml_errors_name_the_line(self) -> None:
        self.rejected(lambda c: edit(c / "news.yml", "  text: The pressure sensor survived", "  text: Storm: the pressure sensor survived"),
                      "news.yml: line 11, column 14: invalid YAML: mapping values are not allowed here")
        self.rejected(lambda c: edit(c / "publications.yml", "  year: 2022\n", "  year: 2022\n  year: 2023\n"),
                      'invalid YAML: the key "year" appears twice')
        self.rejected(lambda c: (c / "cv.yml").unlink(), "cv.yml: file not found")
        self.rejected(lambda c: (c / "news.yml").write_text("date: 2026\n", encoding="utf-8"), "news.yml: expected a list of news items, found a mapping")

    def test_an_asset_name_clash_fails(self) -> None:
        def change(c: Path) -> None:
            (c / "assets/css").mkdir()
            (c / "assets/css/site.css").write_text("body{}", encoding="utf-8")
        self.rejected(change, "name clash: theme/static/css/site.css is also served as assets/css/site.css")


class Gates(Workspace):
    """Each gate of tools/check.py must fail on the defect it exists for."""

    def broken(self, change: Callable[[Path], None], *expected: str) -> str:
        site = Path(shutil.copytree(self.site, self.fresh("site")))
        change(site)
        code, log = run_check(site)
        shutil.rmtree(site)
        self.assertEqual(code, 1, log)
        self.assertIn("check: FAILED", log)
        for text in expected:
            self.assertIn(text, log)
        return log

    @staticmethod
    def add(text: str, name: str = "index.html") -> Callable[[Path], None]:
        """Puts a piece of HTML at the top of a page's main element."""
        return lambda site: edit(site / name, 'tabindex="-1">', 'tabindex="-1">' + text)

    def test_1_links(self) -> None:
        self.broken(lambda s: edit(s / "index.html", '<a class="section__more" href="blog/">', '<a class="section__more" href="blogg/">'),
                    'FAIL [1 links] index.html: line', 'href="blogg/": there is no such page')
        self.broken(lambda s: edit(s / "index.html", 'href="#main"', 'href="#nowhere"'), 'there is no id "nowhere" on this page')
        self.broken(self.add('<a href="blog/tide-tables-from-scratch/#no-such-heading">x</a>'),
                    'there is no id "no-such-heading" in blog/tide-tables-from-scratch/index.html')
        self.broken(self.add('<a href="cv">x</a>'), 'href="cv": it is a page and needs a trailing slash')
        self.broken(lambda s: edit(s / "index.html", 'src="assets/avatar.png"', 'src="assets/Avatar.png"'),
                    'src="assets/Avatar.png": there is no such file')  # the server is case-sensitive
        self.broken(self.add('<a href="../outside/">x</a>'), "points outside the site")
        self.broken(self.add('<img src="a.png" srcset="assets/none.png 2x" alt="" width="1" height="1">'),
                    'src="a.png": there is no such file', 'srcset="assets/none.png": there is no such file')
        self.broken(lambda s: edit(s / "assets/css/site.css", ":root {", '@font-face { src: url("../fonts/none.woff2"); }\n:root {'),
                    '[1 links] assets/css/site.css: url("../fonts/none.woff2"): there is no such file')
        self.broken(lambda s: edit(s / "index.html", 'property="og:image" content="https://ines-marlow.example/assets/img/social-card.png"',
                                   'property="og:image" content="https://ines-marlow.example/assets/gone.png"'), "meta og:image")

    def test_2_structure(self) -> None:
        self.broken(self.add("<h1>Again</h1>"), "[2 structure] index.html: has 2 h1 elements, expected exactly one")
        self.broken(lambda s: edit(s / "index.html", '<h1 class="hero__name">Ines R. Marlow</h1>', "<p>Ines R. Marlow</p>"), "has 0 h1 elements")
        self.broken(lambda s: edit(s / "cv/index.html", "<title>CV | Ines Marlow</title>", ""), "[2 structure] cv/index.html: has no <title>")
        self.broken(lambda s: edit(s / "404.html", '<meta name="description" content="This page does not exist.">', ""), "404.html: has no meta description")
        self.broken(lambda s: edit(s / "news/index.html", '<link rel="canonical" href="https://ines-marlow.example/news/">', ""), "news/index.html: has no canonical link")
        self.broken(self.add('<p id="main">x</p>'), 'the id "main" is used 2 times')
        self.broken(lambda s: (s / "robots.txt").unlink(), "[2 structure] robots.txt: this output of SPEC 4 is missing")
        self.broken(lambda s: edit(s / "index.html", '{"@context"', '{"@context" "broken"'), "JSON-LD does not parse")

    def test_3_leftovers(self) -> None:
        self.broken(self.add("<p>Hello {{ person.name }}</p>"), '[3 leftovers] index.html: {{ in the text: "', "Hello {{ person.name }}")
        self.broken(self.add("<p>{% if x %}</p>"), "{% in the text")
        self.broken(self.add("<p>Lorem  ipsum dolor</p>"), "lorem ipsum in the text")
        self.broken(self.add("<p>TODO write this</p>"), "TODO in the text")
        self.broken(self.add("<p>Venue TBD.</p>"), "TBD in the text")
        self.broken(self.add('<a href="https://example.com/paper">Paper</a>'), "example.com in the href attribute of <a>")
        self.broken(lambda s: edit(s / "feed.xml", "<subtitle>", "<subtitle>TODO "), "[3 leftovers] feed.xml: TODO")
        self.broken(lambda s: edit(s / "assets/css/site.css", ":root {", "/* TODO tidy */ :root {"), "[3 leftovers] assets/css/site.css: TODO")

    def test_3_braces_are_allowed_inside_pre_and_code_only(self) -> None:
        site = Path(shutil.copytree(self.site, self.fresh("site")))
        self.add("<pre><code>@article{key, title = {{A Title}}} {% tag %}</code></pre><pre>{{ bare }}</pre>"
                 "<p>Use <code>{{ x }}</code> and <code>{% y %}</code>.</p>")(site)
        self.assertChecks(site)
        self.assertIn("title   = {{Tide Tables from a Single Gauge}},", self.read(TIDE))  # the fixture's own BibTeX
        # The exemption is for the braces. A placeholder word is a leftover in code as well.
        self.broken(self.add("<pre><code>note = {TODO: add the pages}</code></pre>"), '[3 leftovers] index.html: TODO in code: "')
        self.broken(self.add("<p>Run <code>curl https://example.com</code>.</p>"), "example.com in code")
        self.broken(self.add("<pre>Lorem ipsum</pre>"), "lorem ipsum in code")
        self.broken(self.add("<pre><code>x = 1  # TBD</code></pre>", TIDE), f"[3 leftovers] {TIDE}: TBD in code")
        # The same holds for the copy of a post in the feed.
        self.broken(lambda s: edit(s / "feed.xml", "{{ constituents }}", "{{ constituents }} TODO"), "[3 leftovers] feed.xml: TODO in code")
        self.broken(lambda s: edit(s / "feed.xml", "The harbour office prints", "{{ intro }} The harbour office prints"),
                    "[3 leftovers] feed.xml: {{ in the text")

    def test_4_privacy(self) -> None:
        self.broken(self.add(f"<p>Write to {EMAIL}.</p>"), f"[4 privacy] index.html: plain email address: {EMAIL}")
        self.broken(self.add("<p>ines&#64;saltmarsh.example</p>"), f"plain email address: {EMAIL}")
        self.broken(self.add('<a href="mailto:someone">Mail</a>'), "mailto: link")
        self.broken(self.add('<a href="&#109;ailto:someone">Mail</a>'), "mailto: link")
        self.broken(lambda s: edit(s / "feed.xml", "<subtitle>", f"<subtitle>{EMAIL} "), f"[4 privacy] feed.xml: plain email address: {EMAIL}")
        self.broken(lambda s: edit(s / "assets/js/site.js", '"use strict";', '"use strict"; var m = "mailto:";'), "[4 privacy] assets/js/site.js: mailto: link")
        for number in ("(615) 555-0123", "615-555-0123", "615.555.0123", "615 555 0123", "+1 615 555 0123", "+44 20 7946 0958",
                       "+16155550123", "1-615-555-0123", "1 615 555 0123"):
            self.broken(self.add(f"<p>Call {number} today.</p>"), f'[4 privacy] index.html: phone number: "{number}"')
            self.broken(self.add(f"<p>Call {number}.</p>"), f'phone number: "{number}"')
        self.broken(self.add('<img src="assets/avatar.png" alt="Call 615-555-0123" width="1" height="1">'), 'phone number: "615-555-0123"')
        self.broken(self.add("<p>Call 615-555-0123 or see https://papers.saltmarsh.example/a.</p>"), 'phone number: "615-555-0123"')
        self.broken(self.add("<p>In 2026 call 615 555 0123 24 hours a day, or +1 615 555 0123x5.</p>"),
                    'phone number: "615 555 0123"', 'phone number: "+1 615 555 0123"')
        self.broken(self.add('<a href="tel:6155550123">Call me</a>'), '[4 privacy] index.html: phone link: "tel:6155550123"')
        self.broken(self.add('<a href="sms:+16155550123">Text me</a>'), 'phone link: "sms:+16155550123"')
        self.broken(lambda s: edit(s / "feed.xml", "<subtitle>", "<subtitle>Call 615-555-0123. "), '[4 privacy] feed.xml: phone number: "615-555-0123"')
        self.broken(self.add("<p>I am Open to   Work.</p>"), 'the phrase "open to work"')
        log = self.broken(self.add("<p>The paper is under\nreview at a venue.</p>"), 'the phrase "under review": "')
        self.assertEqual(log.count("FAIL ["), 1, log)  # one line per finding, not one per way of reading the file
        self.broken(self.add("<p>Two papers are <em>in</em> submission.</p>"), 'the phrase "in submission"')

    def test_4_numbers_that_are_not_phone_numbers_pass(self) -> None:
        site = Path(shutil.copytree(self.site, self.fresh("site")))
        self.add("<p>On 2026-03-02 and 2019-2023, DOI 10.1109/5.771073 and 10.1007/978-3-031-43904-9_5, ISBN 978-3-16-148410-0, "
                 "arXiv 2405.12345, a gain of +0.123456789 and +12.5 points (95% CI 10.1-14.2), 1,000,000 tokens, version 3.12.1, "
                 "at 12:30:45, pages 123-456, deltas of +1.5 2.5 3.5 4.5 and (+3.2 12.1 45.6 78.9), logo@2x.png, "
                 "git@github.com:owner/repo.git.</p>"
                 "<pre>256 512 1024</pre><svg viewBox=\"0 0 512 512\"><path d=\"M100 200 3000 120 250.1234 300\"/></svg>")(site)
        self.assertChecks(site)

    def test_4_the_phone_pattern_does_not_fire_inside_urls_or_longer_digit_runs(self) -> None:
        # SPEC 8, gate 4. The fixture itself links a post id of 19 digits and a DOI that ends in
        # "s40123-026-04501-8", as link targets and as the text of a BibTeX entry.
        self.assertIn("activity-7412589630147258963-Qx7b", self.read(TIDE))
        self.assertIn("doi     = {10.5555/s40123-026-04501-8}", self.read(TIDE))
        site = Path(shutil.copytree(self.site, self.fresh("site")))
        self.add('<p><a href="https://doi.saltmarsh.example/10.5555/615-555-0123">A DOI</a>, '
                 '<a href="https://network.saltmarsh.example/posts/activity-615-555-0123">a post</a>, '
                 '<a href="https://chat.saltmarsh.example/send?phone=+16155550123&amp;n=615.555.0123">a query</a>, '
                 '<a href="assets/cv.pdf?v=615-555-0123">a path of this site</a> and '
                 '<img src="assets/avatar.png?615-555-0123" alt="" width="1" height="1">.</p>'
                 "<p>Written out: https://doi.saltmarsh.example/10.5555/615-555-0123, www.saltmarsh.example/615.555.0123 "
                 "and &lt;https://network.saltmarsh.example/+16155550123&gt;.</p>"
                 "<p>Longer runs: doi:10.5555/615-555-0123, s40123-026-04501-8, 615-555-0123-77, 77-615-555-0123, "
                 "id 7412589630147258963, +7412589630147258963, activity-7412589630147258963-Qx7b, 6155550123456, "
                 "615-555-0123.5, key=615-555-0123, #615-555-0123, 615-555-0123/4, 615.555.0123.77.</p>"
                 "<pre><code>doi = {10.5555/615-555-0123}, url = {https://doi.saltmarsh.example/615-555-0123}</code></pre>")(site)
        edit(site / "feed.xml", "<subtitle>", "<subtitle>See https://doi.saltmarsh.example/10.5555/615-555-0123 and s40123-026-04501-8. ")
        self.assertChecks(site)

    def test_4_private_patterns(self) -> None:
        patterns = self.scratch / "patterns.txt"
        patterns.write_text("# comment\n\nharbour\\s+wall\n", encoding="utf-8")
        code, log = run_check(self.site, "--patterns", patterns)
        self.assertEqual(code, 1, log)
        self.assertIn("[4 privacy] index.html: private pattern on line 3 of patterns.txt:", log)
        self.assertNotIn("harbour\\s+wall", log)  # the pattern itself is not printed
        self.assertIn("1 private patterns", log)
        patterns.write_text("ok\n(unclosed\n", encoding="utf-8")
        code, log = run_check(self.site, "--patterns", patterns)
        self.assertNotEqual(code, 0)
        self.assertIn("line 2 is not a valid regular expression", log)

    def test_4_a_photo_that_says_where_it_was_taken_fails(self) -> None:
        # EXIF is a small TIFF file: a directory whose tag 0x8825 points to the GPS directory.
        gps = (b"MM\x00\x2a\x00\x00\x00\x08" + b"\x00\x01" + b"\x88\x25\x00\x04\x00\x00\x00\x01\x00\x00\x00\x1a" + b"\x00" * 4
               + b"\x00\x01" + b"\x00\x02\x00\x05\x00\x00\x00\x03\x00\x00\x00\x2c" + b"\x00" * 4 + b"\x00" * 24)
        turned = b"MM\x00\x2a\x00\x00\x00\x08\x00\x01\x01\x12\x00\x03\x00\x00\x00\x01\x00\x06\x00\x00\x00\x00\x00\x00"  # orientation only
        empty = gps.replace(b"\x00\x02\x00\x05", b"\x00\x00\x00\x01")  # a GPS directory with a version tag and no position
        frame = b"\xff\xc0\x00\x11\x08\x00\x08\x00\x08\x03" + b"\x00" * 9 + b"\xff\xd9"

        def jpeg(exif: bytes) -> bytes:
            return b"\xff\xd8\xff\xe1" + (len(exif) + 8).to_bytes(2, "big") + b"Exif\x00\x00" + exif + frame

        def png(exif: bytes) -> bytes:
            return (b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + b"\x00" * 17
                    + len(exif).to_bytes(4, "big") + b"eXIf" + exif + b"\x00" * 4 + b"\x00\x00\x00\x00IEND" + b"\x00" * 4)

        def webp(exif: bytes) -> bytes:
            return b"RIFF\x00\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00" + b"\x00" * 10 + b"EXIF" + len(exif).to_bytes(4, "little") + exif

        xmp = b"\xff\xd8\xff\xe1\x00\x40http://ns.adobe.com/xap/1.0/\x00<x exif:GPSLatitude=\"1,2.5N\"/>   " + frame
        for name, data in (("photo.jpg", jpeg(gps)), ("photo.png", png(gps)), ("photo.webp", webp(gps)),
                           ("photo.tif", gps), ("xmp.jpeg", xmp)):
            self.assertTrue(check.image_position(data), name)
            self.broken(lambda s, name=name, data=data: (s / "assets" / name).write_bytes(data),
                        f"[4 privacy] assets/{name}: the image carries a GPS position in its metadata")
        site = Path(shutil.copytree(self.site, self.fresh("site")))
        for name, data in (("turned.jpg", jpeg(turned)), ("no-position.jpg", jpeg(empty)), ("plain.png", png(turned)),
                           ("cut.jpg", jpeg(gps)[:30]), ("not-an-image.jpg", b"GPS is mentioned, a position is not")):
            self.assertFalse(check.image_position(data), name)
            (site / "assets" / name).write_bytes(data)
        self.assertChecks(site)  # and the fixture's own PNG and JPEG files pass as they are

    def test_4_a_pdf_is_reported_as_unread(self) -> None:
        self.assertIn("warning: assets/cv.pdf: a PDF cannot be searched here", run_check(self.site)[1])

    def test_5_feeds(self) -> None:
        self.broken(lambda s: edit(s / "feed.xml", "</feed>", ""), "[5 feeds] feed.xml: is not well-formed XML")
        self.broken(lambda s: edit(s / "sitemap.xml", "<urlset", "<urlset attr"), "[5 feeds] sitemap.xml: is not well-formed XML")
        self.broken(lambda s: edit(s / "sitemap.xml", "<loc>https://ines-marlow.example/blog/calibrating-with-a-bucket/</loc>", "<loc>https://ines-marlow.example/blog/</loc>"),
                    "[5 feeds] sitemap.xml: the post blog/calibrating-with-a-bucket/index.html is missing")
        self.broken(lambda s: edit(s / "feed.xml", 'href="https://ines-marlow.example/blog/why-i-log-everything-twice/"', 'href="https://ines-marlow.example/blog/"'),
                    "[5 feeds] feed.xml: the post blog/why-i-log-everything-twice/index.html is missing")
        self.broken(lambda s: shutil.rmtree(s / "blog/calibrating-with-a-bucket"),
                    '[5 feeds] feed.xml: "https://ines-marlow.example/blog/calibrating-with-a-bucket/": there is no such page')

    def test_6_images(self) -> None:
        self.broken(self.add('<img src="assets/avatar.png" width="10" height="10">'), '[6 images] index.html: line', 'has no alt attribute')
        self.broken(self.add('<img src="assets/avatar.png" alt="" height="10">'), 'img "assets/avatar.png" has no width in pixels')
        self.broken(self.add('<img src="assets/avatar.png" alt="" width="100%" height="10">'), "has no width in pixels")
        self.broken(self.add('<img src="assets/avatar.png" alt="x" width="10">'), "has no height in pixels")

    def test_spec_rules_outside_section_8(self) -> None:
        self.broken(self.add('<script src="https://cdn.somewhere.example/lib.js"></script>'),
                    "[spec 2 requests] index.html", "is a third-party request at view time")
        self.broken(self.add('<img src="https://images.somewhere.example/a.png" alt="" width="1" height="1">'), "third-party request at view time")
        self.broken(lambda s: edit(s / "index.html", "</head>", '<link rel="stylesheet" href="https://fonts.somewhere.example/css"></head>'),
                    "third-party request at view time")
        self.broken(lambda s: edit(s / TIDE, "katex@0.19.1/dist/katex.min.js", "katex@latest/dist/katex.min.js"), "third-party request at view time")
        self.broken(lambda s: edit(s / TIDE, f' integrity="{build.KATEX["js_sri"]}"', ""), "must carry an integrity attribute")
        self.broken(lambda s: edit(s / "assets/css/site.css", ":root {", '@import "https://fonts.somewhere.example/css";\n:root {'),
                    '[spec 2 requests] assets/css/site.css: url("https://fonts.somewhere.example/css")')
        self.broken(self.add('<a href="/blog/">x</a>', TIDE), f"[spec 4 relative] {TIDE}", 'href="/blog/" must be relative to the page')
        self.broken(self.add("<h2>Two</h2><h4>Four</h4>", "cv/index.html"), "[spec 7.2 headings] cv/index.html", "h4 follows h2, a level is skipped")

    def test_an_address_with_a_scheme_is_never_checked_against_the_site(self) -> None:
        # SPEC 7.5: another site can share the origin, so these are external links, not broken ones.
        site = Path(shutil.copytree(self.site, self.fresh("site")))
        self.add('<a href="https://ines-marlow.example/tide-gauge/">a project site</a>'
                 '<a href="https://ines-marlow.example/tide-gauge/live.html#now">a file of it</a>'
                 '<a href="https://ines-marlow.example/blog/">this site by its full address</a>'
                 '<a href="//ines-marlow.example/other/">without the scheme name</a>')(site)
        code, log = run_check(site)
        self.assertEqual(code, 0, log)
        before = int(re.search(r"(\d+) external links", run_check(self.site)[1]).group(1))
        self.assertEqual(int(re.search(r"(\d+) external links", log).group(1)), before + 3)  # the first is in the fixture
        # Fetching from there is a request to another site all the same (SPEC 2).
        self.broken(self.add('<img src="https://ines-marlow.example/tide-gauge/a.png" alt="" width="1" height="1">'),
                    "third-party request at view time")
        # The addresses the build writes itself are still held to the site (SPEC 4).
        self.broken(lambda s: edit(s / "cv/index.html", '<link rel="canonical" href="https://ines-marlow.example/cv/">',
                                   '<link rel="canonical" href="https://ines-marlow.example/vita/">'),
                    '[1 links] cv/index.html', 'href="https://ines-marlow.example/vita/": there is no such page')
        self.broken(lambda s: edit(s / "cv/index.html", '<link rel="canonical" href="https://ines-marlow.example/cv/">',
                                   '<link rel="canonical" href="https://elsewhere.example/cv/">'),
                    'href="https://elsewhere.example/cv/" is not an address of this site')

    def test_exit_codes_and_summary(self) -> None:
        code, log = run_check(self.scratch / "nothing-here")
        self.assertEqual(code, 2)
        self.assertIn("no built site", log)
        log = self.broken(self.add("<h1>Again</h1><p>TODO</p>"))
        self.assertRegex(log.splitlines()[-1], r"^check: FAILED - 2 problems in 1 files \(11 pages, \d+ files, ")


class Shots(Workspace):
    """What tools/shots.py decides before it starts a browser. The pictures themselves need Chrome."""

    def test_the_post_to_shoot_is_the_newest_published_one(self) -> None:
        self.assertEqual(shots.feed_posts(self.site)[0], "blog/tide-tables-from-scratch/")
        site = self.built(FIXTURES, "--drafts")
        posts, drafts = shots.feed_posts(site), shots.draft_posts(site)
        self.assertEqual(posts[0], "blog/notes-for-next-season/")  # the draft is the newest post of a drafts build
        self.assertEqual(drafts, ["blog/notes-for-next-season/"])
        self.assertEqual(next(path for path in posts if path not in drafts), "blog/tide-tables-from-scratch/")

    def test_a_page_on_the_web_needs_an_output_directory(self) -> None:
        code, log = run(shots.main, "--url", "https://papers.saltmarsh.example/")
        self.assertEqual(code, 2, log)
        self.assertIn("--url needs --out DIR", log)

    def test_unknown_page_names_are_refused(self) -> None:
        code, log = run(shots.main, "--dist", self.site, "--out", self.fresh("shots"), "--only", "home,nonsense")
        self.assertEqual(code, 2, log)
        self.assertIn("unknown page 'nonsense'. Choose from home, blog, post, publications, news, cv, 404, drafts", log)


class Serving(Workspace):
    """Relative links must work from a nested page, and the 404 page from any depth."""

    def crawl(self, site: Path, paths: List[str], prefix: str = "") -> None:
        server = serve.make_server(site)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_port}"

        def fetch(url: str) -> Tuple[int, bytes]:
            try:
                with urllib.request.urlopen(url, timeout=10) as reply:
                    return reply.status, reply.read()
            except urllib.error.HTTPError as exc:
                return exc.code, exc.read()

        try:
            for path, status in paths:
                code, body = fetch(origin + path)
                self.assertEqual(code, status, path)
                if status == 404:
                    self.assertEqual(body, (site / "404.html").read_bytes(), path)
                doc = check.Document(body.decode("utf-8"))
                targets = {urljoin(origin + path, value).split("#")[0] for _, _, value, _, _ in doc.refs
                           if not re.match(r"[a-z]+:|#", value)}
                self.assertGreater(len(targets), 8, path)
                for target in sorted(targets):
                    self.assertTrue(target.startswith(origin + prefix + "/"), target)
                    self.assertEqual(fetch(target)[0], 200, f"{target} linked from {path}")
        finally:
            server.shutdown()
            server.server_close()

    def test_links_resolve_from_every_depth(self) -> None:
        self.crawl(self.site, [("/", 200), ("/blog/", 200), ("/blog/tide-tables-from-scratch/", 200), ("/cv/", 200),
                               ("/404.html", 200), ("/no-such-page", 404), ("/blog/no-such-post/", 404),
                               ("/a/b/c/d/", 404)])

    def test_links_resolve_under_a_base_path(self) -> None:
        content = self.content()
        edit(content / "site.yml", "url: https://ines-marlow.example", "url: https://ines-marlow.example/tides")
        site = self.built(content)
        self.crawl(site, [("/tides/", 200), ("/tides/blog/tide-tables-from-scratch/", 200), ("/tides/missing/deeper/", 404)], "/tides")
        self.crawl(site, [("/", 200), ("/blog/tide-tables-from-scratch/", 200)])  # and still at the root

    def test_headers(self) -> None:
        server = serve.make_server(self.site)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/assets/css/site.css", timeout=10) as reply:
                self.assertEqual(reply.headers["Content-Type"], "text/css; charset=utf-8")
                self.assertEqual(reply.headers["Cache-Control"], "no-store")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
