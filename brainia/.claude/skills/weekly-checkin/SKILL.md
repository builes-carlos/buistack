---
name: weekly-checkin
description: Guided weekly review across every area and project. Gathers the past seven days of notes, interviews the person, finds patterns and writes next week's plan.
area: all
integrations: []
---

# Weekly check-in

Paths are from the instance root. In a light vault (no `BRAINIA-VERSION` file in the instance root, nor in its `.framework/`) notes are under `vault/` and templates in `06-templates/`.

A conversation about the week, backed by what the vault already holds. Use it for "weekly checkin", "weekly review", "reflect on my week" or any end-of-week reflection. It follows the shared rules in `AGENTS.md` (routing, citations, entities, integrations).

## Gather first

Read everything new in the last 7 days from all four places: every project folder listed in `map.md` (`projects/<slug>/`), `areas/*/`, `cross/` and `inbox/`. Reading only one of them and reporting "nothing new" is a defect. Also read earlier check-ins in `me/daily/checkins/`, `me/MY-PROFILE.md` (name, `active_areas`, active projects) and, if present, the open threads in `me/mentorship/`. Count the braindumps and the other notes you reviewed. A very wide week may be delegated per harnessing doctrine (MarcoPolo if harnessing is installed), otherwise read it inline.

Without a profile, offer `/onboarding` once and carry on with the folders you find. In a light vault there is no profile: take the areas from `areas/*/` and the projects from `map.md`, and do not offer `/onboarding`.

## Interview

Talk one theme at a time and follow up on what the person says. Cover: the week's rating from 1 to 5 and why, wins, challenges, one block for each life domain in use (take them from `active_areas` and the active projects, not from job categories), recurring themes, energy highs and lows and what drove them, surprises, links between domains, priorities and experiments for next week, and how they will know it went well. Always ask about energy and mood.

Be warm and honest: name specific wins, do not pad a hard week, do not judge a rating, do not push positivity. Reflect back what you heard and point out patterns they may not see: how often something recurs, what clusters in time, what moves together across domains, where action contradicts stated thinking. Keep their own words; do not over-structure free-form answers.

## Write the check-in

Path: `me/daily/checkins/weekly-checkin-YYYY-MM-DD.md`; in a light vault, create `me/daily/checkins/` the first time you run (LIGHT.md says so). Take the date and time from `date`. `week_of` is the Monday of the week reviewed.

Frontmatter (valid YAML, strings quoted): `type: weekly-checkin`, `domain: integrated`, `date`, `week_of`, `created`, `tags`, `domains_analyzed`, `rating`, `braindumps_reviewed`, `notes_reviewed`.

Body, in this order:
- Summary: the rating with the person's own reasoning, a three-word summary, highlights, challenges.
- One review per domain: progress, status (on track, needs attention, blocked or pivoting), blockers, next steps, rating.
- Patterns: themes, energy, cross-domain links, how their thinking moved.
- Next week: top three priorities with the reason for each, carry-over items, experiments (try, keep, stop), success criteria.
- The week in numbers: notes reviewed and the sentiment trend against earlier check-ins.
- Strategic observations, deeper questions and, if the person offers it, gratitude.

Facts taken from other notes carry the citation form from `AGENTS.md`. Each next step is a task line with a due date computed from today (next Monday, next Friday, +1 week), and it is also appended to the relevant `todo.md` (the project's, or `areas/<area>/todo.md`).

## Close

Give the path, say briefly how the week went, and suggest a next step when one is useful. Offer a `/braindump` for loose thoughts that came up afterwards, and note that patterns across several weeks are material for `/knowledge-consolidation`.
