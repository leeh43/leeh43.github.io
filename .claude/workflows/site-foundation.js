export const meta = {
  name: 'site-foundation',
  description: 'Build the site engine, the structured content and the launch posts from sources/, then integrate them into a passing build',
  whenToUse: 'First build, or bringing engine and content back in line with sources/ and docs/SPEC.md. Usually run as part of build-site.',
  phases: [
    { title: 'Foundation', detail: 'engineer, content editor and blog writer work in parallel against docs/SPEC.md' },
    { title: 'Integrate', detail: 'engineer runs the real build and fixes mismatches' },
  ],
}

// Three roles build in parallel against one written contract (docs/SPEC.md), each inside its own
// folders, and none of them runs the real build. A fourth step then builds the real site once.

// args: a note (string), or { note, only }. "only" lists the parts to run again, from
// "engine", "content" and "posts", when an earlier run finished the others (for example after a
// usage limit stopped one role). Integration always runs.
const note = typeof args === 'string' ? args : (args && args.note) || ''
const ownerNote = note ? `\n\nOwner's note for this run: ${note}` : ''
const only = args && typeof args === 'object' && Array.isArray(args.only) && args.only.length ? args.only : null
const wanted = (part) => !only || only.includes(part)
const ON_DISK = { skipped: true, summary: 'Not run in this pass. The work of an earlier run is on disk: inspect it there.' }

const charter = (role) =>
  `You are the ${role} for this project. Your charter is .claude/agents/${role}.md. Read it now if it is not already part of your instructions, then read docs/SPEC.md.`

// Runs a prompt as one of the team's roles (.claude/agents/<role>.md). A session that was already
// open when the role files were created does not know the role types yet; in that case the prompt
// goes to a general agent, and its first line tells that agent to read the role's charter.
const runAs = async (role, prompt, opts) => {
  try {
    return await agent(prompt, { ...opts, agentType: role })
  } catch (e) {
    if (!/agent type .* not found/i.test(String(e && e.message))) throw e
    log(`Role type "${role}" is not registered in this session; using a general agent that reads the charter file.`)
    return agent(prompt, opts)
  }
}

const REPORT = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: 'What you built or changed, in three or four sentences' },
    files: { type: 'array', items: { type: 'string' }, description: 'Files created or changed' },
    verified: { type: 'array', items: { type: 'string' }, description: 'Each check you ran and its result' },
    unverified: { type: 'array', items: { type: 'string' }, description: 'What you could not verify, and why' },
    handoffs: { type: 'array', items: { type: 'string' }, description: 'Things another role or the owner must do or decide' },
  },
  required: ['summary', 'files', 'verified', 'unverified', 'handoffs'],
}

const ENGINE = `${charter('site-engineer')}

Task: build the site engine to docs/SPEC.md. If parts of it already exist, keep what conforms and fix or complete the rest.

Deliver:
- tools/build.py. Loads and validates content/, renders the Jinja2 templates in theme/templates/, converts posts (Markdown with YAML front matter), copies assets, and writes every output listed in SPEC section 4 into dist/, including feed.xml, sitemap.xml, robots.txt and 404.html. Options: --content DIR, --out DIR, --drafts.
- theme/templates/. A base layout and one template per page type in SPEC section 6, with macros for repeated pieces (post card, post row, publication item, news item, icon). Semantic markup with a small, consistent class vocabulary. Inline SVG icons for the profile-link set in SPEC 5.1.
- theme/static/css/site.css as a minimal readable baseline only: the designer replaces it in the next step. theme/static/js/site.js per SPEC 7.3 and 7.4.
- tools/check.py per SPEC section 8.
- tools/shots.py. Serves a built site on a free local port and drives headless Chrome (default "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", overridable with the CHROME environment variable) with an isolated --user-data-dir in a temporary directory. Writes full-page PNGs of home, blog index, the newest post, publications, news and cv at 1440, 820 and 390 px wide into .shots/. Headless Chrome can clamp very narrow windows: confirm that the 390 px image really shows a 390 CSS px layout, and if it does not, render the page inside a 390 px wide iframe wrapper instead. Also supports --url URL --out DIR for any page on the web.
- Makefile with the targets in SPEC section 2 plus "test". Use .venv/bin/python when .venv exists. It exists already, with the packages in requirements.txt installed.
- .github/workflows/deploy.yml. GitHub Pages deployment through Actions: check out, set up Python 3.12, install requirements.txt, run the build, upload dist/ as the Pages artifact, deploy. Do not run any git command.

Working conditions: the content-editor and the blog-writer are writing content/ at this moment, to the same spec. Do not create or edit anything under content/, and do not run the build against content/ yet. Develop against your own fixture set in tools/fixtures/content/: a small but complete example of every content file, with fictional data that passes check.py, including a post with a code block, a table, a footnote, an image with a caption, math and bibtex, and edge cases (a post with no cover and no links, a publication with et_al, a missing optional section, a very long title). "make test" builds the fixtures into a temporary directory and runs check.py on the result.

Do not write README.md, CLAUDE.md or anything under docs/.

Done means: "make test" passes; build.py reports a clear validation error for a missing required field (quote one in your report); relative links work from a nested page and from 404.html; you have looked at screenshots of the fixture build at all three widths.${ownerNote}`

