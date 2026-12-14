# Design language

## 1. Character

Peter's name and portrait introduce three short paragraphs on background, selected
work and current focus. Lead the writing section with one moving illustration and use
plain links for the other posts. Let readers open extra background and summaries in place.

The small shaded Möbius strip identifies the site. Use navy type, indigo links and
white space. Reserve orange for points of interest in illustrations. Give each research
figure a source, a clear explanation and a way to inspect the underlying data.

For the next design pass, start from the owner's current direction and real material on
the site. The art director saves a local baseline, the designer implements the brief and
an independent reviewer tests the result. The repository's `/site-design` workflow records
decisions, evidence and unresolved issues.

## 2. Files

| Path | Responsibility |
|---|---|
| `theme/templates/` | Page structure, including the links, name, portrait and reusable article and publication entries |
| `theme/static/css/site.css` | Type, colour, layout, diagrams, responsive behaviour and print styles |
| `theme/static/js/site.js` | Menu, email, citation copying, current section, optional maths and logo motion |
| `theme/static/js/figures.js` | Chart rendering and controls, including the article preview |
| `theme/static/js/rep3d.js` | Interactive slices and full 3D filter for the Rep3D method |
| `tools/make_logo.py` | Geometry for the shaded mark, line drawing, icons and sharing preview |
| `theme/static/fonts/` | Local variable fonts and licences |
| `content/site.yml` | Introduction, affiliations, biography, links, and featured order |
| `content/posts/` | Essays, captions and the source tables for their interactive figures |

## 3. Tokens

### Colour

