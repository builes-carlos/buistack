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

After revising, continue with /devaing-work, or with /devaing-ship
if the phase was already complete and got no new tasks.
```

## Step 0b — Read ship state

Before checking phase state, determine what's already in prod:

```bash
git tag --list "ship/*" --sort=-creatordate | head -1   # the most recent
```

If ship tags exist: store the most recent as `<last-ship-tag>`. This marks what's already in prod.
If no tags: prod has never been shipped to, or devaing-ship has not been run yet. Store `<last-ship-tag>` = none.

Output one line so the user knows the context:

```
Last shipped: <last-ship-tag> / not yet shipped to prod
```

## Step 0 — Verify phase is open and definition is closed

Read the phases from the remote, because the local file may be old: run `git fetch origin --prune` (if it fails, say so and stop) and `git show origin/main:CONTEXT.md`. The live phase is the highest-numbered row of `## Phases` that is not archived and is not `Pre-devaing`. `main` keeps saying `In Progress` until devaing-ship merges the phase, so if `origin/phase-<N>` exists, take the row from there: `git show origin/phase-<N>:CONTEXT.md`.

It is open to revision when its Status is `In Progress`, or when it is `Complete` and its branch still has commits `main` lacks (`git rev-list --count origin/main..origin/phase-<N>`).

If none:

```
No open phase to revise.

  → To start a new phase: /devaing-phase-def
  → To add something small to a phase that already shipped: /devaing-work (Direct)
```

If the row is `Complete` and its branch is gone or already in `main`, a ship is under way or stopped halfway: add that `/devaing-ship` finishes it.

Stop.

Count the issues of the phase's epics, the ones listed in its row, and no others:

```bash
# once per epic
gh issue list --milestone "<epic-name>" --state all --limit 1000 --json state \
  --jq '"\(length) issues, \([.[] | select(.state == "CLOSED")] | length) closed"'
```

If 0 issues exist (definition not yet closed):

```
⛔ Phase "<name>" is still being defined — no tasks generated yet.

/devaing-phase-revise is only available after /devaing-phase-def closes.

Use /devaing-phase-def to adjust prototype, epics, or business logic
while the phase is being defined.
```

Stop.

If any issues are already closed (implementation started), warn:

```
⚠ Implementation has already started — <N> issues are closed.
  Revising scope may conflict with work already done.
  Continue? (y/n)
```

From here on, work on the phase's branch, which is where every skill reads the phase from: `git checkout phase-<N> && git pull`. If the working tree has uncommitted changes, stop and say so.

## Step 1 — Read current state

Read `CONTEXT.md` completely. Read all open and closed issues for the current phase milestones. Load the prototype if it exists.

## Step 2 — Understand what needs adjusting

Ask:

```
What needs adjusting?

  1. Scope     — epics or issues that are wrong, missing, or should be cut
  2. Prototype — screens that don't make sense or need redesign
  3. Business  — something that changed the plan since discovery
  4. New feature area  — add functionality that wasn't in the original plan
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
- [ ] WHEN <trigger>, THE SYSTEM SHALL <response>

## Part of epic
<epic>
EOF
)"
```

- Remove issue (not yet started):
```bash
gh issue close <N> --reason "not planned" --comment "Removed from phase during revision: <reason>"
```

- Modify issue:
```bash
gh issue edit <N> --title "<new title>"
gh issue comment <N> --body "Scope updated: <what changed and why>"
```

Update the Epics column of this phase's row in `CONTEXT.md ## Phases` if an epic was added or removed. That column is the phase's scope: `/devaing-work` and `/devaing-ship` count only the issues of the epics listed there. When you add an epic, put it in the row, commit and push before publishing any of its issues:

```bash
git add CONTEXT.md && git commit -m "docs: add <epic> to Phase <N>" && git push
```

