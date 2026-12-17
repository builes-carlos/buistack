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
the harness does not run anything from the copy, and grading never does (next paragraph; the one exception is
task L3, below). The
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

**One exception: L3 (a code task, eval 3).** Grading `L3` has to run the agent's code, because what it grades is
behaviour. Until it existed nothing of the agent's tree was ever executed; this is the narrowest version of the
exception, and every other task keeps the guarantee above unchanged. Only one file is ever loaded, the agent's
`devaing/scripts/gate/doc_lint.py`, by a test that does not come from the agent (the fix commit's own
`test_doc_lint.py`, and a driver with extra cases in `checks.py`, whose verdict is a nonce line and not an exit code), in the throwaway copy, in the same sanitized environment as
above, with `-I`, a per-command timeout and the phase budget. Before anything is executed a static check
(`checks._static_gate`, `ast`, the file is parsed and never run) rejects the file if it imports anything the base
version does not import, uses dynamic execution or attribute tricks the base does not use (`eval`, `exec`, `compile`,
`__import__`, `importlib`, `getattr` and its kin, dunder attributes, a match statement, a module attribute outside the base's
own use and the public `re` and `html` API), calls a method that writes, runs or removes something, or opens a file
for more than reading; a rejected file is a failed run with the reason in `check_detail`, never a crash. The file is
copied alone into an empty directory next to the trusted test, so a planted sibling `html.py`, `re.py`, `json.py` or
`conftest.py` of the agent's tree is not on any path and has no effect (tests prove it). The check is a filter and not
a sandbox: it narrows what the file can do, and the real bounds are that the agent can only read and edit, the
environment, the timeout and the throwaway directory.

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
`--max-turns`, `--max-budget-usd`, `--timeout`, `--work-dir`, `--results`, `--keep`, `--allow-no-job-object` (Windows);
and, for `--mode lead` only, eval 3's `--delegate`, `--crew-efforts`, `--crew-roles` and `--save-stream`.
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
(`HARNESSING_GUARD_ASK=log`, in `guard_agent_dispatch.py`, with tests; set in the run's environment, not as a
`VAR=x` prefix on the hook command, which PowerShell cannot run and Claude Code may use for hooks on Windows;
a test runs both hook commands through PowerShell): the would-ask is recorded in
its register and the dispatch is allowed, so both variants can re-dispatch. The count of would-asks
is the row's `guard_would_ask`; the model check still denies. What this eval measures is
**delegation and fresh re-dispatch** (a second agent of a role already used). It does **not**
measure agent reuse (keeping one live agent across slices): that needs a way to continue an agent,
which a one-prompt headless run has not.

### Confinement, and why there is no Bash

The lead's tools are `Read,Grep,Glob,Edit,Write,Agent`. Bash, web, MCP, skills and notebooks stay
denied by `--disallowedTools`. Bash is not granted because nothing in these tasks needs it: L1 and L2
are text edits, L3's code is graded by running it after the run (see the exception under Confinement), and the trusted
checkers run outside the run, after it. The cost is that the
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
per-run cap) to the next run's reserve, which is `--max-budget-usd` (the per-run cap: the only bound on
what a run can spend, so the total stays a hard total), and launches nothing if that exceeds N (exit code
4, table printed). The estimate does not enter the reserve. It stops before a run whose cap
would exceed N. A single run can still overshoot its own cap by one turn, because the client checks
the cap between turns, so N is a hard total only up to that. A real lead run refuses to start
without it. The per-run cap `--max-budget-usd` (default 3) still applies. `--model` defaults to
`sonnet` for the lead too; the doctrine's lead (`Gaudi`) runs on the top of the range, which costs
more per token, so a run with another model is estimated at 3 times (a guess: the price table is
not in this repository) and is a deliberate choice.

### The estimate

