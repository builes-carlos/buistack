# Setup

Brainia needs an agent (Claude Code is the native one) and Python 3.8 or newer for the installer. Git is needed for a full instance so it can be updated.

## Full install

```bash
git clone https://github.com/builes-carlos/buistack.git
python3 buistack/brainia/install.py --check      # report only, writes nothing
python3 buistack/brainia/install.py              # the guard hook, in ~/.claude
python3 buistack/brainia/install.py --instance AI-Coached-Life/brainia-<yourname>
cd AI-Coached-Life/brainia-<yourname>
git init && git add -A && git commit -m "brainia instance"
```

Use `python` where `python3` is not on your PATH (Windows). The installer is idempotent and local, and reports each item as ok, written, updated, absent, stale, obstructed or skipped; it exits 1 while anything is incomplete. The guard hook blocks raw reads of LLM-account exports (`LLM memories/` folders, `conversations.json`) in every Claude Code session; without `~/.claude` that item is skipped. The instance holds this folder's files in its own layout, your notes at its root and the framework in `.framework/`, and is created only at an absent or empty path, never overwriting an existing one. Name it as you like: the brain is recognised by its contents, not its name. Siblings next to it become your areas.

The instance needs `git init` once because `brainia-update.sh` runs only inside a git repository; the installer never runs git. For the write boundary on Claude Code, register `.framework/hooks/guard-vault-writes.py` in the instance's `.claude/settings.json`: the block is in [docs/vault-structure.md](docs/vault-structure.md).

## Light install

For a folder and an assistant, no framework copy:

```bash
python3 buistack/brainia/install.py --instance <folder> --light
```

It writes only inside `<folder>`: `vault/` with `map.md`, `entities.md` and the four routing folders, `06-templates/` and an `AGENTS.md` carrying the brainia block. It adds a `CLAUDE.md` shell (`@AGENTS.md`) when `~/.claude` exists, or with `--claude-md`. It never overwrites your files: a changed brainia block is reported `stale` until you pass `--update-block`, and an `AGENTS.md` with no brainia block (and none from another module) is `obstructed` and yours to edit. It refuses the clone, a brainia instance, a folder named `vault` and symlinks. Add `--check` to preview.

With no shell, an agent does the same by hand from [LIGHT.md](LIGHT.md). Either way, finish by giving your assistant the line "Before answering, read `AGENTS.md` in <folder name>", because nothing loads the file by itself.

## Session capture (optional)

