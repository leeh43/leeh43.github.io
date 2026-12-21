# Site specification

The contract between the roles. The engineer builds to it, the content roles write to it, the
designer styles what it describes, and the reviewers check against it. Change this file first
when the contract changes.

## 1. Product

A fast static personal site for a researcher: a home page (bio, blog highlights, selected
publications, news), a blog for long-form posts, a publications page, a news page and a CV page.
It must read well on a phone, load without JavaScript, and be easy for the owner to edit by hand.

## 2. Stack and commands

- Python 3.9 or newer. Dependencies are pinned in `requirements.txt`: Jinja2, Markdown, PyYAML,
  Pygments. No Node. No JavaScript framework. No CSS framework.
- No third-party requests at view time, with one exception: KaTeX from a pinned CDN URL on posts
  that set `math: true`.
- Fonts are self-hosted `woff2` files under `theme/static/fonts/`, each family with its licence text.

| Command | Does |
|---|---|
| `make setup` | Create `.venv` and install `requirements.txt` |
| `make build` | Build the site into `dist/` (`DRAFTS=1` includes drafts) |
| `make serve` | Build, then serve `dist/` at http://localhost:8000 |
| `make check` | Build, then run `tools/check.py` on `dist/`; non-zero exit on any failure |
| `make shots` | Build, then screenshot key pages at 1440, 820 and 390 px wide into `.shots/` |
| `make post title="..."` | Scaffold `content/posts/<today>-<slug>.md` with front matter |
| `make clean` | Remove `dist/` and `.shots/` |

`DRAFTS=1` works with `build`, `serve`, `check` and `shots`, so a draft post can be validated and
screenshotted before it is published.

Use `tools/shots.py --out .shots/design-before` to keep a local baseline for visual review.

## 3. Repository layout and ownership

| Path | What | Owner |
|---|---|---|
| `sources/` | Private facts about the owner. Git-ignored. Agents read it. When the owner states a new fact in a request, the content-editor appends it to "Owner updates" in `facts.md` and the blog-writer saves post notes to `sources/notes/`; nothing else is edited | owner, lead |
| `content/site.yml`, `news.yml`, `publications.yml`, `cv.yml` | Structured content | content-editor |
| `content/posts/*.md`, `content/assets/posts/` | Blog posts and their images | blog-writer |
| `content/assets/` (other) | Portrait, CV PDF, shared images | owner, content-editor |
| `theme/templates/` | Jinja2 templates | site-engineer (logic), site-designer (markup for presentation) |
| `theme/static/css/`, `theme/static/fonts/`, `theme/static/img/`, `tools/make_logo.py` | Styles, fonts, icons, the mark and the tool that draws it | site-designer |
| `theme/static/js/` | Progressive-enhancement scripts | site-engineer |
| `tools/`, `Makefile`, `requirements.txt`, `.github/` | Build, checks, deploy | site-engineer |
| `docs/DESIGN.md` | Design language: tokens, type scale, components | site-designer |
| `docs/SPEC.md`, `CLAUDE.md`, `README.md`, `.claude/` | Contract, rules, team | lead |
| `dist/`, `.shots/` | Generated. Never edited by hand. Git-ignored | build |

Edit only what you own. If your task needs a change in someone else's file, make the smallest
change that unblocks you and say so in your report, or report it as a hand-off.

## 4. URLs and output

Directory-style URLs. Every internal link and asset reference in the HTML is **relative to the
current page**, so the site works at a domain root and under any sub-path. Absolute URLs built
from `site.url` are used only where required: canonical links, Open Graph tags, the feed and the sitemap.

| URL | Output file | Template |
|---|---|---|
| `/` | `index.html` | `home.html` |
| `/blog/` | `blog/index.html` | `blog_index.html` |
| `/blog/<slug>/` | `blog/<slug>/index.html` | `post.html` |
| `/publications/` | `publications/index.html` | `publications.html` |
| `/news/` | `news/index.html` | `news.html` |
| `/cv/` | `cv/index.html` | `cv.html` |
| `/404.html` | `404.html` | `404.html` |
| `/feed.xml` | Atom feed of posts, full content | |
| `/sitemap.xml`, `/robots.txt` | | |
| `/assets/...` | `theme/static/**` and `content/assets/**` copied here | |

