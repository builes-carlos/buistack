# CLAUDE.md (devaing)

Claude es uno más de los agentes usados en este repo (también Codex, Cursor, Aider). Este archivo es solo un cascarón: el contenido de este nivel vive en **@AGENTS.md**, legible por cualquier agente.

## Claude Code mechanics

- `skills/<name>/SKILL.md` is what Claude Code loads: the file name becomes the `/name` slash command, and the frontmatter `description` is the only thing Claude evaluates when deciding whether to invoke the skill. It delegates to `.devaing/skills/<name>.md` in the project, or falls back to `skills/<name>/body.md`.
