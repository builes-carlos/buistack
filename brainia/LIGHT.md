# Brainia light mode

For an assistant that has a folder (a Drive, a synced folder) and no shell. It builds the same vault as `python install.py --instance <folder> --light`, by hand, and copies no framework: updating is re-reading this repository, and the person's files are never touched. With a shell, run the installer instead.

## What you create

Inside the folder the person gave you, only what is absent. Never overwrite, move or delete anything that exists.

```
<folder>/
├── AGENTS.md              # the block below, nothing else of yours
├── CLAUDE.md              # only if the person uses Claude Code: "@AGENTS.md"
├── 06-templates/          # a copy of this repository's brainia/06-templates/*.md
└── vault/
    ├── map.md             # copy of brainia/vault/map.md
    ├── entities.md        # copy of brainia/vault/entities.md
    ├── inbox/  projects/  cross/  fronts/    # a folder with the first note; an empty one may be dropped
```

No mentor charter, no surfaces, no front packs, no `me/` files until the interview writes them.

## Steps

1. If `<folder>/AGENTS.md` exists and has no `brainia:start` marker, it is the person's: show them the block and the exact place you would add it, and write only on their yes.
2. Write the one file first (`vault/map.md`). If the connector cannot create files, stop writing: give the person the block and the file list to paste or upload, and say so plainly.
3. Write the rest from this repository. A template is copied as it is.
4. Tell the person the one line to add to their assistant's instructions, because nothing loads the folder's `AGENTS.md` by itself: "Before answering, read `AGENTS.md` in <folder name>."
5. Interview them to land a first project: follow "Project interview" in `.claude/skills/onboarding/SKILL.md`. Stop when they say enough.

## Updating

Re-read this file and `brainia/06-templates/`. If the block between the markers in the folder's `AGENTS.md` differs from the one below, show the person the new text and replace only that block on their yes. Add templates that are missing; leave the ones present. Notes, `map.md` and `entities.md` are never touched.

## The block

Everything from the first marker to the last, markers included, goes into `<folder>/AGENTS.md`.

<!-- brainia:start -->
## Brainia (light mode)

Read order: this file, `vault/map.md`, then the project's hub in `vault/projects/<slug>/` and its `todo.md`. Notes in `vault/` are the knowledge; everything else in this folder is sources.

**Write boundary.** Write only inside `vault/`. Change this file only with the person's confirmation, showing the exact text first. If you cannot write, give the text to paste. Without a hook this is an instruction, not enforcement: nothing here stops a slip.

**Sources.** Inside this folder: open them, never copy them into `vault/`, cite by path `[Source: path | YYYY-MM-DD | confidence: high|medium|low]`. Outside this folder: reference only, and say you cannot open them.

**Never store third parties' sensitive data** (health, money or identity records of clients, patients) in a note or here. Use an alias.

**Where a note goes.** A project in `vault/map.md`: `vault/projects/<slug>/`, flat, type in the name: `process-` (how it is done), `context-` (constraints, stable facts), `analysis-YYYY-MM-DD-` (a dated diagnosis). A life domain: `vault/fronts/<front>/`. Several projects: `vault/cross/`. Unsure: `vault/inbox/`. Copy the shape from `06-templates/`. Pending work is `todo.md` per project, plain `- [ ]`.

**Entities.** One note per person, organization or client, with `type` and `aliases`. Look in `vault/entities.md` by name or alias before creating one. Propose a person's note and wait for a yes.

To set up a project, interview the person: one question at a time, stop when they say enough. Spec: https://github.com/builes-carlos/buistack/blob/main/brainia/LIGHT.md
<!-- brainia:end -->
