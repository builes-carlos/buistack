# Brainia light mode

For an assistant that has a folder (a Drive, a synced folder) and no shell. It builds the same vault as `python install.py --instance <folder> --light`, by hand, and copies no framework: updating is re-reading this repository, and the person's files are never touched. With a shell, run the installer instead. Every file below is a plain-text `.md` file: never a Google Doc, a Word file or anything else.

## What you create

Inside the folder the person gave you, only what is absent. Never overwrite, move or delete anything that exists. A folder with `.framework/` or `BRAINIA-VERSION` is a full instance: create nothing there. If the folder has `vault/fronts/`, stop: it was made before brainia 7.0.0, so follow "Moving an older vault" below first and never create `vault/areas/` beside it.

```
<folder>/
├── AGENTS.md              # the block below (the installer adds a "# AGENTS.md" title line), nothing else of yours
├── CLAUDE.md              # only if the person uses Claude Code: "@AGENTS.md"
├── 06-templates/          # the seven files listed below
└── vault/
    ├── map.md             # copy of https://raw.githubusercontent.com/builes-carlos/buistack/main/brainia/vault/map.md
    ├── entities.md        # copy of https://raw.githubusercontent.com/builes-carlos/buistack/main/brainia/vault/entities.md
    ├── inbox/  projects/  cross/  areas/    # always all four, each with an empty .gitkeep file
```

The seven templates, each copied as it is from `https://raw.githubusercontent.com/builes-carlos/buistack/main/brainia/06-templates/<file>`: `people-profile-template.md`, `process-template.md`, `context-template.md`, `analysis-template.md`, `project-hub-template.md`, `todo-template.md`, `entity-template.md`.

No mentor charter, no surfaces, no area packs, and no `vault/me/` files at setup. Only two skills write there, and only when run: `/weekly-checkin` creates `vault/me/daily/checkins/` and `/knowledge-consolidation` creates `vault/me/timeline/`.

## Steps

1. If `<folder>/AGENTS.md` exists and has no `brainia:start` marker, it is the person's: show them the block and the exact place you would add it (the end of the file), and write only on their yes. If your connector cannot edit an existing file, give them the block to paste.
2. Write one file first (`vault/map.md`). If the connector cannot create files, stop writing: give the person the block and the file list to paste or upload, and say so plainly.
3. Write the rest, including the four folders, so a hand-built vault equals `--light`.
4. Tell the person the one line to add to their assistant's instructions, because nothing loads the folder's `AGENTS.md` by itself: "Before answering, read `AGENTS.md` in <folder name>."
5. Interview them to land a first project: follow "Project interview" in https://raw.githubusercontent.com/builes-carlos/buistack/main/brainia/.claude/skills/onboarding/SKILL.md. Stop when they say enough.

(If you ran the installer, it did steps 1 to 3; continue at step 4.)

## Updating

Re-read this file and `brainia/06-templates/`. If the folder has `vault/fronts/`, follow "Moving an older vault" below before anything here. If the block between the markers in the folder's `AGENTS.md` differs from the one below, show the person the new text and replace only that block on their yes (the installer does it only with `--update-block`). Add templates that are missing; leave the ones present. Notes, `map.md` and `entities.md` are never touched.

## Moving an older vault

Before 7.0.0 areas were called fronts and lived in `vault/fronts/`. With a shell, run these from a clone of buistack: `python brainia/scripts/migrate_areas.py --root <folder>` shows what would change and `--apply` does it, then `python brainia/install.py --instance <folder> --light --update-block` refreshes the block.

Without a shell, tell the person first, then on their yes: rename `vault/fronts/` to `vault/areas/`; in their notes and in `06-templates/` change links and paths that point at `fronts/`, those in comments too, and the frontmatter keys `front:` to `area:`, `front_id:` to `area_id:` and `active_fronts:` to `active_areas:`; replace the block in `AGENTS.md` with the one below. If you cannot rename a folder, give the person these steps and write nothing under `vault/areas/` until it is done.

## The block

Everything from the first marker to the last, markers included, goes into `<folder>/AGENTS.md`.

<!-- brainia:start -->
## Brainia (light mode)

Read order: this file, `vault/map.md`, then the project's hub in `vault/projects/<slug>/` and its `todo.md`. Notes in `vault/` are the knowledge; everything else in this folder is sources.

**Write boundary.** Write only inside `vault/`. Change this file only with the person's confirmation, showing the exact text first. If you cannot write, give the text to paste. Without a hook this is an instruction, not enforcement: nothing here stops a slip.

**Sources.** Inside this folder: open a source only when the task needs it, never copy it into `vault/`, and cite the folder or a generic description (`[Source: Invoices folder, 2026 | YYYY-MM-DD | confidence: high|medium|low]`), never a file name that identifies a person. Outside this folder: reference only, and say you cannot open them.

**Never store third parties' sensitive data** (health, money or identity records of clients or patients) in a note or here. A client's or patient's real name never enters `vault/`: not in a note, a file name, a path or the index. Use an alias (`client-a`); the key from alias to person stays outside the vault, with the person.

**Where a note goes.** A project in `vault/map.md`: `vault/projects/<slug>/`, flat, type in the name: `process-` (how it is done), `context-` (constraints, stable facts), `analysis-YYYY-MM-DD-` (a dated diagnosis). A life domain: `vault/areas/<area>/`. Several projects: `vault/cross/`. Unsure: `vault/inbox/`. Copy the shape from `06-templates/`. Pending work is `todo.md` per project, plain `- [ ]`.

**Entities.** One note per person, organization or client, with `type` and `aliases` (other spellings of its name or alias). It goes in `vault/areas/people/` (people) or `vault/cross/entities/` (organizations, clients), even when only one project uses it: this rule wins over the project folder. Look in `vault/entities.md` by name or alias before creating one. Propose every new entity note and wait for a yes. For a client or patient the name and the file name are the alias only.

To set up a project, interview the person: one question at a time, stop when they say enough. Spec: https://github.com/builes-carlos/buistack/blob/main/brainia/LIGHT.md
<!-- brainia:end -->
