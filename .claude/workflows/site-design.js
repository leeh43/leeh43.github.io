export const meta = {
  name: 'site-design',
  description: 'Design pass on the built site: the designer creates or revises the visual system and checks it with screenshots at three widths',
  whenToUse: 'After site-foundation, or whenever the look needs work. Give a direction as the argument, for example "warmer accent, tighter hero".',
  phases: [
    { title: 'Design', detail: 'designer styles the real build and records the system in docs/DESIGN.md' },
  ],
}

// One designer, one context: markup and CSS are decided together against the real content, with
// screenshots as the feedback loop. Independent visual critique happens in site-review.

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

// args: a direction (string), or { direction, notes }. "notes" carries hand-offs from other roles.
const direction = typeof args === 'string' ? args : (args && args.direction) || ''
const notes = args && typeof args === 'object' && args.notes ? [].concat(args.notes) : []
const handoffs = notes.length ? `\n\nHand-offs to you from other roles:\n${notes.map((n) => `- ${n}`).join('\n')}` : ''

phase('Design')
const design = await runAs(
  'site-designer',
  `You are the site-designer for this project. Your charter is .claude/agents/site-designer.md. Read it now if it is not already part of your instructions, then read docs/SPEC.md.

Task: ${direction
    ? `revise the visual design of the site in this direction from the owner: ${direction}`
    : 'design the site.'}

If docs/DESIGN.md does not exist, this is the first design. The site builds and has only a baseline stylesheet. Create its visual system and style every page type in docs/SPEC.md section 6: home, blog index, post, publications, news, cv and 404. If docs/DESIGN.md exists, this is a revision: keep the system it describes except where the direction asks for a change, and update the document to match.

Reference: sources/brief.md names the site the owner likes and what to take from it. Screenshot its home page, its blog index and one of its posts first (python tools/shots.py --url URL --out .shots/ref) and study structure, rhythm and restraint. Do not copy it.

What this site needs:
- Hero: a portrait column and a bio column on wide screens. There may be no photo: design the monogram tile so that it looks intended, and so that a square photo dropped in later sits well in the same slot. Profile links as a compact row of icon buttons with accessible names. Affiliations and interests are quiet secondary information.
- Blog section on the home page: featured cards above a dated list. A post without a cover image gets a typographic cover built from its title, so the cards look finished without any artwork.
- Post pages: comfortable long-form reading, a contents rail on wide screens, and good-looking code blocks, tables, footnotes, figures and the citation block.
- Publications: more than eighty entries must stay scannable. The owner's name is emphasised in author lists. Selected items on the home page get a little more room.
- Header with the monogram as brand mark, navigation with a visible active state, one pill for the item marked cta, and a real mobile navigation.
- Favicon: an SVG monogram in theme/static/img/, wired into the base template.

Fonts: choose one sans family and one mono family with open licences. Download the woff2 files (variable if available, latin subset) and the licence texts into theme/static/fonts/ and self-host them. The owner has approved these downloads and no others.

Done means: "make check" and "make test" pass; you have inspected fresh screenshots of every page type at 1440, 820 and 390 px after your last change; text contrast ratios are computed and at least 4.5:1; docs/DESIGN.md describes the system as built.${handoffs}`,
  {
    label: direction ? 'redesign' : 'design',
    phase: 'Design',
    schema: {
      type: 'object',
      properties: {
        summary: { type: 'string', description: 'What you designed or changed, in three or four sentences' },
        decisions: { type: 'array', items: { type: 'string' }, description: 'Typeface, accent, scale and layout decisions, one sentence each with the reason' },
        files: { type: 'array', items: { type: 'string' } },
        contrast: { type: 'array', items: { type: 'string' }, description: 'Computed contrast ratios, as "foreground on background: ratio"' },
        verified: { type: 'array', items: { type: 'string' }, description: 'Checks run and screenshots inspected' },
        rough_edges: { type: 'array', items: { type: 'string' }, description: 'Anything left unfinished or worth a second look' },
        handoffs: { type: 'array', items: { type: 'string' } },
      },
      required: ['summary', 'decisions', 'files', 'contrast', 'verified', 'rough_edges', 'handoffs'],
    },
  },
)

return { status: design ? 'ok' : 'designer-did-not-finish', design }
