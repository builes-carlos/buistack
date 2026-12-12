# Commands

Read this to pick a command or to find where its output lands. Each command is a skill: the
full procedure is in its `SKILL.md`, which a Claude Code session loads on its own and any other
agent reads from the path below. Output lands by the one routing rule in `AGENTS.md`
unless the line says otherwise.

## Core commands

| Command | Use it when | Output | Procedure |
|---|---|---|---|
| `/onboarding` | New user, or the profile needs redoing. Say "get started", "setup my profile". Run first. | `vault/me/MY-PROFILE.md`, `MY-INTERESTS.md`, `MY-INTEGRATIONS.md`, optional project folders and a `vault/map.md` row; also the project interview (one question at a time, lands as hub, `process-`, `context-`, `analysis-` notes, source pointers and `todo.md`) | `.claude/skills/onboarding/SKILL.md` |
| `/braindump` | Raw thoughts to capture: "brain dump", "write down ideas". | routing rule | `.claude/skills/braindump/SKILL.md` |
| `/weekly-checkin` | "weekly review", "reflect on my week". | `vault/me/daily/checkins/weekly-checkin-YYYY-MM-DD.md` | `.claude/skills/weekly-checkin/SKILL.md` |
| `/knowledge-consolidation` | "consolidate knowledge", "build frameworks", "extract patterns". | `vault/cross/consolidated/`, `vault/cross/patterns/`, `vault/me/timeline/` | `.claude/skills/knowledge-consolidation/SKILL.md` |
| `/url-dump` | "save this link", "bookmark this", a pasted URL. | routing rule; life-domain default `vault/fronts/learning/booklets/` | `.claude/skills/url-dump/SKILL.md` |
| `/scout` | "is this relevant?", "should I save this?" for a URL or a tool. Evaluates; `/url-dump` saves. | a recommendation, no file | `.claude/skills/scout/SKILL.md` |
| `/meeting-transcript` | "process this meeting", "summarize this transcript". | `meeting-YYYY-MM-DD-<slug>.md`, routing rule | `.claude/skills/meeting-transcript/SKILL.md` |
| `/front-sync` | Which projects have the artifacts a front declares, or what durable findings came out of them. Read-only on the sibling folder. | none for the report; promotions to `vault/cross/stacks/` and `vault/cross/consolidated/` | `.claude/skills/front-sync/SKILL.md` |
| `/update-brainia` | "check for updates". Never touches personal content. `brainia-update.sh` is the shell alternative (`--check`, `--dry-run`, `--force`). | none | `.claude/skills/update-brainia/SKILL.md` |

Updating is not installing. `python install.py` puts brainia on a machine and never overwrites an
instance; `brainia-update.sh` syncs an existing instance and runs only inside a git repository,
so a new instance gets `git init` once, by hand.

## Work front

The work front has no commands of its own: it is a life domain, served by the core commands above.

## Quick start

1. New user: `/onboarding`.
2. Daily: `/braindump` to capture, `/url-dump` for links, `/scout` before saving a tool.
3. Weekly: `/weekly-checkin`, then `/knowledge-consolidation` now and then.
4. A meeting: `/meeting-transcript`.
5. Is a project's `CONTEXT.md` missing or old? `/front-sync` reports it; the project's state itself is read live from the repo.

Writing code is not Brainia's: the software front hands off to devaing, starting with
`/devaing-director`. Anything else a front needs is declared in its pack (`fronts/_template.md`).

## From idea to memory

How work that is not code moves through Brainia. Capture and consolidation run continuously,
alongside the other steps.

1. Evaluate the idea and understand the domain: the project interview in `/onboarding`, in which the
   assistant asks one question at a time until the person says enough, and lands the answers in the vault.
2. Capture: `/braindump`, `/meeting-transcript`, `/url-dump`.
3. Consolidate what was learned: `/knowledge-consolidation`, `/weekly-checkin`.
4. Execute: whatever the front's pack declares in `methodology` (`fronts/<id>.md`): an external
   tool for a front that has one, nothing for a business without software.

A step whose skill is not installed is skipped, which is information, not an error. When
harnessing is installed, its README holds the full map of stages and owners.
