---
name: "brainia-update"
displayName: "Brainia Update"
description: "Check for and apply upstream brainia framework updates without touching personal content"
keywords: ["update Brainia", "check updates", "new version", "upgrade Brainia", "latest Brainia", "update skills"]
---

# Brainia Update Power

Bring the instance's framework files (skills, docs, scripts) up to date from upstream without
touching personal content.

## When This Power Activates

- User mentions "update Brainia", "check for updates", or "upgrade"
- User asks about their Brainia version or wants new features
- User wants the latest skills or documentation

## Update Steps

Run everything from the instance folder, the one that holds `BRAINIA-VERSION`. The work is
done by `brainia-update.sh`; this procedure drives it and talks to the user. Do not redo it with
your own git commands: the script knows where brainia lives in the upstream repository
(`brainia/` inside buistack by default, or whatever `.brainia-update.local` says) and it
compares every framework file, not just the version number.

### 1. Check
```bash
bash brainia-update.sh --check
```
- Nothing to update: say the instance is up to date and stop.
- "Not inside a git repository": an instance needs `git init` and a first commit, once (the
  installer never runs git). Tell the user, and stop.
- "Remote upstream already points at ...": the instance was set up against another
  repository (older versions of this procedure pointed it at the original COG repo). Ask the
  user, and if they agree move it with the exact command the warning prints, then check
  again.
- Any other error: report it as printed.

### 2. Preview
```bash
bash brainia-update.sh --dry-run
```
Show the user the files that would be updated and created.

### 3. Ask
Two ways to apply, and the user chooses:
- **All at once.** Every file the script replaces is first copied to
  `<file>.backup-<timestamp>`, so a customized file is never lost.
- **File by file.** The script's interactive mode asks about each file and needs a terminal,
  so the user runs `bash brainia-update.sh` themselves.

### 4. Apply
For all at once:
```bash
bash brainia-update.sh --force
```
It runs the packaging validator afterwards and says whether it passed. If the script prints a
migration notice, relay it.

### 5. Summarize
Report the new version (`cat BRAINIA-VERSION`) and the files updated. Every replaced file left
a `.backup-<timestamp>` copy; the ones that matter are those of files the user had customized,
so ask which those were before they delete the backups. Then suggest committing:
```bash
git add -A && git commit -m "Update brainia framework to v<version>"
```

## Pointing at another upstream
To update from a fork, or from a repository where brainia sits at the root, create a
gitignored `.brainia-update.local` next to the script (`BRAINIA_REMOTE_URL`,
`BRAINIA_REMOTE_PATH_PREFIX`; the script's header has an example). Never edit the script for
it: the script is itself a framework file and an update would undo the edit.

## What is never touched
Content: `vault/me/`, `vault/inbox/`, `vault/projects/`, `vault/fronts/`, `vault/cross/`,
`vault/map.md`. Only the files listed in `FRAMEWORK_FILES` inside `brainia-update.sh` are
updated, and that list is the definition of a framework file.
