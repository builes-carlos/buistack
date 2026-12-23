---
name: devaing-init
description: Initialize a new devaing project OR show current status if already initialized. Reads CONTEXT.md first to detect existing setup before doing anything else. Use when starting a new project or re-running setup. Invoked with /devaing-init and a project name, or /devaing-init alone (uses current folder name).
---

# devaing-init

**Execute these steps in order. Do not skip or reorder.**

**Step A.** Use the Read tool to read `CONTEXT.md` if it exists. Do not output any text yet.

**Step A2 — Legacy pending sweep (mandatory, every run).** Before evaluating CONTEXT.md, check whether pending work is sitting in other agent-context files and never made it into the single source of truth.

```bash
for f in CLAUDE.md CLAUDE.local.md AGENTS.md; do
  [ -f "$f" ] && echo "found: $f"
done
```

For each file found, read it and extract pending items: `TODO`/`FIXME`/`PENDING`/"pendiente" markers, entries under a "Known limitations"/"Limitaciones conocidas" or "Next phase backlog"/"Backlog"/"Roadmap" section that are not marked done, unchecked `- [ ]` checkboxes, and phrases like "falta", "por hacer", "temporal", "deuda técnica", "deferred", "not yet implemented". Do not count anything already marked complete/done/resolved.

Compare each extracted item against `CONTEXT.md`'s `## Known limitations` and `## Next phase backlog` sections (if it exists and is populated). An item is **orphaned** if it does not already appear there, even paraphrased.

Store the orphaned list as `<orphaned-pendings>` (empty if none, or if none of the three files exist).

**Items found in `CLAUDE.local.md` never go into `CONTEXT.md` on their own.** That file holds what the project's collaborators must not read (and, when no vault is installed, the project's private knowledge), while `CONTEXT.md` is committed. Keep those items out of `<orphaned-pendings>`: store them as `<local-pendings>` and show them to the user at the end of the run, one line each, saying they stay where they are unless the user moves one. Never copy their text into a committed file yourself.

**What happens to `<orphaned-pendings>` depends on the path taken below:**
- Paths that write CONTEXT.md fresh (Step 1b, RE-scan-3): fold `<orphaned-pendings>` directly into that write's `## Known limitations` / `## Next phase backlog` sections. Do not lose them.
- Path where CONTEXT.md is already populated and devaing is already initialized (Step C): do not silently proceed if `<orphaned-pendings>` is non-empty — see the added sub-step inside Step C below.

**Step B — Content evaluation.** Determine the quality of CONTEXT.md:

CONTEXT.md is **populated** when ALL of these hold:
- `## Project` has a real sentence (not the placeholder `> One sentence describing...` or empty)
- `## Architecture` has non-placeholder content
- `## Domain glossary` has at least one table row with actual terms

CONTEXT.md is **template** if it exists but fails any of the above. CONTEXT.md is **absent** if it does not exist.

**Step B2 — Code detection.** Check whether the working directory already has source code:

```bash
git ls-files | grep -vE "^(CONTEXT|AGENTS|\.devaing|docs/|README|\.github|\.gitignore)" | wc -l
```

Code is **present** when the count is > 5 OR any of `package.json`, `pyproject.toml`, `requirements.txt`, `Cargo.toml`, `go.mod` exist at the project root.

**Step B3 — .devaing.md validity check.** Two things first, on a project that already has the file:

- An earlier version kept `prod_db_url:` in it, the production database URL with its password, and this skill commits the file. If `grep -s '^prod_db_url:' .devaing.md` finds the line, stop here until it is gone: ask the person to delete it, or to let you, and to change the password if the file was ever pushed with it.
- Note which of these files already have uncommitted changes, before you write anything. Those changes are the person's:

```bash
git status --porcelain -- CLAUDE.md AGENTS.md CHECKPOINTS.md .devaing.md 2>/dev/null | cut -c4- \
  | tee "$(git rev-parse --git-dir)/devaing-before"
```

Then run:

```bash
grep -q "^granularity:" .devaing.md 2>/dev/null && \
grep -q "^project:" .devaing.md 2>/dev/null && \
grep -q "^prototyper:" .devaing.md 2>/dev/null && echo "valid" || echo "invalid"
```

`.devaing.md` is **valid** when all three fields are present. **Invalid or absent** otherwise.

If it is invalid because a field is missing, and `CONTEXT.md` exists, the project is already set up: complete the file instead of setting the project up again, which would rewrite `CONTEXT.md` and its phases. Ask for `granularity` or `prototyper` with its question from Step 0, and get `project` as in Step 4b (`<owner>` and `<name>` as in Step 2). Add only the missing lines. It is valid from then on.

**State detection matrix:**

| `.devaing.md` valid and CONTEXT.md exists | Code present | Action |
|---|---|---|
| Yes | — | **Step C** — already initialized |
| No | Yes | **Step D-RE** — existing project (vibe-coded or first run) |
| No | No | **Step D** — greenfield |

CONTEXT.md quality is irrelevant when `.devaing.md` is absent — a vibe-coded project may have a populated CONTEXT.md that was created manually or by a prior AI session. The canonical devaing marker is `.devaing.md` with its three machine-readable fields.

**Step C — Already initialized.** Do the following, then stop:

1. **Refresh what devaing wrote, on every run.** The copies in `.devaing/skills/` are what Codex, Aider or Cursor execute, so an old copy keeps doing what an old version did. Run Step 7b-portable, Step 3 (`AGENTS.md`: it only adds the devaing section when it is missing) and Step 3b below. Then update the sentences earlier versions wrote, only where they still appear word for word. If the project rewrote one, leave it and name it in the output:

   - `AGENTS.md`: `Each issue is implemented in an isolated worktree. Never implement multiple issues in the same working tree simultaneously.` becomes the branch paragraph under `### Execution` in Step 3.
   - `AGENTS.md`: the paragraph that starts ``**Guardrail:** If the user asks to implement a feature or fix without invoking `/devaing-work`, do not implement it directly.`` becomes the `**Guardrail:**` paragraph in Step 3.
   - `AGENTS.md`: `After each PR merges, human QA verifies product behavior. Findings become new GitHub issues.` becomes the first paragraph under `### QA` in Step 3.
   - `CHECKPOINTS.md`: `No direct work commits on main outside merges from epic/* or hotfix/*` becomes `No direct work commits on main outside merges from phase-* or hotfix/*`.
   - `.devaing.md`: in the `subagent_cli:` line, `claude-sonnet-4-6` becomes `sonnet`.

   Commit only these files, on the branch that is checked out:

