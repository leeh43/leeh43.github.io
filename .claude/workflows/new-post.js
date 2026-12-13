export const meta = {
  name: 'new-post',
  description: 'Write a blog post from the notes you give: draft, fact-check and edit side by side, revise, then verify the built page. The post stays a draft until you approve it',
  whenToUse: 'The owner gives notes, a topic with material, a LinkedIn post or a paper to turn into a blog post. Pass the notes as the argument.',
  phases: [
    { title: 'Draft', detail: 'blog-writer drafts from the notes and the public record' },
    { title: 'Check', detail: 'fact-checker and an editorial reviewer read the draft independently' },
    { title: 'Revise', detail: 'blog-writer addresses the findings' },
    { title: 'Verify', detail: 'reviewer checks the built page and each finding' },
  ],
}

// The writer never fills a gap with invention: thin material returns questions for the owner
// instead of a post. The post is written with draft: true, so publishing is the owner's decision.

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

const charter = (role) =>
  `You are the ${role} for this project. Your charter is .claude/agents/${role}.md. Read it now if it is not already part of your instructions.`

const notes = (typeof args === 'string' ? args : (args && args.notes) || '').trim()
if (!notes) {
  return { status: 'no-notes', message: 'Give the notes or the topic with its material as the argument, for example: /new-post <your notes, links, or a pasted LinkedIn post>' }
}

const DRAFT = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['drafted', 'needs-owner'] },
    path: { type: 'string', description: 'Path of the post under content/posts/. Empty when status is needs-owner' },
    slug: { type: 'string', description: 'The post slug. Empty when status is needs-owner' },
    title: { type: 'string' },
    summary: { type: 'string', description: 'Two lines on what the post says' },
    sources: { type: 'array', items: { type: 'string' }, description: 'Files and URLs the post is built from' },
    questions: { type: 'array', items: { type: 'string' }, description: 'Questions only the owner can answer' },
  },
  required: ['status', 'path', 'slug', 'title', 'summary', 'sources', 'questions'],
}

const FINDINGS = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
          owner: { type: 'string', enum: ['blog-writer', 'owner'], description: '"owner" when only the site owner can decide or supply the fact' },
          where: { type: 'string', description: 'The quoted text or the section' },
          problem: { type: 'string' },
          evidence: { type: 'string', description: 'Source line, URL, or "no source found"' },
          fix: { type: 'string', description: 'The specific change or rewrite you recommend' },
        },
        required: ['severity', 'owner', 'where', 'problem', 'evidence', 'fix'],
      },
    },
  },
  required: ['summary', 'findings'],
}

const RESULTS = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    check_passed: { type: 'boolean', description: 'Whether "make check DRAFTS=1" passed at the end' },
    results: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          status: { type: 'string', enum: ['fixed', 'partly-fixed', 'not-fixed', 'declined', 'needs-owner'] },
          note: { type: 'string' },
        },
        required: ['id', 'status', 'note'],
      },
    },
    new_issues: { type: 'array', items: { type: 'string' } },
  },
  required: ['summary', 'check_passed', 'results', 'new_issues'],
}

phase('Draft')
const draft = await runAs(
  'blog-writer',
  `${charter('blog-writer')}

Task: write a new blog post from the owner's request below.

Owner's request and notes:
"""
${notes}
"""

1. Save the request and notes above, verbatim, to sources/notes/<slug>.md and list that file under sources in the front matter. They are the owner's words, so the claims in them count as sourced.
2. Gather the rest of the material your charter describes: related writing in sources/, and the public record of any paper or project the notes mention.
3. If the material is too thin for an honest post, so that you would have to invent the substance, do not write it. Return status needs-owner with the specific questions that would unblock it.
4. Otherwise write the post in content/posts/, dated today (run "date +%F") unless the notes give a date, in the format of docs/SPEC.md section 5.5, with draft: true. The owner decides when it is published.
5. Run "make check DRAFTS=1" and read the rendered page before you report.`,
  { label: 'draft', phase: 'Draft', schema: DRAFT },
)

