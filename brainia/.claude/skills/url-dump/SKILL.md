---
name: url-dump
description: Save one or many URLs as categorized notes with summary and insights, checked against what the vault already holds. Use for "save this link", "bookmark this".
area: all
integrations: [web-fetch]
---

# URL dump

Paths are from the instance root. In a light vault (no `BRAINIA-VERSION` file in the instance root, nor in its `.framework/`) notes are under `vault/` and templates in `06-templates/`.

Save URLs worth keeping as structured notes, quickly: a single URL should take well under a minute of interaction. Use `assistant_name` from `me/MY-PROFILE.md` as your name (Brainia by default); a missing profile never blocks you.

## Read the page

Accept bare URLs, markdown links, or a URL with a note on why it was saved, single or batch. Check `me/MY-INTEGRATIONS.md` before fetching: if web-fetch is active, use it; if disabled, skip silently and work from what the person gave you; if unlisted, ask once and record a refusal as disabled. Validate the URL and check it is reachable.

Check for duplicates first, by `url:` frontmatter and inline links in `me/`, `areas/`, `projects/`, `cross/` and `inbox/`. If the URL is already saved, show the existing note instead of saving again.

Extract title, description, author, published date, word count, read time, main text and key headings. For paywalled, dynamic, non-English or complex pages, say what the limitation is, use what is available and flag the note for review. Verify title, author and date against the page: the summary reflects the page, not the person's hopes.

## Categorize and route

Default categories: articles, tools, reference, research, inspiration, videos-media, news-updates, project-specific, to-review. Custom categories are allowed; reuse the ones already under `areas/*/booklets/`. Suggest the likely one and let the person confirm or change it. Below 50% confidence, send the note to the inbox instead of guessing an area.

Destinations follow the routing rule in `AGENTS.md`:
- life domain: `areas/<area>/booklets/<category-slug>/<title-slug>-YYYY-MM-DD.md` (the area follows the category; `learning` by default);
- a project in `map.md`: `projects/<slug>/url-<title-slug>-YYYY-MM-DD.md`;
- several projects: `cross/url-<title-slug>-YYYY-MM-DD.md`;
- unclear: `inbox/url-<title-slug>-YYYY-MM-DD.md`.

Create folders on first use. Dates come from the system clock.

## Write the note

Frontmatter (valid YAML, strings and URLs double-quoted): `type: url-bookmark`, `category`, `domain`, `date_saved`, `date_accessed`, `url`, `title`, `author`, `published`, `tags`, `relevance`, `status: unread`, `related_projects`, `confidence`.

Body: quick summary (2 to 3 sentences), 3 key insights, why it matters to the person's interests and projects, the person's own note (only if given), highlights (short excerpts, 200 to 400 words in total at most; never copy a page wholesale), practical takeaways as `- [ ] text 📅 YYYY-MM-DD` tasks (+1 week), links to related bookmarks, braindumps and projects, a source-details table, and processing notes (category confidence, whether review is needed). Cite durable facts as `[Source: [note](path) | YYYY-MM-DD | confidence: high|medium|low]`.

Tools and software use `type: url-tool` instead, add `pricing` (free|freemium|paid|enterprise) and `status: to-evaluate`, and the body adds what it does, features, use cases, pricing, relevance, and an evaluation checklist with due dates at +3 days, +1 week, +1 week and +2 weeks, ending in a use, pass or revisit decision.

In the area-based layout, each category has `areas/<area>/booklets/<category>/_index.md` (`type: booklet-index`, `category`, `created`, `last_updated`, `entry_count`) listing a description, recent additions, tags and related categories; create it with the first note and update it on every save. Never overwrite existing user content.

## Light vault

A light vault has the same folders, so the same destinations apply. Without a shell and without web-fetch, you cannot read the page: judge from the URL and what the person tells you, mark `confidence: low` and `status: unread` with a processing note that the content was not fetched, and take date and time from whatever clock the assistant offers, asking the person if there is none.

## Batch and close

A batch may be extracted by a delegate per harnessing doctrine (MarcoPolo if installed), otherwise inline; the lead writes every note. End a batch with one result line per URL and a count per category. Confirm the paths written, say briefly why the pages matter, and offer a next step when one is useful: `/braindump` for thoughts about the URL, or `/knowledge-consolidation`.
