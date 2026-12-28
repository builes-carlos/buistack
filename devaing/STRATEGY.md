# Strategy: devaing-init (and the devaing framework)

What devaing is, who it is for, what it is not and what each of the eight skills does are in [README.md](README.md). This file holds why it is built the way it is.

## Key design decisions

### No PRDs
to-prd eliminated entirely. PRDs are expensive intermediaries nobody reads. Issues with acceptance criteria are the spec. ADRs capture non-obvious decisions after implementation.

### init owns "what is this product", phase-def owns "what we build in this phase"
These two responsibilities are strictly separated but both use grill-me. init discovers or reverse-engineers the product and writes a populated CONTEXT.md. phase-def discovers each phase's scope — what problem this phase solves, for whom, and what's out of scope — and then generates issues.

For greenfield projects, init asks a seed question ("¿Qué hace esta app a alto nivel?") with up to 2 follow-up subquestions if the answer is vague, then upgrade → grill-me (seed as context) → downgrade → CONTEXT.md written before any infrastructure is set up. No brainstorm option — grill-me runs directly. For existing projects, init does a RE scan + validation questionnaire + upgrade → grill-me → downgrade, and writes CONTEXT.md from reality. In both cases, CONTEXT.md is fully populated before phase-def ever runs.

### Init handles legacy state automatically
When a framework skill changes structurally (file renames, heading renames, path conventions), `devaing-init` must detect and migrate legacy state automatically on re-runs, silently, with no user intervention. Users invoke `/devaing-init` expecting it to bring the project current; they don't know what the previous template looked like or what changed, and asking them to decide leaks internal mechanics that the skill should own.

For each structural change, detection-and-migration logic is added to the init skill before the main create/augment steps. Migrations rename rather than delete, preserve user content, and flag unresolvable conflicts in the post-run report, but never ask mid-run. An ad-hoc one-time fix applied by hand in a workspace session is a valid scope exit for an urgent case, but it is not a substitute for adding the migration logic to the skill itself. Avoid the counter-pattern of asking "should the skill detect old files and migrate them, or leave as-is?": that forces the user to design the skill instead of just using it.

### Discovery and human validations
phase-def runs a grill-me focused on each phase's scope (always, including Phase 1). The model upgrade covers the entire discovery block: for Phase 2+, it's upgrade → backlog cross-reference → backlog selection → phase intent → grill-me → epics, prototype and issues → downgrade. For Phase 1, it's upgrade → phase intent → grill-me → epics, prototype and issues → downgrade. The phase intent step is an open question ("¿Qué querés que tenga Phase N?") with sub-prompts; the grill-me then deepens that answer using hypotheses derived from known limitations and the selected backlog. If the phase intent was vague, the grill-me leads with its own hypotheses — it never asks the user to repeat what they just said.

