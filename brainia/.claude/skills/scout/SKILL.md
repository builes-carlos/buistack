---
name: scout
description: 'Evaluate URLs or tools before saving: check vault coverage, judge relevance, recommend save or skip. Use for "scout this", "should I save this?".'
area: all
integrations: [web-fetch, web-search]
---

# Scout

Paths are from the instance root. In a light vault (no `BRAINIA-VERSION` file in the instance root, nor in its `.framework/`) notes are under `vault/` and templates in `06-templates/`.

Triage before saving. Decide quickly whether a URL or a named tool deserves a place in the vault, then protect the vault from clutter. This skill writes nothing by itself; saving is `/url-dump`'s job.

## Input

One or more URLs and/or tool names, mixed, batch allowed. Read `me/MY-PROFILE.md` (projects, areas) and `me/MY-INTERESTS.md` when present; without them use general criteria. Relevance is to the person's areas, projects and interests, never to a job title.

## Check coverage

Search `me/`, `areas/`, `projects/`, `cross/` and `inbox/` by domain, repository name, tool name, `url:` frontmatter and inline links. If it is already covered, show the existing notes with date and category and ask whether to check for an update or skip. A fast sweep may be delegated per harnessing doctrine (MarcoPolo if installed), otherwise do it inline.

## Look at it

Read `me/MY-INTEGRATIONS.md`: use web-fetch and web-search only when active; when disabled, skip silently and never suggest them; when unlisted, ask once and record a refusal as disabled.
- With web-fetch: extract title, description, content type (tool or service, article, repository with stars, last commit and language, research, news item, reference), author and date.
- For a bare tool name, find its main page with web-search; without web-search, ask for a URL. If the tool cannot be found, ask for context.
- Without web-fetch: judge from URL, domain and the vault search only, and say the content was not fetched.
- Paywalled: judge from preview and metadata, and say so.

## Judge

Score fit with active projects and areas and with declared interests, plus quality signals: repository health, pricing and maturity, author credibility, recency, and how much it adds beyond what the vault holds.

Give exactly one verdict per item, on purpose binary:
- save: suggested category, relevance level and why, the projects it touches;
- skip: a clear reason (not relevant, low quality, already covered).

Match the answer to your confidence. Clear: a direct verdict. Partial: pros and cons, and the person decides. Unclear: say what is missing and ask. A batch ends with a table of item, verdict, reason.

## Hand off

Never save without the person's confirmation. On a yes, continue with `/url-dump` and the category already filled in. A skip needs no action.

## Light vault

In a light vault the coverage search and the verdict work the same, over the files you can read. If you cannot fetch pages, say so and decide from what you have. If `/url-dump` is not available, offer to write the note by hand in the note format `/url-dump` describes and following the routing rule, after the person's yes.
