export const meta = {
  name: 'site-review',
  description: 'Review the built site through technical, visual and factual lenses, have each owning role fix its findings, then verify the fixes',
  whenToUse: 'Before publishing, and after any larger change to the engine, the design or the content.',
  phases: [
    { title: 'Prepare', detail: 'one fresh build and screenshot set for all reviewers' },
    { title: 'Review', detail: 'three independent read-only reviewers' },
    { title: 'Fix', detail: 'each owning role fixes its findings, one role at a time' },
    { title: 'Verify', detail: 'a reviewer re-checks every finding against the rebuilt site' },
  ],
}

// Reviewers are read-only and share one build, so they can run side by side. Fixers rebuild as
// they work, so they run one at a time. Findings marked for the owner are returned, not fixed.

// args: a focus (string), or { focus, fresh, extra }.
//   fresh: true  skips Prepare when dist/ and .shots/ were rebuilt just before this run.
//   extra        known to-dos that go straight to the fix stage alongside the review findings,
//                each { owner, where, problem, fix, severity? }.
const opts = args && typeof args === 'object' ? args : {}
const focus = typeof args === 'string' ? args : opts.focus || ''
const extra = Array.isArray(opts.extra) ? opts.extra : []
const focusNote = focus ? `\n\nThe owner asked this review to pay particular attention to: ${focus}` : ''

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

const ROLES = ['content-editor', 'blog-writer', 'site-designer', 'site-engineer']

const FINDINGS = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: 'Overall judgement in two or three sentences' },
    checked: { type: 'array', items: { type: 'string' }, description: 'What you checked and found clean, with counts' },
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
          owner: { type: 'string', enum: [...ROLES, 'owner'], description: 'The role that owns the file, or "owner" when only the site owner can decide' },
          where: { type: 'string', description: 'File or page, with selector, line or quoted text' },
          problem: { type: 'string' },
          evidence: { type: 'string', description: 'Screenshot file, source line, URL or command output' },
          fix: { type: 'string', description: 'The specific change you recommend' },
        },
        required: ['severity', 'owner', 'where', 'problem', 'evidence', 'fix'],
      },
    },
  },
  required: ['summary', 'checked', 'findings'],
}

const FIXES = {
  type: 'object',
  properties: {
    summary: { type: 'string' },
    results: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          status: { type: 'string', enum: ['fixed', 'declined', 'needs-owner'] },
          note: { type: 'string', description: 'What changed and where, or why not' },
        },
        required: ['id', 'status', 'note'],
      },
    },
    check: { type: 'string', description: 'Last line of "make check" after your changes' },
  },
  required: ['summary', 'results', 'check'],
}

const VERDICT = {
  type: 'object',
  properties: {
    check_passed: { type: 'boolean' },
    summary: { type: 'string' },
    results: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          status: { type: 'string', enum: ['fixed', 'partly-fixed', 'not-fixed', 'declined-ok', 'needs-owner'] },
          note: { type: 'string' },
        },
        required: ['id', 'status', 'note'],
      },
    },
    new_issues: { type: 'array', items: { type: 'string' }, description: 'Problems the fixes introduced' },
  },
  required: ['check_passed', 'summary', 'results', 'new_issues'],
}

const charter = (role) =>
  `You are the ${role} for this project. Your charter is .claude/agents/${role}.md. Read it now if it is not already part of your instructions.`

let buildState = 'dist/ and .shots/ were rebuilt just before this review and are current.'
if (!opts.fresh) {
  phase('Prepare')
  const prep = await runAs(
    'site-reviewer',
    `${charter('site-reviewer')}

Task: prepare the build for a review that other reviewers will carry out. Run "make check" and then "make shots". Do not review and do not fix anything. Report whether each command succeeded, and quote the failing output if one did not.`,
    {
      label: 'prepare',
      phase: 'Prepare',
      effort: 'low',
      schema: {
        type: 'object',
        properties: {
          check_passed: { type: 'boolean' },
          shots_made: { type: 'boolean' },
          output: { type: 'string', description: 'Summary lines, and the failing output if any' },
        },
        required: ['check_passed', 'shots_made', 'output'],
      },
    },
  )
  buildState = prep
    ? `A fresh build was just made. make check ${prep.check_passed ? 'passed' : 'FAILED'}; screenshots ${prep.shots_made ? 'are in .shots/' : 'could NOT be made'}. Output: ${prep.output}`
    : 'The preparation step did not finish, so dist/ and .shots/ may be stale. Say so in your summary if it affects your findings.'
}

const shared = `${buildState}
Other reviewers are reading dist/ and .shots/ at this moment. Do not run "make build", "make check" or "make shots", because they rewrite those folders. You may run "python tools/check.py" against dist/ (it only reads), and you may take extra screenshots into your own folder with "python tools/shots.py --out .shots/<your-lens>".${focusNote}`

