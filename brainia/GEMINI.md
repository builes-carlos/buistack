# GEMINI.md (brainia)

Gemini es uno más de los agentes usados en este repo. Los comandos y reglas compartidos viven en **AGENTS.md**; este archivo solo agrega lo propio de `.gemini/`.

Estás operando dentro de un segundo cerebro **Brainia**. Reglas siempre cargadas: `AGENTS.md`. Estructura del vault: `docs/vault-structure.md`; configuración: `docs/configuration.md`.

## Available Skills

Use `/onboarding`, `/braindump`, `/daily-brief`, `/weekly-checkin`, `/knowledge-consolidation`, `/url-dump` or `/update-brainia` to invoke Brainia skills. Each has a detailed playbook in `.gemini/skills/`, and each has a command definition in `.gemini/commands/`.

The rest of the skills are not packaged for Gemini; the shared definitions are in `docs/commands.md`.

## Rules

- All output files use Obsidian-compatible markdown with YAML frontmatter
- Tasks use [Obsidian Tasks emoji format](https://publish.obsidian.md/tasks/Reference/Task+Formats/Tasks+Emoji+Format): `- [ ] Task 📅 YYYY-MM-DD`
- News must be verified with sources and within last 7 days
- Respect domain separation: personal, professional, project-specific
- Never fabricate sources or dates
- All files are editable by the user — treat configuration as knowledge
