# CLAUDE.md (harnessing)

Claude es uno más de los agentes usados en este repo. Este archivo es solo un cascarón: el contenido de este nivel vive en **@AGENTS.md**, legible por cualquier agente.

## Claude Code mechanics

- `hooks/inject_doctrine.py` (SessionStart) injects `doctrine/condensed.md` and self-repairs hook registrations and skill links; `hooks/guard_agent_dispatch.py` (PreToolUse on Agent) enforces a determined model on every dispatch. Both install into `~/.claude/hooks/`.
- `agents/*.md` are copied into `~/.claude/agents/` so the role's model comes from the definition.
