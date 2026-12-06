# CLAUDE.md (brainia)

Claude es uno más de los agentes usados en este repo (también Codex, Gemini, Kiro). Este archivo es solo un cascarón: el contenido de este nivel vive en **@AGENTS.md**, legible por cualquier agente.

## Claude Code mechanics

- Core skills live in `.claude/skills/` (domain-agnostic only, 12 skills); worker agent definitions live in `.claude/agents/` (6 agents). Both are framework files, updated via `brainia-update.sh` or `/update-brainia`.
- Front-owned skills are staged under `fronts/<id>/skills/` and copied into `.claude/skills/` only when the front is activated.
- Dispatch (roles, agent lifetime, model tier) is governed by harnessing's doctrine when it is installed, and `AGENTS.md` § Worker Agents says how to detect it; the worker output rule is brainia's own, in the same section. The agent definitions in `.claude/agents/` carry the tier each worker runs on.
