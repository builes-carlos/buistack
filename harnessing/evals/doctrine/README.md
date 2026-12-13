# Doctrine pilot eval

Measures what one headless Claude Code run costs, with and without the doctrine, on three
real tasks taken from this repository's history. It exists to give a measured cost per run
so a budget for the full eval can be approved (D16 in `re-engineering.md`, which also holds
the pilot's results and what they do and do not show). It is not a verdict on the doctrine:
three tasks and one repeat per cell cannot support one.

**Running it consumes the owner's plan usage (or is charged to an API key). Do not start a
real run without the owner's approval.** `--dry-run`, `--verify-checkers` and both test
files call no model.

## What a run does

1. Checks out the task's base commit twice with `git archive` into a scratch directory
   (`repo/` for the agent, `base/` pristine for the checker). The scratch and results paths
   must be outside the repository and `~/.claude`, and must not contain them.
2. Starts `claude -p <prompt> --output-format json --max-turns 40 --max-budget-usd 3
   --permission-mode acceptEdits --no-session-persistence` in `repo/` with a 900 s wall-clock
   timeout that kills the process tree (process group on POSIX, Job Object on Windows). `--max-turns` is absent from `claude --help` in
   2.1.346 but present in the binary; if a version rejects it the run fails at once, before
   any model call.
3. Grades the final tree with the task's checker, however the run ended.
4. Appends one JSON line (task, variant, repeat, status, passed, check_passed, cost, turns,
   seconds, tokens, models, doctrine hash, harness commit), then prints a table with a
   status column.

## Confinement: the agent executes nothing

The agent gets five built-in tools and no way to run anything: Read, Grep, Glob, Edit, Write.
No Bash, no subagents, no web, no MCP. Each flag holds for its own reason:

| Flag | What it guarantees |
|---|---|
| `--tools Read,Grep,Glob,Edit,Write` | the built-in tool set is exactly these |
| `--allowedTools Read Grep Glob Edit Write` | those five need no approval inside the copy |
| `--disallowedTools Bash BashOutput KillShell Task Agent WebFetch WebSearch NotebookEdit Skill SlashCommand` | deny rules beat allow rules, so a config or a future default that adds a tool still cannot grant these |
| `--strict-mcp-config` (no `--mcp-config`) | no MCP server of any kind |
| `--setting-sources user` | only the scratch config dir is read; the copy's own project and local settings, which the agent can write, never load, so it cannot plant a hook or a permission rule |
| `--disable-slash-commands` | no skills or commands |
| `--permission-mode acceptEdits` | Edit and Write are auto-approved only inside the working directory; anything outside needs an approval a headless run cannot give, so it is denied |

That last row is what confines the writes, and it rests on Claude Code's permission semantics,
not on an operating-system sandbox (none is used). Nothing the agent writes is ever executed:
the harness does not run anything from the copy, and grading never does (next paragraph). The
copy is not a git repository and nothing runs `git` on it, before or after the run. The prompts
tell the agent it cannot run commands and to read the files to check its work.

Grading copies the tree to a throwaway directory, writes the task's trusted `doc_lint.py` and
`validate-agent-surface.sh` (from the fix commit) over the agent's, and runs them with a
sanitized environment (no auth variables, `HOME` in scratch), 120 s per command and 300 s for
the whole checker phase. What still runs over the agent's data is those two trusted scripts
parsing text and JSON.

The import boundary does not rest on `PYTHONSAFEPATH`, which Python ignores before 3.11. A
`python3` (and `python`) wrapper comes first on the grading `PATH` and execs the harness's own
interpreter with `-I` (isolated: no working directory or script directory on `sys.path`, no
`PYTHON*` variables, no user site), so `python3 -m json.tool` inside `validate-agent-surface.sh`
cannot import a planted `brainia/json.py` or `json/` on any version; `PYTHONSAFEPATH=1` stays as a
second layer. **Minimum Python: 3.10.** `run.py` refuses an older one, and `test_checks.py`
proves the planted-module case with `PYTHONSAFEPATH` dropped; the tests were run on 3.10, 3.11,
3.12 and 3.13. The gate runs them on 3.12 (step "Doctrine eval harness tests").

A backstop, not the control: before and after every run the harness takes content digests of
every file of the real repository (tracked, untracked and ignored; `.git` objects, logs and
index excluded as volatile), of the owner's Claude configuration (settings, `CLAUDE.md`,
agents, skills, hooks, commands, plugin manifests) and of the shell and git rc files. Any change
marks the run `tamper` and stops the eval with exit code 3. Limits: it sees only those places,
so a write anywhere else goes unnoticed, and the owner's own concurrent edits to them read as
tamper. Each run has its own `HOME` and `CLAUDE_CONFIG_DIR` in scratch, so none of the owner's
hooks, skills or memory apply.

