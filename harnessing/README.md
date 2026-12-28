# harnessing

The discipline of working with agents, independent of what you build with them.

Every session with an AI agent pays for a dispatch decision: one agent or three,
a fresh one or a reused one, a subagent or the lead itself. Get that wrong often
enough and the waste shows up as a token bill, not as a bug. harnessing is the
part of the stack that answers those questions before any code, any spec, or
any vault entry exists. It governs how work gets handed to an agent. It does
not care whether that work is a software feature or a personal errand.

## What it governs

- **The doctrine.** How a go is scoped, when a fresh agent is worth its
  read-the-world cost, when review has to happen in a clean context, what
  "verify the tree, not the report" means in practice. Lives in `doctrine/`:
  the condensed version loads in every session, the full text is read on demand.
- **The stage-to-owner map.** Which framework owns which point in the life of
  a project, so two modules never compete for the same stage and none is left
  unowned. See below.
- **The `.md` hierarchy.** The layers a repo or a machine can carry
  (`structure/`), what each one is allowed to hold, and what it must never
  repeat from the layer above.
- **The module contract.** harnessing and brainia are the base, devaing is a
  trade built on harnessing. See "The contract between modules".
- **The rules every module shares.** How the person's notes are found and used
  (`structure/README.md`) and how third-party skills are used (below).
- **The install contract.** What any module's own install step has to
  guarantee (idempotent, a `--check` that writes nothing, no network,
  non-interactive, per-item reporting) so "what of mine is out of date" has
  one honest answer across all three. See `install-contract.md`.

## What it does not govern

Building software is devaing's domain. Running a personal vault is brainia's.
harnessing carries the vocabulary both use (see `doctrine/universal.md` for
the shared agent roles) and the mechanism that gets any of them off the
ground, nothing about how a codebase or a vault should be organized inside
itself.

## Install, from the clone

```bash
git clone https://github.com/builes-carlos/buistack.git
cd buistack/harnessing
python install.py --check     # see what's missing, writes nothing
python install.py             # bootstrap: skills, role agents and hooks (the clone stays clean)
python install.py --path <your project>   # also write the doctrine pointer into that project
```

The doctrine pointer is written at the directory you name with `--path` (or at the current
directory), never inside this folder: from a fresh clone, `python install.py` writes nothing
into the clone itself, and reports that it skipped the pointer there. A file that already has
a hand-written `## harnessing doctrine` section without the markers is left as it is. The
pointer asks an agent to read `doctrine/universal.md` in full before it starts, unless the
condensed version is already in its context.

Bare `install.py` is the idempotent primitive: it detects which agents are on
the machine (`~/.claude`, `~/.codex`, `~/.gemini`) and writes only to those,
never overwrites a file it does not already own a marked block in, and
prints what it wrote, what it skipped, and why.

**Skills install as links into this clone, not copies of it**, so `git pull` is
the update. If the clone moves or is deleted the link dangles, and
`install.py --check` says so. The header of `install.py` has the mechanics,
including when it falls back to a copy.

Most people should not call it directly. Run the setup skill instead, once
the bootstrap above has put it on the machine:

```
/harnessing-init
```

`harnessing-init` asks three questions and one confirmation, detects
everything else (see `skills/harnessing-init/SKILL.md`), and calls
`install.py` with the answers. Inside that confirmation it also sets up
brainia, unless one already exists or you say no. `install.py` alone does not know where your
instance goes or what your profile says; the skill is what turns detection
into a decision.

### What it keeps on your machine

`~/.buistack/` holds what the installers and `harnessing-init` need outside any
agent's folder. devaing's installer uses the same one.

| Path | What it is |
|---|---|
| `doctrine-path` | one line, the `doctrine/` folder of the harnessing installed last; a trade finds the doctrine through it |
| `instance-path` | one line, your harnessing instance, written by `harnessing-init` |
| `install.lock` | held while an install runs, so two never overlap; the file staying there is normal |
| `backups/<time>-<pid>/` | copies of what an installer was about to replace: a skill you edited, the doctrine block, `settings.json`. Never deleted for you |

To check the install later, or audit a repo that has drifted:

```
/harnessing-audit
```

## What it costs you, in context

A framework about the economy of context owes you its own number, so here it is,
measured rather than estimated.

| What | Words | When it loads |
|---|---|---|
| `doctrine/condensed.md` | ~790 | Every session, injected by the hook |
| Every installed skill's name and description | ~160 harnessing alone, ~830 with the skills of all three modules, ~860 counting brainia's agents and area packs | Every session. This is how an agent knows a skill exists at all, so it is in the system prompt whether or not the skill ever fires |
| `doctrine/universal.md` | ~3,300 | Only when an agent follows the pointer, which is the point of the condensed version |
| `devaing/DOCTRINE.md` | ~1,900 | Only while building software |

**The standing cost is about 950 words with harnessing alone and about 1,650 with all
three installed.** The ceiling, if an agent reads every pointer, is around 4,250 with
harnessing alone and around 6,800 with all three.

Every row above has a cap enforced in CI: one per doctrine file, and one on the total
words announced by every installed skill across all five surfaces, area packs
included. If any of them grows past its cap the build fails.

## The contract between modules

| Module | Kind | Requires |
|---|---|---|
| harnessing | base: how work gets done | nothing |
| brainia | base: what is known | nothing |
| devaing | trade: building a software product | harnessing |

