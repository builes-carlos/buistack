# Doctrine, the software half

How software gets built with agents. This is the instrumentation of the universal
doctrine in `harnessing/`, which is the authority and is never repeated here. If a rule
below reads like it would apply to any kind of work, it is in the wrong file.

Two role names appear throughout. `Faber` is the one who builds. `Testarossa` is the one
who verifies against the requirement rather than against the implementation. Their full
definition, their lifetime and their model live in `harnessing/doctrine/universal.md`.

## Risk decides rigor

Before starting, the question that changes everything is whether the work is going to
production or is going to be looked at.

**Mock or demo.** No tests, no type checks, no lint. Done means it looks right.

**Production.** Full rigor. Tests written to break the thing. Review in fresh context.
Verification measured, not assumed.

If the level is not clear, ask before starting. It is one question and it changes the
cost of everything after it.

## Specification

**A spec is a disposable contract.** It governs while the slice is being built, then it
gets folded into the feature area document and deleted. Two living documents describing the
same thing will disagree, and nobody will know which one is current.

**One document per product area, never one per story.**

[Why: a project that kept one living document per user story ended up with 99 files and
433,000 words. Two documents in the same repository gave two different counts for the
same thing, 42 and 95, and both were checked in.]

**Acceptance criteria go in EARS.** A trigger and a response: WHEN or IF or WHILE or
WHERE something happens, THE SYSTEM SHALL do something. A criterion without a trigger is
a wish.

**Anything checkable by a regular expression goes to a lint in CI**, not to an agent
asked to count it. Missing sections, broken links, leftover TBDs.

[Why: 191 lines of standard library hold five invariants on every push, with no session
present and no tokens spent.]

**A claim in a spec about how existing code behaves needs a file and line citation.**
Without one it is a guess, and the guess governs the build.

**Before designing anything that discriminates over a dimension, inventory that
dimension in full.** A gate, a feature flag, a cutoff.

[Why: a notification module shipped with a toggle that had no effect on seventeen of the
notification types, because the toggle was designed before anyone counted them.]

## Slices

**One vertical slice at a time.** Never two in the same working tree.

**Say what the slice is worth before it starts.** A two-line fix and an afternoon of
work are read differently: the first should not send a builder through the whole
repository, the second should not be rushed to fit a number nobody set.

**An isolated worktree when the slice would share the folder** with something else that is
open: another slice, another session, changes nobody committed. On its own, a branch in the
current folder is enough.

**An issue is a tool, not a rite.** It is worth opening when the work has to be resumed
in another session or handed to someone else. For a two-minute fix it is overhead.

**The phase plan lives in a project document, not scattered across issues.**

**The agent closes the issue once it is verified:** tests green, every criterion confirmed on
the diff, the review's findings settled. The person's check is the QA at the end of the phase,
on the running product, and what it finds becomes a new issue.

## Building

**No obvious comments.** The scope rule that governs this is in `harnessing/`, and
here it means one more thing: a comment restating what the line already says is scope
nobody asked for.

**A silent catch is not a fix.** If it fails without the user finding out, the visible
surface of the error is part of the fix.

**Look at the screen before handing over a UI change.** Bring up the browser and look.
A green suite and a green build do not know what the page looks like.

**A data problem is diagnosed with the rows.** Not with a theory about timestamps.
Pull the actual records and read them.

**Exercising a fix means running the exact failing case**, not a similar one. If the
problem was in the data, the affected rows get corrected in the same session: code that
stops producing bad rows does not repair the bad rows already there.

**When debugging with temporary logging, leave it in until the bug is confirmed gone.**

## Tests

Three layers, each with a different owner, because the person who wrote the code is not
a good judge of whether it is right.

**Layer 1, `Faber`.** Runs its own gates before handing anything over: type check, the
suite. It is an obligation, not a request, and it is not delegated.

**Layer 2, `Testarossa`.** Tests against the requirement, never against the
implementation, and sweeps in the opposite direction from whoever built it. Looking for
what is missing, not confirming what is there.

**Layer 3, the lead.** Reads the diff.

**The automated test is written by the agent, in the same slice and the same commit as the
code.** Not in a follow-up. It is written when the code has branching business logic, fixes a
bug, runs where nobody clicks (a cron, a webhook, a background job), controls access or
touches personal data, or when its criteria ask for one. The rest goes without.

**A criterion is checked against the tree, not against the report.** The builder's
report says what it meant to do. The acceptance criterion is confirmed on the diff or in
the running app, and reading the report and agreeing with it is paraphrase.

