# Design language

How the site looks, and why. It describes what is built: `theme/static/css/site.css`, the
fonts and marks beside it, and the presentation markup in `theme/templates/`. Change this file
together with the stylesheet. The page contract is `docs/SPEC.md`.

## 1. Character

A calm, confident academic page. White paper, near-black ink, one accent. The reader came for
the person and the work, so hierarchy comes from size, weight and space, not from boxes,
shadows or colour. Three things make it this site and no other:

- **Source Sans 3**, a humanist sans, for everything, with **Source Code Pro** for code and for
  small data: every date on the site is mono.
- **Viridian** (`--accent`), a deep green, as the single accent: links, the active state, the
  pill, focus rings, the rule of a note.
- **The mark: a Moebius strip.** A band with one half-twist, joined into a loop: one side,
  one edge, no end. It is drawn as a shaded ribbon seen from above at an angle, in tones of
  the accent with a darker edge. In the header it is alive: it leans towards the pointer, turns
  about its upright axis while its link is hovered or focused, and turns once when a visit
  begins. It is also the favicon, the signature on a post's typographic cover and the mark on
  the social card. It is the site's own drawing of a mathematical object: keep its tones in
  the viridian family, and do not restyle it toward a film's hologram or any company's logo.
  The monogram on an ink tile remains only as the portrait's stand-in when there is no photo.

Structure and restraint follow the reference named in `sources/brief.md` (portrait column and
bio, featured cards over a dated list, a compact news log). Typeface, palette, marks, card
design and layout geometry are this site's own.

## 2. Files

| Path | What |
|---|---|
| `theme/static/css/site.css` | The one stylesheet. Tokens first, then components in page order |
| `theme/static/fonts/` | Three `woff2` files and the two licence texts |
| `theme/static/img/logo.svg` | The mark alone, in the accent colour. Also the mask that signs the typographic covers |
| `theme/static/img/favicon.svg` | The mark in white on an accent tile. The build links it as the favicon when it exists |
| `theme/static/img/apple-touch-icon.png` | The same mark, 180 px, square corners (the device rounds them) |
| `theme/static/img/social-card.png` | Default 1200 x 630 social preview: mark, name, role. The build uses it for every page that has no raster cover of its own |
| `theme/templates/*.html` | Markup. Logic belongs to the engineer; classes and structure are described here |

## 3. Tokens

All values live in `:root` at the top of the stylesheet. Components use tokens only; the
literal sizes left in the file are the dimensions of single components (the brand mark, the
menu icon) and border widths (1 px hairlines, 2 px accent rules and focus rings).

### 3.1 Colour

Light theme only (`color-scheme: light`).

| Token | Value | Use |
|---|---|---|
| `--paper` | `#ffffff` | Page |
| `--ink` | `#161c1a` | Text, titles, the monogram tile |
| `--ink-soft` | `#48524f` | Secondary text: ledes, descriptions, author lists, navigation at rest |
| `--ink-muted` | `#5d6865` | Dates, captions, labels, footer |
| `--line` | `#e1e6e4` | Hairlines |
| `--line-strong` | `#c4ccc9` | Borders of controls. Never an underline: it is 1.64:1 on the page |
| `--surface` | `#f2f5f4` | Panels: code, typographic covers, the mat behind a cover image |
| `--accent` | `#0c6b58` | Links, active navigation, the pill, focus, note rules, keywords in code |
| `--accent-strong` | `#084c3f` | The accent under the pointer |
| `--accent-soft` | `#e3f0ec` | Tint of a hovered control or cover, the note tag, selected text |
| `--accent-line` | `#55978a` | Underline of every link that is underlined at rest, whatever the colour of its text |
| `--code-string` | `#8a3d16` | Strings and numbers in code. The only other hue on the site |

Contrast, computed with the WCAG 2 formula (text needs 4.5:1):

| Foreground on background | Ratio |
|---|---|
| `--ink` on `--paper` | 17.28 |
| `--ink` on `--surface` | 15.75 |
| `--ink` on `--accent-soft` | 14.77 |
| `--ink-soft` on `--paper` | 8.09 |
| `--ink-soft` on `--surface` | 7.38 |
| `--ink-muted` on `--paper` | 5.78 |
| `--ink-muted` on `--surface` | 5.27 |
| `--accent` on `--paper` | 6.44 |
| `--accent` on `--surface` | 5.87 |
| `--accent-strong` on `--paper` | 9.92 |
| `--accent-strong` on `--accent-soft` | 8.48 |
| `--code-string` on `--surface` | 6.94 |
| `--paper` on `--ink` | 17.28 |
| `--paper` on `--accent` | 6.44 |
| `--accent-line` on `--paper` (underline, not text; needs 3:1) | 3.40 |

