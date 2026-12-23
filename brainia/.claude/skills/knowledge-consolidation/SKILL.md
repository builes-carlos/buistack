---
name: knowledge-consolidation
description: Turn scattered notes into evidence-linked frameworks, patterns and thinking timelines, with one report per run. Use for periodic consolidation or before a big decision.
area: all
integrations: []
---

# Knowledge consolidation

Paths are from the instance root. In a light vault (no `BRAINIA-VERSION` file in the instance root, nor in its `.framework/`) notes are under `vault/` and templates in `06-templates/`.

The consolidate step of capture, consolidate, recall. Use it for "consolidate knowledge", "build frameworks", "synthesize insights", "extract patterns", periodic maintenance, a project retrospective, or before a decision a framework could inform. Shared rules (routing, citations, entities) are in `AGENTS.md`.

## Scope

Ask which period to cover (last week, month, quarter, everything or a custom range). The unprocessed material is whatever has `status: captured` or no consolidation metadata. Read:
- braindumps wherever routing put them: `projects/*/braindump-*.md`, `areas/*/braindump-*.md`, `cross/braindump-*.md`, `inbox/braindump-*.md`;
- weekly check-ins in `me/daily/checkins/`, and meeting and other project notes in the flat project folders;
- existing frameworks in `cross/consolidated/` and patterns in `cross/patterns/`;
- mentorship threads in `me/mentorship/` when they exist; their decisions can be cited.

A wide per-domain scan may be delegated per harnessing doctrine (MarcoPolo if harnessing is installed), otherwise done inline. All writing stays with you.

## Work

1. Count what you gathered: documents, split by domain and type, and the date range.
2. Look for patterns: frequency, clustering in time, correlation across domains, contradictions (decide whether it is evolution or inconsistency), and wider habits such as how the person decides, learns, spends energy and relates to others.
3. Build or update frameworks. Derive each principle from the notes, test it against the evidence, state confidence, and state its limits: when it applies, when it does not, assumptions, pitfalls. Add applications.
4. Write the outputs below, mark the sources, archive what was superseded, and report.

Do not force a framework out of thin evidence; label maturity honestly. Every claim links to its source notes and states its confidence. Keep unresolved contradictions visible. Update a living framework rather than rewriting it.

## Outputs

All frontmatter is valid YAML with quoted strings; dates come from `date`.

- Framework: `cross/consolidated/<name>-framework.md`. Frontmatter `type: consolidated-knowledge`, `domain`, `framework`, `created`, `last_updated`, `consolidation_id`, `source_documents` (a count), `status` (`emerging`, `working` or `stable`; new ones start `emerging`), `tags`. Body: overview and status; principles, each with a statement, linked evidence, how it evolved and its confidence; applications; boundaries; history; related frameworks; open questions.
- Pattern: `cross/patterns/pattern-<name>.md`. Frontmatter `type: pattern-analysis`, `pattern`, `created`, `domains`, `frequency`, `tags`. Body: dated, linked occurrences, triggers, consequences, cross-domain implications, actions.
- Timeline: `me/timeline/<topic>-evolution-YYYY-MM.md`. Frontmatter `type: timeline-entry`, `topic`, `date_range`, `created`, `tags`. Body: starting and ending state, catalysts with sources, evidence by phase, impact, lessons.
- Report: `cross/consolidated/consolidation-YYYY-MM-DD.md`. Frontmatter `type: knowledge-consolidation`, `domain: integrated`, `date`, `consolidation_period`, `created`, `sources_analyzed`, `frameworks_updated`, `frameworks_created`, `patterns_identified`, `tags`. Body: counts, themes, what changed per framework, new frameworks, patterns, evolution, contradictions, maintenance actions, and a short quality check (completeness, coherence, traceability, actionability).

In a light vault, create `me/timeline/` the first time a timeline is written (LIGHT.md says so); there are no mentorship threads to read.

When a run concerns a single project or a single domain, route by the rule in `AGENTS.md` instead of defaulting to `cross/`.

## Effects on sources

Processed braindumps get `status: consolidated`, `consolidated_in` (the report path) and `consolidated_date`. A superseded framework moves to `inbox/archive/<name>-archived-YYYY-MM-DD.md` with a note on why and what replaces it. Repair broken links, keep tags consistent, and remove redundancy without losing context. Original notes are never deleted; only their frontmatter changes.

## Close

Give the report path, say briefly what changed, and suggest a next step when one is useful, such as which framework deserves the next look.
