# buistack

**New here?** Paste this, in your own language if you like, into an agent that works with the
files on your computer (Claude Code, Codex, Gemini), and answer what it asks:

```
I want to start. Follow the instructions for agents in the README: https://github.com/builes-carlos/buistack
```

It asks before it creates, installs or moves anything.

Three frameworks for working with AI agents. Together they cover the loop from
"should this exist" to "it is in production and what was learned is written down".

Two are the base, for any kind of work: **harnessing** is how work gets done,
**brainia** is what is known. **devaing** is a trade built on harnessing, for one
kind of work.

| Framework | What it is | Requires | How it arrives | Take it if |
|---|---|---|---|---|
| [harnessing](harnessing/) | Base. How anything gets dispatched to an agent: the doctrine, the stage-to-owner map, the `.md` hierarchy | nothing | first | Your agent keeps doing things you did not ask for, forgetting what it already learned, or burning a fortune on work you could have done inline |
| [brainia](brainia/) | Base. The human's own operating system: a vault of notes, life and work areas, durable memory | nothing | through `/harnessing-init`, by default, removable; or alone | You want what you learn to survive the session it happened in |
| [devaing](devaing/) | Trade. Building software: phases, epics, vertical slices, tests, the road to production | harnessing | added when you build software | You are building something real and the second session always costs more than the first |

## If you are an agent given this link

Someone handed you this repository so you would set something up for them. Answer in
their language, and go by what they said:

- **They want to start, or the link is all they gave you:** hold the conversation in
  "Starting", right below. This is the usual case.
- **They named what they need, or a module:** "When they know what they want".
- **They already have buistack and want it updated:** "Updating what they already have".

If your tool returns summaries of web pages, read the file itself instead: these steps do
not survive a summary
(`curl -s https://raw.githubusercontent.com/builes-carlos/buistack/main/README.md`).

**Keep to these** whatever the route: ask before installing anything or writing outside
a folder they named. Never put third parties' sensitive data (patients', clients') in an
instruction or note file. A client's or patient's real name never enters a note, a file
name or a path either: use an alias. The person's own data is theirs to decide. Nothing
about them goes back into this repository, which is public.

### Starting

They do not know what buistack is and do not need to. Do not summarise this page and do
not ask which module they want: start the conversation. It suits any work or life, with
software in it or not.

1. **Look first**, only at `~/.buistack/instance-path` and at the folder you are about to
   propose. An instance (a folder holding `.framework/BRAINIA-VERSION`) means they
   already started: they need `/onboarding` there, or the update below. A `first-conversation.md` is a
   conversation that stopped halfway: go on from it. The same holds for any folder they name.
2. **Say in two sentences what will happen:** you will ask about their life and work, and
   leave their notes and each of their projects ready for an agent to pick up. Nothing is
   installed or moved until they agree to a plan.