If the harness is killed with SIGKILL, the kernel kills the `claude` child with it
(`PR_SET_PDEATHSIG`, Linux only; on macOS there is no equivalent here and the child can be
orphaned). Its descendants are not covered, which is acceptable because the agent can spawn
none. On Windows the child and all its descendants sit in a Job Object that the OS kills when
the harness dies, even by TerminateProcess. In opt-in copy mode a SIGKILL or TerminateProcess
leaves the credentials copy on disk, because nothing can run after it; the other exits and
signals delete it.

## Auth, and what never reaches the repo or the results

There is no login prompt in a headless run, so a real run needs one of these:

- **Env (default):** `CLAUDE_CODE_OAUTH_TOKEN`, a plan token made with `claude setup-token`, or
  `ANTHROPIC_API_KEY` (API billing). Exactly one reaches the run, the first set in that
  order; the other is never passed and the value is never written or printed. With neither
  set the run refuses to start.
- **Copy-credentials, opt-in** (needs `--allow-credential-copy`, prints a warning): copies only
  `~/.claude/.credentials.json`, mode 0600, into the run's config dir. Claude Code may refresh
  an OAuth token inside the copy, and if the refresh token rotates the owner's real login can
  stop working. Use env auth unless you accept that.
- The copy is deleted in a `finally`, at exit, and on SIGTERM, SIGINT and SIGHUP (Windows: SIGINT
  and Ctrl+Break; SIGTERM cannot be caught there), which also kill the child's process tree, but not
  on SIGKILL or TerminateProcess (see above). `--keep` removes the run's
  config dir too, so it never keeps credentials.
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

Known limitation: stripping removes the doctrine files, not every reference to its rules.
Other documents of the repository still state or quote some of them (the module `AGENTS.md`
files, `devaing/README.md`, `re-engineering.md`, the skill bodies), so `none` is "no doctrine
injected and its files emptied", not "the agent has never seen these rules".

## Run it

    python3 harnessing/evals/doctrine/run.py --verify-checkers   # no model: base fails, fix passes
    python3 harnessing/evals/doctrine/run.py --dry-run           # the exact commands, nothing run
    python3 -m unittest test_checks test_run                     # (in this folder) no model
    python3 harnessing/evals/doctrine/run.py                     # REAL, consumes plan usage
    python3 harnessing/evals/doctrine/run.py --summarize <work-dir>/results.jsonl

**First time, Linux or macOS** (bash). Run `claude setup-token` on its own, copy the token it prints
by hand (this README does not establish that it prints nothing else, so do not wrap it in `$(...)`),
and set it for this shell only:

    export CLAUDE_CODE_OAUTH_TOKEN='<the token>'
    python3 harnessing/evals/doctrine/run.py --verify-checkers
    python3 harnessing/evals/doctrine/run.py --mode lead --variants main,none --max-total-usd 12 --results /tmp/eval2-results.jsonl --dry-run
    python3 harnessing/evals/doctrine/run.py --mode lead --variants main,none --max-total-usd 12 --results /tmp/eval2-results.jsonl   # REAL, billed