What was said in an agent session about a project, the "why" of a pivot above all, otherwise dies with the session. Capture keeps it with no model call: `.framework/scripts/session_capture.py` archives each Claude Code session that ran inside a working folder listed in `map.md` as `<working folder>/.brainia/sessions/<date>-claude-<id>.md` (git never sees it, common secrets are redacted) and writes one line per active day to `projects/<slug>/activity.md`. Nothing is summarised: when you ask about a project, the assistant reads the archives its `activity.md` cites and writes the decision into the hub (see [docs/vault-structure.md](docs/vault-structure.md#session-capture-and-lazy-distillation)). Claude Code only: where Codex sessions were checked they were zstd-compressed, which the standard library of Python 3.8 cannot read.

Needs a full instance (the script runs from it) with `.framework/scripts/session_capture.py`, so an instance that lacks it is updated first (see Keeping brainia Updated). Turning it on archives, on the first run, the sessions of the last 30 days in those folders, pasted text included, other people's words too. Then, from the clone:

```bash
python3 buistack/brainia/install.py --check --instance <instance> --session-capture    # report only
python3 buistack/brainia/install.py --instance <instance> --session-capture            # SessionStart hook in ~/.claude/settings.json
```

`.brainia/` is hidden only from git: a Docker build context, an `rsync` or a zip of the project folder still includes the archives, so add `.brainia/` to the project's `.dockerignore` (or the equivalent) when it is built, copied or shared.

The installer writes to Claude Code's config folder, `CLAUDE_CONFIG_DIR` when it is set and `~/.claude` otherwise, and the hook command names the interpreter that ran the installer by absolute path. The hook prints nothing, never fails a session and stops after about ten seconds, leaving the rest for the next run. The installer never creates an OS task; the same command on a schedule also catches sessions a start missed. One line per OS, with the path of your instance:

```bash
# Windows (Task Scheduler), every day at 09:00
schtasks /Create /TN "brainia session capture" /SC DAILY /ST 09:00 /TR "pythonw \"C:\path\to\instance\.framework\scripts\session_capture.py\""
# Linux or macOS (cron), every day at 09:17: add this line with `crontab -e`
17 9 * * * python3 /path/to/instance/.framework/scripts/session_capture.py
```

The container is the instance's parent folder; pass `--container <dir>` (and `--config-dir <dir>` for a Claude Code config that is not `CLAUDE_CONFIG_DIR` or `~/.claude`) in the same command when it is not. To remove it, delete the `SessionStart` entry that runs `session_capture.py` from `~/.claude/settings.json` and the scheduled task; archives under `.brainia/` stay until you delete them.

## First run

The short way is to give your agent the link to buistack and answer what it asks: it proposes a folder, asks about your areas, what you want coaching on and where your material is, shows one plan, and installs brainia when you agree. After that, the first session you open in each project interviews you about it.

Installed by hand, open your agent in the instance and run `/onboarding`. It asks for your name and what to call the assistant, detects your areas from the sibling folders (or asks for them when there are none), records your integrations, and offers to review your projects, one question at a time. In a light vault the interview is the whole first run. Then try `/braindump`.

If you already keep notes, in the instance or in another folder, `/onboarding` also sorts them: it lists what it found, proposes where each thing goes and copies only what you approve. It never moves anything outside the instance; for that it gives you the command.

## Keeping brainia Updated

Run from the instance, with `/update-brainia` or by hand:

| Command | Effect |
|---|---|
| `bash .framework/brainia-update.sh --check` | Lists changed and new framework files, writes nothing. |
| `bash .framework/brainia-update.sh --dry-run` | The same list as would-update and would-create. |
| `bash .framework/brainia-update.sh --force` | Applies everything; each replaced file first gets a `<file>.backup-<timestamp>`. |
| `bash .framework/brainia-update.sh` | Interactive, in a terminal: per file Enter or `y` to replace, `n` to keep, `d` for the diff, `b` to back up then replace. |
| `bash .framework/brainia-update.sh --validate` | Runs only the packaging validator. |

It fetches from `upstream` (buistack, `brainia/` folder), compares every framework file and refuses, in every mode, to apply a version lower than yours. Never touched: your `me/`, `inbox/`, `projects/`, `areas/`, `cross/`, `map.md`, `entities.md` and `templates/`. A starter a release adds is created only if absent. To follow a fork, create a gitignored `.framework/.brainia-update.local` with `BRAINIA_REMOTE_URL`, `BRAINIA_REMOTE_PATH_PREFIX` and optionally `BRAINIA_REMOTE_NAME` and `BRAINIA_BRANCH`. Commit afterwards with a message naming the new version (`cat .framework/BRAINIA-VERSION`).

An instance at 5.6.0 or earlier needs `--force` twice: the first run is made by its old script, which does not know the files a release retired, so those stay until the second run. The validator may list them between the two runs (as warnings, or as FAIL lines); the second run clears them. If `python3 .framework/scripts/area.py status` then reports an area whose skills no longer ship, run `python3 .framework/scripts/area.py deactivate <area>`.

### Updating to 8.0.0: the instance is the vault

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

### Updating to 7.0.0: fronts are now areas

Paths in this section are those of an instance that has not migrated to 8.0.0.

A breaking release: `fronts/` is `areas/`, `vault/fronts/` is `vault/areas/`, `/front-sync` is `/area-sync`, `scripts/front.py` is `scripts/area.py`, and the frontmatter keys `front:`, `front_id:` and `active_fronts:` are `area:`, `area_id:` and `active_areas:`. The update brings the framework files and never touches your notes, so moving them is a second step you run:

```bash
bash brainia-update.sh --force
python3 scripts/migrate_areas.py            # dry run: what would move and change
python3 scripts/migrate_areas.py --apply
```

Commit your work first: the migration refuses to rewrite a file whose changes git does not hold (`--allow-dirty` overrides). It moves `vault/fronts/` and your own or edited packs, and rewrites links, path references and the keys above in your notes and templates, `vault/fronts/` in plain text included. Other prose stays as you wrote it, and what it left alone is listed. An edited shipped pack is kept as `areas/_<id>.yours.md` beside the new one. If it stops half way, run it again. Until it has run, the validator fails, `area.py` says so and the write guard refuses writes under `vault/areas/`.

A light folder, made by the installer or by hand, has no scripts: run it from a clone of buistack, `python brainia/scripts/migrate_areas.py --root <folder>` (then with `--apply`), and then `python brainia/install.py --instance <folder> --light --update-block`. Without a shell, follow "Moving an older vault" in [LIGHT.md](LIGHT.md). Instruction files outside the folder that name `fronts/` (the `AGENTS.md` at your container root, a project's `CLAUDE.local.md`) are yours to update.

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

The vault is plain files, so any sync works. With iCloud, keep the container (the instance and your areas) inside iCloud Drive and let it finish syncing before opening an agent. Work on one device at a time so a sync does not collide with git.

## Reset

Delete the instance folder to remove brainia; it holds your notes, so copy them out first. To remove session capture, see its section above. To remove the global guard, delete `~/.claude/hooks/guard-bulk-extraction.py` and its `PreToolUse` entry in `~/.claude/settings.json`. To redo your profile, run `/onboarding`; it archives the old one.

## Troubleshooting

- **Not inside a git repository:** run `git init` and commit once in the instance.
- **Permission denied on the script:** use `bash .framework/brainia-update.sh`, not `./`.
- **Installer reports obstructed:** something it does not own is in the way (an `AGENTS.md` without the block, an unreadable `settings.json`). It touched nothing; fix or move that file and re-run.
- **Refusing to update, upstream older:** your remote points at a stale fork; point `.brainia-update.local` at buistack.
- **Validator failed after an update:** a warning only; run `bash .framework/scripts/validate-agent-surface.sh` to see why.