Every grill-me in every skill is preceded by the model upgrade prompt and followed by the model downgrade prompt (init shows it right after the grill-me, phase-def once the phase's issues are generated), unless the session already runs on the most capable model: then there is nothing to switch to and neither shows. Both grill-me calls also receive `<granularity>` and calibrate question depth: Broad = 3-5 questions, Balanced = 6-10, Detailed = go deep.

This means the human validations in the full flow are: seed question + grill-me in init (product), phase intent + grill-me in phase-def (phase scope), backlog cross-reference (Phase 2+), epic list approval, and the prototype review loop.

### Milestones = epics
GitHub milestones group issues by epic. Human navigates by milestone, not flat list.

### CONTEXT.md is the single source of truth
Updated after every operation: devaing-work, devaing-bug, devaing-phase-revise. Never stale because it grows with the product.

To prevent context rot from accumulated slice-by-slice notes, devaing-work edits CONTEXT.md surgically (it rewrites the affected sentence, it never appends), keeps feature implementation detail in `docs/features/<slug>.md`, and at epic close removes the Known limitations the epic resolved. Sub-agents only get a filtered CONTEXT.md. Shipped phase rows are archived by devaing-ship. Nothing compresses CONTEXT.md automatically.

### Known limitations section in CONTEXT.md
Distinct from ADRs (decisions made) and key constraints (non-negotiable limits). Captures problems we are aware of and consciously not fixing yet: what the problem is, why it's deferred, what would trigger the fix, and operational guidance for the current state. devaing-work records these at issue close, from the implementer's report and the review findings.

### Epic branches + ownership lock
One branch per milestone (`epic/<slug>`). One person per epic — the first developer to claim an issue in the milestone becomes the owner. Lock is implemented via GitHub issue assignment: devaing-work assigns the issue at claim time and checks existing assignees before starting. If another user owns the epic, the developer is warned and offered the available ones, and can still take it.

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
| — | Every epic has some, but the phase has no "generate issues" commit | Perhaps interrupted in the last epic | Ask |
| — | Every epic has some, and that commit exists | Definition closed | Block |

### One owner for the phase's state
Every skill answers "where is this phase" the same way:

- **It is read from the remote, on `phase-<n>`.** The local file can be old, and `main` keeps saying `In Progress` until devaing-ship merges the phase, so a skill that trusts the checked-out branch gets a different answer depending on where it runs.
- **Its scope is the Epics column of its row.** An issue in any other milestone is not part of the phase and does not hold it open. Epic, milestone and branch find each other by name, so a name is used once in the life of the repository and does not change.
- **Only three skills write it.** phase-def opens the phase, devaing-work marks it `Complete` or `In Progress` again, devaing-ship archives it. phase-revise and devaing-bug only add or remove issues.
- **`Complete` means every epic has issues, none is open, and no epic branch is outside the phase.** devaing-work checks both before writing it, and devaing-ship checks both again before merging. An epic can run out of issues without being merged (a revision removes the last one, a session ends early), and that code would otherwise be left behind in silence. An epic branch that matches no epic of the phase stops the close too, until the person says to merge it or drop it.

### Sub-agent with fresh context
Issues are implemented by a sub-agent spawned with a clean context. The parent skill passes a filtered CONTEXT.md (only `## Project`, `## Domain glossary`, `## Architecture`, `## Key constraints` — not Phases history) plus the full issue content. The sub-agent commits and reports back. This isolates context rot to the sub-agent, not the orchestrating session.

The implementer is harnessing's `Faber`, one per epic (D14 of the re-engineering plan): its zone is the epic branch, so it covers the epic's issues and their fix rounds, and it is dropped after a Revert because its context describes commits that no longer exist. Every review and verification is a new `Testarossa`. devaing requires harnessing and does not restate it: how long an agent lives, when it is replaced and which model it runs on are its doctrine, and how it is launched, in Claude Code or through `subagent_cli`, is its `doctrine/dispatch.md`.

### Progressive scope
Issues are generated phase by phase, never for the whole product upfront. Scope for a future phase is genuinely unknown until the current one ships, and generating it early would just be backlog that rots before anyone touches it. Deferred epics are tracked in `CONTEXT.md ## Next phase backlog` until their phase is defined.

### Skills execute, they never delegate to the user
Skills run their own checks and commands directly instead of printing a command and asking the user to run it.

If Claude can run the check, it runs it. The only time it stops and asks the user is when something fails or the step genuinely requires a human (an interactive browser login, creating an external account, filling in a `.env` with secret credentials). The exit code decides whether something worked, not a user confirmation.

### Self-verification before closing
A sub-agent's report is not evidence of what it did, so devaing-work runs the tests itself and checks each acceptance criterion against the diff, not against the report.

### Adversarial review
The reviewer constructs failure scenarios (what would break this, what edge case was missed) instead of pattern-matching against a list of known issues. At epic close it reads the whole epic's diff, not only the last commit. The rules for when it runs, the fix-round cap and what happens to each finding are in `skills/devaing-work/body.md`.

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

**Thin by design:** director does not duplicate skill logic. On y, it delegates to the target skill (on a runtime without the `Skill` tool, it follows the target's `.devaing/skills/<name>.md` in the same conversation). The target skill re-reads state itself and runs its own flow. Director's only job is routing, which bounds its complexity and ensures each skill works standalone.

### Health audit via CHECKPOINTS.md
`CHECKPOINTS.md` is written by devaing-init at the project root and committed to git. It defines the objective health categories that any judge — human or agent — can evaluate mechanically.

devaing-director runs these checks on every invocation using gh CLI and git commands. Violations surface as warnings (`⚠ C3: 2 open issue(s) have no milestone`) alongside the normal status report. All clear surfaces as one line (`Health: ✓ all checks OK`).

The file is human-readable for manual auditing when returning to a project after a long break, or before a release.

### Portability: thin adapter + body.md
Each skill is split into two files:
- `SKILL.md` — thin adapter (5-10 lines): runs `body.md` in the same directory.
- `body.md` — portable body: full flow, no frontmatter. How agents are launched is in harnessing's `doctrine/dispatch.md`, which devaing requires.

`devaing-init` copies the installed body.md files to `.devaing/skills/` in each project, overwriting them on every run, and writes `.devaing/AGENTS.md` so Codex, Aider, and Cursor can follow the same workflow. The `subagent_cli:` field in `.devaing.md` lets the user swap models or tools for sub-agent launches without touching the skill files; harnessing's `doctrine/dispatch.md` has its default.

`install.sh` links the skills into `~/.claude/skills/`, so a `git pull` updates them, and installs harnessing from the same clone.

### Production deployment strategy

Two DB environments: local dev + prod. No staging. No test users in prod.

Reference data (predefined messages, catalogs, configs) lives as versioned seed migrations with upsert. The `_seed_migrations` table tracks what ran, identical to how Prisma handles schema migrations. The seed runner compares files in repo vs. executed rows in the table.

**devaing-ship** is the single ship command regardless of trigger (phase complete, hotfix, Direct work). A phase-complete ship merges `phase-<n>` into main first, only if that branch still exists and has commits main lacks; a hotfix or Direct ship works with no phase, or while a phase is In Progress, and never merges the unfinished phase. After such a ship, devaing-ship merges main into the open `phase-<n>` (fetch, merge, push) so the phase does not diverge; on a conflict it stops and hands it to the person, never resolving silently. It derives everything it needs from git state and DB state — no other skill needs to feed it data, with one exception: devaing-work must keep `.env.example` updated when new env vars are added.

Ship tags (`ship/*`) are the deploy markers. The diff from the last ship tag tells devaing-ship exactly what changed. First deploys have no tag and branch into two cases: provision fresh prod, or adopt an existing prod (establish baseline without re-running anything already live). The baseline is set before the phase is merged, so it describes what production runs and not what is about to ship.

The ceremony scales to scope: only code changed = one confirmation. Schema migrations or seeds involved = ordered checklist with DB snapshot first.

## Dependencies

devaing requires harnessing. It can also use eight third-party skills at specific steps, none of them modified, under harnessing's third-party rule ([harnessing/README.md](../harnessing/README.md#third-party-skills)). Each step carries its own fallback. Stack-wide sourcing and attribution live in harnessing.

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

Each skill's flow is in its `SKILL.md` and `body.md`, which own what it does. This file owns why. Both are kept up to date and readable by an agent.