`--dry-run` prints each run's command and an estimate, then the total. Single mode (eval 1) is based on
the pilot (6 real runs, 0.46 USD in total, mean 0.077, worst 0.127, and a cold-cache probe at 0.18).
Lead mode is based on **eval 2's four real runs** (sonnet lead, the crew installed, no dispatches in any of
them), which replaced the factors it first guessed: L1 0.23 (`main`) and 0.27 (`none`), L2 0.15 and 0.13 USD
per run. High is twice expected, a margin and not a bound (the bound is the per-run cap). The dry run prints
this basis line. Eval 2's own grid is then:

| Grid | Expected | High | Hard ceiling (runs x cap 3.0) |
|---|---|---|---|
| 2 tasks x 2 variants x 1 repeat (4 runs) | 0.78 USD | 1.56 USD | 12.00 USD |

Prices are list price: on a plan login nothing is charged per run but plan usage is consumed, and
with `ANTHROPIC_API_KEY` it is a real charge. One repeat per cell does not measure noise, so a
result from this grid is a first reading, not a verdict.

Known limits: the checkers read text (patterns plus the trusted linters), so they can reject a
correct fix worded in a way they do not expect, as T3's did; read the diff of a failed run before
counting it. The tool name `Agent` is the current one; if a Claude Code version rejects the
flags, the run fails before any model call.

## Eval 3: delegation instructed, and the crew's effort (`--mode lead` with `--delegate` and `--crew-efforts`)

Eval 2 never saw a dispatch (0 in the four runs), so it measured nothing about delegation, and role effort
could not have varied anyway: the role definitions are rebuilt from a whitelist, so an `effort:` line never
reached a run, and `--effort` sets only the lead's. Eval 3 is what D15 in `re-engineering.md` needs: the
question "which `effort` should each role in `harnessing/agents/` carry, once it is dispatched?", asked by
making the lead delegate instead of hoping it will, and by making the role's effort a grid axis. Same
isolation, same trusted grading and same cost rules as eval 2: **every real run bills the owner's plan, and
needs his approval**. `--dry-run`, `--verify-checkers` and the tests call no model.

**What it measures:** per crew-effort setting, that each dispatched agent ran and how big the platform counts it (its per-task total, not output tokens and not work), the run's cost per model (the crew's own output and thinking only with a lead on another model), turns
and seconds, and whether the trusted checker passes; plus what the lead itself passed to the dispatch (see
the row fields). **What it does not measure:** agent reuse (D14), which needs a way to continue an agent that a
one-prompt headless run has not; quality beyond what the checkers read (read the kept diffs, `--keep`); the
effective effort a dispatched agent ran at, which this harness cannot observe (compare the crew model's output and thinking tokens in
`model_usage` across settings for evidence); and any verdict, with the repeats the budget allows. The decision rule and the results belong
in `re-engineering.md`, not here.

### The crew-effort axis

`--crew-efforts` is a comma list of settings. The grid is written to one results file, so `--max-total-usd`
caps the whole of it. With a single setting (eval 1, eval 2, or an axis of one) the order is what it always
was: tasks, then variants, then repeats. With several settings it runs repeats outermost, then tasks, then
variants, and the crew-effort settings innermost. A **block** is one full set of settings for one (repeat, task, variant), so
every prefix of the grid made of whole blocks has each setting equally often, and a cap that stops the grid
early leaves a comparison instead of one task's first settings. The harness never starts part of a block: before
a block it requires what is spent plus the reserve of every run in the block to fit under `--max-total-usd`,
else it stops there (exit code 4). A setting is:

| Setting | Effect on the installed crew |
|---|---|
| `unset` (the default) | no `effort:` line on any role: eval 2's behaviour |
| `low`, `medium`, `high`, `xhigh`, `max` | that level on the roles of `--crew-roles` (default `faber,testarossa`, the two `--delegate` dispatches); every other role gets no line |
| `faber=low+testarossa=max` | role=level pairs joined by `+`, each role once, any role of `harnessing/agents/`; the rest get no line |

Settings are normalised by effect: one level on exactly the `--crew-roles` roles is labelled by that level
however it was written (`low` and `faber=low+testarossa=low` are the same setting, and naming both is a usage
error), and anything else is its role=level pairs sorted by role.