`--paper` and `--sheet` are white (#ffffff). Controls, code and the homepage preview
use `--surface` (#f5f7ff). The active version and highlights use `--accent-soft`
(#eaeefe). Text contrast ratios for these backgrounds are listed below.

| Token | Hex | White | Surface | Accent soft |
|---|---|---:|---:|---:|
| `--ink` | #19223a | 15.77 | 14.75 | 13.64 |
| `--ink-soft` | #404c66 | 8.59 | 8.03 | 7.43 |
| `--ink-muted` | #5e6881 | 5.57 | 5.20 | 4.81 |
| `--accent` | #4054c7 | 6.34 | 5.93 | 5.48 |
| `--accent-strong` | #29378e | 10.34 | 9.66 | 8.94 |
| `--code-string` | #8a3d16 | 7.61 | 7.11 | 6.58 |

Underlines (`--accent-line`, #727fce) have at least 3.22 to 1 contrast against
these backgrounds. The charts read the six-digit hex values directly from the CSS.
When changing the palette, check the intermediate shades in `figures.js` and the
icons in `tools/make_logo.py`. Chart labels use whichever of white or ink provides
more contrast. Ink on #778bd8 gives 4.86 to 1 and white on #5367cc gives 5.02 to 1.
Grey points (`--chart-neutral`) and orange outlines (`--board-part`) have at least
3.29 to 1 contrast on all three backgrounds.

### Type and space

- `--font-sans` uses Source Sans 3 throughout. The name reaches 48 px, section headings
  28 px, and body text 18–19 px. Article prose has a 1.65 line height. Dates, descriptions
  and controls use 15–17 px type.
- `--font-mono` uses Source Code Pro for numeric chart labels and code.
- The frame is at most 60rem wide plus the gutters. Lists use a date column and up to
  45rem for the entry. Articles allow 56rem for figures and 42rem for text.
- The spacing scale `--sp-0` through `--sp-8` runs from 2 to 64 px at the default text size.
  The page gutter and section intervals respond to viewport width.

## 4. Components

### Header and introduction

The mark and wordmark link home. Indigo text indicates the current section. Below
40rem a menu button opens the navigation, with each link at least 44 px tall.
With scripting disabled all links are visible immediately.

The homepage pairs a first-person introduction with a round portrait on the right.
The first two paragraphs come from `person.intro`. A single sentence in `person.focus`
closes the introduction. When `intro` is absent, affiliation rows precede the focus.
The monogram occupies the same space if `person.avatar` is absent. The name and a
smaller portrait share the top row at narrow widths. Contact links keep accessible
names even where the icons alone are visible.

The native “More about me” disclosure opens the additional background in `person.bio`
and any optional interests or location. Existing links to `#about` open the disclosure
when the script runs. Allow for extra lines when the profile links wrap.

### Writing

Select one lead in `home.featured` and set `home.posts_featured` to 1 for a single
preview. Above 45rem the date, headline and description sit beside the figure.
At narrower widths the illustration follows the description. When there is no
image the title can use the full row. The title link covers the whole entry except
the preview's play control. A compact list of dated links follows the feature.
The blog index lists every post newest first and includes project links and tags.

### Publications, news and CV

Three selected papers and three news items appear on the homepage. Publication
summaries and longer announcements expand in place. Keep a hiring announcement
and its `details` together in `content/news.yml` so the update also appears in the
news archive. A separate `home.callout` remains available for a standalone note.

The publications page groups the full list under sticky year headings with a linked
year index. The owner's name carries extra weight in author lists. The CV aligns date
ranges with positions and education. Its printed version places the owner's name
and email above the title. The footer contains the address and feed link on screen.

### Article

The headline and introduction are centred on wider screens and flush left on phones.
An author line groups the project links, citation jump and native contents disclosure.
`details` and `summary` work without scripting. A post with at least three sections gets
a contents list. The optional `data-toc-label` shortens a contents entry without changing
the heading or its address. Keep the author, resources and contents reachable when the
links wrap.

Figures, code and tables can use the wider article width. Captions identify the result
and source. Dense overview diagrams have full-size links in the captions. Long code blocks
and tables scroll within their own containers. Citations wrap and support copying the
BibTeX. A post ends with links to neighbouring posts when available.

### Interactive figures

The HTML in `figure.poster` contains the real tables. Each figure is drawn locally and
retains a Table view. Raw tables are visible if the script cannot render a figure.
The seven chart types and their input formats are described in `docs/SPEC.md` section 5.5.

ReVision3D opens with a 15-second scan. Four translucent discs separate the volume
groups. They open in a row on wider screens and in two rows on phones. Each lesion
keeps its place within a group across the three versions. These positions are schematic.
Pale outlines await the sweep. A small grey point means never seen, an orange outline
means seen then discarded and a filled indigo circle means kept.

- Each five-second pass counts the filled marks as they appear. Earlier scores stay
  visible. The timeline lets the reader pause and move through the result in either
  direction. Choosing a version shows its complete result.
- The organ switch selects the source table. Rings, By size and Table present the same
  rows. The smallest lesions occupy the outer ring. The note comes from `data-group-note`.
- Select a mark to compare the same lesion across versions. Left and right follow
  source order. Up and down change the volume group. Escape clears the selection.
- The homepage preview uses the first table of the lead figure. Opening the preview
  leads to the full post. The regular cover remains available when scripting is off.

In the scaling post, a cursor moves through measured budgets on aligned traces.
In the kernel study, rows change rank as the benchmark changes. A `data-story` on
a board row or bar chart column header explains the stage. Inspecting a mark
temporarily replaces that sentence with its value.

A `sequence` shows the steps of a short exchange. The first column names the step,
the second identifies the participant and the third explains the action. Each step
can be selected on the path or with a numbered button. In the SWE-Together illustration
a travelling point traces the exchange and amber highlights the correction. Spacing
has no quantitative meaning.

The Rep3D method figure opens on the center slice of one 21 × 21 × 21 filter.
Column heights show magnitudes in the selected slice. The mask moves from the
right of the first equation to the left of the second. All 21 slices spread out
into a numbered grid. As the violet mask sweeps across each plane, teal weights
turn blue. The scaled slices stack into the full filter used at inference without
the mask generator. Labels and formulas use the same responsive type size.
The prior follows the Rep3D README formula. The correction and weight
magnitudes are illustrative. The two equations also appear in the still image used
for the post cover, feeds, print and browsers without JavaScript.

## 5. Interaction and accessibility

- Keyboard focus has a visible outline. The skip link goes to the main landmark and Escape
  closes the navigation. Inline links remain underlined. A whole-row link gets a whole-row
  focus outline in browsers supporting `:has()`.
- Motion follows `prefers-reduced-motion`. The standard screenshots and reduced-motion
  readers get a still frame at the chosen resting stage. Autoplay otherwise waits for the
  plot to be in view, stops during inspection and pauses when the tab is hidden.
- With JavaScript disabled the menu, contents list, ordinary links, written captions,
  tables, citation text and obfuscated email remain usable.
- Keep the private source material out of assets and build output. Run `make check` after
  any change to the templates, figures or generated artwork.

## 6. Markup that tests pin

`tools/test_engine.py` asserts exact strings. Presentation changes must leave these as they
are, or update the corresponding assertion when the structure intentionally changes.

- `<h1 class="hero__name">`, `<h1 class="post__title">`, `<a class="section__more" href="...">`
  (the opening tag; inside it the label is "All" and a `.section__more-noun` span)
- `<span class="affiliation__name">Name</span>` for an affiliation without a `url`
- `<article class="post-card">` and `<article class="post-card post-card--lead">` (no other
  class on the article), `<h3 class="post-card__title"><a href="...">`, and the cover element
  `<div class="post-card__cover post-card__cover--type" aria-hidden="true"></div>`
- `<a class="post-row__title" href="...">`, `<li class="post-row">`, `<li class="news-item">`,
  `<time class="news-item__date" ...>`, `<aside class="callout"`
- `<a class="profile-link" href="...">` with no further attributes (so the accessible name is
  the label inside it, not `aria-label`)
- `<span class="avatar avatar--monogram" ...>MONOGRAM</span>` and the `img.avatar` attributes
- `<li class="pub ...">` (no other `li` may have a class that starts with `pub`), the author
  paragraph, `<span class="pub__note">`, link-row anchors without classes
- `<a class="site-nav__link" href="..." aria-current="...">Label</a>` with nothing inside but
  the label
- contents items as `<li><a href="#id">`, `<time class="post__date" ...>`, the post-nav spans,
  `<h2 class="pub-year__title" id="year-YYYY">`, `<h2 class="cv-section__title" id="cv-...">`,
  CV date ranges as `<time>..</time> to <time>..</time>`
- `tabindex="-1">` must first occur on `<main>`; the stylesheet must contain `:root {`.

## 7. Marks and images

`tools/make_logo.py` projects a Möbius strip with radius 10 and half-width 4.8. For angle
u around the band and distance v across it, the radius at that point is
`r = R + v cos(u/2)`. The projected point starts at `(r cos u, v sin(u/2), r sin u)`.
The shaded version sorts its quadrilaterals by depth. The contour version follows the
same surface lengthwise and uses cubic segments with matching tangents. A half-twist
connects each curve to its opposite.

Run `python tools/make_logo.py` to update `logo.svg`, `contours.svg`, `favicon.svg` and
the matching logo attributes in `macros.html`. The large drawing uses 43 paths at full
width and progressively fewer at 350 and 205 px to reduce interference patterns.
The sharing preview uses this line drawing. The homepage keeps the compact shaded mark.

The header mark has a 31.6 by 26.2 frame. Its default pose is -1.48 radians of yaw
and 0.62 radians of elevation. In `site.js` it responds to a fine pointer within 280 px,
turns on hover or focus and unwinds on the first page of a visit. Reduced motion and
script-free viewing keep the static SVG.

Use `python tools/make_logo.py --png` with local Chrome to regenerate the 180 px touch
icon and 1200 by 630 sharing preview. The sharing image combines the name, role and
institution from `content/site.yml` with the same line drawing. The generator uses it
when a page has no raster cover. A post's own illustrations stay in its asset folder.

## 8. Fonts

| File | Family | Axis | Size |
|---|---|---|---|
| `source-sans-3-latin-wght-normal.woff2` | Source Sans 3 | weight 200 to 900 | 29 KB |
| `source-sans-3-latin-wght-italic.woff2` | Source Sans 3 italic | weight 200 to 900 | 28 KB |
| `source-code-pro-latin-wght-normal.woff2` | Source Code Pro | weight 200 to 900 | 22 KB |
| `source-sans-3-OFL.txt`, `source-code-pro-OFL.txt` | SIL Open Font License 1.1, copyright Adobe | | |

Font files come from the Fontsource CDN (packages `source-sans-3` and `source-code-pro`,
version 5.3.1, variable, latin subset), downloaded 2026-12-11. Licence texts come from the
Google Fonts repository (`ofl/sourcesans3/OFL.txt`, `ofl/sourcecodepro/OFL.txt`). Both families
carry the reserved name "Source". Serve the files unmodified.

- `base.html` preloads the upright sans only. Its `href` is written with `url()` and must be
  the file that the first `@font-face` rule names, or the browser downloads the font twice.
- All faces use `font-display: swap`.
- The latin subset has no arrows (except up and down), no Greek and no mathematical operators
  beyond the multiplication and minus signs. Such characters fall back to a system font, so the
  navigation and links use SVG arrows or CSS chevrons.
- Keep code upright. The mono family has no italic file.

**Fallback faces.** `Source Sans 3 Fallback` is local Arial (or Liberation Sans, Arimo)
with `size-adjust`, `ascent-override`, `descent-override` and `line-gap-override`, in three
faces: regular, bold and italic. `Source Sans 3 Fallback Roboto` does the same for Android.
The table gives the measurements in Chrome for these files.

| | Source Sans 3 | Arial | `size-adjust` |
|---|---|---|---|
| Average advance of running text, regular | 0.4179 em | 0.4451 em | 93.9% |
| The same at weight 600 against Arial Bold | 0.4306 em | 0.4805 em | 89.6% |
| The same in italic | 0.4093 em | 0.4452 em | 91.9% |
| Ascent / descent | 1.024 / 0.400 em | | overrides are these divided by `size-adjust` |

After a font update, compare layouts in Chrome with the fonts available and blocked.
For fallback metrics, measure a long paragraph in both fonts at the same size. Divide the
widths and read `fontBoundingBoxAscent` and `fontBoundingBoxDescent` from a canvas.

## 9. Responsive checks

1. Run `make check`, `make test` and `make shots`. Inspect the generated pages in
   `.shots/parts/` at 1440, 820 and 390 px. Include a long article, dated lists and charts.
2. Capture the narrow layout and static fallbacks with
   `.venv/bin/python tools/shots.py --no-js --widths 320,390 --only home,post --out .shots/no-js`.
   Check open navigation, legible tables, the preview cover and the biography disclosure.
3. Verify actual interaction separately. Check play and pause, opening the preview, the
   article's contents, changing organs and versions, keyboard and touch selection, and
   reduced motion. Compare the displayed totals against the two source tables.
4. Exercise long titles, a missing portrait and entries without covers using a local copy
   of the fictional content under `tools/fixtures/`. Build the fixture to a separate output
   directory and point `tools/shots.py --dist` at that directory.