`theme/static/css/site.css` is served as `assets/css/site.css`; `content/assets/avatar.jpg` as
`assets/avatar.jpg`. On a name clash the build fails.

## 5. Content schema

All files are UTF-8. The build validates them and fails with a message that names the file, the
entry and the field. Text fields marked *inline Markdown* allow links, emphasis and code only.

### 5.1 `content/site.yml`

```yaml
site:
  url: https://example.github.io      # origin plus base path, no trailing slash
  title: Peter Lee                    # brand in the header; suffix of every <title>
  description: One or two sentences.  # default meta description, at most 160 characters
  language: en
person:
  name: Ho Hin (Peter) Lee            # hero heading and JSON-LD name
  short_name: Peter Lee
  monogram: PL                        # shown when there is no avatar; also the favicon mark
  role: Research Scientist
  org: Meta Superintelligence Labs
  location: Bellevue, WA              # optional
  email: name@example.com             # optional; always rendered obfuscated (see 7.4)
  avatar: assets/avatar.jpg           # optional; path under content/. Missing file means monogram
  pub_names: ["H. H. Lee", "HH Lee"]  # author-name forms to emphasise in publication lists
  intro: |                            # optional Markdown, shown in place of the affiliation rows
    ...
  focus: My current project.          # optional plain-text paragraph closing the introduction
  bio: |                              # Markdown, extra background in the profile disclosure
    ...
  interests: [Scaling Laws, Evaluations]   # optional short labels
  affiliations:                       # one to three rows, required only when intro is absent
    - name: Meta Superintelligence Labs
      detail: Research Scientist
      url: https://example.com        # optional
  links:                              # profile links. icon is one of:
    - label: Google Scholar           #   scholar, github, linkedin, x, email, cv, rss, link
      icon: scholar
      url: https://example.com        # for icon: email use the literal value "email"
home:
  latest_writing: true                # optional, use publication order regardless of featured flags or lists
  posts_featured: 1                   # number of posts to show as cards
  posts_listed: 3                     # dated links after the highlighted posts
  publications: 3                     # selected publications shown
  news: 3                             # news items shown
  callout:                            # optional note with the news
    title: Hiring
    body: |                           # Markdown
      ...
    links:
      - {label: Read the post, url: https://example.com}
nav:                                  # header order; href is relative to the site root
  - {label: Home, href: ""}
  - {label: Blog, href: "blog/"}
  - {label: Publications, href: "publications/"}
  - {label: News, href: "news/"}
  - {label: CV, href: "cv/", cta: true}   # at most one featured link
```

### 5.2 `content/news.yml`

A list, newest first. The build sorts by date anyway.

```yaml
- date: "2026-09"        # "YYYY-MM" or "YYYY-MM-DD", quoted
  text: Inline Markdown, one sentence, with [links](https://example.com).
  details: Optional inline Markdown shown when the reader expands this item.
```

Month-level dates display as "Sep 2026", day-level dates as "Sep 25, 2026".

### 5.3 `content/publications.yml`

A list. The publications page groups by `year`, newest first, and keeps file order within a year.
Items with `selected: true` appear on the home page in file order.

```yaml
- title: Paper title in the published form
  authors: ["H. H. Lee", "D. Du", "Y. Wu"]
  et_al: false             # true when the author list is truncated
  venue: NeurIPS           # short label
  year: 2026
  type: conference         # conference | journal | workshop | preprint | thesis
  note: Oral               # optional short distinction
  selected: true           # optional
  summary: One sentence on what the paper shows.   # optional; shown with selected items
  links:                   # optional
    - {label: Paper, url: https://example.com}
```

### 5.4 `content/cv.yml`