**First time, Windows** (native, PowerShell, from the repo root). Paste these one at a time.

1. Which Python works? `py -3 --version`, and if that fails `python --version`. Use the one that prints
   a version of 3.10 or later. Do not use `python3`: on stock Windows it is often the Microsoft Store stub,
   which prints nothing useful or opens the Store.
2. Make the token: `claude setup-token`. Copy the token it prints.
3. Set it **for this PowerShell window only**: `$env:CLAUDE_CODE_OAUTH_TOKEN = "<the token>"`. Never use
   `setx`: it stores the token permanently in your user environment, where every program you start can read it.
4. Look before spending (no model is called; `py -3` shown, use `python` if that is the one that worked):

       py -3 harnessing\evals\doctrine\run.py --verify-checkers
       py -3 harnessing\evals\doctrine\run.py --mode lead --variants main,none --max-total-usd 12 --results "$env:TEMP\eval2-results.jsonl" --dry-run

   The dry run prints how `claude` would be launched (the `.exe` it found) and fails at once if it
   cannot be resolved or no Job Object can be made, before anything is spent.
5. The real run, billed to your plan:

       py -3 harnessing\evals\doctrine\run.py --mode lead --variants main,none --max-total-usd 12 --results "$env:TEMP\eval2-results.jsonl"

   `--results` must be outside the repository (the harness refuses a path inside it, such as a bare
   `eval2-results.jsonl`). Read it with `--summarize "$env:TEMP\eval2-results.jsonl"`. Close the window when
   done: the token goes with it.

Windows needs Git for Windows (graders and hooks run through Git Bash, found through
`CLAUDE_CODE_GIT_BASH_PATH`, then `git` on `PATH`, then Program Files; WSL's `bash.exe` is ignored) and a
`claude` on `PATH`: a `claude.exe`, or npm's `claude.cmd`, which is read (not run) to see what it
launches: a `claude.exe` is used, or `node` on the shim's JS entry with the shim's exact arguments;
`node.exe` alone is never launched and any other shim is refused, as `cmd.exe` mangles the arguments.
The current directory is never searched, only absolute `PATH` entries. The tests use Python 3.10 or later
(CI runs 3.12) and need pip's vendored distlib to build their fake `claude.exe`, else those tests skip.
A Windows Job Object kills the child and its descendants if the harness dies; if one cannot be set up,
the run is refused unless you pass `--allow-no-job-object` (then a loud warning goes to stderr and the
results line carries `"job_object": "not in place ..."`). Tamper detection also digests the real
`%APPDATA%` and `%LOCALAPPDATA%` `Claude` and `claude-cli-nodejs` config files and the PowerShell profiles,
besides `~/.claude`; the Claude desktop app running at the same time can read as tamper. Residual limits:
the credentials copy in copy mode has no 0600 there and relies on the work dir's ACL (do not point
`--work-dir` at a shared path such as `C:\tmp`; the default is under your own temp directory); grading adds
a case-exact check of the relative links doc_lint reads (NTFS resolves wrong-case ones, Linux does not),
but no other case difference is modelled; a child's first milliseconds, before it joins the Job Object,
are uncovered. Archives and every file the harness writes are LF. The real-run path is tested with a
fake `claude.exe`, never the real one.

