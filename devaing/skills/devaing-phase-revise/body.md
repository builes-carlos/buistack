# devaing-phase-revise

Adjust scope, prototype, or business logic during implementation — or add a net-new feature area. Only available after /devaing-phase-def has generated issues.

## Opening — Welcome message

```
╔══════════════════════════════════════════════════════════════╗
║  devaing-phase-revise                                       ║
╚══════════════════════════════════════════════════════════════╝

Adjust the current phase — scope, prototype, or business logic.

Use this command during implementation when something needs to change.
For pre-implementation adjustments, use /devaing-phase-def (which
handles prototype revisions inline before generating tasks).

Here's what's going to happen:

  1. Verify a phase is currently open
  2. Understand what needs adjusting
  3. Make the changes
  4. Confirm what changed

After revising, run /devaing-phase-def to generate the task backlog
(if tasks don't exist yet) or continue with /devaing-work.
```

## Step 0b — Read ship state

Before checking phase state, determine what's already in prod:

```bash
git tag --list "ship/*" | sort -V
```

If ship tags exist: store the most recent as `<last-ship-tag>`. This marks what's already in prod.
If no tags: prod has never been shipped to, or devaing-ship has not been run yet. Store `<last-ship-tag>` = none.

Output one line so the user knows the context:

```
Last shipped: <last-ship-tag> / not yet shipped to prod
```

## Step 0 — Verify phase is open and definition is closed

Read CONTEXT.md `## Phases`. Find the live phase row with status `In Progress`, or `Complete` and not yet shipped (no `ship/phase-<N>` tag; a shipped phase is archived out of `## Phases`, so it has no row).

If none:

```
No open phase to revise.

  → To start a new phase: /devaing-phase-def
  → To add something small to a phase that already shipped: /devaing-work (Direct)
```

Stop.

Check whether any issues exist for this phase (open or closed):

```bash
gh issue list --state all --json number,milestone \
  --jq '[.[] | select(.milestone != null)] | length'
```

If 0 issues exist (definition not yet closed):

```
⛔ Phase "<name>" is still being defined — no tasks generated yet.

/devaing-phase-revise is only available after /devaing-phase-def closes.

Use /devaing-phase-def to adjust prototype, epics, or business logic
while the phase is being defined.
```

Stop.

Read the epic names from the `In Progress` row in `CONTEXT.md ## Phases`. For each epic milestone in the current phase, count closed issues:

```bash
gh issue list --milestone "<epic-name>" --state closed --json number --jq 'length'
```

Sum the counts across all current-phase epics. Use this total as the "already closed" count. Do not include issues from other phases.

If any issues are already closed (implementation started), warn:

```
⚠ Implementation has already started — <N> issues are closed.
  Revising scope may conflict with work already done.
  Continue? (y/n)
```

## Step 1 — Read current state

Read `CONTEXT.md` completely. Read all open and closed issues for the current phase milestones. Load the prototype if it exists.

## Step 2 — Understand what needs adjusting

Ask:

```
What needs adjusting?

  1. Scope     — epics or issues that are wrong, missing, or should be cut
  2. Prototype — screens that don't make sense or need redesign
  3. Business  — something that changed the plan since discovery
  4. New area  — add functionality that wasn't in the original plan
  5. Multiple  — describe everything
```

Wait for response. Ask follow-up questions until the full scope of the adjustment is clear.

## Step 3 — Make adjustments

**Scope changes:**

- Add issue:
```bash
gh issue create --title "<title>" --milestone "<epic>" --label "ready-for-agent" \
  --body "$(cat <<'EOF'
## What to build
<behavior>

## Acceptance criteria
- [ ] <criterion>

## Part of epic
<epic>
EOF
)"
```

- Remove issue (not yet started):
```bash
gh issue close <N> --comment "Removed from phase during revision: <reason>"
```

- Modify issue:
```bash
gh issue edit <N> --title "<new title>"
gh issue comment <N> --body "Scope updated: <what changed and why>"
```

Update `CONTEXT.md ## Epics` if an epic was added or removed from this phase.

**Prototype changes:**

**Availability check (suggestion with fallback, not a requirement):** a `prototype` skill is listed among this session's available skills, or `$HOME/.claude/skills/prototype/SKILL.md` exists on disk.

