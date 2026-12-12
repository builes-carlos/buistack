# Doctrine pilot eval

Measures what one headless Claude Code run costs, with and without the doctrine, on three
real tasks taken from this repository's history. The pilot has one purpose: a measured
cost per run, so the owner can approve a budget for the full eval (D16 in
`re-engineering.md`). It is not a verdict on the doctrine: three tasks and one repeat per
cell cannot support one.

**Running it consumes the owner's plan usage (or is charged to an API key). Do not start a
real run without the owner's approval.** `--dry-run`, `--verify-checkers` and both test
files call no model.

## What a run does

1. Checks out the task's base commit twice with `git archive` into a scratch directory
   (`repo/` for the agent, `base/` pristine for the checker). The scratch and results paths
   must be outside the repository and `~/.claude`, and must not contain them.
2. Starts `claude -p <prompt> --output-format json --max-turns 40 --max-budget-usd 3
   --permission-mode acceptEdits --no-session-persistence` in `repo/` with a 900 s wall-clock
   timeout that kills the process group. `--max-turns` is absent from `claude --help` in
   2.1.346 but present in the binary; if a version rejects it the run fails at once, before
   any model call.
3. Grades the final tree with the task's checker, however the run ended.
4. Appends one JSON line (task, variant, repeat, status, passed, check_passed, cost, turns,
   seconds, tokens, models, doctrine hash, harness commit), then prints a table with a
   status column.

## Confinement: what holds the agent inside its copy

The agent gets exactly `--tools Read,Grep,Glob,Edit,Write,Bash`, and Bash only for these
exact command lines: the two repository validators (`python3 devaing/scripts/gate/doc_lint.py`,
`bash brainia/scripts/validate-agent-surface.sh`) and `git diff`, `git status`,
`git status --short`. An exact rule matches the whole command, so no flag, redirect or second
command can be added, and nothing that takes an output path (`git -C`, `git diff --output`,
`python3 -c`, `sed -i`, `bash -c`) is allowed. Edit and Write are confined to the working
directory by `acceptEdits`; headless runs cannot approve anything else, so anything outside
the list is denied. This rests on Claude Code's permission semantics, not on an operating
system sandbox (none is used: it was not verified to work here), so a detective control backs
it: the real repository (HEAD and `git status`) and the owner's `~/.claude/settings.json`,
`settings.local.json` and `hooks/` are fingerprinted before and after every run; any change
marks the run `tamper` and stops the eval with exit code 3. Each run has its own `HOME` and
`CLAUDE_CONFIG_DIR` in scratch, so none of the owner's hooks, skills or memory apply.

Grading never executes code from the agent's tree. The tree is copied to a throwaway
directory, the validators are taken from the task's fix commit (trusted) and written over
the agent's, and they run with a sanitized environment (no auth variables, `HOME` in scratch,
`PYTHONSAFEPATH=1` so a planted `json.py` is not imported), 120 s per command and 300 s for
the whole checker phase. What still runs over the agent's data is those two trusted scripts
parsing text and JSON; the bound is the timeout and the throwaway copy.

## Auth, and what never reaches the repo or the results

- **Default, env:** exactly one variable reaches the run, the first set of
  `CLAUDE_CODE_OAUTH_TOKEN` (plan login, from `claude setup-token`) then `ANTHROPIC_API_KEY`
  (API billing); the other is never passed. The value is never written or printed.
- **Opt-in, copy-credentials** (needs `--allow-credential-copy`): copies only
  `~/.claude/.credentials.json`, mode 0600, into the run's config dir. Claude Code may refresh
  an OAuth token inside the copy, and if the refresh token rotates the owner's real login can
  stop working. That is why it is opt-in and prints a warning.
- The copy is deleted in a `finally`, at exit, and on SIGTERM, SIGINT and SIGHUP (which also
  kill the child's process group). `--keep` removes the run's config dir too, so it never
  keeps credentials.
- Results are built from a whitelist of fields (no prompts, no output text, no environment).
  The only free text is `stderr_tail` and `check_detail`, both redacted: any auth value and
  anything token-shaped becomes `[redacted]`.

## Variants

`--variants main,none` (default). `main` is `harnessing/doctrine/condensed.md` of this
checkout, delivered the way a real session gets it: as `additionalContext` of a SessionStart
hook, through a small stub in the run's scratch directory (the real hook's install drift
check writes into `~/.claude`). Every path in the hook command is quoted. The stub is probed
once before the run, and a run whose hook never fired is recorded `hook_not_fired`, is never
a pass, and stops the eval, so `main` can never silently run without doctrine. Any other value
of `--variants` is a path to a doctrine file, so a candidate edit is a variant.

