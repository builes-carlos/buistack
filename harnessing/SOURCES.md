# Sources

Where the ideas in this stack came from, what survived, and what was dropped.

Two things get confused often enough to be worth separating here.

**A dependency** is third-party code that has to be installed for something to work.
It costs: it can vanish, it can drift under an upstream update, it can break a phase
halfway through. Dependencies are declared by the module that has them, so devaing
lists its own in `devaing/STRATEGY.md`.

**Provenance** is where an idea came from. It costs nothing and needs no maintenance.
It is written down for two reasons: a rule without its origin gets relitigated, and a
public framework owes attribution.

This file is provenance. Nothing listed here has to be installed for this stack to
work.

## Matt Pocock's skills

**Kept:** atomic issues, isolated worktrees, an ADR written after implementing rather
than before, vertical slices. devaing also uses five of these skills, under
harnessing's third-party rule (`README.md`, "Third-party skills"), and
`devaing/STRATEGY.md` lists where.

**Dropped:** `to-prd` and `to-issues`, because `devaing-phase-def` already generates
issues from a defined phase. `tdd`, because it duplicates the three test layers, each
with a different owner.

## Interpretable Context Methodology (RinDig/icm-architect, MIT)

Inspiration, not source: no code or text from it is used, and nothing is installed.

**Kept as ideas:** a walk test, where an agent with no memory of a project has to find
its way from the entry file (`harnessing-audit`); a verifier's verdict left on disk
(`agents/testarossa.md`); and, for work that runs as steps, a contract per step, with
what is new in a run read apart from what every run reads, and reference material kept
apart from output (`structure/templates/project-nocode/STEPS.md`).

**Dropped:** using it directly, and its file names and layout, which mean other things
than this stack's layer contract.

## gstack (Garry Tan, MIT)

**Kept:** the feed-forward pipeline where each step writes what the next one consumes.
Chaining roles instead of convening them. Prototyping before committing to a UI. And
the checkpoint, reworked into mid-flight recovery, because a session dies in the
middle of a slice and the work should not have to start over.

Also `office-hours`, where the idea that mattered, as described in the earlier
in-repo skill and not checked against gstack (no gstack text is held here), was a short
set of forcing questions routed by stage. Inspiration, not source: the skill in
`harnessing/skills/office-hours/` was rewritten from a written description of its
behavior by someone who did not open the earlier text, and nothing of gstack is
installed or required. Kept as ideas: evidence of demand over expressed interest, the
existing workaround as the real competitor, narrow before wide, observing use rather
than asking about it, and a closing assignment in the real world. What came out of it
is this stack's own: a verdict written to disk where the layout says, no building at
any stage, no questions or notes about third parties' sensitive data, and a diagnostic
mode for a business that already has paying customers.

**Dropped:** `/autoplan`, `/plan-ceo-review`, `/plan-design-review`, `/plan-eng-review`.
All four are review by a panel of role personas, which this doctrine rejects by name:
a panel produces agreement, not scrutiny, and pays for one context per reviewer. Also
dropped: taste learning, multi-model validation, and safety gates. From the
`office-hours` skill, as the earlier in-repo file was described to the rewriter (not
checked against gstack), dropped: the founder-accelerator persona and tone, and the
extra infrastructure around it.

## GSD

**Kept:** the context rot model. Quality peaks in the first 30% of a context window,
rushes past 50%, and hallucinates past 70%. That model is baked into the context figures
in `doctrine/` and into the rule that a closed slice gets a fresh session. Zero code,
zero installation.

**Dropped:** autonomous next-step detection, and keeping REQUIREMENTS, STATE and
ROADMAP as separate files. One living document per project holds all three, because
three files drift against each other and nobody notices which one is stale.

## Compound Engineering

**Kept:** three review agents, invoked by devaing when present. Nothing from its
design side.

**Dropped:** `ce-work` and `ce-frontend-design`, no longer in use. A `docs/solutions/`
directory as a knowledge store, which contradicts both one document per feature area and the
admission filter: a store that accepts everything is a store nobody reads. Panels of N
reviewers, and scored rubrics.

## Superpowers

**Kept: nothing.** It is listed here because it was adopted once and then reverted,
and a reversion without its reason gets proposed again.

It was adopted in a methodology document to solve one thing: starting from a
description instead of a ticket. That requirement is real and it still stands. It is
now met by the Direct lane of `devaing-work`, which starts from a description, needs
no issue and no active phase, and is a first-class lane rather than a fallback. So the
reason to adopt it is gone, and what remains is the cost.

Two of its distinctive choices are deliberate differences here, not gaps:

**Its mandatory double gate** (spec compliance plus code quality, both must pass) is a
panel. This stack uses the lean version: the builder runs its own gates before
handing off, the tester checks against the requirement rather than the
implementation, and the lead reads the diff.

**Its decomposition into two-to-five-minute tasks with a fresh subagent per task** is
the most expensive topology available. Every task pays to read the world again: the
instruction chain, the context document, the feature docs, and only then the code. That
is tens of thousands of tokens before any work happens. Here the unit is the slice,
and an agent lives a whole slice.

[Why: on one session, four files were touched by six different agents, each reading
them from scratch. The waste was invisible per dispatch and only showed up when the
bill was added together.]

## Unhobbling agent harnesses (Lance Martin, 2026-12-08)

https://claude.dev/blog/unhobbling-agent-harnesses/. Its thesis: structure added to cover
a model's weaknesses becomes an anti-pattern when the model improves. Its figures come
from a support-desk benchmark (the post itself calls it a toy), so none of them is a measurement of this stack, and it
asks each reader to run their own evals. The `[Why]` on delegation in `doctrine/universal.md`
cites it and says so.