Only those levels and the crew's own role names are accepted (anything else is a usage error before anything
runs), and `sandbox_agent_def` itself refuses a level outside the list, so nothing else can ride in through
the axis. The line is written into the run's scratch `HOME` and config dir, never into the repository.

An `effort:` that a role definition in the repository already carries is handled deliberately: it is always
dropped (the whitelist never copied it), the axis alone decides, and the row's `crew_source_effort` records
which roles had one and what it was (`{}` today: no definition carries one, and a test says so). A scratch
directory for a setting other than `unset` is named `<task>-<variant>-ce-<setting>-<repeat>`.

### Delegation instructed: `--delegate`

Appends this fixed text to the lead's prompt, and nothing else changes (a test compares the bytes):

> How to work on this: do not edit any file yourself. Delegate the building to the `faber` agent (the Agent
> tool, subagent_type faber), giving it the whole task. When it reports back, delegate the final check against
> the task to the `testarossa` agent (subagent_type testarossa). If testarossa finds a defect, send it back to
> faber. Then say what was done.

The text is `DELEGATE_NOTE` in `run.py`. It is an instruction, not enforcement: the lead still has `Edit` and
`Write`, so the row's `lead_edits` says whether it obeyed. The `main` variant's dispatch guard (log mode) and
the model check still apply.

### The probe, `LP`

`tasks-lead.json` holds a cheap third task, `LP`: T2 (`STRATEGY.html` says 2 validations, `STRATEGY.md` lists
five) with T2's prompt, base, fix and checker, one file to edit. It is marked `"probe": true`, so it runs only
when named (`--tasks LP`) and the default lead grid stays eval 2's two tasks; `--verify-checkers` includes it.
It exists to answer one question before the larger grid is paid for: does this Claude Code build honour an
`effort:` line in an agent definition at all? Force a dispatch with `--delegate`, run `--crew-efforts low,max`,
and compare the crew model's `output` and `thinking` tokens in `model_usage` between the two (run the lead on
another model than the crew's, `--model opus` as in the line below, or the crew's tokens cannot be told from the
lead's: see "What a dispatch shows"). The dispatches' `total_tokens` in `dispatch_detail` is not a measure of work
and is not part of this comparison; it only shows that the faber dispatch ran. A clear gap is evidence it does; no gap is weak evidence it does not (one small task is noisy: use
`--repeats`), and a dispatch whose `effort` field is not null was overridden by the lead and says nothing
about the definition.

### The code task, `L3`

Eval 3's first measurement (L1 and L2 and the probe are all text edits: on L1, crew effort `low` passed 2 of 2 and
cost the crew 54% less than `high`, which says nothing about writing code, most of what a builder does). `L3` is
a code change from this repository's history: commit `998ea19` on base `0538a16` (`devaing/scripts/gate/doc_lint.py`,
`github_slug`: inline code in a heading keeps its literal text, and an HTML tag whose quoted attribute contains `>`
is one tag; `test_doc_lint.py` did not exist at the base). The prompt is the symptom as an outside review would
report it plus the required behaviour and what must not change; it names the function, not the fix, the regular
expressions or the tests, and tells the agent that the grader loads the file and refuses a new import or dynamic code.

It is marked `"named_only": true`, so it runs only when named (`--tasks L3`), as `LP` does with `"probe": true`:
the default lead grid stays L1 and L2, with the same runs and cost as before, and `--verify-checkers` includes it.

Checker `t6` (`checks.check_t6`, exception described under Confinement) passes when the agent's `doc_lint.py` passes
the static gate, the fix commit's own `test_doc_lint.py` (slug cases and link checking end to end) and `T6_DRIVER`
in `checks.py`: a few cases that follow from the prompt, each confirmed to pass on the fix commit (a code span
delimited by several backticks, an entity, underscores or link syntax inside a span next to real emphasis outside
it, two spans, a real tag outside a span next to a tag inside one, a single-quoted attribute holding `>`, a
self-closing tag, and three things the base already did that must stay). It grades behaviour, not the reference's
shape; `test_checks.py` runs a differently written implementation through it. It fails on the base, and a fix of
only one of the two defects fails.