**Two rounds, then the person.** A specific failure goes back to the builder with the
case that failed. The cap is two fix rounds per issue in total, counted across every fix
loop, so a fix that only trades one failure for another still spends a round. When the
second round leaves something open, the lead takes the fork to the person: fix it by
hand, record it as a known limitation, or revert. A known risk in what the change touches
(a HIGH finding) cannot be recorded as a limitation, only fixed or reverted, as below. A
third round usually means the fix is not the problem.

**A test has to die with the mutant.** Break by hand the thing it claims to protect,
confirm the test fails, put it back. A test that passes against broken code is worse
than no test, because it buys confidence it has not earned.

**Do not pad with speculative tests outside the scope asked for.**

[Why: a suite of 1052 tests was green while eight form fields were never being sent.
Every one of those tests asserted what the code did.]

**Review in fresh context** when the slice touches authentication, money, data
mutations or migrations, or when it runs past roughly 300 lines. Below that,
self-review is enough. When that slice is the whole pull request, the adversarial review
below is that review: one fresh context per change, not two. Whoever reviews is told to break the invariant, not to confirm
the happy path.

**Before a PR is opened or updated, an adversarial review in fresh context runs over
the PR's whole diff against the integration branch,** not slice by slice. What it finds
is fixed before the PR. The human reviewer should not be the first to find the bug.

**No PR ships a known risk in what it changes.** Close it or take that part out. "Out
of scope" is for what the PR does not touch.

**Access control and health or personal data get at least one test against a real
database,** not only mocked queries matched by regex.

[Why: three PRs came back blocked from review. The verifier had been told which variants
to check and missed the neighbouring path, two findings had been declared as known
risks, and the access rules were tested only against mocked SQL.]

**Which gates a change actually needs** is the software reading of sizing verification
to the change. A copy edit does not need the type check. A shared type does. A style
change needs the screen and not the suite. Running the whole battery by reflex hides
which gate was the one that mattered.

## Documentation

**Code and the document that governs it stay in sync in the same task**, in both
directions.

**The lead updates the feature area document when the issue closes**, in the commit that
updates the project's documents, from what `Faber` reports. The lead owns the spec. Method
rules are written only by the lead and a change is approved by the person.

**The top-level document drifts in silence.** When a cross-cutting fact changes, search
the top-level document for the old claim.

[Why: two documents in the same repository stated 42 and 95 for the same count, because
one was updated and the other was not.]

## Enforcement

Instruction is not enforcement, and that rule is in `harnessing/`. Here is what it means
for a repository.

**The teeth live at the merge boundary.** Rules are declared where every agent reads
them, but what must not rot is forced in CI, which runs with no session present. That is
the whole point: when someone merges from their laptop, no skill is running.

**A red workflow blocks nothing by itself.** People merge anyway. It blocks only when it
is a required status check in branch protection, which is repository configuration, not
workflow configuration.

**A skill can create the gate and can never be the gate.** It writes the workflow,
generates the check scripts into the repository, and sets branch protection. If the
logic lived inside the skill it would be instruction again.

**A feed gate can be gamed** by touching the living document with an empty line. It
raises the floor. It does not manufacture care. Say so when proposing one.

## Git

**`git stash` is invisible.** Commit to a throwaway branch instead, `wip/<topic>-<date>`.
Run `git stash list` at the start of any non-trivial session, because someone else's
stash is someone else's lost work.

**Resolving a conflict and committing are two steps, never chained.** Check that no
marker survived before committing.

**Commit and push only when the person asks.** If the current branch is the deploy
branch, branch first. A push to production triggers a deploy and never happens without
an explicit order. Invoking a devaing skill is that ask for what its own steps commit,
push and merge: `devaing-work` on `epic/*`, `phase-*` and `hotfix/*`; `devaing-init` for the
project's setup, its first `prod` branch included; `devaing-phase-def`,
`devaing-phase-revise` and `devaing-bug` for the project's documents and the phase branch;
`devaing-ship` for the merge to `main`, the tags and the records of a release. None of them
covers a deploy to production: `devaing-ship` asks for that one when it gets there.

**The commit message is written by the agent and captures the structural reason for the
change**, not the list of files touched. The file list is already in the diff.

## Security

**Never commit an environment file.** The anonymous key belongs in the frontend, the
service role key only in the backend, and a database password is never exposed to a
client.

**Always an ORM or parameterized queries.** Never string concatenation into a query.
