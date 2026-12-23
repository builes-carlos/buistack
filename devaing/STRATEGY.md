# Strategy: devaing-init (and the devaing framework)

## What devaing is

A hyper-agile framework for building products with AI. Targets solo builders, dev pairs, and early-stage startups who want product fast without heavy process. Not a large-team process. Not vibe coding (no structure). The middle path.

**Core insight:** GitHub Issues is not bureaucracy — it's a token rationalization system. Issues let the user work granularly (one issue per session), share work with friends (parallel token consumption), and give agents enough context to execute without re-explanation.

## The eight skills

| Skill | Purpose |
|-------|---------|
| `/devaing-init` | Bootstrap: repo, CI, CONTEXT.md, CHECKPOINTS.md, `.devaing/skills/` portable layer, Phase 1 via phase-def. For existing projects: RE scan + grill-me + dev env validation + seeds scaffold. |
| `/devaing-phase-def` | Define a phase end-to-end: epics, prototype, review loop, issue generation. Generates seed migration issues for epics with reference data. |
| `/devaing-phase-revise` | Adjust scope, prototype, or business logic during implementation. Reads ship tags to note what is not in prod yet. Also adds to a Complete phase that has not shipped; additions to a shipped phase go Direct or into a new phase. |
| `/devaing-work` | Implement GitHub issues on epic branches via sub-agent. Self-verify (tests + AC), adversarial review on the last issue of the epic, auto-merge epic into its phase branch at close (`devaing-ship` merges the phase branch to main). Hotfix flow included. |
| `/devaing-ship` | Ship to prod: first deploy (new or adopt existing), incremental deploys from git diff, ordered checklist, git tagging, archive shipped phases to CONTEXT_ARCHIVE.md. |
| `/devaing-bug` | Bug in natural language → structured issue with diagnosis + regression test criteria → CONTEXT.md |
| `/devaing-director` | Project state, health audit (CHECKPOINTS), next step recommendation, thin orchestrator. Invokes the next skill on y/n confirmation. |
| `/devaing-help` | Static framework reference: what devaing is, all commands, typical flow. No project reads. |

## Key design decisions

### No PRDs
to-prd eliminated entirely. PRDs are expensive intermediaries nobody reads. Issues with acceptance criteria are the spec. ADRs capture non-obvious decisions after implementation.

### init owns "what is this product", phase-def owns "what we build in this phase"
These two responsibilities are strictly separated but both use grill-me. init discovers or reverse-engineers the product and writes a populated CONTEXT.md. phase-def discovers each phase's scope — what problem this phase solves, for whom, and what's out of scope — and then generates issues.

For greenfield projects, init asks a seed question ("¿Qué hace esta app a alto nivel?") with up to 2 follow-up subquestions if the answer is vague, then upgrade → grill-me (seed as context) → downgrade → CONTEXT.md written before any infrastructure is set up. No brainstorm option — grill-me runs directly. For existing projects, init does a RE scan + validation questionnaire + upgrade → grill-me → downgrade, and writes CONTEXT.md from reality. In both cases, CONTEXT.md is fully populated before phase-def ever runs.

### Init handles legacy state automatically
When a framework skill changes structurally (file renames, heading renames, path conventions), `devaing-init` must detect and migrate legacy state automatically on re-runs, silently, with no user intervention. Users invoke `/devaing-init` expecting it to bring the project current; they don't know what the previous template looked like or what changed, and asking them to decide leaks internal mechanics that the skill should own.

For each structural change, detection-and-migration logic is added to the init skill before the main create/augment steps. Migrations rename rather than delete, preserve user content, and flag unresolvable conflicts in the post-run report, but never ask mid-run. An ad-hoc one-time fix applied by hand in a workspace session is a valid scope exit for an urgent case, but it is not a substitute for adding the migration logic to the skill itself. Avoid the counter-pattern of asking "should the skill detect old files and migrate them, or leave as-is?": that forces the user to design the skill instead of just using it.

