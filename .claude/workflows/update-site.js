export const meta = {
  name: 'update-site',
  description: 'Apply a content change (news, a publication, the bio, the CV) with the content editor, then fact-check it and fix what the check finds',
  whenToUse: 'The owner wants to add or change site content other than a blog post, for example "add news: paper accepted at X" or "update my bio to mention Y".',
  phases: [
    { title: 'Apply', detail: 'content-editor makes the change' },
    { title: 'Check', detail: 'fact-checker verifies the change against the request and the sources' },
    { title: 'Fix', detail: 'content-editor resolves the findings' },
  ],
}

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

const request = (typeof args === 'string' ? args : (args && args.request) || '').trim()
if (!request) {
  return { status: 'no-request', message: 'Say what to change as the argument, for example: /update-site add news: our paper X was accepted at Y (link)' }
}

const CHANGE = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['applied', 'needs-owner'] },
    summary: { type: 'string' },
    changes: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          file: { type: 'string' },
          what: { type: 'string', description: 'The entry or text added, changed or removed, quoted' },
          source: { type: 'string', description: 'The owner\'s request, a line in sources/, or a URL you opened' },
        },
        required: ['file', 'what', 'source'],
      },
    },
    questions: { type: 'array', items: { type: 'string' }, description: 'Questions only the owner can answer' },
    check: { type: 'string', description: 'Last line of "make check"' },
  },
  required: ['status', 'summary', 'changes', 'questions', 'check'],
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
          owner: { type: 'string', enum: ['content-editor', 'owner'] },
          where: { type: 'string' },
          problem: { type: 'string' },
          evidence: { type: 'string' },
          fix: { type: 'string' },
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
    results: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          status: { type: 'string', enum: ['fixed', 'declined', 'needs-owner'] },
          note: { type: 'string' },
        },
        required: ['id', 'status', 'note'],
      },
    },
    check: { type: 'string', description: 'Last line of "make check"' },
  },
  required: ['summary', 'results', 'check'],
}

phase('Apply')
const change = await runAs(
  'content-editor',
  `${charter('content-editor')}

Task: apply this content change from the owner.

Owner's request:
"""
${request}
"""

1. The owner's words above are a source for the facts they state. Record them first: append a dated entry to the "Owner updates" section at the end of sources/facts.md (create the section if it is missing), quoting the request.
2. Make the change in content/, to the schema in docs/SPEC.md section 5. Keep it as small as the request: do not rewrite neighbouring content.
3. Confirm bibliographic details and links against their public pages, as your charter describes.
4. If the request is ambiguous, or needs a fact the owner did not give, do what is clear, leave the rest, and return the questions. If nothing can be done without an answer, return status needs-owner.
5. Run "make check" and look at the changed page in the build.`,
  { label: 'apply', phase: 'Apply', schema: CHANGE },
)

if (!change) return { status: 'failed', message: 'The content editor did not finish. Check content/ for a partial change.' }
if (change.status === 'needs-owner') return { status: 'needs-owner', summary: change.summary, questions: change.questions }

phase('Check')
const review = await runAs(
  'fact-checker',
  `${charter('fact-checker')}

Task: check one content change before the owner publishes it. Run "make build" and check the changed entries, in content/ and on the built pages, against the owner's request, sources/ and the public pages. Check privacy. Also confirm that nothing outside the request was changed.

Owner's request:
"""
${request}
"""

Content editor's report (JSON):
${JSON.stringify(change, null, 1)}

Assign each finding to "content-editor", or to "owner" when only the owner can decide or supply the fact.`,
  { label: 'fact-check', phase: 'Check', schema: FINDINGS },
)

if (!review) {
  return { status: 'unverified', summary: change.summary, changes: change.changes, questions: change.questions, message: 'The fact-checker did not finish, so this change is NOT verified.' }
}

const findings = review.findings.map((f, j) => ({ id: `fact-${j + 1}`, ...f }))
const mine = findings.filter((f) => f.owner === 'content-editor')
let fixes = null
if (mine.length) {
  phase('Fix')
  fixes = await runAs(
    'content-editor',
    `${charter('content-editor')}

Task: fix the fact-check findings on the change you just made. Fix each at its cause, stay within the findings, and decline one only with a reason. "make check" must pass when you finish. Report one result per finding id.

Findings (JSON):
${JSON.stringify(mine, null, 1)}`,
    { label: 'fix', phase: 'Fix', schema: RESULTS },
  )
}

const unresolved = mine.length && (!fixes || fixes.results.some((r) => r.status !== 'fixed'))
return {
  status: unresolved ? 'needs-attention' : 'ok',
  summary: change.summary,
  changes: change.changes,
  questions_for_owner: [...change.questions, ...findings.filter((f) => f.owner === 'owner').map((f) => `${f.where}: ${f.problem}`)],
  findings,
  fixes,
  note: mine.length ? 'Fixes were applied after the fact-check and were not checked a second time.' : 'The fact-check found nothing to fix.',
}
