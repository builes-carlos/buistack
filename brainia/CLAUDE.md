# CLAUDE.md (brainia)

Claude es uno más de los agentes de este repo. El contenido vive en **@AGENTS.md**, legible por cualquier agente.

- Skills core en `.claude/skills/` (9) y el agente `people-updater` en `.claude/agents/`: archivos del framework, se actualizan con `brainia-update.sh` o `/update-brainia`.
- Las skills de un frente se preparan en `fronts/<id>/skills/` y se copian a `.claude/skills/` solo al activarlo.
- El despacho (roles, vida del agente, modelo) lo gobierna la doctrina de harnessing si está instalada; sin ella, el trabajo se hace en línea.
