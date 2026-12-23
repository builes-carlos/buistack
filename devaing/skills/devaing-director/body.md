# devaing-director

Show project state, run health checks, and offer to execute the next step.

## Opening

Read the following files silently before outputting anything:
1. `CONTEXT.md` — project name, phases table, UX conventions section
2. `.devaing.md` — granularity, prototyper

Do not output any text until the state is fully determined.

## Step 1 — Determine state

From what you read, determine:

- `<project-name>`: first sentence from `CONTEXT.md ## Project`
- `<prototyper>`: from `.devaing.md`. Default: Claude
- `<phase>`: the live phase. Read the phases from the remote, because the local file may be old: run `git fetch origin --prune --tags` (if it fails, say that the state shown may be old) and `git show origin/main:CONTEXT.md`. It is the highest-numbered row of `## Phases` that is not archived and is not `Pre-devaing`, if there is one. `main` keeps saying `In Progress` until devaing-ship merges the phase, so if `origin/phase-<N>` exists, take the row from there: `git show origin/phase-<N>:CONTEXT.md`. The epics listed in the row are the phase's whole scope
- `<has-ux-conventions>`: does that same `CONTEXT.md` contain `## UX conventions`?
- `<unshipped>`: `origin/phase-<N>` exists and has commits `main` lacks (`git rev-list --count origin/main..origin/phase-<N>`)
- `<unmerged>`: the epic branches with code the phase lacks, `git branch -r --no-merged origin/phase-<N> --list 'origin/epic/*'`, only if `origin/phase-<N>` exists

Run:
```bash
gh issue list --state all --limit 1000 --json number,title,state,milestone,body \
  --jq '.[] | {number, title, state, milestone: .milestone.title, body}'
```

Only the issues whose milestone is one of the phase's epics count for the phase. Classify into one of these states, the first that matches:

| State ID | Condition |
|----------|-----------|
| `not-initialized` | `CONTEXT.md` or `.devaing.md` missing |
| `no-active-phase` | No live phase: `## Phases` is missing or empty, or its rows are archived or `Pre-devaing` |
| `phase-complete` | Status `Complete`, and either it is no longer `<unshipped>` (a ship that stopped halfway: devaing-ship finishes it), or every epic has issues, none is open and `<unmerged>` is empty |
| `definition-unfinished` | Some of its epics have issues, open or closed, and at least one epic has none |
| `implementing` | It has open issues, whatever its Status says |
| `phase-closing` | It has issues and all are closed, but its Status is not `Complete` or `<unmerged>` is not empty |
| `prototype-pending` | No issues in its epics yet + UX conventions exist |
| `setup-interrupted` | No issues in its epics yet + no UX conventions |

## Step 2 — Health audit

Run these checks silently. Collect failures in two buckets:
- `<health-issues>`: C1–C5 — coherence and setup integrity
- `<quality-issues>`: C6–C8 — fixable setup quality gaps

**C1 — Setup integrity**
```bash
test -f CONTEXT.md || \
  echo "C1: CONTEXT.md missing → run /devaing-init"
test -f .devaing.md && grep -q "^granularity:" .devaing.md && \
  grep -q "^project:" .devaing.md && grep -q "^prototyper:" .devaing.md || \
  echo "C1: .devaing.md missing or incomplete → run /devaing-init"
grep -q "devaing-work" AGENTS.md 2>/dev/null || \
  echo "C1: AGENTS.md missing devaing section → run /devaing-init"
grep -qs "@AGENTS.md" CLAUDE.md || \
  echo "C1: CLAUDE.md missing, or without the @AGENTS.md import → run /devaing-init"
if ! ls .devaing/skills/*.md >/dev/null 2>&1; then
  echo "C1: .devaing/skills/ missing or empty → run /devaing-init (it writes the copies)"
else
  # installed with install.sh, or as a Claude Code plugin
  SKILL_DIR="$HOME/.claude/skills"
  [ -f "$SKILL_DIR/devaing-work/body.md" ] || \
    SKILL_DIR=$(ls -dt "$HOME"/.claude/plugins/cache/*/devaing/*/skills 2>/dev/null | head -1)
  old=""
  for s in work phase-def phase-revise ship bug help director; do
    src="$SKILL_DIR/devaing-$s/body.md"
    [ -f "$src" ] || continue
    diff -q --strip-trailing-cr "$src" ".devaing/skills/$s.md" >/dev/null 2>&1 || old="$old $s"
  done
  [ -n "$old" ] && \
    echo "C1: .devaing/skills/ copies missing or different from the installed devaing:$old → run /devaing-init (it refreshes them)"
fi
```

