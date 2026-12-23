---
name: update-brainia
description: Find out whether a newer brainia release exists and install it over the framework files, leaving your notes alone. Use for "update brainia", "check for updates", "which version am I on".
area: all
---

# Update Brainia

Drive `.framework/brainia-update.sh` to bring the framework files (skills, agents, docs, scripts) up to date. Run from the instance root. Use `bash .framework/brainia-update.sh`, not `./`: the file mode may not be executable. An instance with `vault/` beside a root `BRAINIA-VERSION` has not migrated to this layout: there the script, `BRAINIA-VERSION` and `scripts/` are at the root, so drop the `.framework/` prefix until step 6 has run.

## Flow

1. Run `bash .framework/brainia-update.sh --check`.
   - Up to date: say so and stop, unless a migration in steps 5 and 6 is pending.
   - Not inside a git repository: the instance needs `git init` and one commit (the installer never runs git). Tell the person and stop.
   - A remote named `upstream` already points elsewhere: ask. If they agree, run the `git remote set-url` command the script printed, then check again.
   - Any other error: relay it as printed.
2. Run `bash .framework/brainia-update.sh --dry-run` and show what would be updated, created or removed.
3. Ask: everything at once, or file by file. At once, every replaced file first gets a `<file>.backup-<timestamp>` copy. File by file is interactive and needs a terminal, so the person runs the script themselves.
4. Apply with `bash .framework/brainia-update.sh --force`. It runs the validator afterwards; relay the result and any layout notice. Run `--check` again. An instance at 5.6.0 or earlier needs a second `--force`: the first run is made by its old script, which does not know the files a release retired, so it leaves them behind. The validator may list those files (as warnings, or as FAIL lines if it counts them) between the two runs. That is expected: do not relay it as an error, say that the second run clears it, then run it. After the second run, a validator line naming a pending migration is cleared by steps 5 and 6; any other is a real problem to relay. Then, on their yes, commit the update, since the migrations refuse to rewrite files git does not hold.
5. Areas migration. In an instance that has not migrated, run `python3 scripts/migrate_areas.py` (`python` where `python3` is not found). If it says there is nothing to migrate, go on. Otherwise show the person the dry run, ask, then run it with `--apply`. If it lists conflicts or uncommitted files, relay them and let the person decide; pass `--allow-dirty` only on their yes. Relay what it left alone. Commit on their yes before step 6.
6. Layout migration, while `vault/` sits beside a root `BRAINIA-VERSION`: it brings the notes to the instance root and the framework into `.framework/`. Run `python3 scripts/migrate_layout.py`, a dry run, show it, ask, then add `--apply`, with `--allow-dirty` only on their yes. It stops on a name collision: relay it, the person decides. If it stops half way, run it again (by then it may be at `.framework/scripts/migrate_layout.py`). Relay what it left alone and the files outside the instance it lists as naming `vault/`; the person edits those.
7. After step 6, finish what the migration cannot: run on their yes the installer command it prints to re-register session capture, remind them to repoint a scheduled capture task if they made one, and ask them to reopen the instance folder, not `vault/`, in Obsidian and to restart agent sessions open in the instance, which read the hook path at start. Suggest committing.
8. Report the new version (`cat .framework/BRAINIA-VERSION`) and the files updated. Ask about the files that got backups before the person deletes them, and suggest committing with a message naming the new version.

## Retired files

When a release drops a framework file, the script removes it only if it is identical to a version upstream shipped. A retired file the person edited is kept and listed; tell them and let them decide. The validator reports such a file as a warning that names it, never as a failure.

If the person had activated an area whose skills a release retired (the work area in 6.0.0), `python3 .framework/scripts/area.py status` prints one line telling them to run `python3 .framework/scripts/area.py deactivate <area>`; offer to run it, and to activate the area again if they still want it.

## Rules

- Do not redo the update with your own git commands. The script knows the upstream path and compares every framework file.
- To follow another upstream, create a gitignored `.framework/.brainia-update.local` with `BRAINIA_REMOTE_URL` and `BRAINIA_REMOTE_PATH_PREFIX` (optionally `BRAINIA_REMOTE_NAME`, `BRAINIA_BRANCH`). Never edit the script.
- Never touched: the person's `me/`, `inbox/`, `projects/`, `areas/`, `cross/`, `map.md`, `entities.md` and `templates/` (in an instance that has not migrated, `vault/` and `06-templates/`). Only the files the script lists as framework files are replaced; starters are created when absent and never overwritten.
