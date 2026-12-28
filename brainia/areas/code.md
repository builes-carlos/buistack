---
area_id: code
display_name: Code
aliases: [Code]
sibling: Code/
writes_to: [projects/]
methodology: devaing
reads_back: [CONTEXT.md, CHECKPOINTS.md]
mines_durable: [AGENTS.md, REFERENCE.md]
skills: []
profiles: []
integrations: []
---

# Area Pack: Code

**The folder holds the code and what is technical and shared.** The Code area covers building
and shipping software, plus the discovery that directly feeds a build (specs, prototypes,
architecture). A project is more than its code: it owns everything of its own, business
included (strategy, market intel, ownership/legal, co-founders, the user's own pay), and that
private knowledge lives in the project's folder in the vault, `projects/<slug>/`, not in
this area and not in the repo. What the project commits for its collaborators (`CONTEXT.md`,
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
  `install.sh` installs harnessing too and links each `skills/devaing-*/` folder into
  `~/.claude/skills/` (it copies them only without Python 3 or harnessing beside it), so devaing
  installs itself machine-wide and is not vendored into any brain.
- **Detection:** presence of `devaing-*` directories in `~/.claude/skills/`.
- **Local convenience only:** if the buistack clone happens to live inside this area,
  devaing is at `<clone>/devaing` and can be used from there. That path is not part of
  the contract and its absence means nothing is wrong.

### Entry point

`/devaing-director`: start here. It reports the project's state and recommends the next step.

### NON-OWNERSHIP — read this before touching a code project

**Brainia does not plan, build, review, or ship code. It hands off to devaing and stops.**
Brainia contains no development tooling and never will — no build systems, no test runners, no
deploy scripts, no issue-tracker clients of its own. When a code task comes up, the correct
Brainia action is to point at the devaing entry point above, not to attempt the work itself.

## reads_back: CONTEXT.md and CHECKPOINTS.md

devaing maintains `CONTEXT.md` and `CHECKPOINTS.md` in each project. Brainia reads them live,
in the project's folder, when a question needs them; it never copies them into the vault and
writes no state note. `area-sync` only reports which projects have these files and how old they
are.

## mines_durable: AGENTS.md and REFERENCE.md

Gotchas, stack traps and litigated decisions land in `AGENTS.md` or `REFERENCE.md`, at any
level of `Code/`: the workspace root (`Code/AGENTS.md`, `Code/REFERENCE.md`) or a project's own.
`area-sync` never reports them as state: it mines them for durable findings and promotes the ones
that outgrow a single project to `cross/`; a project-level finding stays in its own file (see
`area-sync`'s Durable Knowledge process). The sibling root itself is a unit for this pass even
though it holds no `CONTEXT.md`.

## Profiles

None. This area declares no sub-profiles.
