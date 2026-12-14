export const meta = {
  name: 'site-design',
  description: 'Develop an original visual direction, implement it on the local site and independently review the result',
  whenToUse: 'After site-foundation or for a redesign or focused visual change. Pass the owner’s direction as the argument.',
  phases: [
    { title: 'Direction', detail: 'art director studies the published work and captures the current site' },
    { title: 'Design', detail: 'designer implements and tests the chosen direction' },
    { title: 'Review', detail: 'a fresh reviewer assesses the site on desktop, tablet and phone' },
    { title: 'Fix', detail: 'designer addresses reproducible visual findings' },
    { title: 'Verify', detail: 'reviewer rechecks the fixes and looks for regressions' },
  ],
}

// Accept a direction string or { direction, notes } with hand-offs from other roles.
const direction = typeof args === 'string' ? args : (args && args.direction) || ''
const notes = args && typeof args === 'object' && args.notes ? [].concat(args.notes) : []
const request = `Owner's direction: ${direction || 'Create a coherent visual system if one is missing. Otherwise refine the existing design.'}
${notes.length ? 'Hand-offs from other roles: ' + JSON.stringify(notes) : ''}
Read docs/SPEC.md. The current direction supersedes old visual references in sources/brief.md. Start with this site's public content. Use outside references only when requested. Keep builds and screenshots local. No commits or publishing.`

// Run sequentially so only one role at a time can refresh dist/ or .shots/.
const runAs = async (role, stage, task, schema) => {
  phase(stage)
  const prompt = `You are the ${role}. Read .claude/agents/${role}.md now if the charter is not already in your instructions.
${request}

${task}`
  const opts = { label: stage.toLowerCase(), phase: stage, schema }
  try {
    return await agent(prompt, { ...opts, agentType: role })
  } catch (e) {
    if (!/agent type .* not found/i.test(String(e && e.message))) throw e
    log(`Role "${role}" is not registered in this session. Using a general agent with its charter.`)
    return agent(prompt, opts)
  }
}

const report = (properties) => ({ type: 'object', properties, required: Object.keys(properties) })
const line = { type: 'string' }
const lines = { type: 'array', items: line }

const brief = await runAs('site-art-director', 'Direction',
  `Set the direction without editing sources. Capture the local baseline in .shots/design-before as described in your charter. Ground the concept and the criteria in specific material from this site.`,
  report({
    baseline_captured: { type: 'boolean' },
    observations: lines,
    concept: line,
    decisions: lines,
    criteria: lines,
  }),
)
if (!brief || !brief.concept.trim() || !brief.criteria.length) return { status: 'direction-did-not-finish', brief }

const implement = (stage, task) => runAs('site-designer', stage,
  `${task}
Art direction (JSON): ${JSON.stringify(brief)}
After your last change, run make check, make test and make shots, then inspect the screenshots. Report any failed or missing checks.`,
  report({
    summary: line,
    decisions: lines,
    files: lines,
    contrast: { ...lines, description: 'Computed foreground and background contrast ratios' },
    verified: { ...lines, description: 'Command results, screenshots inspected and interactions tested' },
    checks_passed: { type: 'boolean', description: 'All three commands and the required visual checks succeeded' },
    rough_edges: lines,
    handoffs: lines,
  }),
)

const inspect = (stage, implementation, task) => runAs('site-reviewer', stage,
  `Use only the visual lens. ${task}
${implementation.checks_passed
    ? 'Use the fresh shared build and screenshots just created in dist/ and .shots/.'
    : 'Run make check and make shots yourself. Investigate failed checks reported here: ' + JSON.stringify(implementation.verified)}
${brief.baseline_captured ? 'Compare against .shots/design-before/.' : 'There is no reliable before capture.'}
Form an independent first impression, then check these criteria: ${JSON.stringify(brief.criteria)}
Review every page type at 1440, 820 and 390 px. Check figure controls and fallbacks where present. Report reproducible issues with evidence and a proposed fix. Do not edit the site.`,
  report({
    summary: line,
    checked: lines,
    review_complete: { type: 'boolean', description: 'Fresh screenshots and required interaction checks were reviewed' },
    findings: {
      type: 'array',
      items: report({
        severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
        owner: { type: 'string', enum: ['site-designer', 'site-engineer', 'content-editor', 'blog-writer', 'owner'] },
        where: line, problem: line, evidence: line, fix: line,
      }),
    },
  }),
)

const design = await implement('Design', 'Implement the direction on the real site. Update docs/DESIGN.md to match.')
if (!design) return { status: 'designer-did-not-finish', brief, design }

const review = await inspect('Review', design, 'Assess the result against the owner’s request.')
if (!review) return { status: 'unverified', brief, design, review }

// One fix cycle. Return work outside the designer's ownership with its evidence.
const assigned = review.findings.filter((finding) => finding.owner === 'site-designer')
let fixes = null
let verification = null
if (assigned.length) {
  fixes = await implement('Fix', `Reproduce and fix these findings only. Explain any remaining issues in rough_edges. Findings (JSON): ${JSON.stringify(assigned)}`)
  if (!fixes) return { status: 'fixes-did-not-finish', brief, design, review, fixes }
  verification = await inspect('Verify', fixes,
    `Recheck every previous finding, including those for other roles. Record each result in checked and include all open issues and regressions in findings. Previous findings (JSON): ${JSON.stringify(review.findings)}`)
  if (!verification) return { status: 'unverified', brief, design, review, fixes, verification }
}

const finalDesign = fixes || design
const finalReview = verification || review
const complete = finalDesign.checks_passed && finalDesign.verified.length && finalDesign.contrast.length
  && finalReview.review_complete && finalReview.checked.length && !finalReview.findings.length
return { status: complete ? 'ok' : 'needs-attention', brief, design, review, fixes, verification }
