# AGENTS.md (devaing)

Tool-agnostic. Any agent working in this repo reads this file. The method this framework implements is in `DOCTRINE.md`; the framework design is in `STRATEGY.md`.

## What this repo is

Two things in one:
1. **The devaing framework** — eight Claude Code skills for hyper-agile product development (`skills/`). Read `STRATEGY.md` for the full framework design.
2. **Checks**: Python scripts that validate the skills (`scripts/`): `quick_validate.py` for frontmatter, `check_integrity.py` for skill integrity. `scripts/gate/` is the exception: it is shipped into users' projects.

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

The eight and what each does: [README.md](README.md#the-eight-skills).

Phases are the scoping unit. Each phase runs a full discovery cycle before generating issues. Tracking is always GitHub Issues + GitHub Projects — no local file alternative.

### Discovery convention

Every `grill-me` call in any skill is preceded by the model upgrade prompt and followed by the model downgrade prompt (`devaing-init` shows it right after the grill-me, `devaing-phase-def` once the phase's issues are generated): grill-me is expensive cognitive work and benefits materially from a more capable model. Both prompts are skipped when the session already runs on the most capable model the person can pick. Skills that add grill-me in the future follow the same pattern: upgrade → grill-me → downgrade.

Every call receives `<granularity>`; the depth each level means, and the order of each discovery, are in [STRATEGY.md](STRATEGY.md).

### What lives where

- `STRATEGY.md` — framework design and decision rationale. Each skill's flow is in its own files.
- `skills/<name>/SKILL.md` — thin adapter (5-10 lines). Claude Code runs the `body.md` installed next to it; a project's `.devaing/skills/` copies are for the other runtimes.
- `skills/<name>/body.md` — portable skill body. No frontmatter. `devaing-init` copies these to `.devaing/skills/` in each project, overwriting them on every run, so other LLMs (Codex, Aider, Cursor) can follow the same flow.
- `shipped.sha256`: every published version of every skill file; how the installer tells an old copy from a person's file. After changing a file under `skills/`, run `python scripts/gen_shipped.py` from the repository root and commit both.
- `scripts/` — validation checks, runnable as `python -m scripts.<name>` from the devaing folder.
- `scripts/__init__.py` — empty, makes `scripts/` a package.
- `scripts/gate/`: the checkers `devaing-init` copies into a user's project (`.devaing/gate/`) when they enable the gate. They run in that project's CI, so standard library only.
- `.claude-plugin/plugin.json`: raise `version` when anything else in this folder changes; CI runs `scripts/check_plugin_version_bump.py` from the repository root.
