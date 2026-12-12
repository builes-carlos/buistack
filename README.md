# buistack

Three frameworks for working with AI agents. Each one is effective on its own.
Together they cover the loop from "should this exist" to "it is in production and what
was learned is written down".

| Framework | What it governs | Take it if |
|---|---|---|
| [harnessing](harnessing/) | How anything gets dispatched to an agent: the doctrine, the stage-to-owner map, the `.md` hierarchy | Your agent keeps doing things you did not ask for, forgetting what it already learned, or burning a fortune on work you could have done inline |
| [devaing](devaing/) | Building software: phases, epics, vertical slices, tests, the road to production | You are building something real and the second session always costs more than the first |
| [brainia](brainia/) | The human's own operating system: a vault, life and work fronts, durable memory | You want what you learn to survive the session it happened in |

## If you are an agent given this link

Someone handed you this repository so you would set something up for them. Answer in
their language. Do this, in order.

1. **Find the need**, from what they said or with one question, and pick the module by it:

   | They want | Module | What you need |
   |---|---|---|
   | To organize their work or life and keep what they learn | brainia | a shell; without one, step 3's second route |
   | To build software | devaing | a shell, git and `gh` |
   | Their agent to stop overdoing, forgetting or overspending | harnessing | a shell, and Claude Code, Codex or Gemini |

   Take only what the need asks for; two needs, two modules. A module they do not need is
   not installed. "Start here" below is advice for a person choosing alone, not for you.
2. **Look before creating.** A brainia instance is any folder holding
   `vault/me/MY-PROFILE.md`; if one exists, use it and never start a parallel one.
   harnessing reports its own state with `python install.py --check`.
3. **Pick the route your tools allow.**
   - *With a shell and a filesystem:* clone this repository and run the module's
     installer from its README (in Claude Code, the plugin marketplace works too).
     Installers take effect after the agent restarts: tell the person, and continue in
     the new session with the module's setup skill, `/harnessing-init`, `/devaing-init`,
     or `/onboarding` inside a brainia instance.
   - *With only a connector to a folder (a Drive, for instance):* nothing installs, and
     a guided path for this is planned but does not exist yet. Until then, a tree of
     `.md` files is what has worked. Do not copy brainia's `vault/` layout: that is the
     full module and needs a shell. Write one file first to check the connector can create
     files; if it cannot, give the person the text to paste instead. Ask how they work
     (what they do, for whom, where their records live, what worries them), never to pick a
     role from a list. Then write, inside the folder they gave you:
     - `AGENTS.md` at the top: who they are, what applies everywhere, and the reading
       order (this file, then the area's, then the project's).
     - One subfolder per area of their life or work (`business/`, `personal-finances/`),
       each with an `AGENTS.md` holding only what is true for that area.
     - One subfolder per project inside its area, the same way.

     A level never repeats the one above; the full rules are the layer contract in
     [harnessing/structure/README.md](harnessing/structure/README.md). Data files
     (spreadsheets, PDFs) stay where they are and a note points to them. Nothing loads the
     top file on its own, so ask the person to add "read `<folder>/AGENTS.md` before
     answering" to their assistant's instructions.
4. **Keep to these** whatever the route: ask before installing anything or writing
   outside a folder they named. Never put third parties' sensitive data (patients',
   clients') in an instruction or note file, and name clients by alias; the person's own
   data is theirs to decide. Nothing about them goes back into this repository, which is
   public.

## Start here, if you are a person

If you only take one, take **harnessing**. It is the smallest, it needs nothing else,
and it changes every session you have afterwards rather than only the ones about code.

```bash
git clone https://github.com/builes-carlos/buistack.git
cd buistack/harnessing
python install.py --check     # reports what it would do, writes nothing
python install.py             # three skills, the crew's role agents and the hooks; writes nothing into the clone
python install.py --path <your project>   # also point that project's instruction files at the doctrine
```

Restart your agent. From then on the doctrine loads in every session without anyone
invoking it, which is the whole point: a rule you have to remember to look up is a rule
you will skip exactly when it matters.

Then read [`harnessing/doctrine/universal.md`](harnessing/doctrine/universal.md)
yourself, once. It is the argument, and you should disagree with parts of it.

For the other two, each folder's README has its own install. In Claude Code the repo is
also a plugin marketplace, so you can take one without the other two:

```bash
claude plugin marketplace add builes-carlos/buistack
claude plugin install devaing@buistack
```

Outside Claude Code, and devaing runs in Codex and Cursor too, install is the clone
plus the folder's own installer.

## What you are agreeing to

**They suggest each other. They never require each other.** A module that is absent is
information, not an error. Adopt one, two, or all three, and each delivers its full
value alone. That is a discipline rather than an accident of packaging, so it is
written down in `harnessing/` and checked by `harnessing-audit`.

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
- that brainia's agent surfaces stay in step, and that each adaptation was reviewed after
  its source changed;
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