If the session ends halfway, the epic is already in the phase and `/devaing-phase-def` generates what is missing. In the other order, its issues would look like work from outside the phase and would go straight to `main`. When you drop an epic, close its open issues first, as in Remove issue. If it already has an `epic/<slug>` branch, leave the branch: `/devaing-work` asks what to do with it before closing the phase.

An epic keeps its name: the row, the milestone, the issues and the branch find each other by it. If what it covers changed, change the milestone's description.

**Prototype changes:**

**Is `prototype` installed?** It runs under harnessing's third-party rule ("Third-party skills" in its `README.md`, in the folder above the one `~/.buistack/doctrine-path` names, or in the plugin's folder).

If available, invoke `prototype` for the affected screens only. Do not touch screens from previous phases or unrelated screens.

If not available, rebuild only the affected screens yourself: throwaway code, one command to run, no persistence beyond in-memory fixtures, no polish — same rules the skill would apply. Tell the user once: "prototype not installed — rebuilding the affected screens inline."

Either way, after validation update `CONTEXT.md ## UX conventions` if interaction patterns changed.

**Business logic changes:**

Update the relevant sections of `CONTEXT.md` (glossary, architecture, constraints). If the change affects existing open issues, update those issues with a comment explaining what changed.

**New feature area:**

Ask these four questions and wait for all answers:

```
Before generating issues:

1. What problem does this feature solve for the user?
2. Who uses it and in what situation?
3. What is explicitly out of scope?
4. Are there any technical or business constraints to respect?
```

If any answer contradicts something in `CONTEXT.md`, flag it before continuing.

Determine if the feature fits one of the epics in the phase's row or requires a new one. A milestone that is not in the row belongs to other work: issues filed there stay out of this phase.

```bash
gh api "repos/{owner}/{repo}/milestones?state=all&per_page=100" --paginate --jq '.[] | {number, title, state}'
```

If unclear, ask: "Is this an extension of `<existing milestone>` or a new feature area?"

Create a milestone if needed, with a title none of those has, open or closed:

```bash
gh api repos/{owner}/{repo}/milestones --method POST \
  --field title="<name>" \
  --field description="<description>"
```

Add a new milestone to the Epics column of the phase's row, as in Scope changes: the row is committed and pushed before the first issue exists.

Generate vertical slices in natural implementation order (foundations first, features on top — the issue number captures the order). Publish each as a GitHub issue with `ready-for-agent` label, using the same `## What to build / ## Acceptance criteria / ## Part of epic` body format as other issues. The number is the only record of the order: no dependency section in the body, no REST API dependency registration.

If `<last-ship-tag>` is set and is not 'none' (i.e., at least one actual ship tag exists), add a note at the top of each issue body: `> Not in prod as of <last-ship-tag>.`

Update `CONTEXT.md` if the new feature area introduces domain terms, architectural components, or constraints not already documented.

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

Do not change the phase's Status: `/devaing-work` owns it, and reopens a `Complete` phase when one of its epics has an open issue again. Output the message below, according to what the phase has now:

- **Open tasks:** as written.
- **No open tasks, and Status `In Progress` or an epic branch outside the phase** (`git branch -r --no-merged origin/phase-<N> --list 'origin/epic/*'`): first line `/devaing-work <epic>`, "Merge what the epics already have and close the phase". Leave out `/devaing-work #N` and the "When the new issues" part. The phase cannot ship yet.
- **No open tasks, Status `Complete`, every epic branch merged:** first line `/devaing-ship`, "Deploy the phase to prod". Leave out `/devaing-work #N` and the "When the new issues" part.

```
╔══════════════════════════════════════════════════════════════╗
║  Phase revised. Ready to build.                             ║
╚══════════════════════════════════════════════════════════════╝

  /devaing-phase-revise     Revise again if needed
  /devaing-work #N          Implement a task
  /devaing-bug              Report something broken
  /devaing-phase-revise     Add something not in the current plan (New feature area)

When the new issues are implemented and tested in dev:

  /devaing-ship             Deploy additions to prod

Not available yet:

  /devaing-phase-def        Blocked until this phase is finished and shipped.
```
