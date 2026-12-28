# Upgrading an older instance

Read this when an instance predates a breaking release, or is older than 5.4.1. Everyday updating is in [SETUP.md](../SETUP.md#keeping-brainia-updated).

## Updating to 8.0.0: the instance is the vault

A breaking release: there is no `vault/` folder in an instance. Your notes (`me/`, `areas/`, `projects/`, `cross/`, `inbox/`, `map.md`, `entities.md`) sit at its root, `06-templates/` is `templates/`, and the framework is in `.framework/`. An instance with `vault/` beside a root `BRAINIA-VERSION` has not migrated. The update brings the framework files and leaves your notes where they are, so run these from the instance, in this order:

1. `bash brainia-update.sh --force`, then commit.
2. If `vault/fronts/` exists, the areas migration (next section), then commit.
3. `python3 scripts/migrate_layout.py`, a dry run of what would move and change, then the same with `--apply`. It leaves in place what is neither brainia's nor known.
4. If you use session capture, run the installer command the migration prints: `~/.claude/settings.json` holds the script's old path. Repoint a scheduled task you made.
5. Restart agent sessions open in the instance, then commit. If you read your notes in Obsidian, open the instance folder itself as the vault.

**What stops it.** The dry run and `--apply` stop for the same reasons, before the first change, and say which:

- A name used both in `vault/` and at the root. Two folders are compared, and you are told what each holds that the other does not. Keep the one you use, move the other out of the folder, run it again. An `.obsidian` in both places is the usual case: the one in `vault/` is yours if you opened `vault/` in Obsidian. Nothing is chosen or deleted for you.
- A `vault/06-templates/` folder: move what you want from it into `06-templates/`.
- A link or junction that would lead elsewhere once moved.
- A `.gitignore` rule that cannot keep its meaning, in this folder or in a repository around it: rewrite it so it covers the old and the new path.
- A file or folder something holds open (an editor, a viewer, a terminal inside `vault/`, a sync client) or that you may not change.
- Uncommitted notes it would rewrite (`--allow-dirty` overrides).

**If it stops half way**, fix what it names and run the command it prints. Without that message: `python3 scripts/migrate_layout.py --apply`, or, when that file is gone, `python3 .framework/scripts/migrate_layout.py --apply`. Until it finishes, the updater refuses to run.

It also lists, and never edits, what still names the old places: your own tools and agent settings inside the instance, and instruction files outside it (the `AGENTS.md` at your container root, a project's `CLAUDE.local.md`). A long list goes to a file the output names. `/update-brainia` walks through all of it. A light folder keeps its `vault/` and needs none of this.

**Limits.** Read the list of rewritten notes before you commit: a sentence about another project's `vault/` folder can be rewritten when nothing on the line says it is another project. A file of yours at the root spelled exactly like a framework file moves to `.framework/` with it. Files over 1 MB, and files that are not text, are not searched for old paths. Outside the instance the search covers instruction files in ordinary folders, not `node_modules`, build output or hidden folders.

## Updating to 7.0.0: fronts are now areas

Paths in this section are those of an instance that has not migrated to 8.0.0.

A breaking release: `fronts/` is `areas/`, `vault/fronts/` is `vault/areas/`, `/front-sync` is `/area-sync`, `scripts/front.py` is `scripts/area.py`, and the frontmatter keys `front:`, `front_id:` and `active_fronts:` are `area:`, `area_id:` and `active_areas:`. The update brings the framework files and never touches your notes, so moving them is a second step you run:

```bash
bash brainia-update.sh --force
python3 scripts/migrate_areas.py            # dry run: what would move and change
python3 scripts/migrate_areas.py --apply
```

Commit your work first: the migration refuses to rewrite a file whose changes git does not hold (`--allow-dirty` overrides). It moves `vault/fronts/` and your own or edited packs, and rewrites links, path references and the keys above in your notes and templates, `vault/fronts/` in plain text included. Other prose stays as you wrote it, and what it left alone is listed. An edited shipped pack is kept as `areas/_<id>.yours.md` beside the new one. If it stops half way, run it again. Until it has run, the validator fails, `area.py` says so and the write guard refuses writes under `vault/areas/`.

A light folder, made by the installer or by hand, has no scripts: run it from a clone of buistack, `python brainia/scripts/migrate_areas.py --root <folder>` (then with `--apply`), and then `python brainia/install.py --instance <folder> --light --update-block`. Without a shell, follow "Moving an older vault" in [LIGHT.md](../LIGHT.md). Instruction files outside the folder that name `fronts/` (the `AGENTS.md` at your container root, a project's `CLAUDE.local.md`) are yours to update.

## Updating from a version before 5.4.1

Such an instance has an old script and an old skill. Do not ask the agent first: that skill points `upstream` at the original COG repository and compares versions only. Its old file list would also overwrite `.gitignore`, `vault/fronts/people/README.md` and `06-templates/people-profile-template.md`. From the instance, in a terminal:

```bash
git remote -v                                   # if upstream is not buistack:
git remote set-url upstream https://github.com/builes-carlos/buistack.git
git fetch upstream main
git show upstream/main:brainia/brainia-update.sh > brainia-update.sh.new && mv brainia-update.sh.new brainia-update.sh
bash brainia-update.sh --check
bash brainia-update.sh --force
```

Use `git remote add upstream <url>` if there is no `upstream`. The script is replaced only if the extraction succeeded. If you already updated and those three files were overwritten, restore each from its oldest `<file>.backup-<timestamp>`.
