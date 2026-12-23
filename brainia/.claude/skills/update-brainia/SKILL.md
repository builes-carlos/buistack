---
name: update-brainia
description: Find out whether a newer brainia release exists and install it over the framework files, leaving your notes alone. Use for "update brainia", "check for updates", "which version am I on".
area: all
---

# Update Brainia

Drive `brainia-update.sh` to bring the framework files (skills, agents, docs, scripts) up to date. Run from the instance folder, the one holding `BRAINIA-VERSION`. Use `bash brainia-update.sh`, not `./brainia-update.sh`: the file mode may not be executable.

## Flow

1. Run `bash brainia-update.sh --check`.
   - Up to date: say so and stop.
   - Not inside a git repository: the instance needs `git init` and one commit (the installer never runs git). Tell the person and stop.
   - A remote named `upstream` already points elsewhere: ask. If they agree, run the `git remote set-url` command the script printed, then check again.
   - Any other error: relay it as printed.
2. Run `bash brainia-update.sh --dry-run` and show what would be updated, created or removed.
3. Ask: everything at once, or file by file. At once, every replaced file first gets a `<file>.backup-<timestamp>` copy. File by file is interactive and needs a terminal, so the person runs the script themselves.
4. Apply with `bash brainia-update.sh --force`. It runs the validator afterwards; relay the result and any layout notice. Run `--check` again. An instance at 5.6.0 or earlier needs a second `--force`: the first run is made by its old script, which does not know the files a release retired, so it leaves them behind. The validator may list those files (as warnings, or as FAIL lines if it counts them) between the two runs. That is expected: do not relay it as an error, say that the second run clears it, then run it. After the second run, any remaining line is a real problem to relay.
5. Run `python3 scripts/migrate_areas.py` (`python` where `python3` is not found). If it says there is nothing to migrate, go on. Otherwise this instance still keeps its areas in the old folders: show the person the dry run, ask, then run it with `--apply`. If it lists conflicts or uncommitted files, relay them and let the person decide; pass `--allow-dirty` only on their yes. Relay what it left alone. Until it has run, the validator fails and nothing may be written under `vault/areas/`.
6. Report the new version (`cat BRAINIA-VERSION`) and the files updated. Ask about the files that got backups before the person deletes them, and suggest committing with a message naming the new version.

## Retired files

When a release drops a framework file, the script removes it only if it is identical to a version upstream shipped. A retired file the person edited is kept and listed; tell them and let them decide. The validator reports such a file as a warning that names it, never as a failure.

If the person had activated an area whose skills a release retired (the work area in 6.0.0), `python3 scripts/area.py status` prints one line telling them to run `python3 scripts/area.py deactivate <area>`; offer to run it, and to activate the area again if they still want it.

## Rules

- Do not redo the update with your own git commands. The script knows the upstream path and compares every framework file.
- To follow another upstream, create a gitignored `.brainia-update.local` with `BRAINIA_REMOTE_URL` and `BRAINIA_REMOTE_PATH_PREFIX` (optionally `BRAINIA_REMOTE_NAME`, `BRAINIA_BRANCH`). Never edit the script.
- Never touched: `vault/me/`, `vault/inbox/`, `vault/projects/`, `vault/areas/`, `vault/cross/`, `vault/map.md`, `vault/entities.md`, `06-templates/`. Only the files the script lists as framework files are replaced; starters are created when absent and never overwritten.