phase-def runs a grill-me focused on each phase's scope (always, including Phase 1). The model upgrade covers the entire discovery block: for Phase 2+, it's upgrade → backlog cross-reference → backlog selection → phase intent → grill-me → downgrade. For Phase 1, it's upgrade → phase intent → grill-me → downgrade. The phase intent step is an open question ("¿Qué querés que tenga Phase N?") with sub-prompts; the grill-me then deepens that answer using hypotheses derived from known limitations and the selected backlog. If the phase intent was vague, the grill-me leads with its own hypotheses — it never asks the user to repeat what they just said.

Every grill-me in every skill is preceded by the model upgrade prompt and followed by the model downgrade prompt, unless the session already runs on the most capable model: then there is nothing to switch to and neither shows. Both grill-me calls also receive `<granularity>` and calibrate question depth: Broad = 3-5 questions, Balanced = 6-10, Detailed = go deep.

This means the human validations in the full flow are: seed question + grill-me in init (product), phase intent + grill-me in phase-def (phase scope), backlog cross-reference (Phase 2+), epic list approval, and the prototype review loop.

### Milestones = epics
GitHub milestones group issues by epic. Human navigates by milestone, not flat list.

### CONTEXT.md is the single source of truth
Updated after every operation: devaing-work, devaing-bug, devaing-phase-revise. Never stale because it grows with the product.

To prevent context rot from accumulated slice-by-slice notes, devaing-work edits CONTEXT.md surgically (it rewrites the affected sentence, it never appends), keeps feature implementation detail in `docs/features/<slug>.md`, and at epic close removes the Known limitations the epic resolved. Sub-agents only get a filtered CONTEXT.md. Shipped phase rows are archived by devaing-ship. Nothing compresses CONTEXT.md automatically.

### Known limitations section in CONTEXT.md
Distinct from ADRs (decisions made) and key constraints (non-negotiable limits). Captures problems we are aware of and consciously not fixing yet: what the problem is, why it's deferred, what would trigger the fix, and operational guidance for the current state. devaing-work records these at issue close, from the implementer's report and the review findings.

### Epic branches + ownership lock
One branch per milestone (`epic/<slug>`). One person per epic — the first developer to claim an issue in the milestone becomes the owner. Lock is implemented via GitHub issue assignment: devaing-work assigns the issue at claim time and checks existing assignees before starting. If another user owns the epic, the developer is redirected to an available epic.

Parallelism happens between epics, not within them: Dev A on `epic/auth`, Dev B on `epic/billing`. This eliminates merge conflicts within the epic — only one person commits to the branch.

Branch lifecycle: created lazily when the first issue of the epic is claimed. Auto-merged into the phase integration branch `phase-<n>` when the last issue closes; `phase-<n>` reaches main when `devaing-ship` merges it at ship time. Branch deleted after merge.

