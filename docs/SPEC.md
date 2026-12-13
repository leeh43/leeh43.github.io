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

`tools/shots.py` also accepts `--url <any URL> --out <dir>` so a role can screenshot a reference site.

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
  bio: |                              # Markdown, two or three short paragraphs, first person
    ...
  interests: [Scaling Laws, Evaluations]   # optional short labels
  affiliations:                       # one to three rows under the portrait
    - name: Meta Superintelligence Labs
      detail: Research Scientist
      url: https://example.com        # optional
  links:                              # profile links. icon is one of:
    - label: Google Scholar           #   scholar, github, linkedin, x, email, cv, rss, link
      icon: scholar
      url: https://example.com        # for icon: email use the literal value "email"
home:
  featured: [slug-one, slug-two]      # optional: post slugs for the cards, in order (first is the large card)
  posts_featured: 3                   # number of cards. Without `featured`: posts with featured: true, newest first, then newest
  posts_listed: 6                     # rows in the dated list under the cards
  publications: 6                     # selected publications shown
  news: 8                             # news items shown
  callout:                            # optional box beside the news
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
  - {label: CV, href: "cv/", cta: true}   # at most one item is the pill
```

### 5.2 `content/news.yml`

A list, newest first. The build sorts by date anyway.

```yaml
- date: "2026-09"        # "YYYY-MM" or "YYYY-MM-DD", quoted
  text: Inline Markdown, one sentence, with [links](https://example.com).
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
cover: assets/posts/<slug>/cover.svg    # optional; path under content/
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

## 6. Pages

### Home
1. **Hero**: name, bio, portrait or monogram, profile links, affiliations, interests.
2. **Blog**: `posts_featured` cards (title, date, description; cover image, or a typographic
   cover made from the title when there is none), then `posts_listed` rows of date and title.
   Link to all posts.
3. **Selected publications**: title, authors with the owner emphasised, venue and year, note,
   summary, links. Link to all publications.
4. **News** with the optional callout beside it on wide screens. Link to all news.

A section with no content is omitted, heading included.

### Blog index
Page title and one-line lede, then every post newest first: date, title, description, link row
("Read" first, then the post's `links`), tags.

### Post
Breadcrumb to the blog, date and reading time, title, standfirst (`description`), author row,
link row, optional cover, body, citation block when `bibtex` is set, previous and next post links.
A contents list built from the `##` headings shows when a post has three or more; on wide screens
it sits in a sticky rail beside the text.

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
One small script, loaded with `defer`. It may only enhance: mobile navigation toggle, contents
highlighting on posts, copy button for BibTeX, email reveal, and the motion of the mark in the
header (it turns when the pointer comes near, never for a reader who asks for reduced motion).
Every page is fully readable and navigable with JavaScript off.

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
