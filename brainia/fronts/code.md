---
front_id: code
display_name: Code
aliases: [Code]
sibling: Code/
writes_to: [vault/projects/]
methodology: devaing
reads_back: [CONTEXT.md, CHECKPOINTS.md]
mines_durable: [AGENTS.md, REFERENCE.md]
skills: []
profiles: [engineer, engineering-lead]
integrations: []
---

# Front Pack: Code

**The folder holds the code and what is technical and shared.** The Code front covers building
and shipping software, plus the discovery that directly feeds a build (specs, prototypes,
architecture). A project is more than its code: it owns everything of its own, business
included (strategy, market intel, ownership/legal, co-founders, the user's own pay), and that
private knowledge lives in the project's folder in the vault, `vault/projects/<slug>/`, not in
this front and not in the repo. What the project commits for its collaborators (`CONTEXT.md`,
`docs/`, `adr/`) stays in the repo.

## Methodology: devaing

devaing is an external framework for building products with AI via GitHub-issue-sized,
self-contained units of work.

- **Source:** <https://github.com/builes-carlos/buistack/tree/main/devaing> (public). This is the canonical
  reference. Do not point at a local path as if it were the source; a path only exists on the
  machine that already has it.
- **Install:**
  ```bash
  git clone https://github.com/builes-carlos/buistack.git
  cd buistack/devaing && bash install.sh
  ```
  `install.sh` copies each `skills/devaing-*/` folder into `~/.claude/skills/`, so devaing
  installs itself machine-wide and is not vendored into any brain.
- **Detection:** presence of `devaing-*` directories in `~/.claude/skills/`.
- **Local convenience only:** if the buistack clone happens to live inside this front,
  devaing is at `<clone>/devaing` and can be used from there. That path is not part of
  the contract and its absence means nothing is wrong.

### Entry points, in order

1. `/devaing-director` — start here. Project state, health audit (CHECKPOINTS C1-C5), and a
   next-step recommendation.
2. `/devaing-init` — bootstrap a new devaing project.
3. `/devaing-phase-def` — define a phase: discovery, epics, prototype, issue generation.
4. `/devaing-work` — implement issues on epic branches.
5. `/devaing-phase-revise` — adjust scope mid-phase.
6. `/devaing-ship` — deploy to prod.
7. `/devaing-bug` — turn a bug report into a structured issue.
8. `/devaing-help` — framework reference.

### NON-OWNERSHIP — read this before touching a code project

**Brainia does not plan, build, review, or ship code. It hands off to devaing and stops.**
Brainia contains no development tooling and never will — no build systems, no test runners, no
deploy scripts, no issue-tracker clients of its own. When a code task comes up, the correct
Brainia action is to point at the devaing entry point above, not to attempt the work itself.

## reads_back: CONTEXT.md and CHECKPOINTS.md

devaing already maintains, per project, `CONTEXT.md` (domain glossary, architecture, key
constraints, known limitations, phases table) and `CHECKPOINTS.md` (objective health criteria).
Brainia reads these two artifacts live, in the project's folder, at the moment a question needs
them. It does not copy them into the vault and writes no state note: devaing does the building
and keeps its own living truth, and that truth has one home. `front-sync` only reports which
projects have these files and how old they are.

## mines_durable: AGENTS.md and REFERENCE.md

CONTEXT.md and CHECKPOINTS.md say where a project stands. They are not where gotchas, stack
traps, and litigated decisions end up in practice. Those get written to whatever machine-local
`AGENTS.md` or `REFERENCE.md` the working session had open at the time, at any level of `Code/`:
the workspace root (`Code/AGENTS.md`, `Code/REFERENCE.md`), or a single project's own. None of
that is state, so `front-sync` never reports it as state. It mines these
files on a separate pass for durable findings and promotes the ones that outgrow a single
project to `vault/cross/`; a project-level finding stays in its own file. See `front-sync`'s
Durable Knowledge process. The sibling root itself becomes a unit for this pass even though it
holds no `CONTEXT.md` and is invisible to the state report.

## Profiles

`engineer` and `engineering-lead` — see `fronts/code/profiles/`.