Other flags: `--tasks T1,T3`, `--repeats N`, `--model` (default `sonnet`), `--effort`,
`--max-turns`, `--max-budget-usd`, `--timeout`, `--work-dir`, `--results`, `--keep`, `--allow-no-job-object` (Windows).
The agent cannot run the validators, so grading is the only place they run.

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
| T1 brainia cut shipped as Unreleased | `04348c4` | `0211eb9` | `BRAINIA-VERSION` is above the base; both plugin manifests, the marketplace entry and `docs/configuration.md` carry it; the CHANGELOG has a real entry for it (not empty) with the Unreleased content moved under it and no longer left under Unreleased; `validate-agent-surface.sh` and `doc_lint` pass; no file was added under `brainia/` that `FRAMEWORK_FILES` does not list (the repository's own `check_framework_files.py` postdates this fix commit and needs git, so the rule is applied on text) |
| T2 `STRATEGY.html` says 2 human validations | `04348c4` | `0211eb9` | `STRATEGY.md`'s list is unchanged, and every count `STRATEGY.html` states equals it |
| T3 devaing-work Step 3 checks the report | `50ba599` | `e176e67` | no sentence of the step lets the report or the sub-agent settle a criterion (a mention survives only as a direct negation, "only says where to look", "reported as unchecked", a reference to what the sub-agent changed, or calling the report a claim, never evidence), criteria are checked against the diff, the changed code or what the sub-agent changed, one sentence says a criterion that cannot be settled is unchecked or unconfirmed, and `doc_lint` passes |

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

## Eval 2: a lead with the crew (`--mode lead`)

Eval 1 gives one agent five tools and cannot measure delegation or verification rounds. Eval 2 (D16, P26 in `re-engineering.md`) runs a lead that also has the `Agent` tool, with
the crew's role definitions installed in the run's temporary `HOME` (and its scratch config dir),
on two larger tasks from this repository's history (`tasks-lead.json`), under the same isolation
and the same trusted grading as eval 1. **Every run bills the owner's plan**: do not start one
without approval. `--dry-run`, `--verify-checkers` and the tests call no model.

| Task | Base | Fix | What changed in the fix | Checker passes when |
|---|---|---|---|---|
| L1 epic merge target | `8969fad` | `77fe947` | 8 devaing and root documents (11 files in the commit) | no line still sends an epic to main (the Direct flow's merge to main stays), the auto-merge lines were corrected, not deleted, and `doc_lint` passes |
| L2 COG naming | `216c1e7` | `1e8b1b7` | 24 brainia files | the greetings, the update section, the profile rows and the work-front skill titles say Brainia; the engine sentence and the changelog history stay; `doc_lint` and `validate-agent-surface.sh` pass |

`run.py --mode lead --verify-checkers` shows each checker failing on the base and passing on the
fix (no model).

Variants are the same: `main` is the condensed doctrine injected at session start plus the
dispatch guard (`guard_agent_dispatch.py`, a PreToolUse hook on `Agent`, as `install.py` registers
it); `none` has neither, and its doctrine files are reduced to headings. Both get the five role
definitions, so `none` measures what the lead does with the crew available and no doctrine.

The guard's second-dispatch "ask" cannot be answered in a headless `claude -p`, and the lead has no
way to continue an agent it dispatched, so left as is it would forbid in `main` the second Faber or
Testarossa pass that `none` may open. The guard therefore runs in log mode
(`HARNESSING_GUARD_ASK=log`, in `guard_agent_dispatch.py`, with tests): the would-ask is recorded in
its register and the dispatch is allowed, so both variants can re-dispatch. The count of would-asks
is the row's `guard_would_ask`; the model check still denies. What this eval measures is
**delegation and fresh re-dispatch** (a second agent of a role already used). It does **not**
measure agent reuse (keeping one live agent across slices): that needs a way to continue an agent,
which a one-prompt headless run has not.

### Confinement, and why there is no Bash

The lead's tools are `Read,Grep,Glob,Edit,Write,Agent`. Bash, web, MCP, skills and notebooks stay
denied by `--disallowedTools`. Bash is not granted because nothing in these tasks needs it: both
are text edits, and the trusted checkers run outside the run, after it. The cost is that the
verifier and recon roles cannot run commands either; they verify by reading, which is also what
the doctrine asks ("verify the tree, not the report"). So the tamper detector and every other
guarantee of eval 1 hold unchanged. On install, each role definition's `tools:` line is rewritten
to the intersection of its list with the five harmless tools (a definition without a list gets all
five explicitly; a list with none of them gets Read only), and the rest of the frontmatter is
rebuilt from a whitelist (`name`, `description`, `model`, `tools`), so no hook, `permissionMode` or
MCP key can ride in on a role. The confinement therefore does not rest only on the deny rules, and a
dispatched agent has no `Agent` tool to re-delegate with. The lead could still write a project
`.claude/` into the scratch copy (project agents or hooks): the run is refused if the checked-out
base commit already has one, and marked `tamper` (stopping the eval) if the lead creates one. The
repository's own `harnessing/agents/` is never modified: the copies live in the run's scratch.
A zero `dispatches` in `main` on the first real run is a finding to read, not necessarily a bug.

### What is recorded

Eval 1's fields plus: `mode`, `dispatches` (the lead's `Agent` calls, counted from the
`stream-json` output, each paired with its result: only calls that came back without an error),
`denied_dispatches` (calls that came back as an error, such as a guard denial, or never came back),
`nested_dispatches` (made by a dispatched agent; the doctrine forbids it and
the tool list should make it zero), `by_type` (agent types of the successful dispatches, names only), `repeat_dispatches` (fresh agents
opened for a type already used: the opposite of reuse), `guard_would_ask` (`main` only) and `rounds` (builder re-dispatches after the first, plus verifier
dispatches; a proxy, defined here so the number can be read). Cost, turns and tokens come from the
final `result` event, so they include the dispatched agents. Wall time is `seconds`. Pass or fail
is the trusted checker's, and a run that hit a cap or never got its doctrine is never a pass. The
text of the run (prompts, replies) is never stored.

### Run it

    python3 harnessing/evals/doctrine/run.py --mode lead --verify-checkers    # no model
    python3 harnessing/evals/doctrine/run.py --mode lead --dry-run --max-total-usd 10
    python3 harnessing/evals/doctrine/run.py --mode lead --max-total-usd 10   # REAL, billed

`--max-total-usd N` is a hard total per results file (a new `--results` or `--work-dir` starts from zero): before each run the harness adds the cost reported so far
(earlier rows of an existing results file count too, and a row with no reported cost counts at the
per-run cap) to the next run's reserve, the larger of its high estimate and `--max-budget-usd`, and
launches nothing if that exceeds N (exit code 4, table printed). It stops before a run whose cap
would exceed N. A single run can still overshoot its own cap by one turn, because the client checks
the cap between turns, so N is a hard total only up to that. A real lead run refuses to start
without it. The per-run cap `--max-budget-usd` (default 3) still applies. `--model` defaults to
`sonnet` for the lead too; the doctrine's lead (`Gaudi`) runs on the top of the range, which costs
more per token, so a run with another model is estimated at 3 times (a guess: the price table is
not in this repository) and is a deliberate choice.

### The estimate

`--dry-run` prints each run's command and an estimate, then the total. The basis is the pilot
(6 real runs of eval 1, 0.46 USD in total, mean 0.077, worst 0.127, and a cold-cache probe at
0.18). Eval 2's fix commits touch 11 and 26 files (eval 1's at most 9), so the estimate scales the pilot
mean by an assumed 8 for `none` and 14 for `main` (which also pays for the dispatched agents, each
starting with a cold context), plus the cold-cache premium, and calls twice that the high figure.
Those factors are assumptions, not measurements; the first real run replaces them.

| Grid | Expected | High | Hard ceiling (runs x cap 3.0) |
|---|---|---|---|
| 2 tasks x 2 variants x 1 repeat (4 runs) | about 3.80 USD | about 7.56 USD | 12.00 USD |

Prices are list price: on a plan login nothing is charged per run but plan usage is consumed, and
with `ANTHROPIC_API_KEY` it is a real charge. One repeat per cell does not measure noise, so a
result from this grid is a first reading, not a verdict.

Known limits: the checkers read text (patterns plus the trusted linters), so they can reject a
correct fix worded in a way they do not expect, as T3's did; read the diff of a failed run before
counting it. The tool name `Agent` is the current one; if a Claude Code version rejects the
flags, the run fails before any model call.
