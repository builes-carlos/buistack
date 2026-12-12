# Setup

Brainia needs an agent (Claude Code is the native one) and Python 3.8 or newer for the installer. Git is needed for a full instance so it can be updated. Obsidian is an optional viewer.

## Full install

```bash
git clone https://github.com/builes-carlos/buistack.git
python3 buistack/brainia/install.py --check      # report only, writes nothing
python3 buistack/brainia/install.py              # the guard hook, in ~/.claude
python3 buistack/brainia/install.py --instance AI-Coached-Life/brainia-<yourname>
cd AI-Coached-Life/brainia-<yourname>
git init && git add -A && git commit -m "brainia instance"
```

Use `python` where `python3` is not on your PATH (Windows). The installer is idempotent and local, and reports each item as ok, written, updated, absent, stale, obstructed or skipped; it exits 1 while anything is incomplete. The guard hook blocks raw reads of LLM-account exports (`LLM memories/` folders, `conversations.json`) in every Claude Code session; without `~/.claude` that item is skipped. The instance is a copy of this folder, created only at an absent or empty path, never overwriting an existing one. Name it as you like: the brain is recognised by its contents, not its name. Siblings next to it become your fronts.

The instance needs `git init` once because `brainia-update.sh` runs only inside a git repository; the installer never runs git. For the write boundary on Claude Code, register `hooks/guard-vault-writes.py` in the instance's `.claude/settings.json`: the block is in [docs/vault-structure.md](docs/vault-structure.md).

## Light install

For a folder and an assistant, no framework copy:

```bash
python3 buistack/brainia/install.py --instance <folder> --light
```

It writes only inside `<folder>`: `vault/` with `map.md`, `entities.md` and the four routing folders, `06-templates/` and an `AGENTS.md` carrying the brainia block. It adds a `CLAUDE.md` shell (`@AGENTS.md`) when `~/.claude` exists, or with `--claude-md`. It never overwrites your files: a changed brainia block is reported `stale` until you pass `--update-block`, and an `AGENTS.md` with no brainia block (and none from another module) is `obstructed` and yours to edit. It refuses the clone, a brainia instance, a folder named `vault` and symlinks. Add `--check` to preview.

With no shell, an agent does the same by hand from [LIGHT.md](LIGHT.md). Either way, finish by giving your assistant the line "Before answering, read `AGENTS.md` in <folder name>", because nothing loads the file by itself.

## First run

Open your agent in the instance and run `/onboarding`. It asks for your name and what to call the assistant, detects your fronts from the sibling folders, records your integrations and interviews a first project, one question at a time. In a light vault the interview is the whole first run. Then try `/braindump`.

## Keeping brainia Updated

Run from the instance, with `/update-brainia` or by hand:

| Command | Effect |
|---|---|
| `bash brainia-update.sh --check` | Lists changed and new framework files, writes nothing. |
| `bash brainia-update.sh --dry-run` | The same list as would-update and would-create. |
| `bash brainia-update.sh --force` | Applies everything; each replaced file first gets a `<file>.backup-<timestamp>`. |
| `bash brainia-update.sh` | Interactive, in a terminal: per file Enter or `y` to replace, `n` to keep, `d` for the diff, `b` to back up then replace. |
| `bash brainia-update.sh --validate` | Runs only the packaging validator. |

It fetches from `upstream` (buistack, `brainia/` folder), compares every framework file and refuses, in every mode, to apply a version lower than yours. Never touched: `vault/me/`, `vault/inbox/`, `vault/projects/`, `vault/fronts/`, `vault/cross/`, `vault/map.md`, `vault/entities.md`, `06-templates/`. A starter a release adds is created only if absent. To follow a fork, create a gitignored `.brainia-update.local` with `BRAINIA_REMOTE_URL`, `BRAINIA_REMOTE_PATH_PREFIX` and optionally `BRAINIA_REMOTE_NAME` and `BRAINIA_BRANCH`. Commit afterwards with a message naming the new version (`cat BRAINIA-VERSION`).

An instance at 5.6.0 or earlier needs `--force` twice: the first run is made by its old script, which does not know the files a release retired, so those stay until the second run. The validator may list them between the two runs (as warnings, or as FAIL lines); the second run clears them. If `python3 scripts/front.py status` then reports a front whose skills no longer ship, run `python3 scripts/front.py deactivate <front>`.

### Updating from a version before 5.4.1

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

## Syncing the folder across devices

The vault is plain files, so any sync works. With iCloud, keep the container (the instance and your fronts) inside iCloud Drive and let it finish syncing before opening an agent. Work on one device at a time so a sync does not collide with git.

## Reset

Delete the instance folder to remove brainia; it holds your notes, so copy `vault/` first. To remove the global guard, delete `~/.claude/hooks/guard-bulk-extraction.py` and its `PreToolUse` entry in `~/.claude/settings.json`. To redo your profile, run `/onboarding`; it archives the old one.

## Troubleshooting

- **Not inside a git repository:** run `git init` and commit once in the instance.
- **Permission denied on the script:** use `bash brainia-update.sh`, not `./`.
- **Installer reports obstructed:** something it does not own is in the way (an `AGENTS.md` without the block, an unreadable `settings.json`). It touched nothing; fix or move that file and re-run.
- **Refusing to update, upstream older:** your remote points at a stale fork; point `.brainia-update.local` at buistack.
- **Validator failed after an update:** a warning only; run `bash scripts/validate-agent-surface.sh` to see why.
