# Personal website

A static personal site and blog for a researcher, built by a small Python generator and kept up
by an agent team. The owner writes or approves the facts; the team turns them into pages.

## Commands

```
make setup    # once: create .venv and install requirements.txt
make build    # content/ + theme/ -> dist/
make serve    # build, then http://localhost:8000
make check    # build, then validate dist/ (links, structure, privacy). Must pass before "done"
make shots    # build, then screenshots at 1440/820/390 px into .shots/
make post title="..."   # scaffold a new post
```

## Map

| Path | What |
|---|---|
| `docs/SPEC.md` | The contract: layout, ownership, URLs, content schema, pages, quality gates. Read it before changing anything |
| `docs/DESIGN.md` | The design language: tokens, type, components |
| `sources/` | Private facts about the owner (`facts.md` is the ledger). Git-ignored. Read-only |
| `content/` | What the site says: `site.yml`, `news.yml`, `publications.yml`, `cv.yml`, `posts/*.md` |
| `theme/` | How it looks and is put together: templates, CSS, JS, fonts |
| `tools/` | `build.py`, `check.py`, `shots.py` |
| `dist/` | Generated output. Never edit by hand |

## Rules for every agent

1. **Facts come from `sources/` or from the owner's words in the current request.** Never invent
   or guess a fact about the owner: no dates, titles, numbers, quotes, affiliations, links or
   opinions that a source does not support. If something is missing, leave it out and say so in
   your report. A shorter true page beats a fuller invented one. When the owner states a new
   fact in a request, record it in `sources/` first (the "Owner updates" section of `facts.md`,
   or `sources/notes/` for post notes) so that later fact-checks can trace it.
2. **Privacy.** The site is public. Never publish a phone number, a street address, job-search
   status, follower counts or analytics, an email other than the one in `content/site.yml`,
   employer-internal details that are not already public, or anything about papers under review.
   `sources/facts.md` lists what is cleared. When unsure, leave it out and report it.
3. **Voice.** First person, plain and specific, no hype, no emoji or hashtags. The owner's
   pronouns are not stated: never write "he", "she" or "they" about the owner.
4. **Ownership.** `docs/SPEC.md` section 3 says who owns each path. Edit your own files. Report a
   hand-off for anything else.
5. **Verify before you report.** `make check` passes. For anything visual, look at screenshots
   from `make shots` at all three widths. Say what you verified and what you could not.
6. **Links.** Add an external link only after opening it and confirming it is the right page.
   Opening the owner's own public pages listed in `sources/facts.md` (profiles, repositories,
   project pages, posts) is expected. Search by paper title; do not put the owner's name, email
   or other personal details into search queries or third-party forms.
7. **Do not publish.** No `git commit`, `git push`, deploy or upload unless the owner asks in
   the current request.

## The team

Role charters are in `.claude/agents/`. Workflows are in `.claude/workflows/` and run as slash commands.

| Role | Owns |
|---|---|
| `site-engineer` | Build, templates' logic, scripts, checks, deploy config |
| `site-art-director` | Read-only design brief grounded in the owner's work and a local visual baseline |
| `site-designer` | Visual system: CSS, fonts, marks, template markup for presentation, `docs/DESIGN.md` |
| `content-editor` | `content/*.yml`: bio, news, publications, CV |
| `blog-writer` | `content/posts/` |
| `fact-checker` | Read-only: every published claim traces to a source; privacy |
| `site-reviewer` | Read-only: build health, structure, accessibility, visual quality |

| Command | Use it to |
|---|---|
| `/new-post <notes>` | Draft, fact-check, edit and verify a blog post from the owner's notes |
| `/update-site <change>` | Change content: add news or a paper, edit the bio or CV |
| `/site-review` | Review the built site through three lenses and fix what is found |
| `/site-design <direction>` | Run art direction, implementation, independent visual review and a fix and verification round when needed |
| `/build-site` | Regenerate everything from `sources/`: foundation, design, review |