The underline pair holds for every link that is underlined at rest: accent links in running
text, and the links that keep the colour of the text around them (footer in `--ink-muted`,
the year list in `--ink-soft`, a linked affiliation in `--ink`). Where such a link has no
accent colour, the underline is the only sign that it is a link, so it may not be lighter.

A new colour pair must be computed before it ships. `--ink-muted` is the lightest text colour
allowed; `--line` and `--line-strong` are never used for text or for an underline.

### 3.2 Type

Two families, both variable, latin subset, self-hosted (section 8).

- `--font-sans`: Source Sans 3, then the metric-matched fallback faces, then Arial.
- `--font-mono`: Source Code Pro, then Menlo, Consolas, Liberation Mono, Courier New.

Source Sans 3 has a small x-height, so sizes run about one step larger than with a grotesque:
19 px here reads like 17 to 18 px of Arial.

| Token | Size | Use |
|---|---|---|
| `--fs-xs` | 13 px | The draft flag, tooltips |
| `--fs-mono` | 14 px | Dates and small data, always in mono |
| `--fs-sm` | 15 px | Labels, captions, code blocks, footer, the labels of profile links |
| `--fs-md` | 17 px | Secondary text: descriptions, author lists, summaries, navigation, link rows |
| `--fs-base` | 18 to 19 px | Body: bio, post text, news, titles of list entries |
| `--fs-lg` | 20 to 22 px | Ledes and standfirsts, `h3`, titles of cards and blog entries, the callout title |
| `--fs-xl` | 24 to 28 px | `h2`: section titles, headings in a post, the lead card at every width |
| `--fs-2xl` | 34 to 48 px | `h1` only: the name, page titles, post titles |

The four upper steps are fluid (`clamp`) between 390 and 1440 px. Weights: 400 text, 500
controls and links that stand alone, 600 headings and emphasis, 700 only for the monogram.
Line heights: `--lh-tight` 1.1 (h1, titles on covers), `--lh-heading` 1.25, `--lh-snug` 1.4
(titles at body size, secondary text), `--lh-normal` 1.55 (body), `--lh-prose` 1.65 (a post).
Tracking: `--track-tight` -0.02em on h1, `--track-snug` -0.01em on h2 and on mono.