if (!draft) return { status: 'failed', message: 'The writer did not finish. Nothing was checked.' }
if (draft.status !== 'drafted' || !draft.path) {
  return { status: 'needs-owner', message: 'The notes are not enough for an honest post yet.', questions: draft.questions, summary: draft.summary }
}

const shared = `The post is ${draft.path}, rendered at dist/blog/${draft.slug}/index.html in a build that includes drafts.

The owner's request and notes for this post (claims in them count as sourced):
"""
${notes}
"""

Another reviewer is reading the same build at this moment: do not run "make build", "make check" or "make shots". Assign each finding to "blog-writer", or to "owner" when only the owner can decide or supply the fact.`

phase('Check')
const [facts, editorial] = await parallel([
  () => runAs(
    'fact-checker',
    `${charter('fact-checker')}

Task: fact-check one draft blog post before the owner reads it. Check every claim, number, name, date, link and the BibTeX against the notes, sources/ and the public pages, and check privacy. The writer lists these sources: ${JSON.stringify(draft.sources)}

${shared}`,
    { label: 'fact-check', phase: 'Check', schema: FINDINGS },
  ),
  () => runAs(
    'site-reviewer',
    `${charter('site-reviewer')}

Task: review one draft blog post through your editorial lens only. Read sources/linkedin_posts.md first to hear the owner's voice. Judge the title, the standfirst, the structure and the length, and give concrete rewrites for the weakest sentences. Leave facts to the fact-checker.

${shared}`,
    { label: 'editorial', phase: 'Check', schema: FINDINGS },
  ),
])

const findings = []
;[['facts', facts], ['editorial', editorial]].forEach(([lens, r]) => {
  if (!r) return
  r.findings.forEach((f, j) => findings.push({ id: `${lens}-${j + 1}`, lens, ...f }))
})
const silent = [['fact-check', facts], ['editorial review', editorial]].filter(([, r]) => !r).map(([k]) => k)
if (silent.length) log(`Did not report, so this was NOT checked: ${silent.join(', ')}`)
log(`${findings.length} findings on the draft`)

const forWriter = findings.filter((f) => f.owner === 'blog-writer')
const forOwner = findings.filter((f) => f.owner === 'owner')

let revision = null
if (forWriter.length) {
  phase('Revise')
  revision = await runAs(
    'blog-writer',
    `${charter('blog-writer')}

Task: revise your draft ${draft.path} to address the findings below. Fix each one at its cause. Keep the owner's voice, add no new claims, and decline a finding only with a reason. Rebuild, and make sure "make check DRAFTS=1" passes. Report one result per finding id.

Findings (JSON):
${JSON.stringify(forWriter, null, 1)}`,
    { label: 'revise', phase: 'Revise', schema: RESULTS },
  )
}

phase('Verify')
const verification = await runAs(
  'site-reviewer',
  `${charter('site-reviewer')}

Task: verify one draft blog post before the owner reads it: ${draft.path}. Run "make check DRAFTS=1" and "make shots DRAFTS=1", take screenshots of dist/blog/${draft.slug}/ at the three widths if the standard set does not include it, and read the page top to bottom as a reader would. Check rendering (headings, links, code, figures, footnotes, citation block, contents rail) and check that each finding below was really addressed. Report one result per finding id; with no findings, report on rendering alone.

Findings (JSON):
${JSON.stringify(forWriter, null, 1)}

Writer's revision report (JSON):
${JSON.stringify(revision, null, 1)}`,
  { label: 'verify', phase: 'Verify', schema: RESULTS },
)

const open = verification ? verification.results.filter((r) => r.status === 'not-fixed' || r.status === 'partly-fixed').map((r) => r.id) : []

return {
  status: !verification ? 'unverified' : open.length || !verification.check_passed || silent.length ? 'needs-attention' : 'ready-for-owner',
  path: draft.path,
  title: draft.title,
  summary: draft.summary,
  sources: draft.sources,
  questions_for_owner: [...draft.questions, ...forOwner.map((f) => `${f.where}: ${f.problem}`)],
  findings,
  revision,
  verification,
  still_open: open,
  not_checked: silent,
  next_step: `Read ${draft.path}. To publish it, set "draft: false" in its front matter and rebuild.`,
}