**C2 — Phase coherence**
```bash
count=$(grep -c "In Progress" CONTEXT.md 2>/dev/null || echo 0)
[ "$count" -gt 1 ] && \
  echo "C2: $count phases marked In Progress → only the highest-numbered one is live. For each of the others: if its code is in main, mark it Complete on main and the next /devaing-ship archives it; if not, tell the person: its phase-<n> branch has to be merged or dropped by hand"
```

```bash
gh api "repos/{owner}/{repo}/milestones?state=closed&per_page=100" --jq '.[].title' 2>/dev/null | while read m; do
  open=$(gh issue list --milestone "$m" --state open --limit 1000 --json number --jq 'length' 2>/dev/null)
  [ "${open:-0}" -gt 0 ] && \
    echo "C2: Milestone '$m' is closed but has $open open issue(s) → close or reassign them"
done
```

**C3 — Epic coherence**
```bash
orphans=$(gh issue list --state open --limit 1000 --json number,milestone \
  --jq '[.[] | select(.milestone == null) | .number] | join(", ")' 2>/dev/null)
[ -n "$orphans" ] && \
  echo "C3: open issue(s) with no milestone: #$orphans → assign with: gh issue edit #N --milestone \"epic-name\""
```

**C4 — Branch coherence**
```bash
git ls-remote --exit-code --heads origin prod >/dev/null 2>&1 || \
  echo "C4: prod branch missing on the remote → run /devaing-init (creates and pushes the prod branch)"
```

Work reaches main only through a merge. Since the last ship, or since devaing was set up if nothing shipped yet, look for commits made straight on it that touch more than documents and configuration (a squashed PR ends in `(#N)` and is fine):

```bash
git fetch -q origin
since=$(git tag --list "ship/*" --sort=-creatordate | head -1)
[ -n "$since" ] || since=$(git log origin/main --diff-filter=A --format=%H -- .devaing.md 2>/dev/null | tail -1)
if [ -n "$since" ]; then
  direct=$(git log "$since..origin/main" --first-parent --no-merges --format='%h %s' \
    -- . ':(exclude)*.md' ':(exclude).devaing' ':(exclude).github' ':(exclude).claude' 2>/dev/null \
    | grep -vE '\(#[0-9]+\)$')
  [ -n "$direct" ] && \
    echo "C4: committed straight to main, without a PR: $direct → send changes through /devaing-work (Direct opens a reviewed PR)"
fi
```

**C5 — Documentation coherence**
```bash
if grep -q "In Progress" CONTEXT.md 2>/dev/null; then
  open_milestones=$(gh api "repos/{owner}/{repo}/milestones?state=open&per_page=100" --jq 'length' 2>/dev/null || echo 0)
  [ "${open_milestones:-0}" -eq 0 ] && \
    echo "C5: phase is In Progress but no open milestones found → run /devaing-phase-def or check CONTEXT.md ## Phases"
fi
git tag --list "ship/phase-*" | grep -q . && [ ! -f CONTEXT_ARCHIVE.md ] && \
  echo "C5: a phase was shipped but CONTEXT_ARCHIVE.md is missing → restore it from git, or archive the phase as in /devaing-ship Step 7"
```

