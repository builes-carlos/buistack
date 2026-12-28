# AGENTS.md (harnessing)

Tool-agnostic. Any agent working in this module reads this file. `README.md` explains the module; this is the front door, and the folder map is here.

## What this module is

The discipline of working with agents, independent of what is built with them. It governs how work is dispatched to an agent: roles, when a fresh agent is worth its read-the-world cost, when review needs a clean context, how much rigor a change needs. It also owns the `.md` hierarchy (what each layer may hold) and the install contract every buistack module follows. devaing and brainia implement it in their own domain.

## Where things live

- `doctrine/universal.md`: the full doctrine, read on demand. `doctrine/condensed.md`: the short version injected at session start by the hook. `doctrine/dispatch.md`: how a launch is made, read before the first one of a run.
- `structure/README.md`: the layer contract for `.md` files. `structure/templates/`: templates per layer (`root-personal.md`, `workspace.md`, `area.md`, and `project/` with `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`, `CONTEXT.md`, `docs-features.md`; `project-nocode/` with `AGENTS.md`, `CONTEXT.md` and `STEPS.md` for work that is not code; `task-skill.md` for a recurring-task skill). New instruction files are written from these.
- `agents/`: the five crew roles (`faber`, `gaudi`, `janus`, `marcopolo`, `testarossa`) as agent definitions.
- `hooks/`: `inject_doctrine.py` (SessionStart) and `guard_agent_dispatch.py` (PreToolUse on the Agent tool). Under the plugin, `hooks.json` runs them through `plugin_hook.py`. Their tests are the `test_*.py` beside them.
- `skills/`: `harnessing-init`, `harnessing-audit`, `office-hours` (evaluates a business idea, or diagnoses one already running; never builds; writes only its verdict).
- `profile/_template.md`: lets an instance declare itself.
- `install.py`: the installer (see Commands). `shipped.sha256`: every published version of what it installs. `.claude-plugin/plugin.json`: the plugin manifest, which carries the module's version.
- `evals/doctrine/`: the doctrine evals: harness, checkers, tests.
- `install-contract.md`: what any module's install step must guarantee (idempotent, a `--check` that writes nothing, no network, non-interactive, per-item reporting).
- `scripts/context_weight.py`: measures the context a project pays before its first tool call.
- `SOURCES.md`: provenance of ideas and what was kept or dropped (inspiration, not source).

## Commands

Run from `harnessing/` in the clone:

```bash
python install.py --check    # what is missing or out of date; writes nothing
python install.py            # idempotent bootstrap: skills (as links into this clone), role agents, hooks; writes nothing into the clone
python install.py --path <project>   # also writes the doctrine pointer into that project (never into this source tree)
python -m unittest discover -s hooks -p "test_*.py"   # stdlib unittest for the dispatch guard, the doctrine-injection hook and the installer; every run uses a temporary HOME and a temporary project, so it never reads or writes the real ~/.claude or this clone and passes on a machine with no agents installed (only the shim brainia/global-hooks/install.py has no test: CONTEXT.md)
python scripts/context_weight.py [project ...]
```

`install.py` detects which agents are on the machine (`~/.claude`, `~/.codex`, `~/.gemini`) and writes only to those. It never overwrites a file it does not own a marked block in, and prints what it wrote, skipped and why. Most people run the `harnessing-init` skill instead of calling it directly; `harnessing-audit` checks structure and install later.

## Project-specific gotchas

- Doctrine files, and the total words announced by installed skills, have caps enforced in CI (`.github/workflows/gate.yml` at the repo root). Adding words to doctrine or to a skill description is a decision about what it costs every session.
- Roles in `agents/` carry their model tier in the definition; the dispatch guard denies a dispatch that leaves the model to inheritance. Change tiers in the definition, not in a prompt.
- harnessing and brainia never require each other; a trade requires harnessing. Every optional module is detected on disk, and its absence never fails a run. The contract is in `README.md`.