```bash
BEFORE="$(git rev-parse --git-dir)/devaing-before"   # written in Step B3
CHANGED=$(git status --porcelain -uall -- .devaing/skills .devaing/AGENTS.md CLAUDE.md AGENTS.md CHECKPOINTS.md .devaing.md \
  | cut -c4- | grep -vxF -f "$BEFORE")
# the password check of Step B3, once more, because this is what commits
grep -qs '^prod_db_url:' .devaing.md && CHANGED=$(echo "$CHANGED" | grep -vxF '.devaing.md')
echo "$CHANGED"
if [ -n "$CHANGED" ]; then
  git add -- $CHANGED
  git commit -m "chore: refresh devaing's files in the project" -- $CHANGED
  if [ "$(git rev-list --count '@{upstream}..HEAD' 2>/dev/null)" = 1 ]; then git push
  else echo "Committed, not pushed: this branch has other commits of yours that are not on the remote."; fi
fi
```

   Say which files stayed out of the commit because they already had changes, and leave those to the person. If something changed, output one line: `Refreshed on <branch>: <files>.` Other open branches keep their old copies until they merge this one or this skill runs on them. If this machine's devaing is older than the copies, the refresh takes them back: when the list is a surprise, update devaing and run this again.

   Two more things an earlier version may have left:

   - **The phase's scope.** Revisions used to be committed on whatever branch was checked out. If a phase is live, compare its row in `git show origin/main:CONTEXT.md` and in `git show origin/phase-<N>:CONTEXT.md`. If `main` lists an epic that the phase's branch does not, and that epic has open issues, show both and ask which list is right. Without open issues it is an epic that a revision dropped: `main` keeps the old row until the phase ships. The skills read the phase's branch, so write the answer there (`git checkout phase-<N> && git pull`), commit, push, and return to the branch you were on.
   - **The `prod` branch.** If `git ls-remote --heads origin prod` prints nothing, ask before creating it: a deploy target that watches `prod` deploys on that push. It starts from what production runs, the last ship if there is one: `git push origin "$(git tag --list 'ship/*' --sort=-creatordate | head -1 | grep . || echo origin/main)^{commit}:refs/heads/prod"`.

1b. **Orphaned pendings gate.** If `<orphaned-pendings>` from Step A2 is non-empty, do not proceed silently:

```
⚠️  Pendientes encontrados fuera de CONTEXT.md (en <file list from Step A2>):

  - [origen: <file>] <pending item>
  - [origen: <file>] <pending item>
  ...

Estos no están reflejados en CONTEXT.md ## Known limitations / ## Next phase backlog.

  1. Migrar ahora a CONTEXT.md
  2. Ignorar (ya se manejan en otro lado — issues, memoria, etc.)
```

Wait for response. If `1`: edit CONTEXT.md surgically to add each item to the appropriate section (Known limitations for bugs/deferred problems, Next phase backlog for deferred features), then commit: `git add CONTEXT.md && git commit -m "docs: migrate orphaned pendings into CONTEXT.md"`. If `2`: continue without modifying CONTEXT.md, but say "N pendientes legacy detectados, no migrados por decisión del usuario".

If `<orphaned-pendings>` is empty, skip this sub-step entirely — do not mention it.

1c. **Enforcement gate offer (once).** Skip entirely if `.devaing.md` already has a line starting with `enforcement:` — the project was already asked, respect whatever was chosen (`gate` or `off`), do not re-ask on every re-run.

Otherwise this project predates the gate feature. Resolve the same placeholders Step 2 resolves (`<owner>` via `gh api user --jq '.login'`, `<branch>` via `git branch --show-current`, `<name>` via `gh repo view --json name --jq '.name'` or the current directory), then run **Step 6b — devaing gate (optional)** below exactly as written (same questions, same file writes). Once it completes, append the resulting `enforcement: gate` or `enforcement: off` line to the existing `.devaing.md`, immediately after its `subagent_cli:` line — a surgical edit, not a rewrite of the file:

```bash
FILES=".devaing.md"
[ -e .github/workflows/devaing-gate.yml ] && FILES="$FILES .devaing/gate .github/workflows/devaing-gate.yml"
grep -qs '^prod_db_url:' .devaing.md && echo "STOP: Step B3, the password is still in .devaing.md" || {
  git add -- $FILES
  git commit -m "feat: add devaing enforcement gate" -- $FILES
  if [ "$(git rev-list --count '@{upstream}..HEAD' 2>/dev/null)" = 1 ]; then git push
  else echo "Committed, not pushed: this branch has other commits that are not on the remote."; fi
}
```

2. **Show the state.** Invoke `devaing-director` with the `Skill` tool (without that tool, read `.devaing/skills/director.md` and execute it), and stop here. It works out where the phase stands and what comes next, whether there is a phase or not.

**Step D — Greenfield project.** Resolve the project name (argument or `basename "$PWD"`). Output the welcome message below, then continue to Step 0:

```
╔══════════════════════════════════════════════════════════════╗
║  devaing-init: <name>                                       ║
╚══════════════════════════════════════════════════════════════╝

Let's set up your project so it's ready to build, step by step.

Here's what's going to happen:

  1. Capture what you're building (problem + vision)
  2. Set up the repo, CI, and project files
  3. Then: /devaing-phase-def to define Phase 1 (epics, prototype, tasks)

When we're done, your project is wired up and ready to define.
```

**Step D-RE — Existing project.** Resolve the project name (argument or `basename "$PWD"`). Output:

```
╔══════════════════════════════════════════════════════════════╗
║  devaing-init: <name>                                       ║
╚══════════════════════════════════════════════════════════════╝

Existing project detected. I'll scan the codebase to build context,
then validate my findings with you before setting up the framework.

Here's what's going to happen:

  1. Scan the codebase and summarize what I find
  2. Validate with you — correct anything wrong or missing
  3. Deep interview — business context, decisions, constraints
  4. Validate dev environment
  5. Set up the repo and project files
  6. Define the first phase together

When we're done, your project is ready to continue building.
```

Set a flag `<re_flow> = true` to enable RE-specific sub-steps later.

Continue to Steps 0, 0b, 0c and 0d as normal, then run **Step RE-scan** before continuing to Step 2.

## Step 0 — Working style

Skip if `.devaing.md` is valid (Step B3): take both values from it.

```
Question 1 of 2 — How detailed should the tasks be?

  1. Broad    — 2-4 tasks per feature area. Move fast. Great for MVPs.
  2. Balanced — 3-6 tasks per feature area. One task = one concrete user action.
  3. Detailed — 6-12 tasks per feature area. Every edge case covered.
```

Wait for response. Store as `<granularity>`.

