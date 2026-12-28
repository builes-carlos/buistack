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
7. Adversarial review: runs automatically, without asking, when the issue being closed is the last open one in the epic; skipped otherwise. Reviews the full epic diff (`origin/phase-<n>...epic/<slug>` (three-dot, after a fetch)), constructs failure scenarios. A HIGH finding is fixed or reverted, never documented away; lesser ones can go to Known limitations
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

`devaing-phase-def` opens a phase and stays available until every epic has its issues, `devaing-phase-revise` adjusts it once it has issues and until it ships, `devaing-work` marks it `Complete` (or `In Progress` again, when one of its epics gets a new issue) and `devaing-ship` archives it. The state is read from the phase's own branch, `phase-<n>`, and only the issues of the epics in the phase's row count.

---

## How it works

### Epic branches + ownership lock

Each GitHub milestone maps to a `epic/<slug>` branch. The first developer to claim an issue in the milestone becomes the owner, through GitHub issue assignment. The lock is advisory: `/devaing-work` warns anyone else and offers other epics, and they can still take it. One person per epic keeps merge conflicts out of the epic while parallel work happens across epics (Dev A on `epic/auth`, Dev B on `epic/billing`).

Branch lifecycle: created lazily on first issue claim. Auto-merged into the phase branch `phase-<n>` when the last issue closes (main only receives the phase later, at `/devaing-ship`). Deleted after merge.

### Health audit via CHECKPOINTS

`devaing-init` commits `CHECKPOINTS.md` to the project root. `/devaing-director` runs eight checks on every run: the six categories in that file (C1 to C6) and two quality checks (C7, critical patterns in AGENTS.md; C8, operational skills).

### Prototype as living skeleton

The prototype built in phase-def is not deleted after review. Each devaing-work slice replaces one mock screen with real implementation; all other screens stay intact as scaffolding. Screens must be stateless and presentational — no local state, no API calls — so each is independently replaceable without touching adjacent screens.

When Stitch is used as the prototyper, it exports `DESIGN.md` (colors, typography, spacing, component patterns). devaing-work reads this before implementing any UI slice.

### Production-grade deployment

devaing-ship is the only path to prod. It derives everything from git state:

- **Ship tags** (`ship/*`) mark every deploy. The diff from the last tag tells ship exactly what changed.
- **Seed migrations** use a `_seed_migrations` table (same pattern as schema migrations) to track which reference data files have run. Never re-run, never manual.
- **First deploy** has two paths: provision fresh prod, or adopt an existing one (establish baseline without re-running anything already live).

### Multi-LLM portability

Setting devaing up needs Claude Code: the installer links the skills for Claude Code only, and `/devaing-init` is not among the copies it writes into a project. On a project already initialized, Codex, Aider, Cursor or any agent that can read files can follow the rest of the workflow from the copies in `.devaing/skills/`, with `.devaing/AGENTS.md` as the routing table:

```
.devaing/skills/work.md
.devaing/skills/phase-def.md
.devaing/skills/ship.md
.devaing/skills/director.md
...
```

Every later `/devaing-init` overwrites the copies with the installed version, so run it again after updating devaing. The `subagent_cli:` field in `.devaing.md` is the command those agents launch an agent with; [dispatch.md](../harnessing/doctrine/dispatch.md) has the default and the permissions it needs.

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
| `.devaing/gate/doc_lint.json` (you write it) | Turns on the documentation lint's parent-link, lane-trace and EARS rules; what the lint checks without it is in the docstring of [doc_lint.py](scripts/gate/doc_lint.py) |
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

With Python 3 and the sibling `harnessing/`, the script has harnessing's installer install harnessing and link each `skills/devaing-*/` folder into `~/.claude/skills/`, so a `git pull` updates the installed skills. Where no link can be made it copies and says so: run it again after each update. `bash install.sh --check` reports the state and writes nothing. One install runs at a time, and a run that was cut short is finished by running it again. No project is touched: to point a project at the doctrine, run `python harnessing/install.py --path <project>` from the clone root.

A copy you edited is saved under `~/.buistack/backups/` before it is replaced, and the output names the folder. What the installer cannot recognize as devaing's is left alone and reported as obstructed. A `~/.claude/skills` that leads into a buistack source folder is refused.

A linked skill is the clone's own file, so whatever writes to the installed path writes into the clone. An installer from before links, run from another clone, copies its old skills straight through them and reports success. `git status` in the linked clone shows it, and `git checkout -- devaing/skills` restores the files.

**The links point into this clone.** Moving or deleting it leaves them dangling and the commands disappear. Run `bash install.sh` from the clone's new place (clone again if it is gone). Running it from another clone moves the links there.

---

## Design decisions

Why there are no PRDs, why milestones are epics, why phases are discovered one at a time and the rest of the rationale are in [STRATEGY.md](STRATEGY.md#key-design-decisions).

---

## What devaing is NOT

- Not a process for large teams
- Not a way to skip thinking (the discovery interview is mandatory and expensive — that is the investment)
- Not Jira (Jira is for human communication, outside the framework)
- Not vibe coding with structure added on top (the structure is intentional and non-negotiable)