**Kept:** delegation by judgment, not mandate (the post: tell Claude when delegation is
worthwhile, avoid mandatory delegation; applying it to building is our inference, because
the post measured a specialist for fact-finding lookups). A dispatch that carries the goal,
the reason and what done means, not the route (the post: goal, reasons and completion
criteria, no prescribed steps unless order or completeness matters). Checks on finished
work against criteria, and in `devaing-work` against the diff and not the sub-agent's
report. A cap on retries: two fix rounds per issue in total, across every fix loop, then the person decides (the post:
send specific failures back and limit retries). Hard limits as backstops and not as
criteria, which is how Faber's roughly 150 turns are framed (the post: keep hard limits as
backstops).

**Kept:** effort as a lever (the post: try higher effort before adding instructions), tied to
the change and not to the role. No agent definition sets `effort`; the lead names `low` on a
call only for a small, fully specified change that touches no data, permissions or payments,
and never for a review (`doctrine/universal.md`). Decided as D15 in `re-engineering.md`.

**Dropped:** removing the fixed crew roles (the post advises against fixed sub-agent roles
that mirror an org chart, and reports that a single agent using skills often beat a
pre-defined team across several enterprise deployments). The roles stay. The post's own
numbers come from a support-desk benchmark, and this repo measured the named crew at 4% of
a week's usage against 32% for the anonymous catch-all, with the role carrying its model
tier so that a dispatch cannot inherit the top of the range by omission. Also not taken
from it: the 30/50/70% context thresholds, which come from GSD above.

## COG (huytieu, MIT)

https://github.com/huytieu/COG-second-brain. Inspiration, not source. brainia began as
a fork of it, and the history up to its 3.5.0 release stays in `brainia/CHANGELOG.md`.
Nothing from COG is installed or required. The copyright notice stays in
`brainia/LICENSE` (D33), although the COG-era text has been rewritten or retired
(D33 keeps the notice anyway), with the credit in `brainia/README.md` and the changelog
history.

**Kept as ideas:** a personal knowledge base that is a plain markdown folder, driven by
skills that capture and process everyday material (notes, links, meetings, a weekly
review, consolidation). The same instructions usable from several assistants through one
`AGENTS.md`. A safe update path that replaces framework files and leaves personal
content alone. Reading the knowledge base before answering, and citing sources in
durable notes. The skills and most of the docs were rewritten from scratch;
the files that still carried COG text after that (the role packs, the contributing
guide, the profile template and some hook and ignore-file comments) were
rewritten or retired in brainia 6.1.0 (D35). Literal overlap with the earlier text was checked by
a session script (D32), not by a gate step.

**Dropped:** the job-title axis, replaced by life areas found from the filesystem. The
six role packs are retired (D35). The product-management toolchain (PRDs, user stories, release notes,
Confluence publishing), which duplicates devaing and was tied to outside services.
`daily-brief`, `comprehensive-analysis` and `auto-research`. The six worker agents,
since brainia works inline and uses `MarcoPolo` for wide sweeps. The Gemini, Kiro and
Cursor adaptations (`re-engineering.md`, D22). Obsidian as the engine (it is now an optional viewer). COG's brand
strings, upstream links and `[CUSTOMIZE]` markers.

## gbrain (garrytan)

https://github.com/garrytan/gbrain. Inspiration, not source. This repo holds no copy of
it and records no license for it. All it says of it is what `brainia/CHANGELOG.md`
says: COG 3.5.0 credits "knowledge patterns" to gbrain. Nothing here has been checked
against gbrain itself, no code or text from it is used, and nothing is installed or
required.

**Kept as ideas:** only what that credit supports, knowledge patterns for a personal
knowledge base. The specific features COG 3.5.0 added (a two-layer people record,
sources with confidence levels, reading the knowledge base first) are listed there as
COG's own additions, so they are credited to COG above and not to gbrain.

**Dropped:** treating gbrain as an engine.

## devaing/scripts (D28)

The skill-validation scripts in `devaing/scripts/` resembled another tool's skill-authoring
scripts, had no provenance notice, and most had no caller. Resolved by usage:

**Retired (deleted, nothing called them; only docs and each other):** `aggregate_benchmark.py`,
`generate_report.py`, `improve_description.py`, `run_eval.py`, `run_loop.py`, `utils.py` (a
trigger-description eval and optimize loop that ran `claude -p`), and `package_skill.py`
(a `.skill` zip packager; devaing ships as a plugin folder). Their documentation was removed
from `devaing/README.md`, `AGENTS.md` and `CLAUDE.md`.

**Rewritten from scratch:** `quick_validate.py`, twice. First from a written list of the
frontmatter rules devaing needs. After review it was rewritten again around its own small
frontmatter reader (no YAML library, nothing of the old file kept): it handles plain, quoted and
block scalars, block and flow lists, nested mappings and anchors, and rejects ambiguous plain
values (`: ` or ` #` inside them), unclosed quotes, tab indentation, indented or padded fences and
non-text `name` or `description`. Same CLI and `validate_skill` return shape; the messages are
new. `scripts/test_quick_validate.py` holds the accepted and rejected cases, and the gate runs it
with and without PyYAML.

**Own code:** `check_integrity.py` and `gate/`. `check_integrity.py` was changed afterwards to read
each skill's `body.md` as well as `SKILL.md`, and to skip the `claude plugin list` probe in CI.
