# AGENTS.md (devaing)

Tool-agnostic. Any agent working in this repo reads this file. The method this framework implements is in `DOCTRINE.md`; the framework design is in `STRATEGY.md`.

## What this repo is

Two things in one:
1. **The devaing framework** — eight Claude Code skills for hyper-agile product development (`skills/`). Read `STRATEGY.md` for the full framework design.
2. **Checks**: Python scripts that validate the skills (`scripts/`): `quick_validate.py` for frontmatter, `check_integrity.py` for skill integrity.

devaing requires harnessing, the sibling module: it owns how agents are launched and reviewed. `install.sh` installs it and links these skills into `~/.claude/skills/`.

## Commands

### Validate a skill
```
python -m scripts.quick_validate skills/<skill-name>
```
Checks SKILL.md frontmatter: required fields `name` and `description`, allowed fields `name description license allowed-tools metadata compatibility`, kebab-case name, max 64 chars name / 1024 chars description.

## Architecture

### Skill format

Every skill is a folder under `skills/` with a `SKILL.md` holding `name` and `description` frontmatter, and a `body.md` holding the portable body (`devaing-init` is the exception: its body is in `SKILL.md`). The description is the only part a runtime evaluates when deciding whether to trigger the skill; the body is read after the decision.

### Skills in this repo (the devaing framework)

| Skill | Responsibility |
|-------|----------------|
| `devaing-director` | Project state dashboard, health audit (CHECKPOINTS), next step recommendation, thin orchestrator (invokes target skill on y/n) |
| `devaing-init` | Bootstrap: repo, GitHub Project, CI, AGENTS.md, CONTEXT.md, CHECKPOINTS.md, `.devaing/skills/` portable layer, Phase 1 via devaing-phase-def |
| `devaing-phase-def` | Full phase definition loop: discovery, epics, prototype, review, issue generation. Does not exit until issues are created. Blocks devaing-phase-revise while open. |
| `devaing-work` | Implement issues on epic branches via sub-agent. Self-verify (tests + AC) and adversarial review (automatic, on the last issue of the epic) before closing. Auto-merge epic into its phase branch when milestone closes (devaing-ship merges the phase branch to main). |
| `devaing-phase-revise` | Adjust scope, prototype, or business logic during implementation. Blocked until devaing-phase-def has generated issues. |
| `devaing-ship` | Merge the finished phase branch to main (phase ship) or ship main as is (hotfix, Direct), then deploy to prod: detect changes since last tag, run migrations/seeds, verify env vars, tag release, archive shipped phases to CONTEXT_ARCHIVE.md. After a main-only ship while a phase is In Progress, merge main into `phase-<n>` (conflicts go to the person). |
| `devaing-bug` | Convert a bug description into a structured issue with diagnosis and regression test criteria |
| `devaing-help` | Static framework reference: what devaing is, all commands, typical flow |

Phases are the scoping unit. Each phase runs a full discovery cycle before generating issues. Tracking is always GitHub Issues + GitHub Projects — no local file alternative.

### Discovery convention

Every `grill-me` call in any skill is preceded by the model upgrade prompt and followed by the model downgrade prompt: grill-me is expensive cognitive work and benefits materially from a more capable model. Both prompts are skipped when the session already runs on the most capable model the person can pick. Skills that add grill-me in the future follow the same pattern: upgrade → grill-me → downgrade.

Both grill-me calls receive `<granularity>` and calibrate question depth accordingly: Broad = 3-5 questions, Balanced = 6-10, Detailed = go deep on every edge case.

- `devaing-init`: asks a seed question (with up to 2 follow-up subquestions if vague), then upgrade → grill-me (with seed as context) → downgrade. Captures the product: what it is, who it's for, what problem it solves.
- `devaing-phase-def`: upgrade covers backlog analysis + grill-me (single upgrade, positioned before the backlog cross-reference). Flow: upgrade → backlog cross-ref (Phase 2+) → backlog selection (Phase 2+) → phase intent open question → grill-me deepening that intent → downgrade. Captures the phase: what this increment accomplishes. grill-me uses phase intent + hypotheses derived from limitations and backlog — never asks from scratch.

### What lives where

- `STRATEGY.md` — framework design, decision rationale, flows. Authoritative source. `STRATEGY.html` is a periodic human-facing snapshot, never auto-generated.
- `skills/<name>/SKILL.md` — thin adapter (5-10 lines). Claude Code runs the `body.md` installed next to it; a project's `.devaing/skills/` copies are for the other runtimes.
- `skills/<name>/body.md` — portable skill body. No frontmatter. `devaing-init` copies these to `.devaing/skills/` in each project, overwriting them on every run, so other LLMs (Codex, Aider, Cursor) can follow the same flow.
- `shipped.sha256`: every published version of every skill file; how the installer tells an old copy from a person's file. After changing a file under `skills/`, run `python scripts/gen_shipped.py` from the repository root and commit both.
- `scripts/` — validation checks, runnable as `python -m scripts.<name>` from the devaing folder.
- `scripts/__init__.py` — empty, makes `scripts/` a package.