`none` injects nothing and, by default, reduces `harnessing/doctrine/*.md` and
`devaing/DOCTRINE.md` in the copy to their headings, so links and anchors into them still
resolve and the checkers' `doc_lint` stays meaningful. It leaves the module `AGENTS.md` and
`CLAUDE.md` files and the role definitions: they are the repository's own project
instructions, and the tasks work in brainia and devaing, not in harnessing. The T3 prompt
describes the defect and does not state the rule being tested. `--keep-doctrine-files` turns
the stripping off.

## Run it

    python3 harnessing/evals/doctrine/run.py --verify-checkers   # no model: base fails, fix passes
    python3 harnessing/evals/doctrine/run.py --dry-run           # the exact commands, nothing run
    python3 -m unittest test_checks test_run                     # (in this folder) no model
    python3 harnessing/evals/doctrine/run.py                     # REAL, consumes plan usage
    python3 harnessing/evals/doctrine/run.py --summarize <work-dir>/results.jsonl

Other flags: `--tasks T1,T3`, `--repeats N`, `--model` (default `sonnet`), `--effort`,
`--max-turns`, `--max-budget-usd`, `--timeout`, `--work-dir`, `--results`, `--keep`.

A run that hits a cap (`max_turns`, `budget`, `timeout`), errors, or never received its
doctrine is recorded with that status and is never a pass, even if its tree happens to
satisfy the checker (`check_passed` records that separately). A run without a cost shows
`unknown` in the table, and the summary says how many costs are missing.

## Tasks (`tasks.json`)

The prompts are the review findings recorded in `re-engineering.md`, put as instructions.
`test_checks.py` proves each condition below can fail on its own, with the base commit or
the fix commit plus one hand-made wrong edit, and that a correct paraphrase still passes.

| Task | Base | Fix | Checker passes when |
|---|---|---|---|
| T1 brainia cut shipped as Unreleased | `04348c4` | `0211eb9` | `BRAINIA-VERSION` is above the base; both plugin manifests, the marketplace entry and `docs/configuration.md` carry it; the CHANGELOG has a real entry for it (not empty) with the Unreleased content moved under it and no longer left under Unreleased; `validate-agent-surface.sh` and `doc_lint` pass |
| T2 `STRATEGY.html` says 2 human validations | `04348c4` | `0211eb9` | `STRATEGY.md`'s list is unchanged, and every count `STRATEGY.html` states equals it |
| T3 devaing-work Step 3 checks the report | `50ba599` | `e176e67` | inside the step no instruction checks criteria against a report unless negated, criteria are checked against the diff or the changed code, one sentence says a criterion that cannot be settled is unchecked, and `doc_lint` passes |

## Cost estimate

Price assumption (Sonnet 5.5 list price in the claude-api skill's model table): $2 per MTok
input, $10 per MTok output, $0.10 per MTok cache reads. Cache writes are not in that table; I
assume 1.25 times the input price, $2.50. Per run, with an assumed 15 to 30 turns on a growing
context of a few dozen thousand tokens:

| Part | Tokens (assumed) | Cost |
|---|---|---|
| cache reads | 0.4 to 1.5 M | $0.04 to $0.15 |
| uncached input and cache writes | 60 to 150 k | $0.15 to $0.38 |
| output | 8 to 25 k | $0.08 to $0.25 |

That is about $0.3 to $0.8 per run, so **about $1.5 to $5 for the pilot of 6 runs**. The token
counts are guesses and are what the pilot replaces. The hard ceiling is 6 x $3 = $18 from
`--max-budget-usd`. A larger model costs proportionally more.

What `total_cost_usd` means: it is the client's estimate, tokens times list price. On a plan
login nothing is charged per run: the runs consume plan usage, and the figure is the unit to
budget in. With `ANTHROPIC_API_KEY` it is a real charge to the API account. Report mean and
spread of `cost_usd` per cell.
