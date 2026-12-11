---
name: front-sync
description: Report, read-only, which projects have the artifacts an active front declares in reads_back, and mine mines_durable artifacts for durable findings, promoting stack and universal ones into vault/cross/, so work done outside the brain feeds back into it
front: all
integrations: []
---

# Front Sync Skill

## Purpose

Close the loop between execution and the brain, without copying anything. Each front pack declares `reads_back`: the artifacts that the front's own methodology already maintains in its sibling folder. Technical state lives in that repo and is read live, where it lives. It is never distilled into a vault note: a copy is a second home that goes stale the day the source moves.

So this skill does two things, and only the second writes:

- **Part A, state report.** Read-only. For each unit it says which `reads_back` artifacts exist, which are missing and which look old, and writes nothing.
- **Part B, durable knowledge.** A front pack can also declare `mines_durable`: artifacts where gotchas, stack traps, and litigated decisions tend to land. This skill mines those and writes **only promotions**: a stack-level finding to `vault/cross/stacks/<slug>.md`, a universal one as a proposal in `vault/cross/consolidated/engineering-principles-framework.md`, marked pending approval. A project-level finding stays where it already lives, in the project's own `AGENTS.md` or `REFERENCE.md`.

This is the mechanism that lets Brainia learn what happened downstream **without owning any of the work**. The software front is the first case: devaing maintains each project's `CONTEXT.md` and `CHECKPOINTS.md`. Nothing here is specific to devaing. Any front that declares `reads_back` is reported the same way, and any front that declares `mines_durable` is mined the same way.

## When to Invoke

- User says "sync my fronts", "front sync", "which projects have a CONTEXT.md", "what durable findings came out of my projects"
- After a work session in a front whose methodology wrote artifacts (a phase shipped, a checkpoint changed)
- Before a question that depends on a project's state, to see whether its `CONTEXT.md` can be trusted. The state itself is then read from the repo, not from this skill
- As a step inside `weekly-checkin` or `comprehensive-analysis`

## The rule this skill must never break

> **The sibling folder is read-only, and the vault never receives its working files.**

Never copy a source artifact into the vault. Never move working files in. Part A writes nothing. What Part B writes is a **distilled promotion that cites the source and points back at it**. If a sibling artifact is large, the note gets shorter, not the vault fatter. See the Vault Structure rules in `docs/vault-structure.md`.

## Agent Mode Awareness

**Check `agent_mode` in `vault/me/MY-PROFILE.md` frontmatter:**
- If `agent_mode: team`, delegate the reading to a `worker-data-collector` sub-agent (`subagent_type: worker-data-collector`), one per front. Each worker writes its extraction to `front-sync-<front_id>.md` in the session scratchpad and returns only a status plus the path. The lead session reads those files and does the distillation and judgment.
- If `agent_mode: solo` (default) — read and distill directly.

Reading many artifacts is data collection, so it belongs to a worker (see `docs/workers.md`). Deciding what is worth keeping is judgment, so it stays with the lead. This applies doubly to the durable-knowledge pass: a worker may read `mines_durable` artifacts and list candidate claims, but the admission filter, the scope proposal, and the dedup check are judgment calls the lead makes itself, never delegated.

## Pre-Flight Check

1. **Resolve active fronts.** Read `active_fronts` from `vault/me/MY-PROFILE.md` frontmatter. If it is absent, tell the user to run `/onboarding` and stop.
2. **Scope.** If the user named a front, sync only that one. Otherwise sync every active front that declares a non-empty `reads_back` or a non-empty `mines_durable`: a front can have either, both, or neither.
3. **Get the real timestamp.** Run `date '+%Y-%m-%d %H:%M'` via Bash. Never guess or fabricate a date; it is the basis of every staleness judgment in the output.

## Part A: State Report (read-only)

Reports where each unit's declared artifacts stand. It writes no file and no vault note, because technical state is read live from the repo whenever it is needed. It replaces the old state-sync pass, which copied `CONTEXT.md` into a vault note.

### 1. Read the contract, not the assumption

For each front in scope, read `fronts/<front_id>.md` and take from its frontmatter:

- `sibling` — the container folder to read from
- `reads_back` — the artifact filenames to look for
- `writes_to` — where the front's own project material lands in the vault. Part A and Part B do not write there

`mines_durable` is a separate list read the same way, for Part B below. A front may declare one, the other, both, or neither; each list is located and processed independently.

**Never hardcode a filename.** If a pack declares `reads_back: [STATUS.md]`, that is what gets read. The pack is the contract.

### 2. Locate the artifacts

Most fronts hold several units of work (the software front holds one per project), so expect **one set of artifacts per unit**, not one per front.

**A unit is the directory that contains the declared artifacts, not the top-level folder.** This matters and getting it wrong loses whole projects: in a real container some artifacts sit at `Code/<project>/CONTEXT.md` while others sit one or two levels down, at `Code/<project>/<app>/CONTEXT.md` or `Code/<client>/<project>/CONTEXT.md`, because a repo is free to hold more than one deployable. A top-level-only scan silently misses every nested one.