const CONTENT = `${charter('content-editor')}

Task: write the site's structured content: content/site.yml, content/news.yml, content/publications.yml and content/cv.yml. If a file already exists, bring it in line with the sources and keep the owner's manual edits.

sources/brief.md says what each page should contain, sources/facts.md holds the facts, and docs/SPEC.md section 5 is the schema. Resolve every VERIFY item in facts.md that you publish. Curate the full publication list from sources/scholar_publications.json as the brief describes.

Working conditions: the engineer is building tools/build.py at this moment, so do not run the build. Validate each file by parsing it with .venv/bin/python (the yaml module is installed) and by checking every entry against the schema. Do not create files outside content/, and do not write posts.

Done means: all four files parse and match the schema; every statement traces to a source line; VERIFY items are resolved against a public page or left out; your report gives the publication counts (kept, merged, dropped, naming the dropped rows) and every open question for the owner.${ownerNote}`

const POSTS = `${charter('blog-writer')}

Task: write the launch posts listed in sources/brief.md (section "Blog: four posts for launch") that do not exist yet, one Markdown file each in content/posts/, in the format of docs/SPEC.md section 5.5. These posts are published with the site, so set draft: false.

For each post, read the LinkedIn posts it adapts in sources/linkedin_posts.md, then the public record of the work: find the paper by its title (arXiv API or a search by title only), read the abstract, and read the project page or the repository README where one exists. sources/revision3d_project_page.md is already saved for ReVision3D. Take links and BibTeX from those pages.

Working conditions: the engineer is building the generator at this moment, so do not run the build. Make sure each file's front matter parses as YAML (.venv/bin/python with the yaml module) and follows the spec exactly. Do not create files outside content/posts/ and content/assets/posts/. No cover images in this run: leave cover unset.

Done means: each post has 500 to 900 words and three to five "##" sections; every claim traces to the listed sources; numbers are identical to the sources; links were opened and confirmed; your report lists anything you left out because the material did not support it.${ownerNote}`

phase('Foundation')
if (only) log(`Running only: ${only.join(', ')}. The other parts are taken from disk.`)
const [engine, content, posts] = await parallel([
  () => (wanted('engine') ? runAs('site-engineer', ENGINE, { label: 'engine', phase: 'Foundation', schema: REPORT }) : ON_DISK),
  () => (wanted('content') ? runAs('content-editor', CONTENT, { label: 'content', phase: 'Foundation', schema: REPORT }) : ON_DISK),
  () => (wanted('posts') ? runAs('blog-writer', POSTS, { label: 'posts', phase: 'Foundation', schema: REPORT }) : ON_DISK),
])

const missing = [['engine', engine], ['content', content], ['posts', posts]].filter(([, r]) => !r).map(([k]) => k)
if (missing.length) log(`No report from: ${missing.join(', ')}. Integration will work with what is on disk.`)
if (!engine) {
  return {
    status: 'failed',
    reason: 'The engineer did not finish, so there is no build to integrate. Finished parts are on disk; run this workflow again with { only: ["engine"] } to redo just that part.',
    engine,
    content,
    posts,
  }
}

const show = (r) => (r ? JSON.stringify(r, null, 1) : 'No report: this role did not finish. Inspect what it left on disk.')

phase('Integrate')
const integration = await runAs(
  'site-engineer',
  `${charter('site-engineer')}

Task: integrate. The engine, the content and the posts were built in parallel by three roles who could not run the real build. Make the real site build cleanly from content/.

Engine report:
${show(engine)}

Content report:
${show(content)}

Posts report:
${show(posts)}

Steps:
1. Run "make build", then "make check", then "make shots", and fix what fails. When the engine and a content file disagree, docs/SPEC.md decides which is wrong. Fix the engine when the content follows the spec. When a content file breaks the spec, fix its structure only, never its wording or facts, and list that edit in your report.
2. Read the built home page, blog index, one post, publications, news and cv, both as HTML source and in the screenshots. Fix structural problems: empty sections, broken relative links, unrendered Markdown, wrong date formats or ordering, missing metadata, the email appearing in plain text.
3. Leave the visual design alone. The designer works next.

Done means: "make check" passes on the real content, "make test" still passes, and fresh screenshots of all six page types exist at three widths.`,
  { label: 'integrate', phase: 'Integrate', schema: REPORT },
)

return { status: integration ? 'ok' : 'integration-did-not-finish', engine, content, posts, integration }