**C6 — CONTEXT.md size**
```bash
lines=$(wc -l < CONTEXT.md 2>/dev/null || echo 0)
[ "$lines" -gt 200 ] && \
  echo "C6: CONTEXT.md is $lines lines (limit: 200) → split feature details to docs/features/<slug>.md, keep one-liner + pointer [manual]"
```

**C7 — Critical patterns**
```bash
grep -qs "## Critical Patterns" AGENTS.md CLAUDE.md || \
  echo "C7: AGENTS.md missing '## Critical Patterns' [auto-fix]"
```

**C8 — Operational skills**
```bash
skill_count=$(find .claude/skills -maxdepth 2 -name "SKILL.md" 2>/dev/null | wc -l | tr -d ' ')
[ "${skill_count:-0}" -eq 0 ] && \
  echo "C8: no operational skills in .claude/skills/ [fixable with input]"
```

## Step 3 — Output dashboard

```
╔══════════════════════════════════════════════════════════════╗
║  devaing-director: <project-name>                           ║
╚══════════════════════════════════════════════════════════════╝
```

**Health block:** if both `<health-issues>` and `<quality-issues>` are empty, output one line:
```
Health: ✓ all checks OK
```
If `<health-issues>` is non-empty, list each as a warning with its fix inline:
```
Health:
  ⚠ C1: .devaing/skills/ missing or empty → run /devaing-init (it writes the copies)
  ⚠ C4: prod branch missing → run /devaing-init (creates and pushes the prod branch)
```
If `<quality-issues>` is non-empty, show them after health (or alone if health is clear):
```
Health: ✓ coherence OK
Quality:
  ⚡ C7: AGENTS.md missing '## Critical Patterns' [auto-fix]
  ⚡ C8: no operational skills in .claude/skills/ [fixable with input]
```

Then show the relevant state block:

---

### not-initialized

```
Status: Not initialized

No devaing setup found.

Next step:

  /devaing-init
```

---

### no-active-phase

List the phases already shipped (headings of `CONTEXT_ARCHIVE.md`), if any, then:

```
Shipped phases:
  Phase 1 "MVP" — shipped <YYYY-MM-DD>
  ...

Status: No active phase.

Next step:

  /devaing-phase-def         Start Phase <N> — new features, epics, prototype
  /devaing-ship              Deploy current code to prod

Also available:

  /devaing-bug "..."         Something is broken
  /devaing-work              Small addition without a new phase (choose Direct when prompted)
```

---

### setup-interrupted

```
Phase <N>: "<phase-name>" — In Progress
Epics: <epic1>, <epic2>, ...

Status: Phase setup was interrupted before the prototype was built.

Next step:

  /devaing-phase-def         Resume — will pick up at prototype step
```

---

### prototype-pending

```
Phase <N>: "<phase-name>" — In Progress
Epics: <epic1>, <epic2>, ...
Prototyper: <prototyper>

Status: Prototype is ready. Waiting for your review before generating tasks.
        Adjust epics, screens, or business logic inside the review loop.

Next step:

  /devaing-phase-def         Resume — approve or adjust prototype, then generate issues
```

If prototyper is Stitch: add `Review screens at the URLs in CONTEXT.md ## UX conventions.`

---

### definition-unfinished

```
Phase <N>: "<phase-name>" — some epics have no tasks yet

  Without tasks: <epic>, <epic>

Next step:

  /devaing-phase-def         Generate the tasks that are missing

Also available:

  /devaing-work #<N>         Go on with a task that already exists
  /devaing-phase-revise      Take an epic out of the phase
```

---

### implementing

Group issues by milestone. For each epic: total, closed, open. The next task is the open issue with the lowest number: issues are published in the order they get done.

