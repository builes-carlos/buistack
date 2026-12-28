# Context

## Project

buistack is a public monorepo of three frameworks for working with coding agents,
published as one Claude Code plugin marketplace: harnessing and brainia are the base,
each usable alone, and devaing is a trade that requires harnessing. What each one is, and how to install it, is in
[README.md](README.md); this file holds only what crosses more than one of them.

## Domain glossary

| Term | Definition |
|------|------------|
| Module | One of the three frameworks: `harnessing`, `devaing`, `brainia`. Each is a folder, a plugin and a version line of its own. |
| Doctrine | The method for dispatching work to an agent. Universal half in [harnessing/doctrine/universal.md](harnessing/doctrine/universal.md), software half in [devaing/DOCTRINE.md](devaing/DOCTRINE.md). |
| Layer | A level of the `.md` hierarchy (personal root, area, workspace, project), each with a fixed job. Contract in [harnessing/structure/README.md](harnessing/structure/README.md). |
| Area | A domain of life or work managed apart from the others. A layer for harnessing, the top-level unit of the vault for brainia. |
| Feature area | A part of one project's product, documented in `docs/features/<feature>.md`. Project-level docs call it a feature area; "Area" alone is the life domain above. |
| Instance | A user's own configuration of a module, named `<framework>-<user>` and kept outside this repo. |
| Surface | One agent runtime a module ships to. The modules ship Claude Code skills and agents, and the common `AGENTS.md`; harnessing's installer also writes its doctrine pointer into the instruction files of Codex and Gemini when it detects them. A non-Claude surface is a pointer, not a port. |
| Gate | The CI workflow every push runs, [.github/workflows/gate.yml](.github/workflows/gate.yml). |

## Architecture

- **harnessing** is the base for how work gets done, and what the other two build on: the doctrine,
  the stage-to-owner map, the layer contract, and the
  [install contract](harnessing/install-contract.md) every module's installer follows.
- **devaing** owns building software, from discovery to production.
- **brainia** owns the human's vault. What a session learns gets there through its
  capture skills; `area-sync` brings back only what a project's files already declare.
- Each module carries its own `.claude-plugin/plugin.json`; the root
  `.claude-plugin/marketplace.json` lists all three by folder.
- The root holds only what spans modules: the gate, `scripts/` for checks that run
  against more than one module (install contract conformance, and the plugin version check
  that makes harnessing's and devaing's `plugin.json` version rise when anything in their
  folder changes), and
  [re-engineering.md](re-engineering.md), the design log (in Spanish) of the rework that
  touched all three: what was decided, what was found and why. It is read on demand, never
  loaded as instructions. A check about one module lives inside that module.
- `docs/updating.md` is the procedure an agent follows to update what a person already has.
- `docs/adr/` holds the decisions about how the modules relate, one numbered file each. Its
  status line says whether the decision is built. An accepted one is not rewritten: a later
  one replaces it and says so.
- Each module has its own `AGENTS.md` for commands and gotchas, except brainia's, which is the one its
  instances load: whoever works on brainia itself reads `brainia/CONTRIBUTING.md`. There is none at the root:
  the root `README.md` is the entry for a person and for an agent given only the link
  (its section "If you are an agent given this link" routes by need and by what the
  agent's tools allow, and takes someone who brings only the link through brainia's first
  conversation), so no session working inside a module pays for it.

## Key constraints

- **Suggest, never require, except a trade's need for harnessing** (ADR 0001).
  harnessing and brainia never require each other, and brainia comes with harnessing
  by default, through `/harnessing-init`. Every optional module is detected on disk, and its absence never fails
  a run.
- **The repo is public, and nothing private enters it.** No user configuration, no
  instance content, no private names, in any blob, commit message or tag of any ref.
  Nothing here enforces it: it is kept by what is committed, not by a check.
- **Context has a published budget.** Word caps on the doctrine files and on the total
  of skill names and descriptions across all modules are enforced by the gate. A word
  added to any module's skill description spends the shared budget.
- **Versions are per module**, in `brainia/BRAINIA-VERSION` and in the `plugin.json` of
  harnessing and devaing. A change to one module never bumps another.
- **brainia derives from COG** and keeps its original copyright notice; the rest is MIT.

## Known limitations

- The gate proves each installer's `--check` writes nothing and that a second run is
  idempotent. The contract's other promises (no network, no interaction, never
  destroying what it does not own) are not asserted | they need sandboxing CI does not
  have | an installer that breaks one of them in practice | a person reads each
  installer against the contract when it changes.
- Direct work merged to main and not shipped on its own before the phase ships can
  conflict at `/devaing-ship` Step 0c | `devaing-ship` merges main into `phase-<n>` only
  after a main-only ship, so unshipped Direct work leaves the phase branch behind | a
  conflict when the phase merges | the person resolves it at that merge; shipping Direct
  work promptly avoids it.
- `brainia/global-hooks/install.py` (the shim that calls `brainia/install.py`) has no test of
  its own | the gate suites cover harnessing's dispatch guard, doctrine-injection hook and
  installer, brainia's vault guard, bulk-extraction guard and installer | a regression in
  the shim reaches sessions silently | a person reads it when it changes; no suite is
  written until it breaks.
- Writes through links are not all refused | an installer that predates the links,
  run from another clone, copies its old skills into the linked clone, and a
  `~/.buistack` that is itself a link is written wherever it leads | a clone shows
  changes nobody made | `git status` in the clone shows it;
  [devaing/README.md](devaing/README.md) says how to restore.
- The installers are not tested against being killed mid-run or against a program
  editing `settings.json` at the same moment | neither has a test that would prove it |
  a lost or half-made install | run the installer again; `settings.json` is copied to
  `~/.buistack/backups/` before it is edited.
- A plugin-only `/harnessing-init` writes into the plugin cache | the doctrine pointer
  and the doctrine record name the versioned cache folder | the plugin updates | both go
  stale: the session hook still injects the doctrine, other agents rely on the pointer.
- The plugin's hooks ignore a no | a plugin's hooks are not a choice `/harnessing-init`
  offers | a person who declined the hook has the plugin enabled | both hooks run;
  disabling the plugin is the way off.
- `harnessing/hooks/hooks.json` calls `python` | one command serves every platform | a
  machine that only has `python3` | the plugin's hooks fail there.
- harnessing installed both as a plugin and through `install.py` | the two installs do
  not see each other's skills and agents | both are present | its skills and role agents
  appear twice.
- The plugin's dispatch guard is verified by running its command | no live session has
  been observed firing it | a Claude Code change to how plugin hooks run | a dispatch
  could pass unchecked without notice.
- The gate runs on Linux, so link case is checked case-sensitively | it matches where the
  docs are served from | n/a | a link that resolves on Windows and fails in CI is wrong,
  not the gate.

## How to resume

- Where the work happens: a branch of its own from an updated `main`, then a pull request;
  the gate decides whether it merges.
- State: the product is frozen ([docs/adr/0002](docs/adr/0002-frozen-and-projects-with-steps.md)).
  What breaks is fixed. Anything else is an exception with its own ADR.
- Next step: nothing is half done.
- Check before calling it done: every step of
  [.github/workflows/gate.yml](.github/workflows/gate.yml), run from the folder it names.