```
Question 2 of 2 — Who generates the prototype?

  1. Claude     — Built-in prototype skill. No setup needed.
  2. Stitch     — Google Stitch via MCP. Better visual quality.
                  Requires a free account at stitch.withgoogle.com.
  3. Other MCP  — Any design tool you have configured as an MCP server.
```

Wait for response. Store as `<prototyper>`.

If `<prototyper>` is **Other MCP**, ask:

```
MCP tool name? (e.g., mcp__figma__generate_screen)
```

Wait. Store as `<prototyper_tool>`.

```
Briefly describe what it expects and returns:
(e.g., "Call with epic_name and description. Returns a URL.")
```

Wait. Store as `<prototyper_instructions>`.

## Step 0b — Stitch MCP setup

Skip if `<prototyper>` is not `Stitch`.

The real availability test is whether any `mcp__stitch__*` tool is accessible in the current session. Do not go by `claude mcp list`: a server registered after this session started is listed and still not usable here.

If any `mcp__stitch__*` tool is accessible: skip to the next step.

Otherwise, output and wait:

```
Stitch MCP is not connected. How would you like to proceed?

  1. Set up Stitch now (requires restart)
  2. Use Claude for prototyping instead
```

- If 2: change `<prototyper>` to `Claude`, continue to the next step.
- If 1: output the following, then stop:

```
Steps to connect Stitch:

  1. Create a free account: stitch.withgoogle.com
  2. Generate an API key: Settings → API Keys → New key
  3. In a terminal (the key stays in your own Claude Code configuration,
     do not paste it in this chat):

     claude mcp add --transport http --scope user stitch \
       https://stitch.googleapis.com/mcp --header "X-Goog-Api-Key: <your-key>"

  4. Restart Claude Code.

Re-run /devaing-init when you're back.
```

## Step 0c — Third-party skill availability

`<harnessing>` is harnessing's folder: the one above the folder `~/.buistack/doctrine-path` names, or the highest version under `~/.claude/plugins/cache/*/harnessing/`. With neither, say that devaing requires harnessing, give `python harnessing/install.py` from a buistack clone, and go on without notes, interviewing one question at a time.

The third-party skills devaing uses run under one rule, `<harnessing>/README.md`, "Third-party skills": read it. Check once here and reuse the result.

**`grill-me`.** Used in Step 1b and RE-scan-2b. Store as `<grillme-status>`. When it is absent, the interview at each site below is that section's own text.

**Review plugin (`compound-engineering`).** Backs `ce-code-review` (referenced in the AGENTS.md written in Step 3), and `ce-adversarial-reviewer` / `ce-data-integrity-guardian` (used by `devaing-work`, which re-checks live rather than trusting a stale flag from init). Checked here, before Step 3, because Step 3 needs the answer:

```bash
claude plugin list 2>/dev/null | grep -q "compound-engineering" && echo present || echo absent
```

Store as `<ce-plugin-status>`. - **present:** the AGENTS.md written in Step 3 points at `/ce-code-review`.
- **absent:** the AGENTS.md written in Step 3 points at a manual review checklist instead. Note "compound-engineering not installed — code review and devaing-work use the built-in fallback" in the final report.

## Step 0d: What the notes already say

Find the person's vault as `<harnessing>/structure/README.md`, "The person's notes", says, and read what it holds on this project: its row in `map.md` (by folder or name), its hub and its `todo.md`. Store as `<notes-context>`; it is empty with no vault or no row, and then say nothing about it.

With something there, ask only what it does not answer, in the seed question, the interviews and the RE questions alike; tell the person what you took from the notes and from which file, so they can correct it; and give it to the interview as already known. This skill writes nothing to the vault.

`CONTEXT.md` and every other committed file take only what the project's collaborators may read. Partners, ownership, the position toward a client and anything about a person stay in the notes. When in doubt, ask before writing it.

## Step 1b — Product discovery (greenfield only)

Skip entirely if `<re_flow>` is true (RE scan will capture context in RE-scan-2b).

**Scope:** this discovery captures the product — what it is, who it's for, what problem it solves. It does NOT define Phase 1. Phase 1 scope is defined later in `/devaing-phase-def`, which runs its own grill-me focused on what to build first.

First, check GitHub auth before the discovery session starts:

```bash
gh auth status 2>/dev/null
```

If not authenticated, stop: "Run `gh auth login` before continuing. Then re-run `/devaing-init`."

Ask the seed question, unless `<notes-context>` already answers it (then take `<seed>` from there):

```
¿Qué hace esta app a alto nivel?
```

Wait for response. Store as `<seed>`. If the answer is vague (one word, or no mention of who the users are or what problem it solves), ask up to 2 follow-up questions — one at a time, stop as soon as enough context is gathered:

1. "¿Para quién es?"
2. "¿Qué problema específico resuelve?"

Append any follow-up answers to `<seed>`.

If this session already runs on the most capable model the person can pick in `/model`, there is nothing to switch to: set `<model_upgraded> = false` and go on. Otherwise show the model upgrade prompt before the interview:

```
╔══════════════════════════════════════════════════════════════╗
║         MODEL UPGRADE RECOMMENDED                           ║
╠══════════════════════════════════════════════════════════════╣
║  Discovery works better with a more capable model.          ║
╚══════════════════════════════════════════════════════════════╝

To switch: /model — then come back and answer below.

Did you switch to a more capable model?
  y — yes, switched
  n — no, continuing as-is
```

Wait for response. If `y`: set `<model_upgraded> = true`. If `n`: set `<model_upgraded> = false`.

If `<grillme-status>` is present, invoke `grill-me` with:

> "I'm setting up a new project called <name>. Here's what I know so far: <seed>.
>
> Granularity: <granularity>. Calibrate question depth: Broad = 3-5 focused questions covering problem, user, and core scope. Balanced = 6-10 questions adding constraints and key flows. Detailed = go deep on every persona, edge case, and technical constraint.
>
> Now capture it properly: what is this, who is it for, what problem does it solve, what are the key constraints, what's out of scope? Ask targeted questions based on what you already know — do not repeat what I already answered."

If `<grillme-status>` is absent, run the interview inline instead, covering the same ground: what this is, who it's for, what problem it solves, key constraints, what's out of scope. Calibrate depth to `<granularity>` the same way.

Run until the user signals done. Store all context as `<discovery-context>`.

Write CONTEXT.md immediately from discovery (do not leave it blank):

