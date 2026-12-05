# CLAUDE.md (devaing)

Claude es uno más de los agentes usados en este repo (también Codex, Cursor, Aider). Este archivo es solo un cascarón: el contenido de este nivel vive en **@AGENTS.md**, legible por cualquier agente.

## Claude Code mechanics

- `skills/<name>/SKILL.md` is what Claude Code loads: the file name becomes the `/name` slash command, and the frontmatter `description` is the only thing Claude evaluates when deciding whether to invoke the skill. It delegates to `.devaing/skills/<name>.md` in the project, or falls back to `skills/<name>/body.md`.

### Description optimization pipeline

The core loop in `scripts/run_loop.py`:
1. `run_eval.py` — for each query, creates a temporary `.claude/commands/<skill-name>-<uuid>.md`, runs `claude -p <query> --output-format stream-json`, detects whether Claude calls `Skill` or `Read` with that file name, then deletes it. Uses `ProcessPoolExecutor` for parallel queries.
2. `improve_description.py` — calls `claude -p` (subprocess) with failing/false-triggering queries and history; asks for a new description under 1024 chars; retries if over limit.
3. Loop runs until all train queries pass or `--max-iterations` reached. Best description is chosen by test-set score (not final iteration).

The `CLAUDECODE` env var is stripped before each subprocess call — this is intentional to allow nesting `claude -p` inside a running Claude Code session.
