# Commands

Read this to pick a command or to find where its output lands. Each command is a skill: the
full procedure is in its `SKILL.md`, which a Claude Code session loads on its own and any other
agent reads from the path below. Output lands by the one routing rule in `AGENTS.md`
unless the line says otherwise. Paths are from the instance root.

## Core commands

| Command | Use it when | Output | Procedure |
|---|---|---|---|
| `/onboarding` | New user, the profile needs redoing, projects need reviewing, or notes that already exist need sorting. Say "get started", "setup my profile", "review my projects", "sort my notes". Run first. | `me/MY-PROFILE.md`, `MY-INTERESTS.md`, `MY-INTEGRATIONS.md`, optional project folders and a `map.md` row; also the project interview (one question at a time, lands as hub, `process-`, `context-`, `analysis-` notes, source pointers and `todo.md`); a review shows one table of projects and, once approved, leaves in each one a starter that interviews the person the first time it is opened; a sort proposes a table first and copies only what was approved | `.claude/skills/onboarding/SKILL.md` |
| `/braindump` | Raw thoughts to capture: "brain dump", "write down ideas". | routing rule | `.claude/skills/braindump/SKILL.md` |
| `/weekly-checkin` | "weekly review", "reflect on my week". | `me/daily/checkins/weekly-checkin-YYYY-MM-DD.md` | `.claude/skills/weekly-checkin/SKILL.md` |
| `/knowledge-consolidation` | "consolidate knowledge", "build frameworks", "extract patterns". | `cross/consolidated/`, `cross/patterns/`, `me/timeline/` | `.claude/skills/knowledge-consolidation/SKILL.md` |
| `/url-dump` | "save this link", "bookmark this", a pasted URL. | routing rule; life-domain default `areas/learning/booklets/` | `.claude/skills/url-dump/SKILL.md` |
| `/scout` | "is this relevant?", "should I save this?" for a URL or a tool. Evaluates; `/url-dump` saves. | a recommendation, no file | `.claude/skills/scout/SKILL.md` |
| `/meeting-transcript` | "process this meeting", "summarize this transcript". | `meeting-YYYY-MM-DD-<slug>.md`, routing rule | `.claude/skills/meeting-transcript/SKILL.md` |
| `/area-sync` | Which projects have the artifacts an area declares, or what durable findings came out of them. Read-only on the sibling folder. | none for the report; promotions to `cross/stacks/` and `cross/consolidated/` | `.claude/skills/area-sync/SKILL.md` |
| `/update-brainia` | "check for updates". Never touches personal content. `.framework/brainia-update.sh` is the shell alternative (`--check`, `--dry-run`, `--force`). | none | `.claude/skills/update-brainia/SKILL.md` |

Updating is not installing. `python .framework/install.py` puts brainia on a machine and never overwrites an
instance; `.framework/brainia-update.sh` syncs an existing instance and runs only inside a git repository,
so a new instance gets `git init` once, by hand.

## Work area

The work area has no commands of its own: it is a life domain, served by the core commands above.

## Quick start

1. New user: `/onboarding`.
2. Daily: `/braindump` to capture, `/url-dump` for links, `/scout` before saving a tool.
3. Weekly: `/weekly-checkin`, then `/knowledge-consolidation` now and then.
4. A meeting: `/meeting-transcript`.
5. Is a project's `CONTEXT.md` missing or old? `/area-sync` reports it; the project's state itself is read live from the repo.

Writing code is not Brainia's: the software area hands off to devaing, starting with
`/devaing-director`. Anything else an area needs is declared in its pack (`.framework/areas/_template.md`).

## From idea to memory

How work that is not code moves through Brainia. Capture and consolidation run continuously,
alongside the other steps.

1. Evaluate the idea and understand the domain: the project interview in `/onboarding`, in which the
   assistant asks one question at a time until the person says enough, and lands the answers in the vault.
2. Capture: `/braindump`, `/meeting-transcript`, `/url-dump`.
3. Consolidate what was learned: `/knowledge-consolidation`, `/weekly-checkin`.
4. Execute: whatever the area's pack declares in `methodology` (`.framework/areas/<id>.md`): an external
   tool for an area that has one, nothing for a business without software.

A step whose skill is not installed is skipped, which is information, not an error. When
harnessing is installed, its README holds the full map of stages and owners.