const LENSES = [
  {
    key: 'technical',
    role: 'site-reviewer',
    prompt: `${charter('site-reviewer')}

Task: review the built site through your technical lens only (build health, HTML structure, links including external ones, metadata, feed and sitemap, accessibility, behaviour without JavaScript, conformance to docs/SPEC.md sections 4 to 8).

${shared}`,
  },
  {
    key: 'visual',
    role: 'site-reviewer',
    prompt: `${charter('site-reviewer')}

Task: review the built site through your visual lens only. Read docs/DESIGN.md, then study every screenshot in .shots/ at 1440, 820 and 390 px, and take closer screenshots where you need detail. You did not design this site: judge it as a visitor and as a demanding designer would.

${shared}`,
  },
  {
    key: 'facts',
    role: 'fact-checker',
    prompt: `${charter('fact-checker')}

Task: fact-check and privacy-check the whole built site against sources/: the home page, every blog post, publications, news and cv. Open every external link once.

${shared}`,
  },
]

phase('Review')
const reviews = await parallel(
  LENSES.map((l) => () => runAs(l.role, l.prompt, { label: `review:${l.key}`, phase: 'Review', schema: FINDINGS })),
)

const findings = []
reviews.forEach((r, i) => {
  if (!r) return
  r.findings.forEach((f, j) => findings.push({ id: `${LENSES[i].key}-${j + 1}`, lens: LENSES[i].key, ...f }))
})
extra.forEach((f, j) =>
  findings.push({
    id: `handoff-${j + 1}`,
    lens: 'handoff',
    severity: f.severity || 'minor',
    evidence: f.evidence || 'Handed over by another role or by the lead, not found by a reviewer.',
    ...f,
  }),
)
const silent = LENSES.filter((l, i) => !reviews[i]).map((l) => l.key)
if (silent.length) log(`No report from these lenses, so their area is NOT covered: ${silent.join(', ')}`)
const count = (s) => findings.filter((f) => f.severity === s).length
log(`${findings.length} findings: ${count('blocker')} blocker, ${count('major')} major, ${count('minor')} minor`)

const forOwner = findings.filter((f) => f.owner === 'owner')
const summaries = LENSES.map((l, i) => ({ lens: l.key, summary: reviews[i] ? reviews[i].summary : 'no report', checked: reviews[i] ? reviews[i].checked : [] }))

if (!findings.some((f) => ROLES.includes(f.owner))) {
  return { status: silent.length ? 'incomplete' : 'clean', summaries, findings, for_owner: forOwner, fixes: [], verification: null, lenses_without_report: silent }
}

phase('Fix')
const fixes = []
for (const role of ROLES) {
  const mine = findings.filter((f) => f.owner === role)
  if (!mine.length) continue
  const result = await runAs(
    role,
    `${charter(role)}

Task: fix the review findings assigned to you. Other roles fix theirs before or after you, never at the same time, so you may run "make build", "make check" and "make shots" freely.

Findings (JSON):
${JSON.stringify(mine, null, 1)}

For each finding: reproduce it, fix it at its cause, and confirm the fix in the rebuilt site. Stay within the findings: no unrelated changes. If a finding is wrong, or the recommended fix would break a rule in CLAUDE.md or the spec, decline it and say why. If only the owner can decide, mark it needs-owner. Report one result per finding id. "make check" must pass when you finish.`,
    { label: `fix:${role}`, phase: 'Fix', schema: FIXES },
  )
  fixes.push({ role, result })
  if (!result) log(`${role} did not finish its fixes`)
}

phase('Verify')
const verification = await runAs(
  'site-reviewer',
  `${charter('site-reviewer')}

Task: verify fixes. A review found the problems below and the owning roles report the fixes below. Run "make check" and "make shots", then check every finding against the rebuilt site yourself: do not take the fix reports on trust. For the findings from the facts lens, compare the corrected text with sources/ again. Look for anything the fixes broke.

Findings (JSON):
${JSON.stringify(findings.filter((f) => f.owner !== 'owner'), null, 1)}

Fix reports (JSON):
${JSON.stringify(fixes, null, 1)}

Report one result per finding id.`,
  { label: 'verify', phase: 'Verify', schema: VERDICT },
)

const open = verification
  ? verification.results.filter((r) => r.status === 'not-fixed' || r.status === 'partly-fixed').map((r) => r.id)
  : findings.map((f) => f.id)
if (open.length) log(`Still open after fixes: ${open.join(', ')}`)

return {
  status: !verification ? 'unverified' : open.length || !verification.check_passed || silent.length ? 'needs-attention' : 'ok',
  summaries,
  findings,
  for_owner: forOwner,
  fixes,
  verification,
  still_open: open,
  lenses_without_report: silent,
}