Figures are proportional in text (`font-variant-numeric: proportional-nums` on `body`; the
font's default is tabular) and tabular in tables. Headings use `text-wrap: balance`. All other
text that is read uses `text-wrap: pretty`, set once on `p, li, dd, figcaption` and inherited
by what is inside them, so no block ends on a single word: news items, CV lines,
descriptions, summaries, ledes and the contents list as much as prose.

### 3.3 Space

One scale for every margin, padding and gap: `--sp-0` 2 px, `--sp-1` 4, `--sp-2` 8, `--sp-3`
12, `--sp-4` 16, `--sp-5` 24, `--sp-6` 32, `--sp-7` 48, `--sp-8` 64. Sections of a page are
`--section-gap` apart (56 to 104 px, fluid). Space inside rendered Markdown is in `em`, so it
follows the text size.

### 3.4 Layout

| Token | Value | Use |
|---|---|---|
| `--page` | 68rem | Widest content |
| `--gutter` | 20 to 40 px | Side padding of the page |
| `--measure` | 35rem | Prose at body size: about 68 characters a line (measured) |
| `--measure-sm` | 32rem | The same count for 17 px text |
| `--measure-wide` | 44rem | Lists that are scanned, not read: publications, CV, blog index |
| `--rail` | 15rem | The portrait column of the hero and the contents rail of a post |
| `--rail-gap` | 40 to 80 px | Between a rail and the text beside it |
| `--date-col` | 8rem | The mono date column of every list |
| `--page-top` | 40 to 72 px | Between the header and the page |
| `--control` / `--control-sm` | 44 / 36 px | Touch target; a control beside text for pointer use |
| `--radius-sm` / `--radius` / `--radius-lg` / `--radius-pill` | 4 / 8 / 14 px / pill | Tags and inline code; blocks and marks; covers and the portrait; pills |

Breakpoints, in `rem`: **40rem** the navigation becomes a row, cards and facts go two across;
**48rem** two columns: the hero, and the date column of every list; **64rem** the wide layout:
the two-column rows, the contents rail.

Two switches are not breakpoints of the window. The shelf of cards appears when the blog
section itself is **66rem** wide (a container query on `.home-blog`: four columns of at least
the rail's 15rem and three gaps of 2rem), which is a window of about 1136 px; below that its
quarter columns would be too narrow to read. And the profile links are icons only where the
window is 48rem wide **and** the pointer can hover; everywhere else they carry their labels.

Layout rules:

1. **One left edge.** Brand, page titles, hero, section titles and text all start at the left
   edge of the page container. Text is left-aligned and never centred.
2. **Prose keeps its measure.** Bio, post text, news items, ledes: `--measure`. Descriptions,
   summaries, the callout, the highlights and details of a CV entry: `--measure-sm`. Only
   lists that are scanned run to `--measure-wide`; inside them the sentences still keep to
   `--measure-sm`, and only titles, places and hairlines use the full column.
3. **A rail and a text column share one geometry.** Hero: portrait rail (portrait, profile
   links, affiliations, interests), gap, bio. Post: text, gap, contents rail. Both are
   `--rail + --rail-gap + --measure` wide, so the bio, a post's rail and a post's cover end on
   the same line.
4. **Dates sit in a left column, in mono.** Blog rows, news, publications by year, CV entries,
   blog index entries: `--date-col`, then the content. Below 48rem the date moves above.
5. **Twelve columns on the home page from 64rem.** A selected publication is 7 + 5 (entry,
   summary), news and callout are 8 + 4, and the shelf of cards, once the section is 66rem
   wide, is 6 + 3 + 3. Gaps are `--sp-6`.

## 4. Components

Class names are the ones in the templates. "Wide" means from 64rem, "narrow" below 40rem.

### Site frame

- **Header** `.site-header`, `.site-header__inner`: 64 px bar (56 px narrow), hairline below.
- **Brand** `.brand`, `.brand__mark`, `.brand__name`: the mark (the picture `img/logo.svg` from
  the `logo` macro, in a frame 34 px tall) and the site title. `site.js` swaps the picture for
  a canvas of the same size and turns the strip (section 7).
- **Navigation** `.site-nav`, `.site-nav__list`, `.site-nav__link`: links in `--ink-soft`,
  medium weight. The active item (`[aria-current]`, set by the build for the page and for its
  section) is ink with a 2 px accent bar that sits on the header's hairline.
- **The pill** `.site-nav__link--cta`: the one item with `cta: true`. Outlined in the accent at
  rest, tinted on hover, filled when it is the current page.
- **Mobile navigation** (narrow): `.site-nav__toggle` with `.site-nav__toggle-icon`, two drawn
  bars that become a cross while `aria-expanded="true"`. The list opens in the flow under the
  bar: 48 px rows, the active item semibold with a 3 px accent bar at the screen edge, the
  pill 44 px tall. Without JavaScript the button stays hidden and the list is open. The
  bar's 56 px are carried by its first row (6 px of margin above and below the 44 px brand
  and button), not by a minimum height of the container: brand and button therefore sit at
  the same place whether the list is closed, open or always open, and their focus rings have
  room above them.
- **Skip link** `.skip-link`: an ink pill that appears top left on focus.
- **Footer** `.site-footer`: name, address (`.email`, built by `site.js`), feed link. Quiet,
  15 px, a column on narrow screens. `body` is a column as tall as the window and `.site-main`
  takes the spare height, so on a short page (the 404 page) the footer sits at the bottom of
  the screen.

### Shared pieces

- **Section header** `.section__header`, `.section__title`, `.section__more`,
  `.section__more-noun`: `h2` on the left, the "All ..." link on the right on the same
  baseline. No rule under it. Below 40rem the link reads "All": its noun (the
  `.section__more-noun` span, "posts", "publications", "news") is clipped from sight and stays
  in the accessible name, so the three headers stay on one line and look alike. There the
  link has 8 px of padding on every side, taken back by an equal negative margin: a 42 px
  target without a change of layout.
- **Onward link** `.section__more`, `.callout__links a`, `.error-page__links a`: accent,
  medium, with a drawn chevron (borders, not a glyph: arrows are not in the latin subset).
- **Link row** `.link-row`: stand-alone links ("Paper", "Code") in accent, medium weight,
  underlined on hover only. The anchors carry no class; style them through `.link-row a`.
- **Tags** `.tag-list`, `.tag`: plain labels. Mono, muted, in a comma-separated line, as the
  interests are. No hash sign and no chip: the site's voice has no hashtags.
- **Button** `.button` (CV download) and `.copy-button` (BibTeX): outlined pills.
- **Draft flag** `.draft-flag`: small outlined label beside a date.
- **Label** `.hero__label`, `.toc__title`, `.post-nav__label`, `.cv-fact dt`: 15 px, semibold,
  muted. The one style for a small heading above or beside quiet content.
- **Page header** `.page-header`, `.page-title`, `.page-lede`, `.page-actions`: `h1`, a lede
  in `--ink-soft` at `--fs-lg`, optional actions.

### The portrait and the monogram

`.avatar` is a square with `--radius-lg`. With a photo it is the image (`object-fit: cover`).
Without one, `.avatar--monogram` is an ink tile with the monogram in white at 700; the letters
are two fifths of the tile (`--tile` on `.hero__portrait`). Size, shape and corner are the
same, so a square photo dropped into `content/assets/` needs no change here. In a post's
byline (`.post__avatar`) the same element is 36 px with `--radius`.

### Home: hero

`.hero` has four parts in source order: `.hero__intro` (name, role, location),
`.hero__aside` (`.hero__portrait`, `.hero__links`), `.hero__bio`, `.hero__facts`.

- From 48rem: two columns. The left one is the rail (`--rail`): the aside, and under it the
  facts, so that the first screen of a laptop holds name, role, links, affiliations, interests
  and the start of the bio. The right one is the intro and the bio. The parts keep their
  source order and are placed by grid row (`auto auto 1fr`): the aside takes rows 1 and 2, the
  facts row 3, the intro row 1, the bio rows 2 and 3. The facts therefore start right under
  the aside whatever its height (one row of links, two, or none), and the bio right under the
  name. The name is lifted 0.2em so that the top of its capitals meets the top of the portrait.
- Below 48rem: one column in source order; only the portrait, which cannot take focus, is
  moved above the name (88 px tile). The facts follow the bio.
- **Focus order.** Below 48rem it matches what is seen. From 48rem the facts are seen under
  the links but still come after the bio in the source, so a linked affiliation takes focus
  after the last link of the bio. This is on purpose: the source order is the one a phone
  shows, and moving the facts before the bio in the source would put that jump on the phone,
  a screen and a half away from the links, instead of here, where both are in view.
- **Profile links** `.profile-links`, `.profile-link`, `.profile-link__label`: a link is an
  icon and its label in a 44 px outlined chip (label at `--fs-sm`, medium); the chips wrap.
  This is the form on every narrow screen and on every screen that cannot hover, so a touch
  screen never shows an unnamed icon. Only from 48rem **and** where the pointer can hover
  (`@media (min-width: 48rem) and (hover: hover)`) they become icon buttons: five span the
  portrait exactly, a sixth starts a second row, and the label, still the accessible name, is
  clipped from sight and shown as a tooltip on hover and on keyboard focus. Icons are the
  inline SVGs of `macros.html`, drawn on a 24 px grid with `currentColor`; they are generic
  drawings, not the marks of the services, which is one more reason for the labels.
- **Facts** `.hero__facts`, `.hero__fact`: affiliations (`.affiliations`, `.affiliation__name`,
  `.affiliation__detail`) and interests (`.interests`, a comma-separated line) under a
  hairline. Quiet: 17 and 15 px, labels muted. Below 40rem one column under the bio, from
  40rem two side by side, from 48rem one column in the rail. A name is 24 px tall (2 px of
  padding above and below). A name with a `url` is a link in the same ink and weight as its
  neighbours, with the underline that every link has at rest, and a focus ring 1 px away so
  that it clears the detail line. A row without a `url` is plain text: the two are meant to
  differ only by that underline.

### Home: blog

- **Cards** `.post-cards`, `.post-card`, `.post-card--lead`: cover, date, title, description.
  The whole card is the link (the title link is stretched over it); a focused card gets the
  ring around all of it. `.post-card__body` has `display: contents`, so the three text parts
  are rows of the card's grid.
- **Cover image** `img.post-card__cover`: 16:9, `--radius-lg`, cropped to fill.
- **Typographic cover** `.post-card__cover--type`: a post without a cover image gets a title
  card. The cover element is a `--surface` panel signed with the mark (`::after`, with
  `img/logo.svg` as its background, `--cover-mark` tall). The card's real heading is laid over the panel
  (same grid cell), bottom left, so the title is read once; the cover element itself is
  empty. The panel tints on hover.
- **A typographic cover is sized to its text**, not to a picture's proportions: it is as tall
  as mark, title and padding need, and at least `--cover-min` (9rem; 11rem on the lead card;
  the shelf's height on the shelf). A long title makes its panel taller. Padding
  (`--cover-pad`, 24 px) and mark (`--cover-mark`, 24 px) are the same on every card at every
  width, so marks and titles share one left edge when cards are stacked and one line when
  they stand side by side.
- **The lead card** `.post-card--lead` is larger by its title (`--fs-xl`), its description
  (`--fs-base`) and its cover, at every width. Its title is never larger than an `h2`: the
  name and the section title outrank it.
- **Narrow**: one column. **From 40rem**: the lead card across, the others two up. In a row
  of two, a typographic cover beside a cover image takes the image's 16:9 shape, so the dates
  line up; when no card has an image (`.post-cards:not(:has(img.post-card__cover))`) it keeps
  to its text.
- **The bento**, from 66rem of section width, when exactly three cards are shown and at least
  one has a cover image: the lead card takes two thirds and the other two stack beside it.
  Every cover is 16:9 and shown whole, because a figure cannot be read in a quarter slot. The
  side cards show date and title only, so the two columns end near each other. Needs `:has()`;
  without it the shelf below is used.
- **The shelf**, from 66rem of section width (a container query, see 3.4): four columns, the
  lead card takes two. Every cover is one height, `--shelf`. With a cover image on the shelf
  that is the height of the lead card's 16:9 cover, from the section's width in container
  units; with typographic covers only it is 12rem, which holds a lead title of three lines
  and a quarter title of four. A cover image in a quarter slot is shown whole, matted on the
  panel, not cropped. Without `:has()` the shelf keeps the 16:9 height, so an image is never
  cropped to a title's height.
- **Rows** `.post-rows`, `.post-row`, `.post-row__date`, `.post-row__title`: date column and
  title, hairline between rows.

### Publications

`.pub-list`, `.pub`, `.pub__title`, `.pub__authors`, `.pub__me`, `.pub__meta`, `.pub__venue`,
`.pub__year`, `.pub__note`, `.pub__summary`, `.pub__links`.

- An entry is three lines: title (semibold, ink), authors (17 px, `--ink-soft`), then venue
  in italic with the year, the note as a tag (`--accent-soft`), and the links on the same line.
  Hairline between entries.
- **The owner** `.pub__me`: ink and semibold among soft names, and never broken across lines.
- **Publications page**: groups `.pub-year` with the year `.pub-year__title` in the date
  column, mono, sticky while its group is read (a bar with paper behind it on a phone).
  `.year-nav` under the lede jumps to a year. Its items are inline boxes in a block with
  `text-wrap: balance`: when the years do not fit on one line, the lines come out equally
  long (four and four, five and four), never one year alone, however many there are. The
  word space between items is closed (`word-spacing: -1ch`), so the gap is the margin alone
  and does not depend on white space in the markup.
- **Home** (`.home-publications`): more room. Title at `--fs-lg`, wider spacing, and on a wide
  screen the one-sentence summary in its own column beside the entry (7 + 5).

### News and the callout

- `.news-list`, `.news-item`, `.news-item__date`, `.news-item__text`: date column and one
  sentence, no rules, links underlined as running text.
- **Callout** `.callout`, `.callout__title`, `.callout__body`, `.callout__links`: a margin
  note, not a box: a 2 px accent rule on the left. Beside the news on a wide screen (8 + 4),
  under it otherwise.

### Blog index

`.post-list`, `.post-entry`, `.post-entry__meta`, `.post-entry__title`,
`.post-entry__description`, `.post-entry__links`, tags. Date (and draft flag) in the date
column from 48rem, above the title below that. Hairline between entries.

### CV

`.cv-section`, `.cv-section__title` (`h2` with a hairline), `.cv-list`, `.cv-entry` with
`.cv-entry__title`, `.cv-entry__place`, `.cv-entry__dates`, `.cv-entry__highlights`,
`.cv-entry__detail`; `.cv-facts`, `.cv-fact` for service; `.cv-lines` for talks and awards.
Dates go to the date column in mono; a range wraps after "to". Highlights and details are
sentences, so they keep to `--measure-sm` (about 65 characters a line); titles, places and
hairlines use the full column. Talks and awards have no dates: from 48rem the list itself
(`.cv-lines`, by a left margin) starts at the content column, so the whole page reads on one
axis and the hairlines between the lines start at the text, with no empty date cell ruled off.

### Post

- **Header** `.post__header`: `.breadcrumb` (drawn chevron, "Blog"), `.post__meta` (date in
  mono, reading time, update, draft flag, separated by middle dots), `.post__title` (`h1`),
  `.post__standfirst`, `.post__byline` with `.post__avatar`, `.post__links`.
- **The dots of the meta line.** Every item carries its dot in front of it, in a box of one
  width (`--dot`, 24 px); the line is pulled left by that width and clipped there
  (`clip-path`). The first item of every line, a wrapped one too, thus starts at the left
  edge without a dot: on a phone the update moves to a second line and reads "Updated ...",
  not " · Updated ...". The draft flag has no dot and a left margin of the same width.
- **Cover** `.post__cover`: as wide as text plus rail.
- **Layout** `.post__layout`, `.post__layout--toc`, `.post__body`: text at `--measure`, line
  height 1.65. On a wide screen the contents sit in a sticky rail to the right.
- **Contents** `.toc`, `.toc__title`, `.toc__list`: a list on a hairline. The section being
  read (`a[aria-current]`, set by `site.js`) is ink, semibold, with the accent on the rule.
  Below 64rem the same block sits above the text.
- **Citation** `.citation`, `.citation__header`, `.citation__title`, `.copy-button`,
  `.citation__bibtex`: the BibTeX entry on a `--surface` panel. Unlike code, its long lines
  wrap, so the whole entry can be read on a phone. The rest of a wrapped line hangs four
  characters in (`text-indent: 4ch hanging each-line`), so it cannot be taken for a new
  field; this needs no markup, the copied text is the source text, and a browser without the
  keywords shows the lines flush left as before. **Previous and next** `.post-nav`,
  `.post-nav__link`, `--prev`, `--next`, `.post-nav__label`, `.post-nav__title`. Both blocks
  sit in the text column.

### Rendered Markdown (`.prose`)

Used for a post, the bio and the callout body. Blocks are 1.1em apart.

- `h2` at `--fs-xl`, `h3` at `--fs-lg`; lists with muted markers; `blockquote` with the accent
  rule; `hr` a hairline.
- **Inline code**: mono on `--surface`, wraps anywhere, so a long address cannot widen the page.
- **Code blocks** `pre`, `.highlight`: `--surface` panel, `--radius`, 15 px mono, scrolls
  sideways. Side padding is 24 px, and 16 px below 40rem, which gives a phone two more
  characters a line. Syntax colours are ink plus three tones: comments `--ink-muted`, keywords
  `--accent` semibold, strings and numbers `--code-string`; function and class names semibold.
- **Tables** `.table-wrap`, `table`: no box. Header in 15 px semibold over an ink rule,
  hairlines between rows, tabular figures, first column flush left. A column head wraps and
  stands on the rule (`vertical-align: bottom`); it is never `nowrap`, or a table of three
  columns would be wider than a phone. `.table-wrap` still scrolls sideways for a table that
  really is wide.
- **Figures** `.figure`, `figcaption`: image with `--radius`, caption 15 px muted.
- **Maths** `.math`, `.math--display`: the TeX source in mono until KaTeX has drawn it, then
  KaTeX scaled to the x-height of the text.
- **Footnotes** `.footnote`, `.footnote-ref`, `.footnote-backref`: 17 px, under a hairline.

### 404

`.error-page`: a mono kicker (`.page-kicker`), the title, a lede and two onward links.

## 5. Interaction and accessibility

- **Links in running text** are accent with an underline at all times (`--accent-line`, 1 px);
  on hover the colour deepens and the underline thickens. Links that are not running text
  and are known by their place (titles, rows, link rows, navigation) show their underline on
  hover.
- **Links in the colour of their surroundings** (the footer, the year list, a linked
  affiliation) are underlined at rest with the same `--accent-line` underline, because the
  underline is all that marks them. So every link is accent-coloured, or underlined, or known
  by its place in a list where every item is a link. Where only some items of a list are
  links (affiliations), the linked ones are underlined.
- **Focus**: `:focus-visible` draws a 2 px accent ring with a 3 px offset on everything. Inside
  the header bar the ring is inset; on a linked affiliation it is 1 px away. Do not remove
  outlines without a replacement.
- **Touch targets**: mobile navigation rows 48 px, toggle and pill 44 px, profile links 44 px
  wherever they carry their label (narrow screens and touch screens), the "All" link of a
  section header 42 px on a phone. Stand-alone text links are at least 24 px tall, a linked
  affiliation included.
- **Nothing is named by hover alone.** A control whose name appears only as a tooltip is
  allowed only where the pointer can hover (see the profile links).
- **Motion**: only colour transitions (0.15 s) and the menu icon (0.2 s), inside
  `prefers-reduced-motion: no-preference`. Smooth scrolling likewise.
- **No JavaScript**: every state above has a plain form. Navigation open, tooltips still work
  on hover and focus, copy button hidden, address shown as "name [at] domain", TeX as text.
- **Decoration** never looks like data: covers are a panel, the mark and the title.
- **Print**: header, footer, contents, post navigation, copy button, year list and page
  actions are hidden; a heading is never the last thing on a sheet, and an entry is not
  split. On the CV page, the page that is printed and kept, the footer is not hidden: it
  prints above the title as a letterhead, the name at `--fs-lg` on the left and the address
  on the right over a hairline (the `body` is a flex column, so `order` moves it; the feed
  link is left out). Without it the printed CV would name nobody.

## 6. Markup that tests pin

`tools/test_engine.py` asserts exact strings. Presentation changes must leave these as they
are, or be agreed with the engineer:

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

- **The mark** is drawn by `tools/make_logo.py`, which is the only place its numbers live: the
  radius of the band's centre line (10 units), half its width (4.8), the rest pose (turned
  -1.48 rad about the upright axis, seen from 0.62 rad above the band's plane), the direction
  of the light and the three colours (shadow `#084c3f`, light `#6cc4ae`, edge `#063b31`). Run
  `python tools/make_logo.py` after changing them. It writes `theme/static/img/logo.svg`,
  `theme/static/img/favicon.svg` and the mark's tag in the `logo` macro of
  `theme/templates/macros.html`; with `--png` it also renders `apple-touch-icon.png` and
  `social-card.png` (needs Chrome, and reads the name and role from `content/site.yml`).
- **Geometry.** A point of the band is ((R + v cos(u/2)) cos u, v sin(u/2), (R + v cos(u/2)) sin u)
  for u once round the loop and v across the band. The band is cut into pieces along u; each
  piece is lit by the angle between its surface and the light, with no difference between its
  two faces, since the strip has only one side. Pieces are painted farthest first, each with
  its two outer edges, so the nearer part of the ribbon covers the farther.
- **The frame** (31.6 x 26.2 units) holds the strip in every pose the script can reach, so the
  rest pose leaves a little room above and below.
- **Motion** (`site.js`, section 6, the same formulas on a canvas): the pose is the rest pose
  plus a lean towards the pointer (at most about 45 degrees round and 0.2 rad up or down, only
  for a fine pointer within 280 px), a steady turn about the upright axis while the brand link
  is hovered or focused (one turn in about 3.6 s, with a flick on press), and an unwinding of
  three quarters of a turn at the first page of a visit. At rest the canvas shows exactly the
  picture it replaced. Under `prefers-reduced-motion: reduce` the picture is not replaced, and
  without the script it simply stays. The standard screenshots are taken with reduced motion,
  so they always show the rest pose.
- **`favicon.svg`**: a 64-unit tile, corner radius 14, `--accent`, with the strip in light tones
  (`#bfe6da` to white) at 86% of the tile's width. The build links this file as the favicon
  because it exists (`Build.favicon_path`).
- **`apple-touch-icon.png`**: the favicon with square corners at 180 px.
- **`social-card.png`**, 1200 x 630: the mark, the name and the role on the surface colour. It is
  the link preview of every page without a raster cover of its own.
- **The monogram** (`person.monogram`, set in the site font on an ink tile) appears only where
  a portrait would be when there is no photo: the hero and a post's byline.
- **Post covers made from figures** are 1600 x 900 images: the figure on a white sheet with
  rounded corners, centred on the surface colour (`#f2f5f4`), so that the cover has the same
  look in the lead card, in a side card and at the top of the post. Crop a figure to its
  drawing (no caption baked into the image), keep its labels readable, and credit the source
  in the last line of the post.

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
carry the reserved name "Source": serve the files as they are, do not subset or rename them.

- `base.html` preloads the upright sans only. Its `href` is written with `url()` and must be
  the file that the first `@font-face` rule names, or the browser downloads the font twice.
- All faces use `font-display: swap`.
- The latin subset has no arrows (except up and down), no Greek and no mathematical operators
  beyond the multiplication and minus signs. Such characters fall back to a system font, which
  is why chevrons are drawn in CSS.
- There is no mono italic: do not italicise code.

**Fallback faces.** `Source Sans 3 Fallback` is local Arial (or Liberation Sans, Arimo)
with `size-adjust`, `ascent-override`, `descent-override` and `line-gap-override`, in three
faces: regular, bold and italic. `Source Sans 3 Fallback Roboto` does the same for Android.
The numbers were measured in Chrome on the files above:

| | Source Sans 3 | Arial | `size-adjust` |
|---|---|---|---|
| Average advance of running text, regular | 0.4179 em | 0.4451 em | 93.9% |
| The same at weight 600 against Arial Bold | 0.4306 em | 0.4805 em | 89.6% |
| The same in italic | 0.4093 em | 0.4452 em | 91.9% |
| Ascent / descent | 1.024 / 0.400 em | | overrides are these divided by `size-adjust` |

Checked by loading pages with the `woff2` files blocked and comparing element boxes: the home
page at 1440 px is the same height to the pixel and nothing measured moves; names, titles,
standfirsts and the contents rail do not move on any page. Elsewhere a paragraph gains or
loses one line now and then (home at 390 px: three lines in 7200 px; a post at 1440 px: one
line; the publications page: two lines in 10600 px; home at 820 px: one line in the last
paragraph of the bio). The Roboto face is derived from published metrics, not measured. To re-measure after a font update: lay out a long paragraph in each
font at one size, divide the widths, and read `fontBoundingBoxAscent` and `Descent` from a
canvas.

## 9. Open points

- **Straight quotes in titles.** A title such as `Most "medical vision foundation models" ...`
  is set at up to 48 px, where typewriter quotes show. Titles come from front matter and do
  not pass through the Markdown typographer; curly quotes in the source would fix it.
- **Tablet measure.** Between 48rem and 64rem the bio column is about 55 characters wide,
  a little under the 60 to 75 aimed for, because the portrait rail keeps its full width.
- **Author names** can break between initials and surname on narrow screens; the markup of
  the author list is pinned by a test, so only the owner's name is protected.

## 10. Rules a change must keep

1. Tokens first. A new colour, size or distance is a token in `:root`, with a reason, or it is
   not needed. Compute contrast for every new text pair and add it to the table above.
2. One accent. Viridian marks what can be acted on or where the reader is. It is not
   decoration, and no second accent joins it. Code may use `--code-string`; nothing else may.
3. One sans, one mono. Mono is for code and for dates and small data, never for prose.
4. Hierarchy from size, weight and space. No shadows, no gradients, no cards with borders. A
   panel (`--surface`) is used only where an image would be: covers, code, mats.
5. Left-aligned text on the shared left edge; prose inside its measure.
6. Links in running text stay underlined. Everything interactive has a hover and a visible
   focus state.
7. The narrow layout is designed, not collapsed: check 390, 820 and 1440 px after every change
   (`make shots`), and the fixture site for long titles, cover images and a portrait
   (`python tools/build.py --content tools/fixtures/content --out DIR`, then
   `python tools/shots.py --dist DIR --out DIR2`).
8. No framework, no icon font, no external request. Icons are inline SVG; fonts are the files
   in `theme/static/fonts/` with their licences.
9. Every page works without JavaScript and without a portrait.