```markdown
# Context

## Project

<one sentence describing what this project does and for whom, from discovery>

## Domain glossary

| Term | Definition |
|------|------------|
| <term from discovery> | <definition> |

## Architecture

> To be defined during Phase 1. Stack TBD.

## Key constraints

<constraints from discovery — legal, technical, business>

## Known limitations

> Problems we are aware of and consciously not fixing yet.
> Format: what the problem is | why it's deferred | what would trigger the fix | operational guidance for the current state.

<if `<orphaned-pendings>` from Step A2 is non-empty, add one row per item here, phrased as: what the problem is | why it's deferred (best guess from source file, or "carried over from <file>, reason not specified") | what would trigger the fix | operational guidance>

## Phases

| Phase | Name | Status | Epics |
|-------|------|--------|-------|

## Next phase backlog

> Epics identified but deferred to future phases.
> Format: Phase N — Epic name — one-line description

<if `<orphaned-pendings>` includes deferred features/epics rather than bugs/limitations, list them here instead, in this format>
```

If `<model_upgraded>` is true, show the downgrade prompt before continuing:

```
╔══════════════════════════════════════════════════════════════╗
║         MODEL DOWNGRADE SUGGESTED                           ║
╠══════════════════════════════════════════════════════════════╣
║  Discovery complete. You can switch back to a lighter model. ║
╚══════════════════════════════════════════════════════════════╝

To switch: /model

Type 'continue' when ready.
```

## Step RE-scan — Codebase reverse engineering (D-RE flow only)

Skip this entire section if `<re_flow>` is not set.

If this session already runs on the most capable model the person can pick in `/model`, there is nothing to switch to: set `<model_upgraded> = false` and go on. Otherwise, before starting, show the model upgrade prompt (the RE scan and the grill-me that follow both benefit from a more capable model):

```
╔══════════════════════════════════════════════════════════════╗
║         MODEL UPGRADE RECOMMENDED                           ║
╠══════════════════════════════════════════════════════════════╣
║  Discovery works better with a more capable model.          ║
╚══════════════════════════════════════════════════════════════╝

To switch: /model — then come back and answer below.

Did you switch to a more capable model?
  y — yes, switched
  n — no, continuing as-is
```

Wait for response. If `y`: set `<model_upgraded> = true`. If `n`: set `<model_upgraded> = false`.

### RE-scan-1: Read the codebase

Do all of the following silently — no output until RE-scan-2:

1. **Stack detection**: read `package.json`, `pyproject.toml`, `requirements.txt`, `Cargo.toml`, `go.mod`, or similar files at the root. Note language, framework, key dependencies.
2. **Structure**: run `git ls-files`. Identify main source directories, entry points (e.g., `src/index.ts`, `app/main.py`), model/schema files, route/controller files.
3. **Deep read**: read up to 5 key files in this priority order: data models/schemas first, then main router or app entry point, then any `README.md`. Skip test files, lock files, and generated files.

### RE-scan-2: Present findings and validate

```
Here's what I found in <name>:

**What it does**: <one-sentence description inferred from the code>
**Stack**: <framework + language + key dependencies>
**Main entities**: <entity1>, <entity2>, ...
**Key flows**: <flow1>, <flow2>
**Architecture**: <brief description of structure and how components connect>

Is this accurate? What's wrong, missing, or outdated?
```

Wait for response. Store as `<re-corrections>`.

For each correction where the user says something is wrong, deprecated, or no longer used: mark it as a `<contradiction>` (what the code shows vs. what the user reported).

Then ask:

```
A few things the code can't tell me:
<ask only those `<notes-context>` does not answer>

1. Who are the primary users of this system?
2. What business rules are most important that aren't obvious from the code?
3. Any constraints I should know about (legal, performance, integrations, third-party limits)?
4. What bugs or mistakes have you already seen repeated in this codebase?
   (patterns that looked plausible but were wrong — for docs/agents/conventions-and-gotchas.md)
```

Wait for response. Store as `<re-validation>`. Store Q4 answers separately as `<re-antipatterns>`.

Then output:

```
---
Technical scan complete.

Next: a business context interview. It covers different ground: why this
was built, the decisions made, what's deferred and where it's going.
---
```

### RE-scan-2b: Business context — grill-me

If `<grillme-status>` (from Step 0c) is present, invoke `grill-me` with the RE scan as context:

> "I've analyzed the codebase for <name>. Here's what I found: <RE summary from RE-scan-2>.
>
> Granularity: <granularity>. Calibrate question depth: Broad = 3-5 focused questions. Balanced = 6-10 questions. Detailed = go deep on every decision, constraint, and deferred work.
>
> Now I need to understand the business side: why this exists, who uses it, what decisions shaped it, what's broken or deferred, and where it's going. Ask targeted questions based on what the codebase already reveals."

If `<grillme-status>` is absent, run the interview inline instead, using the RE summary as its starting context: why the project exists, who uses it, what decisions shaped it, what's broken or deferred, and where it's going.

Run until the user signals done. Store responses as `<re-business-context>`.

If `<model_upgraded>` is true, show the downgrade prompt before continuing:

```
╔══════════════════════════════════════════════════════════════╗
║         MODEL DOWNGRADE SUGGESTED                           ║
╠══════════════════════════════════════════════════════════════╣
║  Discovery complete. You can switch back to a lighter model. ║
╚══════════════════════════════════════════════════════════════╝

To switch: /model

Type 'continue' when ready.
```

Integrate into CONTEXT.md in RE-scan-3.

### RE-scan-3: Write CONTEXT.md

Write `CONTEXT.md` at the project root, combining RE findings, corrections, and validation answers:

```markdown
# Context

## Project

<description from RE findings + re-corrections>

## Domain glossary

| Term | Definition |
|------|------------|
| <entity> | <inferred definition, corrected if applicable> |

## Architecture

<stack + structure from RE + re-corrections>

## Key constraints

<constraints from RE scan + re-validation answers>

## Known limitations

> Problems we are aware of and consciously not fixing yet.
> Format: what the problem is | why it's deferred | what would trigger the fix | operational guidance for the current state.

<if `<orphaned-pendings>` from Step A2 is non-empty, add one row per item here — this is the primary place legacy CLAUDE.md/AGENTS.md pendings land, since RE-scan runs on projects most likely to have accumulated them. Phrase each as: what the problem is | why it's deferred (best guess from source file, or "carried over from <file>, reason not specified") | what would trigger the fix | operational guidance>

## Phases

| Phase | Name | Status | Epics |
|-------|------|--------|-------|
| 1 | Pre-devaing | Complete | Existing codebase |

## Next phase backlog

> Epics identified but deferred to future phases.
> Format: Phase N — Epic name — one-line description

<if `<orphaned-pendings>` includes deferred features/epics rather than bugs/limitations, list them here instead, in this format>
```

