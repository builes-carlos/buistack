---
name: update-brainia
description: Check for and apply upstream brainia framework updates without touching personal content. Use for "update brainia", "check for updates", "which version am I on".
front: all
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
4. Apply with `bash brainia-update.sh --force`. It runs the validator afterwards; relay the result and any layout notice. Run `--check` again: an instance made at 5.5.0 or earlier may need a second `--force`, because its old script only knew its old file list.
5. Report the new version (`cat BRAINIA-VERSION`) and the files updated. Ask about the files that got backups before the person deletes them, and suggest committing with a message naming the new version.

## Retired files

When a release drops a framework file, the script removes it only if it is identical to a version upstream shipped. A retired file the person edited is kept and listed; tell them and let them decide.

## Rules

- Do not redo the update with your own git commands. The script knows the upstream path and compares every framework file.
- To follow another upstream, create a gitignored `.brainia-update.local` with `BRAINIA_REMOTE_URL` and `BRAINIA_REMOTE_PATH_PREFIX` (optionally `BRAINIA_REMOTE_NAME`, `BRAINIA_BRANCH`). Never edit the script.
- Never touched: `vault/me/`, `vault/inbox/`, `vault/projects/`, `vault/fronts/`, `vault/cross/`, `vault/map.md`, `vault/entities.md`, `06-templates/`. Only the files the script lists as framework files are replaced; starters are created when absent and never overwritten.