A session that dies mid-slice loses nothing structural: the epic branch and the issue assignment are exactly where they were. The next `/devaing-work` run finds the existing branch (Step 1's local/remote check) and resumes on it instead of starting the epic over.

### Enforcement gate (optional)
Instruction is not enforcement: a rule in AGENTS.md, or a documentation step inside a skill, only fires when that skill actually runs. Any change that bypasses it — an ad-hoc fix, a collaborator not using devaing, a different agent entirely — feeds nothing back into CONTEXT.md, and nothing downstream notices. The epic-ownership lock above has the same shape: it's a check inside devaing-work, advisory only, easy to race if two people run the skill at the same moment.

The gate is the one layer that doesn't depend on a skill running at all: `.github/workflows/devaing-gate.yml`, installed by init only if the user opts in (`enforcement: gate` in `.devaing.md`, default off). It runs in CI with no agent session present and checks three things, stdlib-only, no framework dependency: (1) domain code changed past a line floor without CONTEXT.md/AGENTS.md/docs/** also changing in the same range — an explicit `[skip-docs-check]` marker in a commit message opts out; (2) a numbered migration file (`migrations/NNN_*.sql`) collides with one already on the target branch under a different name — the actual failure mode observed once two people numbered migrations from their own local checkouts without seeing each other's branch; (3) documentation lint: relative links and cited headings that do not resolve and, when the project configures it, acceptance criteria that are not in EARS. If confirmed a second time, init also marks the gate as a required status check via branch protection — asked separately from installing the workflow, since blocking merges repo-wide is a bigger commitment than adding a check that merely reports.

Off by default because most devaing projects are solo, where the skill runs every time and the gate adds process for no benefit. Exists for the moment a second committer (human or agent) starts landing changes outside the skill.

### Working mode choice
After the opening issue list, the user picks: One (single issue), All (all issues in the epic), Cascade (implement all epics in sequence), or Direct (off-backlog work). Cascade repeats until zero open issues remain in the phase. Direct uses a separate `hotfix/<slug>` branch cut from main and auto-merges to main, with no issue needed; `devaing-ship` deploys it. An issue whose epic is not in the active phase (a bug in something already shipped) also goes Direct, and its pull request closes it.

### Prototype as living skeleton
UI prototypes are not deleted after UX validation. They survive as navigation skeletons. Each devaing-work slice replaces one mock screen with real implementation. The rest stays intact as scaffolding for future slices. UX decisions persist in CONTEXT.md under `## UX conventions`.

Prototype screens must be stateless and presentational — no local state, no API calls, no hardcoded data beyond display fixtures. This constraint keeps each screen independently replaceable without touching adjacent screens.

### Phase definition loop
devaing-phase-def owns the full definition process and does not exit until issues are generated. After the prototype is built, it enters a review loop: the user can adjust screens, epics, or business logic inline, then re-review, as many times as needed. When they confirm "looks good," issues are generated and the definition closes. There is no need to re-run the command or jump to another skill during definition.

/devaing-phase-revise is blocked while the phase is being defined (no issues exist yet). It becomes available once there are issues. If a session ended before every epic had its own, both are available: devaing-phase-def generates the missing ones, or devaing-phase-revise takes the epic out.

### Prototyper selection
The tool that generates the prototype is configured per-project in `.devaing.md` as `prototyper: Claude | Stitch | Other MCP`. Set at init time.

- **Claude**: invokes the built-in `prototype` skill. No external accounts.
- **Stitch**: uses the Stitch MCP server (`https://stitch.googleapis.com/mcp`), which the person registers once with `claude mcp add` and their own API key. Generates higher-quality visual screens. Exports `DESIGN.md` to the project root.
- **Other MCP**: any MCP server already configured. User provides tool name and a brief description of what it expects and returns.

### DESIGN.md as design system bridge
When Stitch (or any external tool) generates the prototype, it exports a `DESIGN.md` file containing the design system: color palette, typography, spacing, and component patterns. devaing-work reads this file before implementing any UI slice and uses its tokens directly. This ensures the implemented code matches the approved visual design without inventing a parallel system.

### Phase state detection matrix
devaing-phase-def detects setup state at every invocation, enabling safe re-entry after interrupted sessions:

| UX conventions in CONTEXT.md | Issues in the phase's epics, open or closed | State | Action |
|---|---|---|---|
| No | None | Interrupted before prototype | Resume at prototype step |
| Yes | None | Prototype built, review in progress | Resume review loop |
| — | Some, but an epic has none | Interrupted while publishing the tasks | Resume with what is missing |
| — | Every epic has some | Definition closed | Block |

### One owner for the phase's state
Every skill answers "where is this phase" the same way:

- **It is read from the remote, on `phase-<n>`.** The local file can be old, and `main` keeps saying `In Progress` until devaing-ship merges the phase, so a skill that trusts the checked-out branch gets a different answer depending on where it runs.
- **Its scope is the Epics column of its row.** An issue in any other milestone is not part of the phase and does not hold it open. Epic, milestone and branch find each other by name, so a name is used once in the life of the repository and does not change.
- **Only three skills write it.** phase-def opens the phase, devaing-work marks it `Complete` or `In Progress` again, devaing-ship archives it. phase-revise and devaing-bug only add or remove issues.
- **`Complete` means every epic has issues, none is open, and no epic branch is outside the phase.** devaing-work checks both before writing it, and devaing-ship checks both again before merging. An epic can run out of issues without being merged (a revision removes the last one, a session ends early), and that code would otherwise be left behind in silence. An epic branch that matches no epic of the phase stops the close too, until the person says to merge it or drop it.

### Sub-agent with fresh context
Issues are implemented by a sub-agent spawned with a clean context. The parent skill passes a filtered CONTEXT.md (only `## Project`, `## Domain glossary`, `## Architecture`, `## Key constraints` — not Phases history) plus the full issue content. The sub-agent commits and reports back. This isolates context rot to the sub-agent, not the orchestrating session.

The implementer is one agent per epic (D14 of the re-engineering plan, following the doctrine: an agent lives a slice, not a task). In Claude Code it is spawned on the epic's first issue, then continued with SendMessage (naming the new issue number and its `(closes #<N>)` commit message) for the epic's next issues in the same session, including separate `/devaing-work #N` calls, and for the fix rounds of its own issue. A fresh one starts when the epic changes (the previous one is closed: its id is discarded and never messaged again), in a new session, after a Revert (its context describes commits that no longer exist), when most of what it holds is finished work, or when it goes in circles, hangs or breaks a constraint it used to respect. An agent idle for more than about five minutes reloads its whole context when written to again, so each message carries everything known at that moment (a fix round is one message, and a known failure is never held back for a later check); idleness is not a reason of its own, and the implementer is closed early only when most of what it holds is finished work and its report and the commits carry its decisions. The `subagent_cli` pipe of other environments cannot keep an agent alive, so there every call is a new invocation. Reviewers and verifiers (adversarial review, data integrity check, known-limitations check) are always fresh and never the implementer.

### Progressive scope
Issues are generated phase by phase, never for the whole product upfront. Scope for a future phase is genuinely unknown until the current one ships, and generating it early would just be backlog that rots before anyone touches it. Deferred epics are tracked in `CONTEXT.md ## Next phase backlog` until their phase is defined.

### Skills execute, they never delegate to the user
Skills run their own checks and commands directly instead of printing a command and asking the user to run it.

If Claude can run the check, it runs it. The only time it stops and asks the user is when something fails or the step genuinely requires a human (an interactive browser login, creating an external account, filling in a `.env` with secret credentials). The exit code decides whether something worked, not a user confirmation.

### Self-verification before closing
After the sub-agent commits, devaing-work runs the project's test suite (auto-detected: `npm test` / `pytest` / `cargo test`). If tests fail, the user chooses: fix now (send the failure output to the epic's implementer; two fix rounds per issue in total, counted across all its fix loops (tests, acceptance criteria, review findings); after that the person decides), document in Known limitations, or revert (reset to the commit before the issue's first commit, discarding any fix commits too). Then it reads each `- [ ]` acceptance criterion from the issue and checks it against the diff (`git show` and the changed files), not against the sub-agent's report. All confirmed: it continues without asking. Any not covered, or that the diff does not settle (reported as unchecked): it stops and lists them.

### Adversarial review
After each implementation commit, a review pass constructs failure scenarios (not pattern-matching against known issues). devaing-work decides automatically, without asking: it runs when the issue being closed is the only open one left in the milestone (before the auto-merge into the phase branch), and skips otherwise (the person can still ask for it explicitly). In the Direct lane it always runs, over the whole diff against main. The diff reviewed at epic close is `origin/phase-<n>...epic/<slug>` (three-dot, after a fetch) (the full epic), not just the issue's commits; for intermediate issues, only the issue's commits. A HIGH finding cannot be documented away: fix now (it uses one of the issue's two fix rounds; after the cap the person fixes it by hand or reverts); MEDIUM/LOW findings can go to Known limitations. Uses `ce-adversarial-reviewer` on Claude Code; other environments pipe an inline adversarial prompt to `subagent_cli`.

When the diff touches migration or seed files, `ce-data-integrity-guardian` runs first (before adversarial review), also with a Claude Code / inline-prompt dual path.

### GitHub Projects integration
Every devaing project gets a linked GitHub Project (created by devaing-init). phase-def adds its issues to the Project when it creates them. No skill moves the cards: progress is read from the issues themselves. Order within an epic is captured by issue number alone (phase-def creates issues in natural implementation order), with no dependency section in the body.

### CONTEXT_ARCHIVE.md for shipped phases
devaing-ship moves completed phase rows from `CONTEXT.md ## Phases` to `CONTEXT_ARCHIVE.md` after tagging a release. `## Architecture`, `## Domain glossary`, `## Key constraints`, and `## Known limitations` never move — they accumulate. This keeps the active CONTEXT.md lean across many phases while preserving history.

### CONTEXT.md maintenance rules
Two rules enforced by devaing-work to prevent drift in the living sections:

- `## Architecture`: always edited surgically (update existing sentences to reflect current state). Never appended to — appending creates an archaeology layer that agents read as contradictory truth.
- `## Known limitations`: items are added after each issue close or adversarial review finding. At epic close, devaing-work reviews the list and asks whether any items were resolved by the epic. Resolved items are removed. This prevents the section from becoming a cemetery of past problems.

### Director pattern (thin orchestrator)
devaing-director reports project state, audits health and executes the next step.

**What it adds over a plain status command:**
1. Runs CHECKPOINTS mechanically on every invocation and surfaces violations.
2. Asks "Execute now? [y/n]" after the report. On y, invokes the target skill via the `Skill` tool (Claude Code) or reads the target's `.devaing/skills/<name>.md` body (other LLMs).

**Thin by design:** director does not duplicate skill logic. On y, it delegates to the target skill. The target skill re-reads state itself and runs its own flow. Director's only job is routing — this bounds its complexity and ensures each skill works standalone.

**Portable path (non-Claude Code runtimes):**
- Claude Code: `Skill(skill="devaing-work", args="#N")`
- Other LLMs: `cat .devaing/skills/work.md | $SUBAGENT_CLI`

### Health audit via CHECKPOINTS.md
`CHECKPOINTS.md` is written by devaing-init at the project root and committed to git. It defines the objective health categories that any judge — human or agent — can evaluate mechanically.

devaing-director runs these checks on every invocation using gh CLI and git commands. Violations surface as warnings (`⚠ C3: 2 open issue(s) have no milestone`) alongside the normal status report. All clear surfaces as one line (`Health: ✓ all checks OK`).

The file is human-readable for manual auditing when returning to a project after a long break, or before a release.

### Portability: thin adapter + body.md
Each skill is split into two files:
- `SKILL.md` — thin adapter (5-10 lines): runs `body.md` in the same directory.
- `body.md` — portable body: full flow, no frontmatter, sub-agent invocation described tool-agnostically.

`devaing-init` copies the installed body.md files to `.devaing/skills/` in each project, overwriting them on every run, and writes `.devaing/AGENTS.md` so Codex, Aider, and Cursor can follow the same workflow. The `subagent_cli:` field in `.devaing.md` (default: `claude -p --model sonnet`) lets the user swap models or tools for sub-agent invocations without touching the skill files.

### Production deployment strategy

Two DB environments: local dev + prod. No staging. No test users in prod.

Reference data (predefined messages, catalogs, configs) lives as versioned seed migrations with upsert. The `_seed_migrations` table tracks what ran, identical to how Prisma handles schema migrations. The seed runner compares files in repo vs. executed rows in the table.

**devaing-ship** is the single ship command regardless of trigger (phase complete, hotfix, Direct work). A phase-complete ship merges `phase-<n>` into main first, only if that branch still exists and has commits main lacks; a hotfix or Direct ship works with no phase, or while a phase is In Progress, and never merges the unfinished phase. After such a ship, devaing-ship merges main into the open `phase-<n>` (fetch, merge, push) so the phase does not diverge; on a conflict it stops and hands it to the person, never resolving silently. It derives everything it needs from git state and DB state — no other skill needs to feed it data, with one exception: devaing-work must keep `.env.example` updated when new env vars are added.

Ship tags (`ship/*`) are the deploy markers. The diff from the last ship tag tells devaing-ship exactly what changed. First deploys have no tag and branch into two cases: provision fresh prod, or adopt an existing prod (establish baseline without re-running anything already live). The baseline is set before the phase is merged, so it describes what production runs and not what is about to ship.

The ceremony scales to scope: only code changed = one confirmation. Schema migrations or seeds involved = ordered checklist with DB snapshot first.

## Dependencies (suggestion with fallback, never required)

Eight third-party skills are suggested at specific steps, none of them modified. Each is checked live at its point of use: if present, devaing invokes it; if absent, the same step runs an inline fallback and says so. Absence is information, never an error, and never blocks a step. Stack-wide sourcing and attribution live in harnessing, the umbrella this framework implements.

| Skill | Kind | Used at |
|-------|-------|---------|
| `grill-me` | skill | devaing-init (product discovery, RE scan), devaing-phase-def (phase discovery) |
| `prototype` | skill | devaing-phase-def, devaing-phase-revise |
| `triage` | skill | label vocabulary only (needs-triage/needs-info/ready-for-agent/ready-for-human/wontfix) — the skill itself isn't invoked by any step today |
| `diagnose` | skill | devaing-bug, when the root cause isn't obvious |
| `improve-codebase-architecture` | skill | devaing-work, optional architecture review at phase close |
| `ce-adversarial-reviewer` | plugin agent | devaing-work Step 3 |
| `ce-data-integrity-guardian` | plugin agent | devaing-work Step 3, when migration or seed files changed |
| `ce-code-review` | plugin agent | referenced in the AGENTS.md devaing-init writes for the target project |

## Roles

devaing's build loop uses two roles from the shared doctrine: `Faber` builds, `Testarossa` verifies against the requirement, not the implementation. Full roster, glosses, and model assignment: harnessing.

## Documentation format

SKILL.md and STRATEGY.md are the permanent source of truth — always up to date, agent-readable.

STRATEGY.html is a generated companion for human consumption. It is a periodic snapshot of STRATEGY.md, not a live document. Rules:
- Generate it only when explicitly requested, never proactively.
- When updating it, use surgical edits on the existing file, not a full rewrite.
- If it diverges from STRATEGY.md, STRATEGY.md wins.

## Flows

### Initial setup

**Greenfield (no prior code):**
```
/devaing-init
  → working style questions (granularity, prototyper)
  → auth check
  → product discovery: seed question (+ up to 2 follow-ups if vague) → upgrade → grill-me → downgrade → CONTEXT.md written
  → repo create/clone
  → GitHub Project created and linked to repo
  → triage labels, CI workflow, AGENTS.md, .devaing.md
  → .devaing/skills/ created + body.md files copied (portable layer)
  → .devaing/AGENTS.md written (Codex/Aider/Cursor instructions)
  → /devaing-phase-def called for Phase 1 (upgrade → phase intent → grill-me on phase scope → downgrade → epics → prototype → issues)
```

**Existing project (code already present, no devaing setup):**
```
/devaing-init
  → semantic check: CONTEXT.md absent or template + code present
  → working style questions (granularity, prototyper)
  → RE scan: stack detection, structure, key files read
  → findings summary + validation questionnaire (users, business rules, constraints)
  → grill-me with RE context (business decisions, constraints, direction)
  → CONTEXT.md written from reality (not blank template)
  → contradictions (code vs. corrections) → needs-triage issues
  → auth check + repo create/clone
  → GitHub Project, triage labels, CI workflow, AGENTS.md, .devaing.md
  → .devaing/skills/ created + body.md files copied (portable layer)
  → dev env validation: .env check, DB connection, typecheck
  → seeds infrastructure scaffold (_seed_migrations table, seeds runner)
  → output: ready for /devaing-phase-def (Phase 2) or /devaing-ship
```

### Define a phase (new or resume)
```
/devaing-phase-def   (no argument — reads state from CONTEXT.md)
  → detect setup state (interrupted / review-in-progress / active / new)
  → if new: verify previous phase closed, ask phase name
  → validate context: brief summary + "anything to correct?"
  → update CONTEXT.md if corrections given
  → define and approve epic list              ← human validation
  → create GitHub milestones
  → generate prototype via <prototyper> (Claude / Stitch / Other MCP)
      if Stitch: export DESIGN.md to project root
  → review loop (inline):
      adjust screens / epics / business logic as many times as needed
      ← human validation (iterative)
  → "looks good" → generate issues
  → add all issues to GitHub Project
  → definition closed — /devaing-phase-revise now available
```

### Check project state and health
```
/devaing-director
  → read CONTEXT.md + .devaing.md + GitHub issues
  → run health audit: the categories in CHECKPOINTS.md
  → output: phase, per-epic progress, health warnings, next task
  → offer to execute next step [y/n] — invokes target skill via Skill tool on y
```

### Get framework help
```
/devaing-help
  → static reference: what devaing is, 8 skills, typical flow
  → no project files read
```

### Build loop
```
human picks task (or uses /devaing-director to find it)
→ /devaing-work (no arg):
    → first choice: Backlog / Direct; then in Backlog: One / All / Cascade / Direct
    → Direct: describe the work → sub-agent via subagent_cli → hotfix/<slug> branch → Step 3, adversarial review always included → PR to main, auto-merged (no issue)
→ /devaing-work <milestone> or #N (Backlog path)
    Step 1 — Claim:
        fetch the open issues, grouped by epic in number order
        user picks (or Cascade picks the next one)
        assign issue to self (epic ownership lock via GitHub assignment)
        create epic/<slug> branch lazily if first issue in milestone
    Step 2 — Implement:
        read DESIGN.md if exists (Stitch design system tokens)
        spawn the epic's implementer via subagent_cli (Claude Code: reuse it for the epic's later issues) with filtered CONTEXT.md
            (only ## Project, ## Domain glossary, ## Architecture, ## Key constraints)
        sub-agent commits directly to epic branch
    Step 3 — Verify and close:
        self-verification: detect test command (npm test / pytest / cargo test),
            run it, check each AC from issue against the diff (confirmed / not covered / unchecked)
            on failure: Fix now (send failure output to the epic's implementer; two fix rounds per issue in total, then the person decides) / Document / Revert (reset to the issue's first-commit parent)
        adversarial review: runs automatically if this is the last open issue in the epic, skipped otherwise (no prompt)
            spawn ce-adversarial-reviewer (or inline prompt for other LLMs)
            triage HIGH per-finding (fix now, within the issue's two rounds / revert; never documented), MEDIUM/LOW as table → document in Known limitations
        CONTEXT.md update + .env.example if new env vars added
        push epic branch, close issue
    Closing checks:
        if last issue in epic: auto-merge epic branch into phase-<n>, delete branch (devaing-ship later merges phase-<n> to main)
        if no epic of the phase has an open issue: close any epic branch the phase still lacks, then set the phase Status to Complete in CONTEXT.md (QA on phase-<n>; devaing-ship merges it to main)
```

### Ship to prod
```
/devaing-ship
  → read CONTEXT.md + .devaing.md for stack and deploy target
  → check last ship tag (git tag --list "ship/*")
  → if no tag (first deploy):
      → prod doesn't exist: provision DB + deploy target + env vars, validate
      → prod exists: adopt baseline (create _seed_migrations, mark existing
          seeds as executed, tag ship/baseline)
  → if tag exists (incremental):
      → diff from last tag: commits, schema migrations, seed files, .env.example
      → if only code: quick deploy
      → if migrations/seeds/env vars: full ordered checklist
  → execute: DB snapshot → schema migrations → seed migrations → env vars → deploy code → verify
  → tag release (ship/phase-N, ship/hotfix-YYYYMMDD, etc.)
  → if phase-complete deploy:
      → move phase row to CONTEXT_ARCHIVE.md (create if absent), with any
          older row an interrupted ship left behind
      → commit both files
```

### Add feature area
```
/devaing-phase-revise → "New feature area"
  → reads ship tags (what's already in prod)
  → 4 scope questions (problem, user, out-of-scope, constraints)
  → evaluate milestone (existing or new)
  → generate issues (noted as not in prod yet if ship tags exist)
  → CONTEXT.md update
  → closing: reminder to /devaing-ship when implemented in dev
```

### Report bug
```
/devaing-bug "description"
  → read CONTEXT.md + investigate code
  → if cause obvious: structured issue with diagnosis
  → if cause not obvious: /diagnose up to the confirmed cause (never the fix), then issue
  → assign milestone
  → CONTEXT.md update if new constraint found
```

## What devaing is NOT

- Not a process for large teams
- Not a way to skip thinking (grill-me is mandatory and expensive — that's the investment)
- Not Jira (Jira is for human communication, outside the framework)
- Not a vibe coding wrapper (structure is intentional, not optional)
