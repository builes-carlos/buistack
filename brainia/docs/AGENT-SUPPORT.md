# Brainia Agent Support

Brainia ships one native surface and one common one. `AGENTS.md` is the common surface: any agent that reads markdown can follow it. Claude Code is the only runtime with native skills, agents and hooks. Other tools read `AGENTS.md`, so brainia keeps no partial adaptation for them.

## Current Support

| Surface | Shipped format | Coverage |
|---|---|---|
| Claude Code | `.claude/skills/*/SKILL.md`, `.claude/agents/*.md`, `hooks/` | 12 core skills |
| Common surface | `AGENTS.md` + `docs/commands.md` | 12 core commands |

The core command set is domain-agnostic by contract:
- `onboarding`
- `braindump`
- `daily-brief`
- `weekly-checkin`
- `knowledge-consolidation`
- `url-dump`
- `scout`
- `meeting-transcript`
- `comprehensive-analysis`
- `front-sync`
- `auto-research`
- `update-brainia`

**Front-owned commands are not part of this contract.** Skills staged under `fronts/<id>/skills/` only exist in `.claude/skills/` while that front is activated, so their absence is never drift. The Work front currently owns `create-user-story`, `generate-prd`, `generate-release-notes`, `export-open-issues`, `publish-to-confluence`, `update-knowledge-base` and `team-brief`.

## Packaging Rules

If you add, remove, rename, or materially change a public Brainia skill:

1. Update the **Claude skill** in `.claude/skills/`
2. Update **`docs/commands.md`** for the universal surface
3. Update **`.claude-plugin/plugin.json`** so marketplace metadata stays truthful
4. Update **README / SETUP / this file** if counts change
5. Add new framework files to `FRAMEWORK_FILES` in `brainia-update.sh`
6. Run `bash scripts/validate-agent-surface.sh`

## Validation

Run this before tagging a release, opening a packaging PR, or after using `bash brainia-update.sh`:

```bash
bash scripts/validate-agent-surface.sh
```

The validator checks:
- manifest JSON validity
- declared skill paths in `.claude-plugin/plugin.json`
- plugin skill count vs actual shipped Claude skills
- `docs/commands.md` coverage for all manifest skills
- common packaging drift like `agents.md` vs `AGENTS.md`

## Safe Update Workflow

Recommended maintainer flow:

```bash
bash brainia-update.sh --check
bash brainia-update.sh
bash scripts/validate-agent-surface.sh
```

If you have local framework customizations, prefer interactive update mode so you can backup per-file before replacing anything.