```yaml
experience:                # also used by: appointments
  - role: Research Scientist
    org: Meta Superintelligence Labs
    location: Bellevue, WA         # optional
    start: "2025-07"               # "YYYY-MM"
    end: present                   # "YYYY-MM" or present
    highlights:                    # optional; inline Markdown
      - One line per highlight.
appointments: []
education:
  - degree: Ph.D., Computer Science
    school: Vanderbilt University
    date: "2023-06"
    detail: Inline Markdown.       # optional
service:                           # optional; label and inline Markdown text
  - {label: Reviewer, text: "NeurIPS, ICLR"}
talks: ["Inline Markdown"]         # optional
awards: ["Inline Markdown"]        # optional
pdf: assets/cv.pdf                 # optional; adds a download link when the file exists
```

### 5.5 `content/posts/YYYY-MM-DD-slug.md`

The slug is the file name without the date. Front matter:

```yaml
---
title: Post title
date: 2026-05-11
description: The standfirst. One or two sentences. Also the meta description and feed summary.
tags: [scaling-laws, medical-imaging]   # optional
featured: true                          # optional
cover: assets/posts/<slug>/cover.svg    # optional; path under content/. Shown on cards and in link previews, not in the post
cover_alt: What the cover shows         # required when cover is set
links:                                  # optional row under the title and on the blog index
  - {label: Paper, url: https://example.com}
math: false                             # optional; true loads KaTeX on this page
bibtex: |                               # optional; rendered as a Citation section with a copy button
  @inproceedings{key, ...}
updated: 2026-12-10                     # optional
draft: false                            # optional; drafts build only with DRAFTS=1
sources:                                # required for agent-written posts; never rendered
  - sources/linkedin_posts.md#2026-05-11
---
```

Body features: `##` and `###` headings (the title is the only `h1`), paragraphs, lists, block
quotes, tables, footnotes, fenced code with build-time syntax highlighting, raw HTML, and images.
An image written as `![Alt text](assets/posts/<slug>/fig.png "Caption")` becomes a `<figure>` with
a `<figcaption>`; image paths are relative to `content/`. With `math: true`, `$...$` and `$$...$$`
are protected from Markdown and rendered by KaTeX.

**Sections and figures.** A post's sections are numbered findings (`## 1. ...`); a closing section
may go without a number. Figures are numbered in their captions ("Figure 1. ...") and are referred
to by number in the text.

**Figures with data.** A chart is written as its data: a table inside a `figure.poster`, in raw
HTML with no blank lines inside. `theme/static/js/figures.js` draws the chart from the table,
shows the value of the mark under the pointer, and keeps the table one click away. Without the
script the table is the figure.

```html
<figure class="poster" id="fig-name" data-figure="KIND" data-dek="One sentence under the title.">
<div class="poster__data">
<table>
<caption>The chart's title: what it shows</caption>
<thead><tr><th>Row heading</th><th>Column A</th><th>Column B</th></tr></thead>
<tbody>
<tr><th>Row 1</th><td>0.90</td><td>0.91</td></tr>
</tbody>
</table>
</div>
<figcaption>Figure 1. What is measured, on what, and where the numbers come from.</figcaption>
</figure>
```

| `data-figure` | Table | Drawn as |
|---|---|---|
| `matrix` | rows against columns, one number in each cell (`data-row-label`, `data-col-label`) | a heat map; pointing at a cell also marks the cell the other way round |
| `bars` | one number for each row (`data-unit`); several columns are stages; `data-main` on the row to pick out | bars from zero, or dots when the scale does not start at zero (`data-min`, or `data-span` for a window of that width around the values of each stage) |
| `pairs` | two numbers for each row, before and after (`data-min`, `data-max`) | two dots on one scale |
| `strip` | many rows measured in the same columns, as percentages; `data-main` on the row to pick out (`data-others`, `data-axis`) | a dot for every row in every column |
| `shares` | each row a whole split into the columns, as percentages | one segmented bar for each row |
| `sequence` | ordered rows with a step name, participant and description | a path that traces an exchange, with the current step explained below |
| `board` | one row for each stage, one column for each state from least to most, the cells the counts; `data-states` on a row gives the state of every unit as one letter (`a` for the first column), `data-groups` on the table names the groups (`name:count\|name:count`) and `data-values` gives a number for each unit (`data-unit`, `data-item`, `data-value-unit`) | one mark for each unit, which keeps its place from stage to stage: a grey point, a ring, a full dot |