If available, invoke `prototype` for the affected screens only. Do not touch screens from previous phases or unrelated screens.

If not available, rebuild only the affected screens yourself: throwaway code, one command to run, no persistence beyond in-memory fixtures, no polish — same rules the skill would apply. Tell the user once: "prototype not installed — rebuilding the affected screens inline."

Either way, after validation update `CONTEXT.md ## UX conventions` if interaction patterns changed.

**Business logic changes:**

Update the relevant sections of `CONTEXT.md` (glossary, architecture, constraints). If the change affects existing open issues, update those issues with a comment explaining what changed.

**New area:**

Ask these four questions and wait for all answers:

```
Before generating issues:

1. What problem does this feature solve for the user?
2. Who uses it and in what situation?
3. What is explicitly out of scope?
4. Are there any technical or business constraints to respect?
```

If any answer contradicts something in `CONTEXT.md`, flag it before continuing.

Determine if the feature fits an existing milestone or requires a new one:

```bash
gh api repos/{owner}/{repo}/milestones --jq '[.[] | {number, title}]'
```

If unclear, ask: "Is this an extension of `<existing milestone>` or a new area?"

Create a milestone if needed:

```bash
gh api repos/{owner}/{repo}/milestones --method POST \
  --field title="<name>" \
  --field description="<description>"
```

Generate vertical slices in natural implementation order (foundations first, features on top — the issue number captures the order). Publish each as a GitHub issue with `ready-for-agent` label, using the same `## What to build / ## Acceptance criteria / ## Part of epic` body format as other issues. No `## Blocked by`, no REST API dependency registration.

If `<last-ship-tag>` is set and is not 'none' (i.e., at least one actual ship tag exists), add a note at the top of each issue body: `> Not in prod as of <last-ship-tag>.`

Update `CONTEXT.md` if the new area introduces domain terms, architectural components, or constraints not already documented.

## Step 3b — Status revert (pre-ship only)

Before committing, check whether this revision needs to revert the phase Status:

1. Read `CONTEXT.md ## Phases`. Find the current phase row.
2. If its Status is **not** `Complete`: skip this step (already In Progress, no revert needed).
3. If Status is `Complete`: check if a ship tag exists for this phase:
   ```bash
   PHASE_NUM=$(grep -E "^\| [0-9]+ \| .* \| Complete \|" CONTEXT.md | awk -F'|' '{print $2}' | tr -d ' ' | head -1)
   git tag --list "ship/phase-${PHASE_NUM}"
   ```
4. If the tag exists (phase is **Shipped**, its row was left behind): do NOT reopen it. Additions to a shipped phase go Direct (`/devaing-work`) or into a new phase (`/devaing-phase-def`), not through phase-revise.
5. If no tag (phase is **Complete pre-ship**) AND this revision added new issues: revert Status to `In Progress` in `CONTEXT.md ## Phases`. The phase reopens for the new work.

## Step 4 — Confirm changes

Show a summary:

```
Changes made:

  Issues added:    #N <title>
  Issues removed:  #N <title>
  Issues modified: #N <title>
  Prototype:       <screen> revised
  CONTEXT.md:      <section> updated
```

Commit:

```bash
git add CONTEXT.md
git commit -m "docs: phase revision — <one-line summary>"
git push
```

## Closing

Check whether the task backlog exists:
Check whether there are any open issues in the current phase milestones.

**If no tasks exist yet** — this state should not be reached (Step 0 blocks it). If somehow reached, redirect:

```
  → /devaing-phase-def to finish defining the phase.
```

**If tasks already exist (implementation is underway):**

```
╔══════════════════════════════════════════════════════════════╗
║  Phase revised. Ready to build.                             ║
╚══════════════════════════════════════════════════════════════╝

  /devaing-phase-revise     Revise again if needed
  /devaing-work #N          Implement a task
  /devaing-bug              Report something broken
  /devaing-phase-revise     Add something not in the current plan (New area)

When the new issues are implemented and tested in dev:

  /devaing-ship             Deploy additions to prod

Not available yet:

  /devaing-phase-def        Blocked — current phase has open issues.
```
