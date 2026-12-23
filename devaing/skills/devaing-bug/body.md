# devaing-bug

Convert a bug report into a structured, actionable GitHub issue ready for an agent to take.

## Opening — Welcome message

```
╔══════════════════════════════════════════════════════════════╗
║  devaing-bug: logging a problem                             ║
╚══════════════════════════════════════════════════════════════╝

I'm going to turn your report into a structured task ready to fix.

Here's what's going to happen:

  1. Investigate the code to understand what's failing
  2. Propose the likely cause and how to verify the fix
  3. Log the problem formally
  4. Assign it to the right part of the project
```

## Step 1 — Read context

Read `CONTEXT.md` and the relevant code area related to the bug description.

## Step 2 — Investigate

Before creating the issue, investigate the codebase to find the probable cause:

- Locate the code path related to the reported behavior
- Identify the likely root cause
- Determine what a correct fix would look like
- Identify how to verify the fix works

If the root cause is not obvious after reading the code (ambiguous stack trace, intermittent behavior, multiple possible causes), run a diagnosis before proceeding. This is a suggestion with a fallback, not a requirement.

**Availability check:** a `diagnose` skill is listed among this session's available skills, or `$HOME/.claude/skills/diagnose/SKILL.md` exists on disk.

- **present:** invoke `diagnose` and tell it to stop at the confirmed cause: reproduce → minimise → hypothesise → instrument, without its fix and regression-test steps.
- **absent:** run the same loop yourself instead of guessing. Build a fast, deterministic reproduction first (failing test, curl script, or CLI invocation against a fixture): do not skip straight from "read the code" to "propose a fix". Generate 3-5 falsifiable hypotheses and rank them. Instrument only the boundary that distinguishes the top ones, one variable at a time. Tell the user once: "diagnose not installed — running the loop inline."

Either way, this skill registers the problem and does not fix it: `/devaing-work` does, with its tests and its review. Stop when the evidence confirms one hypothesis. If none of the ranked ones holds, stop too, and register the issue with what was ruled out. Then take out of the code whatever you added to diagnose, and put in the issue the reproduction and what you instrumented, so whoever fixes it can use both.

## Step 3 — Assign milestone

Determine which epic/milestone this bug belongs to by comparing the affected part of the product against the milestones. If a phase is live and has not shipped, look first at the epics in its row: run `git fetch origin --prune`, take the highest-numbered row of `git show origin/main:CONTEXT.md` that is not archived, and read it from `git show origin/phase-<N>:CONTEXT.md`. A bug in what that phase built goes to one of those epics, because `/devaing-work` fixes a bug from any other milestone on `main`, where the phase's code is not:

```bash
gh api repos/{owner}/{repo}/milestones --jq '[.[] | {number, title}]'
```

If ambiguous, ask the user one question: "Is this in the '<option A>' or '<option B>' part of the product?"

## Step 4 — Create issue

```bash
ISSUE_URL=$(gh issue create \
  --title "Bug: <concise title>" \
  --milestone "<milestone>" \
  --label "ready-for-agent" \
  --body "$(cat <<'EOF'
## Observed behavior

<what the user described>

## Expected behavior

<what should happen instead>

## Steps to reproduce

1. <step>
2. <step>

## Root cause

<probable root cause from the investigation, including relevant code area>

## Proposed fix

<what to change and how to verify it works>

## Acceptance criteria

- [ ] Bug reproducido con test que falla en el código actual
- [ ] Test pasa con el fix aplicado
- [ ] <criterio funcional específico para verificar el fix>
- [ ] No regression in related functionality
EOF
)")
ISSUE_N=$(echo "$ISSUE_URL" | grep -o '[0-9]*$')
```

## Step 5 — Update CONTEXT.md

If the bug reveals a constraint, edge case, or architectural behavior not documented in CONTEXT.md, update the relevant section and commit:

```bash
git add CONTEXT.md
git commit -m "docs: update CONTEXT.md — constraint surfaced by bug #N"
git push
```

If nothing new emerged, skip.

If the bug itself is a gotcha — the wrong implementation looked plausible from reading existing code — also record it, but only if all three hold: it is not discoverable by reading the code, it generalizes past one component, and the obvious approach is wrong. Append to `docs/agents/conventions-and-gotchas.md` (read on demand; never to CLAUDE.md or AGENTS.md, which load every session), creating it with the heading `# Conventions & gotchas` if absent:

```
- **<name>**: <what the wrong pattern looks like> → <correct pattern>. [Why: <one-line reason>]
```

If `AGENTS.md` exists and does not mention `conventions-and-gotchas.md`, append one line: `Traps found while working: docs/agents/conventions-and-gotchas.md (read on demand, before changing unfamiliar code).` Never duplicate it. If there is no `AGENTS.md`, tell the user that nothing points to the file yet. Leave any existing `## Tactical anti-patterns` or `## Conventions & gotchas` section where it is; moving it needs the user's agreement.

```bash
git add docs/agents/conventions-and-gotchas.md 2>/dev/null
git add AGENTS.md 2>/dev/null
git commit -m "docs: add gotcha surfaced by bug #N"
git push
```

## Closing

```
✓ Problem #<N> logged under "<name>".

What's next?

  → To have an agent fix it now:
    /devaing-work #<N>
```