**`<re-antipatterns>`:** if non-empty, keep only the entries that pass the admission filter (not discoverable by reading the code, generalizes past one component, the obvious approach is wrong) and tell the user which ones you left out. Append those not already there to `docs/agents/conventions-and-gotchas.md`, creating it as in Step 3 (docs/agents/ files) if absent. Never write them to CLAUDE.md or AGENTS.md, which load every session. Leave any existing `## Tactical anti-patterns` or `## Conventions & gotchas` section where it is; moving it needs the user's agreement.

```markdown
- **<name>**: <wrong pattern> → <correct pattern>. [Why: <reason>]
```

The Phase 1 "Pre-devaing / Complete" entry represents everything built before devaing was introduced. This leaves the project in a state where `/devaing-phase-def` can define the next phase, and `/devaing-ship` can deploy what exists.

Store `<contradictions>` for Step 4c.

## Step 2 — Auth and working directory

### Auth check

```bash
gh auth status 2>/dev/null
```

If not authenticated, stop: "Run `gh auth login` before continuing."

```bash
gh api user --jq '.login'
```

Store result as `<owner>`.

### State detection matrix

```bash
test -d <name> && echo "local_exists"
basename "$PWD"
gh repo view <owner>/<name> --json name 2>/dev/null && echo "remote_exists"
```

| Local dir exists | Is current dir | Remote exists | Action |
|-----------------|----------------|---------------|--------|
| Yes | Yes | — | Work here, skip repo creation |
| Yes | No | — | `cd <name>`, skip repo creation |
| No | — | Yes | `gh repo clone <owner>/<name>`, then `cd <name>` |
| No | — | No | `gh repo create <name> --private --clone`, then `cd <name>` |

All subsequent steps run from inside `<name>/`.

### Detect current branch

```bash
git branch --show-current
```

Store as `<branch>`. Default to `main` if empty.

## Step 3 — AGENTS.md

If `AGENTS.md` exists, check whether the devaing execution section is present:

```bash
grep -q "devaing-work" AGENTS.md && echo "devaing_present" || echo "devaing_missing"
```

If `devaing_missing`: append the devaing sections below. If absent entirely: create from scratch with the full content below.

```markdown
## Agent skills

### Issue tracker

Issues live in GitHub Issues for this repo. See `docs/agents/issue-tracker.md`.

### Triage labels

Default canonical labels (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.

### Execution

Full workflow: `.devaing/skills/` (readable by any agent or runtime; `.devaing/AGENTS.md` maps each command to its file). Project config: `.devaing.md`.

Issues are implemented one at a time, on their epic's branch (`epic/<slug>`), in the current folder. To work on two epics at once, give each one its own git worktree.

Claude Code: `/devaing-work #N`

**Guardrail:** If the user asks to implement a feature or fix without invoking `/devaing-work`, do it through `/devaing-work`, in its Direct lane. Create an issue first only when another session or another person will continue the work.

<if `.devaing.md` has `enforcement: gate`, include:>
**Gate:** `.github/workflows/devaing-gate.yml` checks CONTEXT.md sync, migration numbering, and documentation lint on every push/PR — this is a backstop for changes that don't go through `/devaing-work`, not a replacement for it. It doesn't change what you do here.

### Review

Before opening a PR, run a code review in a fresh context (not the implementation context).

<if `<ce-plugin-status>` is present:>
Claude Code: `/ce-code-review`, or the built-in `/code-review`. Its cloud version, `/code-review ultra`, can use paid credits, so only the person starts it.
<if `<ce-plugin-status>` is absent:>
compound-engineering is not installed here. Review the diff yourself in a fresh context against four lenses: correctness (logic errors, edge cases, error handling), test coverage (gaps, weak assertions, missing edge cases), maintainability (coupling, dead code, naming), and this file's own conventions. Flag anything uncertain instead of merging past it. `claude plugin install compound-engineering` re-enables `/ce-code-review` later.

### QA

Human QA happens when a phase is complete, on its `phase-<n>` branch, before `/devaing-ship`. Direct work is checked right after its PR merges. Findings become new GitHub issues.

Claude Code: `/devaing-phase-revise` (adjust phase or add new feature area), `/devaing-bug "description"`

### CONTEXT.md

After each issue closes, evaluate whether domain knowledge, architecture, constraints, or glossary changed. Update `CONTEXT.md` accordingly and commit. It is the single source of truth — keep it alive.

## Critical Patterns

> Not prose — for each pattern easy to misuse, show the wrong snippet and the correct one.
```

When appending to an existing file, add only the sections from `### Execution` onward, and leave out `## Critical Patterns` if `AGENTS.md` or `CLAUDE.md` already has it.

In every case (new, appended, or devaing already present): if `AGENTS.md` does not mention `conventions-and-gotchas.md`, append one line, never a duplicate: `Traps found while working: docs/agents/conventions-and-gotchas.md (read on demand, before changing unfamiliar code).`

## Step 3b — CLAUDE.md

Claude Code reads `AGENTS.md` on its own only when there is no `CLAUDE.md` or `CLAUDE.local.md` in the project folder or in any folder above it. So the project carries a `CLAUDE.md` that imports it and holds nothing else: a rule written there is one the other runtimes never see.

```bash
grep -qs "@AGENTS.md" CLAUDE.md && echo "ok" || { test -f CLAUDE.md && echo "import_missing" || echo "missing"; }
```

- `ok`: nothing to do.
- `missing`: create `CLAUDE.md`:

```markdown
# CLAUDE.md (<name>)

Only a shell: the project's instructions are in the file below, readable by any agent.

@AGENTS.md
```

- `import_missing`: add a line with `@AGENTS.md` after its title, change nothing else, and say so in the final report. If git does not track that file (`git ls-files CLAUDE.md` prints nothing), it is private: leave it out of the commits of this skill and say so.

## Step 3 — docs/agents/ files

Check each file independently. Only write files that do not already exist.

**`docs/agents/issue-tracker.md`** (skip if exists):

```markdown
# Issue tracker: GitHub

Issues for this repo live as GitHub issues. Use the `gh` CLI for all operations.

## Conventions

- **Create an issue**: `gh issue create --title "..." --body "..." --milestone "..."`
- **Read an issue**: `gh issue view <number> --comments`
- **List issues**: `gh issue list --state open --limit 1000 --json number,title,body,labels,milestone`
- **Comment**: `gh issue comment <number> --body "..."`
- **Labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Close**: `gh issue close <number> --comment "..."`

## When a skill says "publish to the issue tracker"

Create a GitHub issue assigned to the relevant milestone.

## When a skill says "fetch the relevant ticket"

Run `gh issue view <number> --comments`.
```

**`docs/agents/triage-labels.md`** (skip if exists):