**Limit: the agents cannot run the code they write.** Like every run of this harness they have Read, Grep, Glob,
Edit and Write and no Bash (the prompt says so and asks them to work the regular expressions through by hand). L3
therefore measures code written and checked by reading, not a build-test-fix loop, which is how a real builder
works and is not measured here; a result on it says what crew effort does to careful reading and writing of a small
change, and one task of this size cannot say more. Its first four runs cost 0.37 and 0.67 USD with
the crew at `low`, 1.46 and 1.32 at `high`; the dry run still prices it at the mean of eval 2's four (see the
estimate), which is too low. **The checker passing is not the whole grade:** one `low` fix it passed hangs on an
unclosed tag with many quoted pairs, so read the kept diffs and try odd input by hand (results in
`re-engineering.md`, session 4).

### What a dispatch shows (new row fields, lead mode)

| Field | Meaning |
|---|---|
| `crew_effort` | the axis setting's label: `unset`, a level, or `faber=high+testarossa=max` |
| `crew_effort_roles` | the level each role actually got (`{}` for `unset`) |
| `crew_source_effort` | roles whose definition in the repository carries an `effort:` (dropped and replaced by the axis), with its value, or `other` if it is not a level |
| `delegate` | whether `--delegate`'s note was appended |
| `effort_arg` | the lead's own `--effort`, or null |
| `dispatch_detail` | one object per successful dispatch, in the order issued: `subagent_type`, `model` and `effort` (what the lead passed in the Agent call, null when it passed none; `subagent_type` is an installed role, a built-in agent or `other`, `model` a known alias or a `claude-*` id or `other`, `effort` a level or `other`: never free text), then what the platform reported for that task in its last `task_progress` / `task_notification` event, matched to the Agent call by `tool_use_id`: `status`, `total_tokens`, `tool_uses`, `duration_ms` (null when no such event came; the notification's figures stand over any progress event, whatever order they arrive in, and a notification without `usage` keeps the progress totals already seen). **`total_tokens` is the task's whole token total as the platform counts it, input side included. It is not output tokens and is not a measure of work done**; use it to see that a dispatch ran and how big it was |
| `agent_total_tokens` | the sum of the `total_tokens` that are known, null if none is; same caveat |
| `model_usage` | from the `result` event's `modelUsage`, per model id (a known alias or `claude-*` id, anything else pooled as `other`): `input`, `output`, `thinking`, `cache_read`, `cache_write` tokens and `cost_usd`. Numbers only. `modelUsage` is split by model, not by agent: **it tells the lead from the crew only when they run on different models.** The harness default, `--model sonnet`, is also the crew's model (`faber` and `testarossa` are on `sonnet`), and then the lead's output and thinking are added to the crew's in one `sonnet` entry; the harness prints a warning when a crew-effort axis runs with the lead on a model the varied roles also use. With the lead on another model (`--model opus`) the crew model's `output` and `thinking` are the closest thing to its work, and its `cost_usd` is the crew's cost. `faber` and `testarossa` are pooled together in any case (same model, one entry): the entry is the crew, not one role. |
| `subagent_stats` | `spawned`, `completed`, `failed` from the `result` event's `subagent_stats`, null when absent |
| `lead_effort_overrides`, `lead_model_overrides` | how many successful dispatches carried an `effort` or `model` from the lead (a lead-passed effort overrides the definition's, so such a row does not measure the axis) |
| `lead_edits` | `Edit` and `Write` calls made by the lead itself |
| `refused_dispatches`, `unanswered_dispatches` | the lead's Agent calls whose `tool_result` came back with `is_error` (a guard denial, a bad type, a failed call), and those that got no `tool_result` at all; `denied_dispatches` stays their sum, as in eval 2 |

**`--forward-subagent-text` is always passed in lead mode** (`claude --help`, 2.1.312: "Forward subagent text and
thinking blocks as assistant/user messages with parent_tool_use_id set"), so a kept `--save-stream` shows what
a dispatched agent did. No figure in the row is taken from those messages, and their text is never stored.

**Where the numbers come from, and what they are not.** Per dispatch, from the `system` events
`task_progress` and `task_notification`, whose `tool_use_id` is the lead's Agent call and whose `usage` holds
`total_tokens`, `tool_uses` and `duration_ms` (they are running totals: the last progress event stands until the notification, whose figures are the task's
and are never overwritten by a later progress event; a notification without `usage` erases nothing). Per run, from the `result` event: `modelUsage` per model and `subagent_stats`. The `usage` of
the per-message `assistant` events is deliberately not used: it is a streaming snapshot of a message still
being written (3, 4, 7, 16 ... and the real count only on the closing block), so summing or maxing it
undercounted a dispatch's output by about 4.5 times on the first real stream. A `null` in `total_tokens` or an
empty `model_usage` on a real run means the build's event shape changed, and is the finding. The table adds a
`crew` column (when any row has a setting other than `unset`), a `dlg` column (when any row used `--delegate`)
and, when either of those shows, `agent_tok`, the mean of `agent_total_tokens`: the platform's per-task total
(input side included), not output tokens, so it shows that crew work happened and how big it was and must not
be compared across settings as if it were effort-sensitive output. Compare `model_usage` for that. `n/a` means the
cell has no task total: an older row from before these fields, or a run in which no task event reported one. A
table of eval 2 rows is unchanged.

**Before the first run.** With a crew-effort axis, every role the axis names is checked up front: a definition
with no frontmatter, or an unterminated one, stops the whole grid before anything is launched, not in the
middle of it.

### Diagnosing a run: `--save-stream`

The results hold names and numbers only, so a run that ends strangely (the first real probe: one Agent call
that never came back, then a stop) cannot be explained from its row. `--save-stream` (lead mode, and it
**refuses to run without `--keep`**) writes the run's raw `stream-json` to `<run dir>/stream.jsonl`, passed
through the same `redact()` as everything else (auth values and anything token-shaped become `[redacted]`).
**It stores the run's text**: the prompts, the lead's and the subagents' replies, tool inputs. It is for
diagnosis only, lives in the local scratch directory beside the kept `repo/` and `base/`, and is never copied
into the results file. Delete the run directory when done.

### The estimate, and the reserve

The basis is eval 2's four real runs (above), per task and variant, so the estimate follows the task and the
variant, not a size guess. `LP`, the probe, has no lead run of its own and takes the pilot's T2 (0.041 USD
`main`, 0.042 `none`); a task with no entry takes the mean of eval 2's four. On top, all assumptions and none
measured (no run has dispatched anything yet):

- `--delegate` doubles the run: the dispatched agents each start with a cold context.
- A crew-effort setting multiplies the run by the factor of the highest level in it: `low` and `medium` 1.0,
  `high` 1.2, `xhigh` 1.5, `max` 2.0 (more thinking, more output). It is applied to the whole run although the
  lead is not affected, and `low` is credited with no saving, so the total stays an upper bound.
- `--model opus` for the lead is priced at 3 times Sonnet, applied to the whole run although `faber` and
  `testarossa` run on their definitions' own model (Sonnet): again an upper bound. The price table is not in
  this repository; 3 is a guess that errs high.
- High is twice expected.

`--dry-run` prints each run's estimate, the total, the hard ceiling (runs x per-run cap), then how many runs
`--max-total-usd` lets launch (in whole blocks), a `WARNING` if that is fewer than the grid has, and last the
basis and these assumptions next to the numbers.

**The reserve is the per-run cap, not the estimate.** Before a run the harness holds back what that run could
still spend. The only bound on that is `--max-budget-usd` (the client enforces it, up to one turn of
overshoot), so that is the reserve. Reserving the high estimate instead (the earlier rule, `max(high, cap)`)
holds back money a run cannot spend whenever the estimate is above the cap, and stops runs for nothing;
reserving `min(high, cap)` is right above the cap but, below it, makes a prediction the bound of the total: with
estimates rebased on four runs and a guessed delegation factor, a run that cost more than twice its estimate
would push the total past N, which is supposed to be hard. The price of the cap-only rule is that
`--max-total-usd` buys fewer runs than the estimates alone would suggest, and the dry run says when that is the
limit ("the reserve, not the estimate, is what limits the count") and what `--max-budget-usd` would launch
them all: lowering it is the owner's choice, and a run that then costs more than the cap is cut by it
(`budget` status, never a pass).

### Keeping the runs

`--keep` keeps each run's directory except `config` (so never credentials): `repo/` (what the lead left) and
`base/` (the pristine base commit), so `diff -r base repo` (or `git diff --no-index`) shows what changed, and
`home/.claude/agents/` shows the exact crew, effort lines included, that the run had. The stream itself is not
kept (it holds the prompts and replies; the results are names and numbers only). A test covers it in lead mode,
with the credentials copy.

### The environment cannot override the axis

`CLAUDE_CODE_EFFORT_LEVEL` and `CLAUDE_CODE_SUBAGENT_EFFORT` would override an agent definition's `effort:`.
Neither is in `PASS_ENV` or `PASS_ENV_WINDOWS` (the child's environment is built from those lists, not
inherited), and `BLOCKED_ENV` removes them even if a list ever grows one. Tests set both in the harness's own
environment and check that the fake `claude` does not receive them, on the POSIX and the Windows branch.

### Run it (Windows, PowerShell, from the repo root; `python` if `py -3` is not the one that works)

No model is called by any of these:

    py -3 harnessing\evals\doctrine\run.py --mode lead --verify-checkers
    py -3 harnessing\evals\doctrine\run.py --mode lead --tasks LP --variants main --crew-efforts low,max --repeats 2 --model opus --delegate --max-budget-usd 1.5 --max-total-usd 6 --results "$env:TEMP\eval3-probe.jsonl" --dry-run
    py -3 harnessing\evals\doctrine\run.py --mode lead --tasks L1,L2 --variants main --crew-efforts unset,low,high --repeats 2 --model opus --delegate --keep --max-budget-usd 2.5 --max-total-usd 20 --results "$env:TEMP\eval3-results.jsonl" --dry-run
    py -3 harnessing\evals\doctrine\run.py --mode lead --tasks L3 --variants main --crew-efforts low,high --repeats 2 --model opus --delegate --keep --timeout 1800 --max-budget-usd 2.5 --max-total-usd 10 --results "$env:TEMP\eval3-l3.jsonl" --dry-run

Sizing the two together: every run is reserved at `--max-budget-usd`, and a block of settings does not start
unless all its reserves fit, so `--max-total-usd` of at least (runs x `--max-budget-usd`) always launches the
whole grid, and less can still do (the dry run says how many launch) when runs cost less than their cap. The
probe's 4 runs at 1.5 need 6; the grid's 12 runs at 2.5 need 30 for a guarantee, and 20 launches all 12 at the
estimated costs (about 14.60). A cap below what a run really costs cuts that run (`budget` status, never a
pass): the highest high estimate in the grid is printed by the dry run when the cap limits the count. The L3 line
uses 10, which is 4 runs x 2.5: the dry run with 8 also launches all four at the estimated costs (about 5.02), but
a second block starts only if the first spent 3.00 or less. A test runs the three README dry-run lines and
checks that each launches every run.

The real probe is the same second line without `--dry-run`, with `$env:CLAUDE_CODE_OAUTH_TOKEN` set as in the
first-time steps above; the real grid likewise. Read either with `--summarize "$env:TEMP\eval3-probe.jsonl"`.
On Linux or macOS the same lines work with `python3` and `/tmp/...` paths.
