# devaing

Vibe coding fails the second time you sit down.

Not because the AI got worse. Because the context window filled up, you lost the thread, and now you're re-explaining the same architecture decisions from two sessions ago. The AI builds confidently — toward something slightly wrong.

devaing is a discipline for building products with AI. Eight Claude Code skills that enforce one rule: **every piece of work is a self-contained GitHub issue with enough context for any agent to execute without re-explanation**. You validate what matters — the problem, the prototype, scope changes. The agent handles the rest.

Targets solo builders, dev pairs, and early-stage startups. Not a large-team process. Not vibe coding (no structure). The middle path.

---

## Where the rules live

[`DOCTRINE.md`](DOCTRINE.md) holds how software gets built here: risk and rigor,
specification, slices, the three test layers, documentation, enforcement, git.

It is the software half of a larger doctrine. The universal half, how anything gets
dispatched to an agent at all, lives in [harnessing](../harnessing/) and is the
authority for anything this file does not cover. devaing requires harnessing:
`/devaing-work` checks for it and stops without it.

## The core insight

GitHub Issues is not bureaucracy. It is a **token rationalization system**.

Each issue is a miniature spec that is always current because it is the thing you are working on right now. It contains the full context for one vertical slice: what to build, acceptance criteria, which epic it belongs to. The agent reads the issue, implements, reports back. No memory of previous sessions required.

Three things prevent context rot:

**1. One implementer sub-agent per epic, fresh reviewers.** Issues are implemented by a sub-agent (harnessing's `Faber`) that starts with a clean context window. It receives a filtered CONTEXT.md (architecture, domain glossary, key constraints, not phase history) plus the full issue. Its zone is the epic branch, so one covers the epic's issues and their fix rounds; it is dropped after a Revert. Every review and verification is a new `Testarossa`. How long an agent lives, when it is replaced and which model it runs on are [harnessing's doctrine](../harnessing/doctrine/universal.md), and how it is launched, in Claude Code or through `subagent_cli`, is in [dispatch.md](../harnessing/doctrine/dispatch.md).

**2. CONTEXT.md as the living truth.** One file at the project root, updated after every issue closes. Domain glossary, architecture decisions, key constraints, known limitations. Any session can pick up any issue without a briefing.

**3. Human validation at the right moments only.** Product discovery when the project starts (a seed question, then grill-me). Phase discovery at the start of each phase (phase intent, then grill-me, after a backlog cross-reference from Phase 2 on). Epic list approval. The prototype review loop before issues are generated. A scope change mid-phase goes through `/devaing-phase-revise` and its structured question set. Everything else the agent executes without asking.

---

## The eight skills

| Skill | When to run | What it does |
|-------|-------------|--------------|
| `/devaing-director` | Every session | Project state + health audit + next step recommendation. Type `y` to execute the recommended skill. Full workflow navigable from a single command. |
| `/devaing-init` | Once per project | Creates repo, CI, GitHub Project, AGENTS.md, CONTEXT.md, CHECKPOINTS.md, and seeds infrastructure on an existing codebase. Kicks off Phase 1 via discovery interview. |
| `/devaing-phase-def` | Start of each phase | Discovery, epics, prototype, review loop, issue generation. Does not close until issues are created. |
| `/devaing-work` | Every build session | Claim an epic branch, implement via sub-agent (one per epic), self-verify AC + tests, automatic adversarial review on the last issue of the epic. Auto-merges the epic into its phase branch (`phase-<n>`) on the last issue; `/devaing-ship` merges the phase branch to main. |
| `/devaing-phase-revise` | During implementation, or after the phase completes and before it ships | Adjust scope, prototype, or business logic. Add a net-new feature area. Also works on a Complete phase that has not shipped. After a ship, additions go Direct (`/devaing-work`) or into a new phase. |
| `/devaing-ship` | Phase complete, or hotfix / Direct work ready | Merge `phase-<n>` to main (phase complete only), then deploy to prod: diff from last tag, ordered checklist (snapshot → migrations → seeds → code), git tag, archive shipped phases. A hotfix or Direct ship works with no phase, or while a phase is In Progress, and does not merge the unfinished phase; afterwards it merges main into the open `phase-<n>` so the phase does not diverge (a conflict stops and goes to the person). |
| `/devaing-bug "..."` | When something breaks | Bug description → structured GitHub issue with diagnosis and regression test criteria. |
| `/devaing-help` | When disoriented | Framework reference: all 8 skills, typical flow, where to learn more. |

---

## Worked example

### Init (once per project)

```
/devaing-init cta-autos
```

Asks two questions: granularity (Broad / Balanced / Detailed) and prototyper (Claude / Stitch / MCP). Then runs a product discovery session — a seed question followed by a structured interview. Writes CONTEXT.md from the answers.

Creates: GitHub repo, GitHub Project, triage labels, CI workflow, AGENTS.md (with a CLAUDE.md that imports it), CHECKPOINTS.md, seeds infrastructure (`_seed_migrations` table + runner, existing codebases only), and the portable `.devaing/skills/` layer.

Ends by calling `/devaing-phase-def` for Phase 1.

### Define a phase

```
/devaing-phase-def
```

Validates CONTEXT.md ("here's what I know — anything to correct?"), proposes epics for approval, builds prototype screens, enters a review loop. Adjust screens, epics, or business logic as many times as needed. On "looks good" → generates all issues in natural implementation order, creates GitHub milestones, adds issues to the Project board.

Does not close until issues are created.

### Build loop

```
/devaing-work #12
```

Per issue:

1. Checks for an orphaned branch from a prior session (resumes on it instead of starting over)
2. Reads `DESIGN.md` for design system tokens if it exists (Stitch output)
3. Hands the issue to the epic's **implementer sub-agent** (one per epic, which also takes its fix rounds; dropped after a Revert) with filtered CONTEXT.md + full issue + relevant prototype screen
4. Sub-agent commits to `epic/<slug>`, reports back
5. Self-verification: runs test suite, checks each acceptance criterion against the diff, not the report (confirmed, not covered or unchecked). Fix loops share a cap of two fix rounds per issue in total, then the person decides (fix by hand, known limitation, revert)
6. If the diff touches migrations or seeds: `ce-data-integrity-guardian` reviews first
7. Adversarial review: runs automatically, without asking, when the issue being closed is the last open one in the epic; skipped otherwise. Reviews the full epic diff (`origin/phase-<n>...epic/<slug>` (three-dot, after a fetch)), constructs failure scenarios
8. Updates CONTEXT.md, closes issue
9. If last issue in epic: auto-merges `epic/<slug>` into `phase-<n>` (not main), deletes branch. An epic that ran out of issues another way (a revision, a session that ended early) is reviewed and merged by the next `/devaing-work`. `phase-<n>` reaches main only when `/devaing-ship` merges it
10. If every epic of the phase has issues, none is open, and no epic branch is left to merge: sets its Status to Complete in CONTEXT.md. QA on `phase-<n>`; `/devaing-ship` merges it to main

### Deploy

```
/devaing-ship
```

Reads last ship tag (`git tag --list "ship/*"`). First deploy: provisions prod, runs migrations + seeds, sets env vars. Incremental: diffs from last tag — code only = quick deploy; migrations or seeds or env var changes = full ordered checklist with DB snapshot first.

Tags the release (`ship/phase-1`, or `ship/hotfix-<date>` for a hotfix or Direct ship), archives a shipped phase to CONTEXT_ARCHIVE.md. Before merging a phase it checks that no epic was left out of it.

### Navigate without remembering commands

```
/devaing-director
```

Shows: project state, health audit (CHECKPOINTS), next task, recommended command. Type `y` to execute immediately. Someone who has never used devaing can navigate an entire phase from this one command.

---

## Phase lifecycle

Three skills move phase state: `devaing-phase-def` opens a phase, `devaing-work` marks it `Complete` (or `In Progress` again, when one of its epics gets a new issue), `devaing-ship` archives it. The other five operate within it.

The state is read from the phase's own branch, `phase-<n>`: `main` keeps saying `In Progress` until the phase ships. The epics in the phase's row are its scope, and only their issues count.

| State | Triggered by | `/devaing-phase-def` | `/devaing-phase-revise` |
|-------|-------------|----------------------|-------------------------|
| No active phase | `devaing-init` (first time) or `devaing-ship` (phase archived) | ✓ starts new phase | ✗ no active phase |
| setup-interrupted | `devaing-phase-def` interrupted before prototype | ✓ resumes at prototype step | ✗ no issues yet |
| prototype-pending | `devaing-phase-def` complete, prototype awaiting approval | ✓ resumes review loop | ✗ no issues yet |
| implementing | `devaing-phase-def` generates issues and closes | ✗ definition closed | ✓ opens |
| phase-closing | the last open issue is gone but an epic is not merged into the phase yet (`devaing-work` finishes it) | ✗ | ✓ opens |
| phase-complete | `devaing-work` closes the phase | ✗ until it ships | ✓ add something before ship (after ship it is archived and additions go Direct or a new phase) |

`/devaing-phase-def` is available while no issues exist. Once it has generated the issues of every epic it closes, and `/devaing-phase-revise` opens. They overlap in one case: an epic of the phase has no issues, because a session ended halfway. Then `/devaing-phase-def` generates them, or `/devaing-phase-revise` takes the epic out.

---

## How it works

### Epic branches + ownership lock

Each GitHub milestone maps to a `epic/<slug>` branch. The first developer to claim an issue in the milestone becomes the owner — enforced via GitHub issue assignment. One person per epic eliminates merge conflicts within the epic while parallel work happens across epics (Dev A on `epic/auth`, Dev B on `epic/billing`).

Branch lifecycle: created lazily on first issue claim. Auto-merged into the phase branch `phase-<n>` when the last issue closes (main only receives the phase later, at `/devaing-ship`). Deleted after merge.

### Self-verification + adversarial review

After each sub-agent commit, devaing-work:

1. Detects and runs the project's test suite (`npm test` / `pytest` / `cargo test`)
2. Checks each `- [ ]` acceptance criterion from the issue against the diff, not against the sub-agent's report
3. On the last issue in an epic: runs `ce-adversarial-reviewer` on the full epic diff — it constructs failure scenarios rather than pattern-matching against known issues. A HIGH finding cannot be documented away: fix now (the epic's implementer) or revert; MEDIUM/LOW findings can go to Known limitations. Every fix loop (tests, acceptance criteria, adversarial findings) shares one cap: two fix rounds per issue in total; after that the person decides (for tests and criteria: fix by hand, document or revert; for a HIGH finding: fix by hand or revert). Revert resets to the commit before the issue's first commit.

For diffs touching migration or seed files: `ce-data-integrity-guardian` runs before adversarial review — checks migration safety, data constraints, transaction boundaries.

### Health audit via CHECKPOINTS

`CHECKPOINTS.md` is committed to the project root by `devaing-init`. Six categories evaluated mechanically by `/devaing-director` on every run:

- **C1 — Setup integrity:** CONTEXT.md, .devaing.md, AGENTS.md and the CLAUDE.md that imports it, .devaing/skills/ present and up to date
- **C2 — Phase coherence:** at most one phase In Progress; no closed milestone with open issues
- **C3 — Epic coherence:** no orphan issues (open issues without a milestone)
- **C4 — Branch coherence:** prod branch exists; no rogue work commits on main
- **C5 — Documentation coherence:** active phase has at least one open milestone; CONTEXT_ARCHIVE.md exists once a phase has shipped
- **C6 — Context size:** CONTEXT.md is under 200 lines

All clear = one line. Violations = `⚠` warnings before the status report.

### Prototype as living skeleton

The prototype built in phase-def is not deleted after review. Each devaing-work slice replaces one mock screen with real implementation; all other screens stay intact as scaffolding. Screens must be stateless and presentational — no local state, no API calls — so each is independently replaceable without touching adjacent screens.

When Stitch is used as the prototyper, it exports `DESIGN.md` (colors, typography, spacing, component patterns). devaing-work reads this before implementing any UI slice.

### Production-grade deployment

devaing-ship is the only path to prod. It derives everything from git state:

- **Ship tags** (`ship/*`) mark every deploy. The diff from the last tag tells ship exactly what changed.
- **Seed migrations** use a `_seed_migrations` table (same pattern as schema migrations) to track which reference data files have run. Never re-run, never manual.
- **First deploy** has two paths: provision fresh prod, or adopt an existing one (establish baseline without re-running anything already live).

### Multi-LLM portability

devaing-init copies all skill execution bodies to `.devaing/skills/` in your project and writes `.devaing/AGENTS.md` with a routing table. Every later run overwrites the copies with the installed version, so run it again after updating devaing:

```
.devaing/skills/work.md
.devaing/skills/phase-def.md
.devaing/skills/ship.md
.devaing/skills/director.md
...
```

Codex, Aider, Cursor, or any agent that can read files can drive the full devaing workflow. The `subagent_cli:` field in `.devaing.md` is the command they launch an agent with; [dispatch.md](../harnessing/doctrine/dispatch.md) has the default and the permissions it needs.

---

## What lands in your repo

| File/Dir | Purpose |
|----------|---------|
| `CONTEXT.md` | Living truth: domain glossary, architecture, constraints, known limitations, phase state |
| `CHECKPOINTS.md` | Objective health criteria. Director audits them on every run. Human-readable for manual audits. |
| `.devaing.md` | Per-project config: granularity, prototyper, GitHub Project number, subagent_cli, enforcement (gate/off) |
| `AGENTS.md` | Agent execution conventions: issue tracker, triage labels, domain docs, workflow spec, guardrails, critical patterns |
| `CLAUDE.md` | A shell that imports `AGENTS.md`, so Claude Code reads it |
| `DESIGN.md` | Design system from Stitch: colors, typography, spacing, components (if using Stitch) |
| `.devaing/skills/` | Portable skill bodies for Codex/Aider/Cursor and other LLM runtimes |
| `.devaing/AGENTS.md` | Routing table for non-Claude Code runtimes |
| `docs/adr/` | Architecture Decision Records for non-obvious decisions, if the project keeps them |
| `docs/agents/` | Supporting agent docs: issue-tracker.md, triage-labels.md, domain.md, conventions-and-gotchas.md (traps found while working, read on demand) |
| `prisma/seeds/` (or `db/seeds/`) | Seed migration runner + `_seed_migrations` tracking table |
| `.github/workflows/ci.yml` | CI pipeline created by init based on detected stack |
| `.github/workflows/devaing-gate.yml` (optional) | Docs-sync + migration-collision + documentation-lint checks — installed only if you opt in during init (`enforcement: gate`) |
| `.devaing/gate/*.py` (optional) | Stdlib checker scripts the gate workflow runs; copied in only when the gate is enabled |
| `.devaing/gate/doc_lint.json` (you write it) | Turns on the documentation lint's parent-link, lane-trace and EARS rules; init never writes it, and without it the lint only checks that every relative link, and its `#anchor`, resolves, and that a quoted section name cited in prose and grammatically bound to a markdown document (`the "X" section of README.md`) is a heading of that document |
| `CONTEXT_ARCHIVE.md` | Shipped phases moved here by devaing-ship (keeps CONTEXT.md lean across many phases) |

---

## Prerequisites

**harnessing**, installed by `install.sh` from the same clone; it needs Python 3. Without it `/devaing-work` stops before dispatching anything. As a plugin, devaing brings harnessing with it. brainia is not required: with a vault, `/devaing-init` reads what your notes already say and asks only the rest.

**1. Claude Code**

Download from [claude.ai/code](https://claude.ai/code). Requires a Pro, Max, Ultra, Team or Enterprise plan, or a Console account.

**2. GitHub CLI**

```bash
# Mac
brew install gh

# Windows
winget install GitHub.cli

# Linux — see cli.github.com/manual/installation
```

Authenticate:

```bash
gh auth login
```

**3. Optional review plugin `compound-engineering`** (recommended)

Provides `ce-adversarial-reviewer` and `ce-data-integrity-guardian`, used by devaing-work for review passes. devaing-work runs without it: the same review is done by a new `Testarossa`.

```bash
claude plugin install compound-engineering
```

If that fails:

```bash
claude plugin marketplace add EveryInc/compound-engineering-plugin
claude plugin install compound-engineering
```

---

## Installation

```bash
git clone https://github.com/builes-carlos/buistack.git
cd buistack/devaing
bash install.sh
```

Restart Claude Code. The eight `/devaing-*` skills load immediately.

**What the script does:**

- With Python 3 and the sibling `harnessing/`, hands the whole job to harnessing's installer: it installs harnessing and links each `skills/devaing-*/` folder into `~/.claude/skills/` (a symlink on Linux and macOS, a directory junction on Windows, no admin needed). A `git pull` updates the installed skills. Where neither link works it copies and says so; run it again after each update.
- Replaces only what it can recognize as devaing's by content (`shipped.sha256` lists every version published). A copy you edited is saved under `~/.buistack/backups/` first, and the output names the folder. Anything else at a skill's path is reported as obstructed and left alone: move it away and run again. A `~/.claude/skills` that leads into a buistack source folder is refused.
- No project is touched. For another runtime, or to point a project at the doctrine, run `python harnessing/install.py --path <project>` from the clone root.

`bash install.sh --check` reports the same, writes nothing and exits non-zero while anything is missing or stale. One install runs at a time, and a run that was cut short is finished by running it again. Without the sibling `harnessing/` or without Python 3, the script copies devaing's skills, names what to run and exits non-zero.

A linked skill is the clone's own file, so whatever writes to the installed path writes into the clone. An installer from before links, run from another clone, copies its old skills straight through them and reports success. `git status` in the linked clone shows it, and `git checkout -- devaing/skills` restores the files.

**The links point into this clone.** Moving or deleting it leaves them dangling and the commands disappear. Run `bash install.sh` from the clone's new place (clone again if it is gone): dangling devaing links are relinked. Running it from another clone moves the links there, and nothing in the old clone changes. A link to anywhere else is reported as obstructed.

SKILL.md is the thin adapter Claude Code loads; it runs the body.md beside it. A project's `.devaing/skills/` copies are real files, written by `devaing-init` for the other runtimes.

---

## Design decisions

**No PRDs.** PRDs are expensive intermediaries nobody reads. Issues with acceptance criteria are the spec. ADRs capture non-obvious decisions after implementation, when the actual tradeoffs are known — not before, when they are speculation.

**Milestones are epics.** GitHub milestones group issues by epic. You navigate by milestone, not by flat issue list. Flat lists do not scale past 20 issues.

**Phases scope what gets built.** Each phase runs a full discovery cycle before generating issues. Future phases are defined when their phase starts, not upfront. Speculative backlogs rot before they are worked.

**Human validation at the right moments only.** Five gates in the full flow, as `STRATEGY.md` lists them: product discovery in init, phase discovery in phase-def, the backlog cross-reference from Phase 2 on, the epic list approval, and the prototype review loop. A scope change mid-phase is validated through `/devaing-phase-revise`. Everything else the agent executes without asking.

**Adversarial review, not pattern-matching.** The code reviewer constructs failure scenarios — what would break this, what edge case was missed — rather than checking against a known list of anti-patterns. It reviews the full epic diff at close, not just the last commit.

**Known limitations are first-class.** CONTEXT.md has a `## Known limitations` section — distinct from ADRs and constraints. Problems we know about and are not fixing yet: what the problem is, why it is deferred, what would trigger the fix. devaing-work records these at issue close, from the implementer's report and the review findings.

---

## What devaing is NOT

- Not a process for large teams
- Not a way to skip thinking (the discovery interview is mandatory and expensive — that is the investment)
- Not Jira (Jira is for human communication, outside the framework)
- Not vibe coding with structure added on top (the structure is intentional and non-negotiable)

---

## Development toolkit

The `scripts/` directory holds the checks devaing runs on its own skills.

### Validate a skill

Checks frontmatter: required fields, allowed fields, kebab-case name, max 64-char name, max 1024-char description.

```bash
python -m scripts.quick_validate skills/<skill-name>
```