So: search the sibling folder recursively to a **bounded depth of 3**, skipping vendored and build directories (`node_modules`, `.git`, `dist`, `build`, `.next`, `target`, `venv`, `__pycache__`). Any directory holding at least one declared artifact is a unit.

**Skip linked git worktrees.** A parallel-work worktree carries a full copy of the artifacts, so a naive scan turns one project into a dozen units that all describe the same thing and vanish the moment the worktree is removed. In one real container, 8 of 18 resolved units were per-issue worktrees of a single project.

The detection is exact and cheap: in a **linked worktree** `.git` is a *file* whose first bytes are `gitdir:`, while in a **primary checkout** `.git` is a *directory*. Skip the former, keep the latter. Do not try to guess from the folder name; naming conventions for worktree parents vary per person and per machine.

If a unit's only copy of the artifacts lives in a worktree and the primary checkout has none, report it as a unit with a note saying so rather than dropping it silently.

**Flag unversioned units instead of trusting them.** Worktree detection catches live worktrees but not dead ones. In the same real container, one unit had no `.git` at all: an abandoned copy of another project's tree, left behind days earlier when a worktree was removed without its directory. By inspection it is indistinguishable from a real project, and including it duplicates the real one and reports a project that no longer exists.

So record per unit whether it is a git repository, and for a front whose work is normally versioned, **list unversioned units separately and include them only if the user confirms**. Do not skip them automatically: a legitimate project may simply not use git. Do not delete anything either; a stray directory is the user's to resolve, and it may sit in a folder you have no authority over.

Derive the unit slug from the path relative to the sibling, collapsing to the top-level folder name when the artifacts sit directly in it (`myproject`) and keeping the distinguishing segment when nested (`myproject-webapp`). If two units would collapse to the same slug, keep the full relative path so nothing overwrites anything.

Record, for each unit found:
- which declared artifacts exist
- which are missing
- the modification date of each
- its path relative to the sibling, for the citation in Part B

A missing artifact is information, not an error. It usually means that unit has not been set up with the front's methodology yet. Report it and move on. Some units will have `CONTEXT.md` but not `CHECKPOINTS.md`, which simply means they were not initialized by the methodology that creates it.

### 3. Report, write nothing

For each unit, give one line: the declared artifacts that exist, the ones that are missing, and the modification date of each. Mark an artifact **old** when it is older than the last commit of the unit's repo (`git log -1 --format=%cs`), and say how old. A unit that is not a git repository is reported without the old-check.

A missing artifact is information, not an error: that unit has not been set up with the front's methodology. If the user then asks about a unit's state, read the artifact there, in the repo, at that moment. Do not paraphrase it into the vault.

### 4. Summarize for the human

Report per front and per unit: present, old, missing. Lead with the old and the missing, because those are where a live read would mislead. If Part B also ran, fold its summary (step 8 below) into the same report rather than issuing two separate ones. The human asked for one sync, not two.

## Part B: Durable Knowledge

The state report returns what is happening. This pass returns what's true regardless of when you ask:
gotchas, stack traps, litigated decisions, findings that would make someone waste a day
rediscovering something already known. It runs for every front in scope that declares a
non-empty `mines_durable`, independently of whether that front also has `reads_back`; a unit
can have state artifacts, durable findings, both, or neither.

### 1. Locate the mined artifacts

Same mechanics as Part A step 2 (bounded depth 3, skip vendored dirs, skip linked worktrees, flag unversioned units) but against `mines_durable` instead of `reads_back`. This can surface units Part A never sees: for the Code front, `Code/AGENTS.md` and `Code/REFERENCE.md` sit at the sibling root itself, so the sibling root is a unit here even though it holds no `CONTEXT.md` and is invisible to the state report.

### 2. Extract candidates

Read each mined artifact and pull out discrete claims: a gotcha, a workaround, a "never do X" rule, a decision with its reasoning, a trap already hit once. One candidate per claim, not per section: split a bullet list of five gotchas into five candidates so each can be filtered, routed, and deduplicated independently.

### 3. Admission filter: the volume is the enemy

Keep a candidate only if it passes all three. Guarding all three matters because saving everything defeats the purpose as completely as saving nothing:

- **Not discoverable by reading the code.** If opening the file in question would tell a future reader the same thing in the same amount of time, it does not belong in the vault.
- **Generalizes past one component.** A fact that only ever matters inside a single function or a single file is not durable knowledge; it is a code comment that has not been written yet.
- **The obvious approach is wrong.** The candidate exists because someone tried the naive thing and it failed. A fact with no trap behind it is documentation, not a finding.

Drop anything that fails a leg. Emphasis in the source ("IMPORTANT", bold, all-caps) is not evidence of durability and never substitutes for the filter.

### 4. Propose a scope, never decide it alone

For each surviving candidate, propose one of three levels and give the one-sentence reasoning:

- **Project**: bites only inside this unit. It already lives in the project's own `AGENTS.md` or `REFERENCE.md`, which is its home. Nothing is written to the vault; it is only listed in the summary.
- **Stack**: would bite any project sharing this unit's stack (same framework, same runtime quirk, same shared infra). Written to `vault/cross/stacks/<slug>.md` only after the user confirms; state the proposed stack slug and why.
- **Universal**: holds regardless of stack (a methodology point, a review discipline, a decision-making rule). Needs a stronger justification than Stack, since this is the level where an over-eager promotion pollutes every project the vault serves. It is written only as a proposal, marked pending approval, and never into a doctrine.

Never promote silently. A candidate proposed at Stack and not yet confirmed is written nowhere and is listed in the summary as pending promotion; the user confirms or corrects it. A Universal proposal stays marked pending approval until the user approves it.

### 5. Never duplicate: search before writing

Before writing a confirmed candidate, search the destination file for the same claim by topic, not by exact wording. For a Stack candidate, also check other stack files for the same trap in case it was already promoted from a different origin. If found, update that entry in place (extend its provenance list, correct anything the new source contradicts) instead of appending a second entry. Two copies of the same finding drift the moment one gets corrected and the other does not, which is worse than writing it once.

### 6. Write promotions, with provenance, one canonical copy

This pass writes promotions only, and only into `vault/cross/`, the place for what touches more than one project:

- **Stack** → `vault/cross/stacks/<stack-slug>.md` (one file per stack, created on first promotion)
- **Universal** → `vault/cross/consolidated/engineering-principles-framework.md`, using the same `consolidated-knowledge` frontmatter `knowledge-consolidation` already writes for frameworks, with `domain: "engineering"` and `framework: "engineering-principles"`, and each new entry marked `status: pending-approval`. A universal finding is a framework like any other the vault holds, not a new document type.

A finding at Project level is not written anywhere by this skill. Once a finding is promoted, its full text lives only at the promoted level and the project's own file is left as it is, never given a second full copy. This is what step 5's "never duplicate" rule requires in practice.

Each note opens with light frontmatter (`type: durable-findings`, `scope: stack|universal`, `last_updated`) and one heading per finding. Every finding carries a provenance line:

`[Source: <front_id>/<unit-slug> | YYYY-MM-DD | confidence: high|medium|low]`

Confidence is `high` when quoted, `medium` when inferred, `low` when the source is ambiguous. A promoted finding keeps every origin's provenance line and gains the promotion date; it never loses where it came from.

### 7. What this pass never does

- **It never edits or deletes the source.** Mining is read-and-cite, exactly like the state report: `AGENTS.md`/`REFERENCE.md` stay exactly what they already are.
- **It never promotes past Project on its own judgment.** See step 4.
- **It never writes a doctrine.** A Universal finding is only a proposal, marked pending approval.
- **It never feeds a state note.** A mined artifact does not describe "current state," even for a unit that also has `CONTEXT.md`, and no state note exists.

### 8. Summarize for the human

Report per front: candidates extracted, candidates dropped by the filter (and which leg), findings left at Project level, promotions written at each level, promotions updated in place, and every pending promotion awaiting confirmation. Lead with pending promotions: those are the ones that need the user's decision before this pass is actually done.

## What this skill does NOT do

- **It does not do the front's work.** It reads what the front's methodology already wrote. If the software front's artifacts are stale, the fix is to run devaing, not to have Brainia infer project state.
- **It does not write outside `vault/cross/`.** Part A writes nothing, and Part B writes promotions there and nowhere else.
- **It does not touch the sibling folder.** Read-only, always. This includes `mines_durable` artifacts, which are mined, never edited.
- **It does not invent state.** If an artifact does not say it, the report does not claim it.
- **It does not save every candidate it finds.** A candidate that fails the admission filter is dropped, not stored "just in case."
- **It does not decide a promotion above Project by itself.** It proposes; the user confirms.

## Success criteria

Sync is successful when:
1. Every active front with a non-empty `reads_back` or `mines_durable` was visited
2. Every promotion carries a source citation with a real date per factual claim
3. No source artifact was copied or moved into the vault, and Part A wrote nothing
4. Old and missing artifacts were reported rather than filled in with inference
5. Nothing was written outside `vault/cross/`
6. The sibling folders are byte-for-byte unchanged
7. Every durable finding kept passed all three admission-filter legs
8. No finding was promoted past Project scope without the user's confirmation
9. No finding exists at more than one level after the run. Promotion left no second copy

## Error Handling

- **`active_fronts` missing** — send the user to `/onboarding`, do not guess the fronts.
- **Front pack missing for an active front** — a front with no pack is valid and simply has nothing to sync. Skip it silently.
- **`vault/cross/stacks/` absent** — create it on the first confirmed Stack promotion. Part A needs no folder, since it writes nothing.
- **Sibling folder absent** — report it. The front may have been renamed or moved, which is normal and is the user's call, not something to auto-correct.
- **Artifact unparseable** — record what could be read, flag the rest, never fabricate the gap.
- **`mines_durable` absent**: that front simply has no durable-knowledge pass this run. The state report still runs if `reads_back` is set. Skip Part B silently, same as a missing front pack.
- **A pending promotion from a prior run is never confirmed**: leave it pending indefinitely. It is already safely stored at Project level, in the project's own file; there is no deadline that forces a decision.