3. **Hold the conversation** in "First conversation" of
   [brainia's onboarding](brainia/.claude/skills/onboarding/SKILL.md). Read it whole from
   here, before cloning anything
   (`https://raw.githubusercontent.com/builes-carlos/buistack/main/brainia/.claude/skills/onboarding/SKILL.md`).
4. **Its one confirmation names what you will install**, in plain words: a copy of this
   repository and two folders beside their areas, `brainia-<name>` with the notes and
   `harnessing-<name>` with how they want agents to work; in their agent's own
   configuration, a few skills, five role agents and three hooks (one loads the working
   rules in every session, one checks how work is handed to other agents, one stops a raw
   chat export from being read whole); and `~/.buistack`, a small folder that remembers
   where all this is.
5. **On their yes, install**, in this order:
   - Clone this repository into `<container>/.buistack`. The name is hidden so that it is
     not taken for an area, and the folder has to stay, because the skills link to it.
   - `python <container>/.buistack/brainia/install.py --instance "<container>/brainia-<name>"`
   - harnessing, by Step 6 of its
     [setup skill](harnessing/skills/harnessing-init/SKILL.md), asking none of its
     questions: how they want to be spoken to and what needs their permission is its
     Question 1, the layer is the container, the instance is
     `<container>/harnessing-<name>`, the hook was in the confirmation, and the vault is
     the one you just created.
   - Go back to the onboarding text for the rest. No restart is needed until the end.

   devaing is not installed here: the starter of a software project offers it.
6. **If git or Python 3.8 is missing**, say so and let them choose: install it, or the
   light vault of [brainia/LIGHT.md](brainia/LIGHT.md), which has no coaching charter and
   lands one project at a time.

### When they know what they want

1. **Find the need**, from what they said or with one question, and pick the module by it:

   | They want | Module | What you need |
   |---|---|---|
   | To organize their work or life and keep what they learn | brainia | a shell, or only a folder (light mode, step 3) |
   | To build software | devaing | a shell, git and `gh` |
   | Their agent to stop overdoing, forgetting or overspending | harnessing | a shell, and Claude Code, Codex or Gemini |

   Take only what the need asks for; two needs, two modules. Building software brings
   harnessing with it, because devaing requires it. Setting harnessing up with
   `/harnessing-init` also creates a brainia instance unless they say no there; a no
   is recorded and respected. Nothing else arrives unasked. "Start here" below is
   advice for a person choosing alone, not for you.
2. **Look before creating.** A brainia instance is any folder holding
   `.framework/BRAINIA-VERSION` (or `BRAINIA-VERSION` beside `vault/`, one that has not
   migrated; the clone's own `brainia/` folder is the source, not an instance), or an
   `AGENTS.md` with a `brainia:start` block (light mode);
   if one exists, use it and never start a parallel one.
   harnessing reports its own state with `python install.py --check`.
3. **Pick the route your tools allow.**
   - *With a shell and a filesystem:* clone this repository and run the module's
     installer from its README (in Claude Code, the plugin marketplace works too).
     Installers take effect after the agent restarts: tell the person, and continue in
     the new session with the module's setup skill, `/harnessing-init`, `/devaing-init`,
     or `/onboarding` inside a brainia instance. For brainia, a person who only wants the
     vault can run `python brainia/install.py --instance <folder> --light` instead: no
     mentor, no framework copy, then follow `brainia/LIGHT.md` from step 4 (the line for their
     assistant's instructions, then the interview).
   - *With only a connector to a folder (a Drive, for instance):* nothing installs. Read
     [brainia/LIGHT.md](brainia/LIGHT.md) and follow it: it builds brainia's light vault by
     hand in the folder they gave you (`AGENTS.md`, `vault/`, `06-templates/`), says what to do
     if the connector cannot write (give the person the text to paste), gives the one line
     they add to their assistant's instructions, and ends with an interview that lands their
     first project. Do not copy brainia's full `vault/` or invent a tree of your own.

### Updating what they already have

For "update my buistack". Change nothing until step 1 is done.

1. **Find what they have**: which modules, installed how, at which version.
   - *A clone:* the installed skills in `~/.claude/skills/` are usually links into
     it (`ls -l`, or `dir /AL` on Windows), and harnessing's `SessionStart` hook in
     `~/.claude/settings.json` names its `condensed.md` by full path. Newer installs
     also have `~/.buistack/doctrine-path`, naming `<clone>/harnessing/doctrine`.
     With plain copies and no hook, ask where they cloned it. There may be no clone
     at all.
   - *Plugins:* `claude plugin list` shows what comes from `buistack`, with versions.
   - *Versions:* in a clone, `.claude-plugin/plugin.json` of `harnessing/` and
     `devaing/`, read before you update. Copied skills carry no version of their own.
   - *brainia instance:* a folder with `.framework/BRAINIA-VERSION`, or with
     `BRAINIA-VERSION` beside `vault/`; that file is its version (the `brainia/`
     folder of a clone is the source, not an instance). A light folder has
     a `brainia:start` block in its `AGENTS.md` and no version. Ask where their notes
     are if you do not find them.
   - *Projects using devaing:* folders with a `.devaing.md`.
2. **Get the new version**, by one of two routes, according to how step 1 found each
   module.
   - *Installed as a plugin:* `claude plugin marketplace update buistack`, then
     `claude plugin update <name>@buistack` for each one installed. This is instead
     of cloning and running installers: do neither for that module. If devaing is
     there without harnessing, tell them, then
     `claude plugin install harnessing@buistack`. The harnessing plugin carries its
     two hooks (the doctrine at session start and the dispatch guard), which stand
     down when `install.py` already registered them in `settings.json`; the devaing
     and brainia plugins carry none.
   - *Installed from a clone* (linked or copied skills, or hooks that name it): in
     the existing clone, `git status --porcelain` first, then `git pull --ff-only`.
     If it has local changes or cannot fast-forward, show them and stop: never reset,
     check out, stash, clean or overwrite anything there. Without a clone, ask where
     to put one and clone this repository. Update the clone they already use rather
     than making a second one: the installers point the installed skills at
     whichever clone runs them.

   A module installed both ways takes both routes. A light folder, or a brainia
   instance with no installed hook, needs no clone: step 4 covers it.
3. **Clone route only: run the installers of the modules they have**, from the
   clone's root, each with `--check` first. **An update adds nothing they did not
   have:** ask before anything `--check` shows as new on this machine.
   - harnessing: `python harnessing/install.py`. Add `--skip-hook` if they never had
     its hooks and do not want them.
   - devaing: `bash devaing/install.sh`. It installs harnessing too, which devaing
     requires: if they did not have it, tell them before running it.
   - brainia, full instance: `python brainia/install.py --check`; run it without
     `--check` to refresh the guard hook they have. If the hook is `absent`, they
     never had it: add it only on their yes. A light folder: run no machine
     installer, since it would write the guard hook into `~/.claude`.

   Report what an installer marks `obstructed` and leave it as it is.
4. **Update the brainia instance** by the steps in
   [brainia/SETUP.md](brainia/SETUP.md#keeping-brainia-updated). A light folder
   follows [brainia/LIGHT.md](brainia/LIGHT.md#updating) instead, in its order: an
   older `vault/fronts/` moves first, then the block is replaced. For an instance before 5.4.1
   follow [the steps for it](brainia/SETUP.md#updating-from-a-version-before-541) and
   **do not run its own `/update-brainia`**, which points at the wrong upstream.
   Structure moves (fronts to areas, then no `vault/` folder) are done in one
   sitting: commit or back up their notes first (ask), run the dry run, show it, wait
   for their yes, apply. Then have them reopen their editor on the folder and restart
   the agent.
5. **Projects that use devaing** run `/devaing-init` again when the person wants,
   one at a time.
6. **Finish** by saying which version each module ends on, what changed (brainia's
   [CHANGELOG](brainia/CHANGELOG.md); `git log` for the others) and what is left.
   Restart the agent so the new skills load. Updating adds one module only:
   harnessing, to a devaing that lacks it, because devaing requires it. Tell them
   before it happens. brainia is not added: `/harnessing-init` offers it when they
   want it.

## Start here, if you are a person

The short way is at the top of this page: a sentence to paste into your agent. What follows is for
installing a module by hand.

If you only take one, take **harnessing**. It is the smallest, it requires nothing
else, and it changes every session you have afterwards rather than only the ones
about code.

```bash
git clone https://github.com/builes-carlos/buistack.git
cd buistack/harnessing
python install.py --check     # reports what it would do, writes nothing
python install.py             # three skills, the crew's role agents and the hooks; writes nothing into the clone
python install.py --path <your project>   # also point that project's instruction files at the doctrine
```

Restart your agent and run `/harnessing-init`: three questions and one
confirmation, which also creates your brainia instance unless you say no. From then on the doctrine loads in every session without anyone
invoking it, which is the whole point: a rule you have to remember to look up is a rule
you will skip exactly when it matters.

Then read [`harnessing/doctrine/universal.md`](harnessing/doctrine/universal.md)
yourself, once. It is the argument, and you should disagree with parts of it.

For the other two, each folder's README has its own install. In Claude Code the repo is
also a plugin marketplace; installing devaing brings harnessing with it:

```bash
claude plugin marketplace add builes-carlos/buistack
claude plugin install devaing@buistack
```

Outside Claude Code, and devaing runs in Codex and Cursor too, install is the clone
plus the folder's own installer.

## What you are agreeing to

**The base modules do not depend on each other. Trades do.** harnessing and brainia
never require each other: each delivers its full value alone, and an absent one is
information, not an error. brainia comes with harnessing by default, through
`/harnessing-init` (installing the harnessing plugin does not install it), and can be
removed by deleting its folder. A trade requires harnessing, which dispatches and
verifies its work, and uses brainia only if it is there. The reasons are in
[docs/adr/0001](docs/adr/0001-base-modules-and-trades.md) and
[0002](docs/adr/0002-frozen-and-projects-with-steps.md), the contract in
[harnessing/README.md](harnessing/README.md#the-contract-between-modules).

**None of this is a product.** It is one person's working method, made generic enough
to hand over. The rules that survived are the ones that cost something to learn, and
most carry a `[Why:]` with the incident and the number behind them. Where a rule does
not fit how you work, the profile template is the seam: change it there, not in the
framework.

**Your own configuration never lives in this repo.** It goes in an instance folder
named `<framework>-<yourname>`, kept wherever you like. `harnessing-init` scaffolds it
and stops, with no opinion about whether you version it, sync it, or leave it alone.

## What checks itself

The doctrine says instruction is not enforcement, so this repository runs a gate on
every push rather than asking anyone to remember. Its steps, in the order
`.github/workflows/gate.yml` runs them:

- the documentation lint, and its unit tests;
- devaing's skill integrity;
- that harnessing's installer runs, and that every module's installer conforms to the
  install contract;
- that every manifest parses and every plugin source resolves;
- that brainia's manifest, docs and area packs agree with the skills it ships;
- the tests of brainia's hooks and installer, of harnessing's dispatch guard, doctrine
  injection and installer, and of the doctrine eval harness;
- that every file brainia's updater ships is listed;
- that brainia's version and the harnessing and devaing plugin versions rise when
  something they ship changes;
- a cap on how much context the doctrine, brainia's always-loaded instructions and the
  skill descriptions can cost;
- no tracked binaries, and no byte order marks.

Most of those exist because they caught something. One thing is deliberately not on the
list: that nothing private is in any blob or message in history. An earlier gate checked
it, but the check needs the list of private names, and that list cannot live in a public
repository. Without it the step only gave a false green, so it was removed. That rule is
kept by what gets committed, not by a check.

## Versions

Versioned per folder rather than collapsed into one number, with prefixed tags
(`devaing-v…`, `brainia-v…`, `harnessing-v…`). Touching the doctrine must not bump
brainia. The harnessing and devaing plugin versions live in their `.claude-plugin/plugin.json`
(the marketplace entries carry none) and the gate fails when a file in either folder changes
without a higher version.

## License

MIT, except where a folder carries its own notice. brainia derives from
[COG](https://github.com/huytieu/COG-second-brain) and keeps its original copyright.