**Stages.** A figure whose kind has stages (`bars` with several columns, `board`, `sequence`) plays through
them by itself while it is in view, with a play and pause button and one button for each stage
(`data-stage` names what a stage is, for example "Budget"). Selecting a mark in the scan
or focusing its plot pauses playback. Other staged plots also pause on hover. Choosing
a stage stops autoplay until the reader selects Play. With reduced motion, figures start
paused at their resting stage. Screenshots use this same stage. Set `data-rest` to a stage
number starting at 1 to override the default of the last stage.

To explain a change while it plays, put a short `data-story` sentence on a board's
`<tr>` or a staged bar chart's column header. The sentence shares the chart's readout
with the selected value. Keep the source numbers and main finding in the table and caption.

**The lead figure.** A post may open with one figure in stages, before its first paragraph:
`<figure class="poster poster--lead" ...>`. It shows the post's main result. Its caption has no
number, and the numbered figures of the text start at Figure 1 after it. A cell may add a note
in brackets after its number, as the source prints it: "0.0712 (+58%)".

Several tables in one figure, each with `data-name`, become a switch between them. Every number
in a table is copied from its source (a table of the paper, a labelled value in a figure, the
project page's data) and the caption names that source. A number is never read off the geometry
of a plot, estimated or interpolated.

A board normally opens with one mark per item in concentric rings and the current total at the centre.
Readers can switch to a horizontal view by group or the original table. An optional
`data-group-note` on the figure explains the ring order. A row may set `data-label` for a short
button label. On the first table of a lead board, `data-cover="Project name"` also enables
an animated preview when the post is the first featured card. The preview uses that table
and keeps the regular cover as its fallback. Posts can give long headings a shorter contents
label with `## Heading {data-toc-label="Short label"}`.

For the four volume groups in ReVision3D, `data-scan` on each table adds a Scan view.
It projects the groups onto separate discs and reads the outcomes in order. Each mark
represents one reference lesion. Position within a disc has no anatomical meaning.
The running counts include only revealed marks. The time slider moves through the
illustration and carries no experimental time scale. The other board views and the
source tables remain available. The homepage reuses the first table in a compact view.

Two optional attributes give staged `bars` figures a different presentation. With
`data-history`, each series gets a line on the same zero-based scale. Columns are
equally spaced checkpoints. The cursor reveals each measured value in turn. The
original bars remain available. With `data-rank="high"`, the rows reorder by score,
highest first, as the benchmark changes. The table always retains the source order.

The Rep3D post uses `<figure class="poster kernel" data-rep3d>` for its method
illustration. Keep an image and caption inside the figure. The post template loads
`rep3d.js` only for this illustration. The canvas starts on slice 11 of a
21 × 21 × 21 filter. In **All slices**, select a plane by tapping it or using the
arrow keys and Enter. Select a column or use the arrow keys to follow one offset
across both equations. Escape clears the selection. Adjusting the prior or example
correction updates the whole filter. **Deploy** stacks the 21 scaled planes.
The sweep illustrates element-wise multiplication. The timeline measures playback
time, independent of the training process.

## 6. Pages

### Home
1. The opening pairs a name and portrait or monogram with a first-person introduction.
   Use two short paragraphs for background and selected work. The current focus follows
   as a third paragraph. Sites without `intro` show the affiliation rows before the focus.
   A native disclosure beside the profile links opens additional background, location
   and interests in place, even without JavaScript.
2. With `home.latest_writing: true`, **Latest writing** follows the blog index in descending
   publication order. Otherwise **Selected writing** uses the optional `home.featured` list
   of slugs in order. Without that list, posts marked `featured: true` come first, then the
   remaining posts, newest first in each group. Show up to `posts_featured` cards with title,
   date, description and optional cover. The lead can show a live preview as described in
   section 5.5. Follow the cards with `posts_listed` dated links to other posts and a link
   to all posts.
3. Selected publications include title, authors with the owner emphasised, venue and year,
   note, expandable summary, links and a link to all publications.
4. News includes a link to all news and the optional callout.

A section with no content is omitted, heading included.

### Blog index
The page title and a short introduction precede the posts, newest first. Each entry includes
its date, reading time, title, description, links (starting with "Read") and tags.

### Post
The article opens with a link to the blog, date and reading time, title, standfirst
(`description`) and author. Project links sit above the article alongside an expandable
contents list when the post has at least three `##` headings. The text has a comfortable
reading measure with room for wider figures, code and tables. The cover stays on listing
pages. A citation block appears when `bibtex` is set, followed by previous and next links.

### Publications, News, CV
Page title and lede, then the full list. Publications grouped by year. CV in the order:
experience, academic appointments, education, service, talks, awards.

### 404
A short message and links home and to the blog. Must work from any path depth.

## 7. Cross-cutting requirements

### 7.1 Head and metadata
Every page: `<title>` ("Page | Site title"; the home page is the site title alone), meta
description, canonical URL, Open Graph and Twitter card tags, a feed autodiscovery link, favicon.
Home adds JSON-LD `Person` (no email); posts add JSON-LD `BlogPosting` and `article:published_time`.

### 7.2 Accessibility
Skip link; `header`, `nav`, `main`, `footer` landmarks; exactly one `h1` per page and no skipped
heading levels; visible focus styles; text contrast of at least 4.5:1; meaningful `alt` text
(empty `alt` for decoration); touch targets of at least 44 px in the mobile navigation; motion
respects `prefers-reduced-motion`; `aria-current="page"` on the active navigation item.

### 7.3 JavaScript
The shared script loads with `defer`. It handles mobile navigation, old links to `#about`,
contents highlighting, copying BibTeX, email reveal and the header mark. The mark turns
near a pointer when the reader allows motion.
A second script, `figures.js`, draws the charts on posts with data and the optional board
preview on the home page (5.5). A figure in stages plays by itself only while it is in view. It can be paused,
and it stays still under `prefers-reduced-motion`. Every page is fully readable and navigable with
JavaScript off.

### 7.4 Email
The address never appears in the HTML source as plain text or as a `mailto:` link. Render it from
split data attributes with JavaScript, and show a readable fallback such as `name [at] domain`
when JavaScript is off.

### 7.5 Links in content
In every content file (YAML link fields, inline Markdown, post bodies), a link or image address
**without a scheme** is internal: it is written relative to the site root (`blog/my-post/`,
`cv/`, `assets/posts/my-post/fig.png`), the build rewrites it relative to the page it appears
on, and the build fails if the target does not exist. An address **with a scheme** (`https://`)
is always external and is never checked against the site, even when it starts with `site.url`:
other sites can share the origin, such as project pages on the same GitHub Pages domain.

### 7.6 Performance
One stylesheet. Images carry `width` and `height`, and `loading="lazy"` below the fold. Preload
the main text font. No layout shift when fonts load (`font-display: swap` with a metric-matched
fallback stack).

## 8. Quality gates: `tools/check.py`

Runs on `dist/` and fails on any of:

1. An internal `href` or `src` that does not resolve to a file in `dist/`, or an internal `#id`
   target that does not exist on the page.
2. A page without exactly one `h1`, a `<title>`, a meta description or a canonical link; duplicate `id`s.
3. Leftover template or placeholder text: `{{`, `{%`, "lorem ipsum", "TODO", "TBD", "example.com".
   Text inside `pre` and `code` elements is exempt from the brace patterns (BibTeX uses `{{`).
4. Privacy patterns in any output file: a phone-number pattern, a plain email address or
   `mailto:`, and the phrases "open to work", "in submission", "under review". The phone pattern
   must not fire inside URLs or longer digit runs (DOIs and post IDs contain phone-like digits).
   Extra patterns are read, one regular expression per line, from
   `sources/private_patterns.txt` when that file exists.
5. `feed.xml` or `sitemap.xml` that is not well-formed XML, or a post missing from either.
6. An `img` without `alt`, `width` or `height`.

`--external` additionally requests every external link once and reports failures as warnings.