```markdown
# Triage Labels

| Label | Meaning |
|-------|---------|
| `needs-triage` | Needs evaluation |
| `needs-info` | Waiting on reporter |
| `ready-for-agent` | Fully specified, agent can take it |
| `ready-for-human` | Requires human decision |
| `wontfix` | Will not be actioned |
```

**`docs/agents/domain.md`** (skip if exists):

```markdown
# Domain Docs

Before exploring the codebase, read:

- `CONTEXT.md` at the repo root
- `docs/adr/` — ADRs that touch the code area you're working in

Use the vocabulary from `CONTEXT.md`. Flag any contradiction with existing ADRs instead of silently overriding.
```

**`docs/agents/conventions-and-gotchas.md`** (skip if exists; read on demand, so it costs nothing in a session that never opens it):

```markdown
# Conventions & gotchas

Traps found while working. An entry is admitted only if all three hold: not discoverable by reading the code, generalizes past one component, the obvious approach is wrong.

<!-- - **<name>**: <wrong pattern> → <correct pattern>. [Why: <reason>] -->
```

## Step 4 — GitHub labels

Run unconditionally (`--force` makes each call idempotent):

```bash
gh label create "needs-triage"    --color "e4e669" --description "Needs evaluation" --force
gh label create "needs-info"      --color "0075ca" --description "Waiting on reporter" --force
gh label create "ready-for-agent" --color "d73a4a" --description "Agent can take this" --force
gh label create "ready-for-human" --color "008672" --description "Requires human decision" --force
gh label create "wontfix"         --color "ffffff" --description "Will not be actioned" --force
```

## Step 4b — GitHub Project

Check if a project named `<name>` already exists:

```bash
gh project list --owner <owner> --format json --jq '.projects[] | select(.title == "<name>") | .number'
```

If found, store as `<project-number>` and skip creation.

Otherwise create it:

```bash
gh project create --owner <owner> --title "<name>" --format json --jq '.number'
```

Store result as `<project-number>`.

Link the project to the repo so issues appear automatically:

```bash
gh project link <project-number> --owner <owner> --repo <owner>/<name>
```

## Step 4c — Contradiction issues (D-RE flow only)

Skip if `<re_flow>` is not set or `<contradictions>` is empty.

For each contradiction, create a GitHub issue:

```bash
gh issue create \
  --title "<short description of the discrepancy>" \
  --label "needs-triage" \
  --body "$(cat <<'EOF'
## What the code shows

<what the RE scan found>

## What was reported

<what the user corrected>

## Proposed action

<cleanup, removal, documentation update, or fix — to be confirmed by a human>
EOF
)"
```

After all contradiction issues are created, output:

```
⚠️  Found <N> discrepanc(ies) between the codebase and your corrections:

  #N — <title>
  ...

These are marked needs-triage. Review them during phase definition or address them with /devaing-bug.
```

## Step 5 — Review plugin

Already detected in Step 0c as `<ce-plugin-status>`, and already applied to the AGENTS.md written in Step 3. Nothing to do here beyond carrying the result into the final report — `devaing-work` re-checks live when it needs `ce-adversarial-reviewer` or `ce-data-integrity-guardian`, rather than trusting a flag from init time.

## Step 6 — CI workflow

Skip if `.github/workflows/ci.yml` already exists.

Otherwise, infer the stack from the project root (look for `package.json`, `requirements.txt`, `pyproject.toml`, `Cargo.toml`, `go.mod`) and create the appropriate workflow replacing `<branch>`:

**Node.js / TypeScript** (`package.json` present):

```yaml
name: CI

on:
  push:
    branches: [<branch>]
  pull_request:
    branches: [<branch>]

jobs:
  ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
          cache: 'npm'
      - run: npm ci
      - run: npm run typecheck
      - run: npm run lint
      - run: npm test
```

**Python** (`requirements.txt` or `pyproject.toml` present, no `package.json`):

```yaml
name: CI

on:
  push:
    branches: [<branch>]
  pull_request:
    branches: [<branch>]

jobs:
  ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: pytest
```

**Unknown stack** — skip CI creation, note "ci.yml pendiente (stack no detectado)" in the final report.

## Step 6b — devaing gate (optional)

Instruction (a rule in AGENTS.md, a step inside a skill) is not enforcement — it's skipped the moment a change doesn't go through the skill that carries it. The gate is the backstop: it runs in CI, with no agent session present, and catches drift regardless of how the change landed.

Always ask, never enable silently — the follow-up step touches branch protection, a repo-wide setting:

```
¿Activar el gate de docs-sync (CONTEXT.md), colisión de migraciones y lint de
documentación en este repo? Esto instala .github/workflows/devaing-gate.yml y,
si confirmás, lo marca como required check en main vía branch protection.
(y/n, default n)
```

If `n`: skip to Step 7b and write `enforcement: off`.

If `y`:

1. Locate the devaing checkout these skills were installed from. It is the `devaing/`
   directory of a buistack clone. Resolve it from `$DEVAING_REPO` if set, otherwise ask
   the user for the path once. Store as `<devaing-repo>`.

2. Copy the checker scripts into the target repo:

```bash
mkdir -p .devaing/gate
cp <devaing-repo>/scripts/gate/feed_gate.py .devaing/gate/feed_gate.py
cp <devaing-repo>/scripts/gate/migration_collision.py .devaing/gate/migration_collision.py
cp <devaing-repo>/scripts/gate/doc_lint.py .devaing/gate/doc_lint.py
```

3. Write `.github/workflows/devaing-gate.yml`, replacing `<branch>`:

```yaml
name: devaing-gate

on:
  push:
    branches: [<branch>]
  pull_request:
    branches: [<branch>]

jobs:
  gate:
    runs-on: ubuntu-latest
    env:
      DEVAING_GATE_BRANCH: <branch>
      DEVAING_GATE_BASE_SHA: ${{ github.event.before }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: "3.x"
      - name: Docs-sync feed gate
        run: python3 .devaing/gate/feed_gate.py
      - name: Migration numbering collision
        run: python3 .devaing/gate/migration_collision.py
      - name: Documentation lint
        run: python3 .devaing/gate/doc_lint.py
```

The documentation lint always checks that every relative link and its `#anchor` resolves, and that a quoted section bound to a markdown document (`the "X" section of README.md`) is a heading of it, with no configuration required. A project that wants the parent-link, lane-trace, or EARS rules adds `.devaing/gate/doc_lint.json`. The script's own docstring carries the schema.

4. Ask a **second, separate** confirmation before touching branch protection (installing the workflow and making `main` un-mergeable without it passing are different blast radii):

```
¿Marcar devaing-gate como required check en <branch>? Esto puede bloquear
pushes/PRs de cualquier colaborador hasta que el gate pase. (y/n, default n)
```

