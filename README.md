# buistack

**New here?** Paste this, in your own language if you like, into an agent that works with the
files on your computer (Claude Code, Codex, Gemini), and answer what it asks:

```
I want to start. Follow the instructions for agents in the README: https://github.com/builes-carlos/buistack
```

It asks before it creates, installs or moves anything. [See how it works](brainia/docs/first-run.md).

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
- **They already have buistack and want it updated:** follow [docs/updating.md](docs/updating.md)
  instead of this page.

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
   already started: they need `/onboarding` there, or [an update](docs/updating.md). A `first-conversation.md` is a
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
   is recorded and respected. Nothing else arrives unasked.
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

## Installing a module by hand

If you only take one, take **harnessing**: it is the smallest, requires nothing else and
changes every session, not only the ones about code.

```bash
git clone https://github.com/builes-carlos/buistack.git
cd buistack/harnessing
python install.py --check     # reports what it would do, writes nothing
python install.py             # three skills, the crew's role agents and the hooks; writes nothing into the clone
python install.py --path <your project>   # also point that project's instruction files at the doctrine
```

Restart your agent and run `/harnessing-init`: three questions and one confirmation, which
also creates your brainia instance unless you say no. After that the doctrine loads in every
session by itself.

[brainia](brainia/README.md) and [devaing](devaing/README.md) say how to install each one in
its own README. In Claude Code the repository is also a plugin marketplace, and installing
devaing brings harnessing with it:

```bash
claude plugin marketplace add builes-carlos/buistack
claude plugin install devaing@buistack
```

## What to know before you take it

- **harnessing and brainia never require each other; devaing requires harnessing.** An absent
  module is information, not an error. brainia comes with harnessing through
  `/harnessing-init` (the harnessing plugin alone does not bring it) and is removed by deleting
  its folder. The reasons are in [docs/adr/0001](docs/adr/0001-base-modules-and-trades.md), the
  contract in [harnessing/README.md](harnessing/README.md#the-contract-between-modules).
- **Your own configuration never lives in this repository.** It goes in a folder named
  `<framework>-<yourname>`, kept wherever you like.
- **It is one person's working method, not a product.** Where a rule does not fit how you work,
  change it in your profile, not in the framework. New modules are not being built
  ([docs/adr/0002](docs/adr/0002-frozen-and-projects-with-steps.md)).

## License

MIT, except where a folder carries its own notice. brainia derives from
[COG](https://github.com/huytieu/COG-second-brain) and keeps its original copyright.