**brainia comes with harnessing by default and can be removed.** It comes through
`/harnessing-init`, or through the root README's ["Starting"](../README.md#starting)
route, which installs both ([ADR 0004](../docs/adr/0004-the-link-is-enough.md));
installing the harnessing plugin does not install it.
`harnessing-init` sets it up unless you say no, records the no, and everything in harnessing keeps
working without it. brainia also installs alone and works without harnessing.

**A trade requires harnessing.** devaing's installer installs it from the same
clone, and `/devaing-work` stops without it. Nothing requires a trade: a script or
a small fix needs only harnessing.

**Everything else is suggested, never required.** brainia's code area points at
devaing and reads its projects, and neither breaks if devaing is missing. A skill
checks for an optional module on disk and adapts. An absent optional module is
information your agent reports, never an error that halts a skill, and no skill
installs one except `harnessing-init` with brainia, inside its confirmation. The
root README's "Starting" route installs both.

**One rule, one place.** A rule that would serve a second trade as well as the
first belongs here in harnessing, and the trades receive it from here.

## Third-party skills

Some stages run better with a skill that is not part of buistack. The stage map and
each module say which one at which step. The rule for all of them:

1. **Use it if it is installed:** a skill is listed among the session's skills, or
   `~/.claude/skills/<name>/SKILL.md` exists; a plugin shows in `claude plugin list`.
2. **Otherwise run the step with the module's own text**, written where the step is.
3. **Say which one is running**, once.
4. **Never install it for the person.** Naming the command is enough.

Own text for an interview, in place of `grill-me`: one question at a time, each
branch settled before the next, and nothing asked that the code or the notes
already answer. A fact only the person knows is asked without a suggested answer. A
decision comes with your recommendation. Continue until no branch is open, not for a
fixed number of questions.

## The stage-to-owner map

`office-hours` is not a stage in the loop: it usually runs once, at the start of a
project or when a running business is first examined, and nothing downstream depends on it. It evaluates an idea, an offer
with users or clients who do not pay, or a business that already has paying customers;
at the last stage it diagnoses the running business and recommends changes. At no stage
does it write code, a plan or scaffolding. Where its verdict lands is in
[structure/README.md](structure/README.md#where-an-office-hours-verdict-lands).

| Stage | Owner | Provenance |
|---|---|---|
| Before the loop: evaluate a business idea or diagnose a running business | `office-hours` | own file, rewritten from a behavior spec (inspiration in `SOURCES.md`), lives in harnessing |
| Domain discovery | `grill-me`, invoked by `devaing-phase-def` (it also runs on its own, see below) | Pocock |
| Phase, epics, prototype, backlog | `devaing-phase-def` (uses `prototype`, `triage`) | own |
| In-flight scope adjustment | `devaing-phase-revise` | own |
| Slice specification | the lead, software doctrine lives in devaing | own |
| Slice construction | `devaing-work`, Backlog or Direct lane | own |
| Testing | devaing's three test layers, `Testarossa` | own |
| Adversarial review | `ce-adversarial-reviewer`, `ce-data-integrity-guardian`, invoked by `devaing-work` | Compound Engineering |
| Debugging a non-obvious cause | `diagnose`, invoked by `devaing-bug` | Pocock |
| Architecture audit at phase close | `improve-codebase-architecture`, invoked by `devaing-work` | Pocock |
| Path to production | `devaing-ship` | own |
| State and next step | `devaing-director` | own |
| Durable memory | `area-sync` toward the vault | brainia |
| How anything gets dispatched to an agent | harnessing doctrine, always loaded | own |

Utilities without a stage, and that is fine because they never compete for
one: `write-a-skill`, `find-skills`, `caveman`, `zoom-out`.

### Work that is not code

The table above is the path of a project that ships software. A project that does not
(a business, a practice, a research question) follows this one. The first two stages are
the same; what differs is who runs after them and what execution means. The rows are
in the usual order, but capture and consolidation run continuously, alongside the other
stages, not after them.

| Stage | Owner | Provenance |
|---|---|---|
| Evaluate the idea or a running business | `office-hours` | own, lives in harnessing |
| Understand the domain | `grill-me`, invocable on its own, not only through `devaing-phase-def` | Pocock, external |
| Research a market or an expansion | `MarcoPolo`, one per question | harnessing's crew |
| Capture and process | `braindump`, `meeting-transcript`, `url-dump` | brainia |
| Consolidate what was learned | `knowledge-consolidation`, `weekly-checkin` | brainia |
| Execute | whatever the area declares: `devaing` for code, nobody for a business with no software | the area's declaration (see `structure/README.md`) |
| Durable memory | the capture and consolidation skills above, which write straight into the vault by the placement rule; `area-sync` only brings back what an area's external tool wrote elsewhere, such as a code project | brainia |

Each stage's output lands by the rule in `structure/README.md` ("Where a project's private
knowledge lives"): `<vault>/projects/<slug>/` when a vault is installed, the project's
own ignored notes when it is not. A stage whose owning module is absent reads as "no owner
installed", which is information the agent reports, never an error that stops the work.

`grill-me` is not part of buistack: it runs under "Third-party skills" above.

## Structure of this folder

The folder map is in [AGENTS.md](AGENTS.md#where-things-live).

## Versioning

The version is the `version` field of `.claude-plugin/plugin.json`, independent
of devaing's and brainia's. A change to the doctrine must not bump either
module's version number.