If confirmed:

```bash
gh api repos/<owner>/<name>/branches/<branch>/protection \
  --method PUT \
  --field required_status_checks='{"strict":true,"contexts":["gate"]}' \
  --field enforce_admins=false \
  --field required_pull_request_reviews=null \
  --field restrictions=null
```

If this fails (e.g. branch protection needs a paid plan on a private repo): note "gate instalado, required check pendiente (manual)" in the final report and continue — do not stop the flow over it.

## Step 7b — .devaing.md

Skip if `.devaing.md` already exists AND was valid (passed the B3 check). If it exists but was invalid, overwrite it.

Otherwise write `.devaing.md` at the project root:

```markdown
# devaing workflow

tracking: GitHub
granularity: <granularity>
prototyper: <prototyper>
project: <project-number>
subagent_cli: claude -p --model sonnet
enforcement: <gate|off>

Runtime-agnostic config. For Claude Code, use the `/devaing-*` skills directly. Any other runtime follows `.devaing/skills/<name>.md`; `.devaing/AGENTS.md` maps each command to its file.

`subagent_cli` is the command a runtime other than Claude Code launches an agent with. How it is used, permissions included, is in harnessing's `doctrine/dispatch.md`.

`enforcement: gate` means `.github/workflows/devaing-gate.yml` is installed and checks CONTEXT.md sync, migration numbering, and documentation lint on every push/PR — see `.devaing/gate/*.py`. `enforcement: off` means those stay instruction only (the skill steps still write CONTEXT.md, but nothing outside a skill session catches a change that skips them).
```

## Step 7b-portable — Portable skills layer

Write the skill bodies to `.devaing/skills/`. This enables other LLMs (Codex, Aider, Cursor) to follow the same workflow by reading these files. They are copies, so every run overwrites them: a project's own rules go in `AGENTS.md`, never in them.

```bash
mkdir -p .devaing/skills
```

Copy body.md files from the installed skill location to the project:

```bash
# installed with install.sh, or as a Claude Code plugin
SKILL_DIR="$HOME/.claude/skills"
[ -f "$SKILL_DIR/devaing-work/body.md" ] || \
  SKILL_DIR=$(ls -dt "$HOME"/.claude/plugins/cache/*/devaing/*/skills 2>/dev/null | head -1)
for skill in work phase-def phase-revise ship bug help director; do
  cp "$SKILL_DIR/devaing-$skill/body.md" ".devaing/skills/$skill.md" || echo "NOT COPIED: $skill"
done
```

Write `.devaing/AGENTS.md` for non-Claude Code agents:

```bash
cat > .devaing/AGENTS.md << 'EOF'
# devaing project

This project uses the devaing workflow. When the user invokes a devaing command,
read and execute the corresponding file in `.devaing/skills/`.

| Command | File |
|---------|------|
| devaing-work / implement issue | `.devaing/skills/work.md` |
| devaing-ship / deploy | `.devaing/skills/ship.md` |
| devaing-phase-def / define phase | `.devaing/skills/phase-def.md` |
| devaing-phase-revise / adjust phase | `.devaing/skills/phase-revise.md` |
| devaing-bug / report bug | `.devaing/skills/bug.md` |
| devaing-director / project state + orchestrator | `.devaing/skills/director.md` |
| devaing-help / framework reference | `.devaing/skills/help.md` |

Each skill file is self-contained markdown with bash commands. Follow it literally.

devaing requires harnessing. Agents are launched as its `doctrine/dispatch.md` says, with the command
in the `subagent_cli` field of `.devaing.md`.
EOF
```

If a skill was not copied, name it in the output: its copy in the project is missing or old. Do not stop.

## Step 7c — CHECKPOINTS.md

Skip if `CHECKPOINTS.md` already exists at the project root.

Otherwise write it:

```markdown
# Checkpoints — Health audit

> Objective criteria for project health. devaing-director audits these on every run.
> Run manually when returning to a project after a long break.

## C1 — Setup integrity
- [ ] CONTEXT.md exists at project root with populated ## Project section
- [ ] .devaing.md exists with fields: granularity, project, prototyper
- [ ] AGENTS.md contains devaing execution section (references devaing-work), and CLAUDE.md imports it
- [ ] .devaing/skills/ contains all skill body files, the same as the installed ones

## C2 — Phase coherence
- [ ] At most one phase has status "In Progress" in CONTEXT.md ## Phases
- [ ] No closed GitHub milestone has open issues

## C3 — Epic coherence
- [ ] All open GitHub issues are assigned to a milestone (no orphans)

## C4 — Branch coherence
- [ ] prod branch exists (created by devaing-init, only updated by devaing-ship)
- [ ] No direct work commits on main outside merges from phase-* or hotfix/*

## C5 — Documentation coherence
- [ ] If a phase is In Progress, at least one GitHub milestone is open
- [ ] CONTEXT_ARCHIVE.md exists if any phase has been shipped

## C6 — Context size
- [ ] CONTEXT.md is under 200 lines
      (if not: move feature implementation details to docs/features/<slug>.md)
```

## Step 7d — Dev environment validation

Skip this step if `<re_flow>` is false (greenfield — no code exists yet to validate; the user validates the dev environment after Phase 1 scaffolds the project).

**For `<re_flow>` projects** (existing codebase): run these checks silently. Stop only if a check fails; continue without output if all pass.

**Check 1 — .env:**

```bash
test -f .env && echo "ok" || echo "missing"
```

If missing: stop with "`.env` is missing. Create it and fill in required vars, then re-run `/devaing-init`."

**Check 2 — DB connection:**

For Prisma projects:

```bash
npx prisma db pull 2>&1 | head -20
```

If output contains "error" (case-insensitive) or exit is non-zero: stop with the error output and "Check `DATABASE_URL` in `.env` and confirm the DB is reachable."

For Python/SQLAlchemy or other ORMs: run an equivalent quick connection test if inferable from the stack.

**Check 3 — Code compiles (Node/TypeScript only):**

```bash
npx tsc --noEmit 2>&1 | tail -20
```

If exit non-zero: stop with the error output and "Fix typecheck errors before continuing."

If all checks pass: continue to the next step without prompting the user.


## Step 7e — Seeds infrastructure

Skip if `<re_flow>` is false (greenfield — stack not known until phase-def runs; seeds will be set up when the first epic with reference data is implemented).

Check if seeds infrastructure already exists:

```bash
ls prisma/seeds/ 2>/dev/null || ls db/seeds/ 2>/dev/null || ls scripts/seeds/ 2>/dev/null
```

If found: skip this step.

Otherwise, infer the seeds directory from the stack in CONTEXT.md `## Architecture`:
- Prisma (Node): `prisma/seeds/`
- Alembic (Python): `db/seeds/`
- Other ORM or raw SQL: `db/seeds/`

Create the seeds directory and a baseline runner:

**For Prisma projects**, add to `schema.prisma`:

```prisma
model SeedMigration {
  id        String   @id
  executedAt DateTime @default(now())
}
```

Create `prisma/seeds/runner.ts`:

```typescript
import { PrismaClient } from '@prisma/client'
import fs from 'fs'
import path from 'path'

const prisma = new PrismaClient()

async function runSeeds() {
  const seedsDir = path.join(__dirname)
  const files = fs.readdirSync(seedsDir)
    .filter(f => f.endsWith('.ts') && f !== 'runner.ts')
    .sort()

  for (const file of files) {
    const id = file.replace('.ts', '')
    const existing = await prisma.seedMigration.findUnique({ where: { id } })
    if (existing) continue

    console.log(`Running seed: ${file}`)
    const seed = await import(path.join(seedsDir, file))
    await seed.default(prisma)
    await prisma.seedMigration.create({ data: { id } })
    console.log(`  Done: ${file}`)
  }
}

runSeeds().finally(() => prisma.$disconnect())
```

Add to `package.json` scripts:
```json
"seed": "ts-node prisma/seeds/runner.ts"
```

Run the migration to create the tracking table in dev:

```bash
npx prisma migrate dev --name add_seed_migrations
```

If exit code is non-zero: stop and report the full output. Otherwise continue.

**For Python/Alembic projects**, create `db/seeds/runner.py` with equivalent logic using the project's ORM.

**For other stacks**, create `db/seeds/runner.<ext>` following the same pattern: read executed seeds from `_seed_migrations` table, run pending files in order, mark each executed.

Create a migration to add the `_seed_migrations` table if not using Prisma (where it's managed via `schema.prisma`).

## Step 7f — Operational skills

Ask:

```
Which project-specific operations will you repeat most? (select any, or skip)

  a) push / deploy flow — commit + push branches, trigger deploy
  b) database migrations — create, apply locally, run in production
  c) new feature scaffold — model + route + UI with project conventions
  d) debug errors — follow request→response flow for this stack
  e) code / component review — checklist for this project's patterns
  f) other: ___
```

For each selected: create `.claude/skills/<name>/SKILL.md` pre-filled with the project's stack and conventions from CONTEXT.md and AGENTS.md. Use 3–5 steps maximum. Bake in project-specific details: branch names, DB connection pattern, deploy URL, traps from `docs/agents/conventions-and-gotchas.md`.

```yaml
---
name: <kebab-name>
description: <one-line — what this does for <project-name>>
---

# <name>

## Step 1 — <first action>
...
```

If the user selects "skip" or no options: skip silently.

## Step 8 — Commit and push

```bash
git status --porcelain
```

If empty: skip, note "no changes".

Stage only devaing setup files — never use `git add .` as it would include the user's uncommitted work-in-progress code:

```bash
# One by one: git add stages nothing at all when one path of the list does not exist.
# Take CLAUDE.md out if it was already there and git did not track it (Step 3b).
for f in CONTEXT.md CHECKPOINTS.md .devaing.md .devaing/ AGENTS.md CLAUDE.md \
  docs/agents/issue-tracker.md docs/agents/triage-labels.md docs/agents/domain.md \
  docs/agents/conventions-and-gotchas.md .github/workflows/ci.yml .github/workflows/devaing-gate.yml; do
  [ -e "$f" ] && git add -- "$f"
done
# Add seeds files if they were created in Step 7e
for d in prisma/seeds/ db/seeds/ scripts/seeds/; do [ -d "$d" ] && git add -- "$d"; done
# Add operational skills if they were created in Step 7f
git add .claude/skills/ 2>/dev/null || true
git diff --cached --quiet && echo "nothing to commit" || \
git commit -m "chore: devaing project setup

- AGENTS.md: devaing workflow, execution and review conventions; CLAUDE.md imports it
- .devaing.md: project config, read by every runtime
- docs/agents/: issue-tracker, triage-labels, domain, conventions-and-gotchas
- .github/workflows/ci.yml: CI pipeline
- CONTEXT.md: populated from codebase scan"
git push -u origin <branch>
```

Create the production deploy branch:

```bash
git checkout -b prod
git push -u origin prod
git checkout <branch>
```

This branch is only ever updated by `devaing-ship`. `devaing-work` merges epics into `phase-<n>` and Direct work into `<branch>`, and never touches `prod`.

## Final report

| Step | Status |
|------|--------|
| Repo | created / cloned / already existed / local |
| AGENTS.md | created / updated / already existed |
| docs/agents/ | created / already existed |
| GitHub Project | created / already existed |
| Labels | applied / already existed |
| compound-engineering plugin | present / absent — built-in fallbacks active |
| ci.yml | created / already existed |
| CONTEXT.md | created from the discovery / created from RE scan |
| Legacy pendings (Step A2) | N found and migrated / N found, ignored by choice / none found |
| CHECKPOINTS.md | created / already existed |
| .devaing.md | created / already existed |
| Operational skills | N created / skipped |
| CLAUDE.md | created / import added / already imported AGENTS.md |
| Gotchas | N entries added to docs/agents/conventions-and-gotchas.md / none |
| Contradictions | N issues created / none |
| Commit | N files / no changes |

Then output one line: `✓ <name> ready.`

## Step 8b — Phase state detection

If `CONTEXT.md ## Phases` has a row other than `Pre-devaing`, archived ones included, this project already had phases: show its state as in item 2 of Step C, and stop. Otherwise continue to Step 8c.

## Step 8c — Kick off Phase 1

**If `<re_flow>` is true** (existing project): CONTEXT.md already has Phase 1 "Pre-devaing / Complete". The code is already built. Do NOT call `/devaing-phase-def`. Output and stop:

```
╔══════════════════════════════════════════════════════════════╗
║  <name> — ready                                             ║
╚══════════════════════════════════════════════════════════════╝

Existing codebase is set up. What do you want to do next?

  /devaing-ship         First deployment to production
  /devaing-phase-def    Plan new features (Phase 2)
```

**If `<re_flow>` is false** (greenfield): show this message, then invoke `/devaing-phase-def`:

```
Starting Phase 1 — calling /devaing-phase-def.

For future phases, you will run this yourself:
  /devaing-phase-def
```

Pass `<granularity>` from Step 0 so devaing-phase-def skips the granularity sub-question in Step 1. The phase name question still runs in phase-def. The closing message comes from devaing-phase-def.
