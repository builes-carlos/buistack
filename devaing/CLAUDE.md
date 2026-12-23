# CLAUDE.md (devaing)

Claude es uno más de los agentes usados en este repo (también Codex, Cursor, Aider). Este archivo es solo un cascarón: el contenido de este nivel vive en **@AGENTS.md**, legible por cualquier agente.

## Claude Code mechanics

- `skills/<name>/SKILL.md` is what Claude Code loads: the file name becomes the `/name` slash command, and the frontmatter `description` is the only thing Claude evaluates when deciding whether to invoke the skill. It runs the `body.md` installed next to it; a project's `.devaing/skills/` copies are for the other runtimes.
