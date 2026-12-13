export const meta = {
  name: 'build-site',
  description: 'Regenerate the whole site from sources/ with the full team: engine, content and posts, then design, then review and fixes',
  whenToUse: 'A full rebuild from the facts in sources/. For everyday changes use new-post, update-site, site-design or site-review instead.',
}

// Chains the three phase workflows. Each one also runs on its own.

const step = async (name, stepArgs) => {
  try {
    return await workflow(name, stepArgs)
  } catch (e) {
    // A session that was open before the workflow files existed does not know them by name.
    log(`Could not run "${name}" by name (${String(e && e.message).slice(0, 120)}); trying its script file.`)
    return workflow({ scriptPath: `.claude/workflows/${name}.js` }, stepArgs)
  }
}

log('Phase 1 of 3: foundation (engine, content, posts, integration)')
const foundation = await step('site-foundation', args)
if (!foundation || foundation.status !== 'ok') {
  return { status: 'stopped-after-foundation', foundation, message: 'The foundation phase did not end with a passing build, so design and review were not run.' }
}

log('Phase 2 of 3: design')
const design = await step('site-design', undefined)
if (!design || design.status !== 'ok') {
  return { status: 'stopped-after-design', foundation, design, message: 'The design phase did not finish, so the review was not run.' }
}

log('Phase 3 of 3: review, fixes and verification')
const review = await step('site-review', { fresh: true })

return { status: review ? review.status : 'review-did-not-finish', foundation, design, review }
