# Agent support

Brainia has two surfaces and nothing else.

## Claude Code: native

Claude Code loads brainia's skills from `.claude/skills/` and its agent from `.claude/agents/` on its own, reads `CLAUDE.md` (which imports `AGENTS.md`), and gets the two hooks: the machine-global guard against bulk reads of LLM exports, and the opt-in hook that keeps a session's writes off the framework and inside the instance. Updating is `/update-brainia` or `bash .framework/brainia-update.sh`.

## Any other agent: AGENTS.md

Any agent that reads markdown can use brainia through `AGENTS.md`, which holds the rules (identity, routing, write boundary, citations, entities, privacy), and `.framework/docs/commands.md`, which lists each command, where its output lands and the path of its procedure. The agent reads the procedure from that path instead of loading it as a slash command. For an agent with only a folder, [LIGHT.md](../LIGHT.md) builds the light vault by hand.

Without a hook the write boundary is an instruction, not enforcement, and the machine guard does not apply. The same goes for Bash on Claude Code.

## Retired

The Gemini, Kiro and Cursor adaptations were removed in 5.5.0: they covered part of the skills and drifted from the Claude versions, and those tools read `AGENTS.md` anyway. Use the second surface for them.