```
Phase <N>: "<phase-name>" — In Progress

Progress:
  <epic-name>     ✓ <closed>/<total>   (<open> remaining)
  <epic-name>     ○ <closed>/<total>   (<open> remaining)
  ...
  Total: <done>/<total> tasks complete (<pct>%)

Next task:

  [ ] #<N> — <one-line description>
      Epic: <epic-name>

<if there are open issues in other milestones:>
Outside this phase: #<N>, #<N> (/devaing-work #<N> does them Direct, on main)

Recommended:

  /devaing-work #<N>

Also available:

  /devaing-phase-revise      Adjust scope, prototype, or add a new feature area
  /devaing-bug "..."         Report something broken
```

---

### phase-closing

```
Phase <N>: "<phase-name>" — all tasks closed, phase still open

  Not merged into the phase: <`<unmerged>`, or "nothing, only the closing step is missing">

Recommended:

  /devaing-work <epic-name>  Review and merge what is left, then close the phase

Also available:

  /devaing-phase-revise      Add something before closing it
```

---

### phase-complete

```
Phase <N>: "<phase-name>" — All tasks complete ✓

  <done> tasks implemented across <N> epics.

Recommended:

  /devaing-ship              Deploy to prod

Also available:

  /devaing-phase-revise      Add something before shipping
  /devaing-bug "..."         Report something found during QA
```

---

## Step 4 — Offer execution

After the state block, ask:

```
─────────────────────────────────────────────────────────────────
Execute recommended step now? [y/n]
```

Wait for response.

- **y**: invoke the recommended skill using the `Skill` tool.
  - `implementing` → `Skill(skill="devaing-work", args="#<N>")` where `#<N>` is the next task.
  - `setup-interrupted`, `prototype-pending` or `definition-unfinished` → `Skill(skill="devaing-phase-def")`
  - `phase-closing` → `Skill(skill="devaing-work", args="<epic-name>")`, with an epic that is missing from the phase, or any of its epics if none is.
  - `phase-complete` → `Skill(skill="devaing-ship")`
  - `no-active-phase` → `Skill(skill="devaing-phase-def")`
  - `not-initialized` → `Skill(skill="devaing-init")`

  **If not running in Claude Code** (no Skill tool available): read `.devaing/skills/<target>.md`
  and execute it step by step in the current conversation.

- **n**: output the command reference and stop.

## Step 4b — Fix quality gaps (conditional)

Skip if `<quality-issues>` is empty.

Output:

```
─────────────────────────────────────────────────────────────────
Quality gaps detected. Fix now? [y/n]
```

Wait for response.

**y**: Fix each gap in sequence:

- **C6 (CONTEXT.md > 200 lines)**: Explain the docs/features/ pattern. Feature details (state machines, file paths, SQL specifics, edge cases) move to `docs/features/<slug>.md`; CONTEXT.md keeps one line + pointer per feature. Ask which section to start with, then do the split.

- **C7 (missing `## Critical Patterns`)**: Append to AGENTS.md, which every runtime reads:
  ```markdown
  ## Critical Patterns

  <!-- Code-level API-misuse patterns: Wrong: `<bad call>`. Correct: `<good call>`. -->
  ```

- **C8 (no operational skills)**: Ask which workflows to scaffold (push/deploy, migration, feature scaffold, debug, review). For each selected: create `.claude/skills/<name>/SKILL.md` as a skeleton pre-filled with project name, deploy mechanism, and migration path from CONTEXT.md.

**n**: skip.

## Step 5 — Command reference (always shown on n, or if state is not-initialized)

```
─────────────────────────────────────────────────────────────────

Commands

  HELP     /devaing-help            Framework overview and command reference
  SETUP    /devaing-init            One-time project setup
  PHASE    /devaing-phase-def       Discovery → epics → prototype → issues
  BUILD    /devaing-work            Implement next task
  ADJUST   /devaing-phase-revise    Fix scope, add new feature area, revise prototype
  DEPLOY   /devaing-ship            Deploy to prod
  REPORT   /devaing-bug "..."       Report something broken
  STATUS   /devaing-director        This screen
```
