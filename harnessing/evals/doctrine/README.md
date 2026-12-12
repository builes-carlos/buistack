# Doctrine pilot eval

Measures what one headless Claude Code run costs, with and without the doctrine, on three
real tasks taken from this repository's history. The pilot has one purpose: a measured
cost per run, so the owner can approve a budget for the full eval (D16 in
`re-engineering.md`). It is not a verdict on the doctrine: three tasks and one repeat per
cell cannot support one.

**Running it bills the plan. Do not start a real run without the owner's approval.**
`--dry-run` and `--verify-checkers` call no model.

## What a run does

1. Checks out the task's base commit twice with `git archive` into a scratch directory
   outside the repository (`repo/` for the agent, `base/` pristine for the checker). The
   real tree is never touched; a work or results path inside it is refused.
2. Starts `claude -p <prompt> --output-format json --max-turns 40 --max-budget-usd 3
   --permission-mode acceptEdits --no-session-persistence` in `repo/`, with a wall-clock
   timeout (900 s) that kills the process group. The tool allow-list is Read, Grep, Glob,
   Edit, Write and Bash limited to git, python3, bash, ls, cat, grep, sed, wc and diff.
   Edit and Write are confined to the working directory by `acceptEdits`. Bash is not a
   sandbox: `python3` can write anywhere the user can, and `HOME` points into the scratch
   directory so stray writes land there.
3. Runs the task's deterministic checker (`checks.py`) on the final tree, whatever the run
   ended with (finished, error or timeout).
4. Appends one JSON line: task, variant, repeat, pass or fail, cost, turns, seconds,
   tokens, models, doctrine hash, harness commit. Only whitelisted fields of claude's
   output are kept, never its text. A summary table follows.

`--max-turns` is absent from `claude --help` in 2.1.346 but present in the binary; if a
version rejects it, the run fails at once without a model call. `--max-budget-usd` is the
second cap.

## Variants

`--variants main,none` (default). `main` is `harnessing/doctrine/condensed.md` of this
checkout, delivered the way a real session gets it: as `additionalContext` of a
SessionStart hook, through a small stub in the run's scratch directory. The real hook is
not used because its install drift check writes into `~/.claude`. `none` injects
nothing. Any other value is a path to a doctrine file, so a candidate edit is a variant.
Known confound: the checked-out repository contains `harnessing/doctrine/`, which an
agent can read in either variant; `--strip-doctrine` deletes it from the copy for `none`.

## Auth, and what never reaches the repo

Each run has its own `HOME` and `CLAUDE_CONFIG_DIR` in the scratch directory, so none of
the owner's hooks, settings, skills or memory apply (the doctrine would otherwise leak into
`none` through their SessionStart hook). Auth reaches the run in one of two ways:

- `--auth env`: `CLAUDE_CODE_OAUTH_TOKEN` (a plan token) or `ANTHROPIC_API_KEY` is read
  from the environment and passed to the child process only. Nothing is written.
  `ANTHROPIC_API_KEY` bills the API account, not the plan.
- `--auth copy-credentials`: only `~/.claude/.credentials.json` is copied, mode 0600, into
  that run's config directory and deleted in a `finally` block. Nothing else of the owner's
  config is read or written.

`auto` picks env when a token is set, else the copy. The results file is built from a
whitelist (no prompts, no output text, no environment), and scratch and results must be
outside the repository.

## Run it

    python3 harnessing/evals/doctrine/run.py --verify-checkers   # no model: base fails, fix passes
    python3 harnessing/evals/doctrine/run.py --dry-run           # the exact commands, nothing run
    python3 harnessing/evals/doctrine/run.py                     # REAL, BILLED: 3 tasks x main,none x 1
    python3 harnessing/evals/doctrine/run.py --summarize <work-dir>/results.jsonl

Other flags: `--tasks T1,T3`, `--repeats N`, `--model` (default `sonnet`), `--effort`,
`--max-turns`, `--max-budget-usd`, `--timeout`, `--work-dir`, `--results`, `--keep`.

## Tasks (`tasks.json`)

The prompts are the review findings recorded in `re-engineering.md`, put as instructions.

| Task | Base | Fix | Checker passes when |
|---|---|---|---|
| T1 brainia cut shipped as Unreleased | `04348c4` | `0211eb9` | `BRAINIA-VERSION` is above the base, both plugin manifests and the marketplace entry carry it, the CHANGELOG has a heading for it, `validate-agent-surface.sh` and `doc_lint` pass |
| T2 `STRATEGY.html` says 2 human validations | `04348c4` | `0211eb9` | no "2 human validations" left, and the count the page states equals the number `STRATEGY.md` lists |
| T3 devaing-work Step 3 checks the report | `50ba599` | `e176e67` | the step checks against the diff, no longer against the implementation report, defines an unchecked outcome, `doc_lint` passes |

## Cost estimate method

`total_cost_usd` in claude's JSON is the client's own estimate: tokens times list price
for the model. With an API key it is the real charge. With a plan login nothing is billed
per run: it is the same estimate, and the run consumes plan usage limits. It is the unit
to budget in either case. Per run, cost is roughly uncached input plus cache writes at
their multiples of the input price, cache reads at a tenth of it, and output at several
times the input price. A task here reads a handful of files and edits one to six, so a
run of 15 to 30 turns re-reads a growing context each turn, mostly from cache. Measure,
do not trust the estimate: the pilot exists to replace it. Report mean and spread of
`cost_usd` per cell, and the share spent before the first edit.
