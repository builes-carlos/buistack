# Changelog

All notable changes are documented in this file. Entries from `4.0.0` on are **Brainia**; entries at
`3.5.0` and below are the upstream **COG** releases this fork is built on, kept verbatim as history.

## [8.4.0] - 2026-12-27

### A person gets a note only with your yes

- **`people-updater`** proposes a new people note when someone appears in more than one note, and creates it only when you agree. A full instance used to create one at the first mention, while a light vault asked. Updating a note that exists works as before.

### Documentation

- A diagram of the first run, in `docs/first-run.md`.
- The notes for upgrading an older instance have their own page, `docs/upgrading.md`.
- Corrections: the vault-write hook enforces only once registered, going from light to full removes the light block, and other stale statements. Repeated text is cut.
- `TO-DO.md` is retired: it was the author's old list, not yours. The update removes it unless you edited it.
- **Update**: run `/update-brainia`. Your own `areas/people/README.md` and `entities.md` are not touched, so an older copy may still describe the previous rule; the agent follows the new one.

## [8.3.0] - 2026-12-27

### A person who brings only the link

- **`/onboarding`** has a first conversation for someone new. It used to read the areas from the folders beside the brain, and a new person has none. Now it asks: a folder for the notes, their areas, what they want coaching on, and where each area's material is. The answers fill the profile and the mentor charter, which until now arrived blank and nothing asked about. How the person wants to be spoken to and what is never done without asking also go where every session under the container reads them.
- **It reviews projects**, software or not. One table says what each one is and what would be done with it, and nothing changes before a yes. Ask for it at any time with "review my projects".
- **Each active project gets a starter** in its `CONTEXT.md`, or in its hub when it has no folder: the first session opened there interviews the person in depth before proposing anything, and then replaces the starter with the next step.
- `map.md` says that a working folder outside the container is written as its full path. The scripts already read it that way.
- No new command and no script. A light vault still uses only the project interview.
- **Update**: run `/update-brainia`. It changes none of your notes, and an existing profile is not asked again.

## [8.2.0] - 2026-12-27

### Onboarding sorts notes that already exist

- **`/onboarding`** has a way in for a person whose notes are older than brainia. Until now the installer refused a folder with files in it, the updater never touched notes, and onboarding with a profile in place changed only what it was asked to. It now lists by name what is out of place inside the instance and in the working folders beside it, proposes where each thing goes, and copies only what the person approves. Exports are never opened. Nothing outside the instance is moved: it gives the command.
- An instance whose profile has no `active_areas` or `assistant_name` is offered them, without rewriting the rest.
- No new command and no script. A light vault still uses only the project interview.
- **Update**: run `/update-brainia`, then `/onboarding`. The update itself changes none of your notes.

## [8.1.0] - 2026-12-23

### The plugin manifest loads, and the installer only replaces hooks it wrote

- **`.claude-plugin/plugin.json`** names its repository as a string and each skill as its folder, so `claude plugin validate` passes and the plugin installs from the marketplace. `validate-agent-surface.sh` checks that each of those folders holds a `SKILL.md`.
- **`install.py`** replaces a guard or session capture registration only when its command has the shape it writes and the script it runs is brainia's or is gone. A hook of yours that only shares the file name stays as it is.
- **README and SETUP** say where brainia stands beside harnessing and devaing, and that turning session capture on also archives, on its first run, the last 30 days of sessions in your project folders.
- **`install.py`** finishes on a console or pipe whose code page cannot print a path.

## [8.0.0] - 2026-12-23

### No vault/ folder: the instance is the vault (breaking)

In an instance your notes now sit at its root (`me/`, `areas/`, `projects/`, `cross/`, `inbox/`, `templates/`, `map.md`, `entities.md`) and the framework is in `.framework/` (scripts, hooks, docs, area packs, installer, updater). `.claude/`, `AGENTS.md`, `CLAUDE.md` and `.gitignore` stay at the root. A light folder does not change: its `vault/` stays. The repository's `brainia/` folder keeps its shape; the installer and the updater place each file (`scripts/layout.py`).

- **`scripts/migrate_layout.py`** moves an existing instance: a dry run unless `--apply`. It moves the framework to `.framework/`, lifts `vault/` to the root and `06-templates/` to `templates/` by renaming, rewrites `vault/...` paths and the relative links that the move would break in your notes and templates, re-points the write guard in `.claude/settings.json` and `settings.local.json`, adds to `.gitignore` what it takes to keep ignored files ignored, stages at their new path the files git tracks although a rule ignores them, and lists what still names the old places, inside the instance and in instruction files outside it, never editing it. It refuses, writing nothing, dry run and `--apply` alike, while the fronts-to-areas migration is pending, when a name is used both in `vault/` and at the root (whatever the case), when a link would change what it leads to, when a `.gitignore` rule (its own or one above) cannot keep its meaning, when something holds a file that has to move, when there is a `vault/06-templates/`, when `vault/` is its own git repository, or when a note to rewrite has uncommitted changes (`--allow-dirty`). A file of yours that differs from a framework file only in capitals stays yours, in the migration and in the updater. An interrupted run is finished by running it again. `--root` names another instance.
- **Until it has run**: the validator fails with the command, the write guard allows only `vault/`, `brainia-update.sh` and `area.py` say so, and `install.py --instance` reports it. While a run is unfinished the guard allows each top-level name only where it is at that moment, session capture does nothing and the updater refuses.
- **Write guard** in the new layout: a session writes anywhere in the instance except the hidden entries at its root and the instruction files there.
- **Nothing Obsidian-specific ships**: a new instance, full or light, gets no `.obsidian` folder. One you already have stays as it is, and `.gitignore` still keeps its per-device state out of git.
- **Update**: run `brainia-update.sh`, then `python3 scripts/migrate_areas.py` if it asks, then `python3 scripts/migrate_layout.py`, each first without and then with `--apply`. Afterwards restart open agent sessions, and re-register session capture with the command the run prints. In the new layout the updater is `.framework/brainia-update.sh`.

## [7.0.0] - 2026-12-22

### Fronts are now areas (breaking)

"Area" is how people already talk about a domain of life, and "front" was not.

- **Renamed**: `fronts/` to `areas/`, `vault/fronts/` to `vault/areas/`, `/front-sync` to `/area-sync`, `scripts/front.py` to `scripts/area.py`, `hooks/test_front.py` to `hooks/test_area.py`, the frontmatter keys `front:`, `front_id:` and `active_fronts:` to `area:`, `area_id:` and `active_areas:`, and "front pack" to "area pack".
- **`scripts/migrate_areas.py`** moves an existing instance: a dry run unless `--apply`. It moves `vault/fronts/`, custom and edited packs (an edited shipped pack is kept as `areas/_<id>.yours.md`) and the activation state, and rewrites wikilinks, markdown links, backticked paths, table cells, frontmatter values and keys in your notes and templates, plus a `vault/fronts/` path written in plain text or in a comment (as the shipped templates do). Other prose, URLs, fenced code and other folders called fronts are left alone and listed, as are your scripts and tool settings that name the old paths. It refuses, writing nothing, when the old and new place hold different files under one path, or when a file to rewrite has uncommitted changes (`--allow-dirty`), or when the old and new folders are one through a link. It never looks inside a link or junction; one it cannot move safely stops the run. With nothing left to migrate it writes nothing. A shipped pack you never edited is not kept aside, whatever its line endings, and `brainia-update.sh` now recognises it on a CRLF checkout. `vault/fronts/` moves last, so an interrupted run is finished by running it again. `--root` names a light folder.
- **Until it has run**: the validator fails with the command, `brainia-update.sh` and `area.py` say so, the write guard denies writes under `vault/areas/` (once `vault/areas/` exists it denies `vault/fronts/` instead), and `install.py --light` creates nothing in a folder that has `vault/fronts/`.
- **Update**: run `brainia-update.sh`, then `python3 scripts/migrate_areas.py` and again with `--apply`; `/update-brainia` does both. See `SETUP.md`. Light folders: run it from a clone with `--root`, or by hand as `LIGHT.md` says. The updater still never touches `vault/`.

## [6.2.2] - 2026-12-22

### Instruction audit

- **`scout`** has a description Claude Code can read: it holds a `: `, so it is quoted. Unquoted it broke the frontmatter, and the skill loaded with no description to trigger on.
- **`front-sync`** says when to use it in its description, the only part read before a skill is chosen. The body keeps what it does.
- **Closing messages** of `braindump`, `knowledge-consolidation`, `meeting-transcript`, `onboarding`, `url-dump` and `weekly-checkin` say what to report and suggest a next step only when one is useful, instead of a fixed number of lines and steps.
- `onboarding` lists the folders it creates and creates no other. `url-dump` and `front-sync` no longer explain themselves against an earlier version.
- **Docs**: `docs/vault-structure.md` says Claude Code asks once per project, in an interactive terminal session, before it loads the container's `AGENTS.md` through the shell. `docs/configuration.md` gives plain `- [ ]` checkboxes as the task format. `fronts/code.md` does not repeat how many checkpoints devaing has.
- **Update**: `brainia-update.sh` delivers these files. Your `vault/` needs no change.

## [6.2.1] - 2026-12-22

### Session capture: what the first run on real data showed

- **A `Vault path` written `projects/<slug>/`** (relative to the vault) is accepted, as is `vault/projects/<slug>/`, bare, in backticks or as a markdown link. Before, such a map got archives and no `activity.md`, silently. The plain (not `--hook`) summary now says how many registered rows have no usable vault path.
- **Commit counts for a working folder that holds several repos**: the primary repos nested in it (three levels down, vendored, build and linked-worktree folders skipped) are counted, each commit once; before, the count was left out. The projects' `git log` calls run side by side, eight at most, so a normal run stays around a second.
- A project with no vault folder no longer stays `dirty` in the state file.
- The plain summary counts the sessions opened in a folder above a registered one, which are skipped because their project cannot be known.
- **Update**: `brainia-update.sh` delivers the script and its test. The next run fills in the notes; your `vault/` and `map.md` need no change.

## [6.2.0] - 2026-12-18

### Session capture

- **`scripts/session_capture.py`** (standard library, Python 3.8+): archives each Claude Code session that ran inside a working folder of a project listed in `vault/map.md`, with no model call, as `<working folder>/.brainia/sessions/<date>-claude-<id>.md` (user and assistant text only, secrets redacted, invisible to git through its own `.gitignore`). The session's working directory is read from inside the transcript, never from the encoded folder name; unregistered folders are skipped and no row is added to `map.md`.
- **`vault/projects/<slug>/activity.md`**: one line per active day (`date | commits | last <local stamp> | archive paths relative to the container`), rebuilt idempotently from the archives. A line cites every archive with turns on that day, so a session resumed the next day is on both. The hub is never touched. A row with no vault folder still gets archives and writes nothing in the vault. Self-healing: a deleted archive or note is rebuilt, a commit count that ran out of time (`?`) is filled by a later run, and a working folder created later is picked up.
- **Archives** carry one turn per transcript record with a local `YYYY-MM-DDTHH:MM:SS` stamp, and `days:` in the front matter. Redaction also covers `Authorization`, `Cookie` and `Set-Cookie` values, Discord webhooks, short JWTs, `pass`/`pwd` assignments, "password is X" prose and bare hex strings of 64 or more characters.
- **Lazy distillation** in brain-first (`AGENTS.md`, details in `docs/vault-structure.md`): if a day's `last` turn in `activity.md` is after the hub's `Distilled through` timestamp, read only the later turns of the archives it cites, write the decisions with their why into the hub and set the timestamp to the newest turn read; with no timestamp, the three newest days, then ask. The project hub template gains that line.
- **Hardening (review)**: every redaction pattern is bounded so none backtracks badly (an unbounded prefix took 13 s on 12k characters) and redaction now also covers `key`-ending assignments (`OPENAI_KEY`, `AccountKey`, `Ocp-Apim-Subscription-Key`), `whsec_`, "password is: X", "the token is X", "the api key is X" and `contraseña: X`; turn, `days:` and `last` stamps carry their UTC offset and are compared as instants; the hub's `Distilled through` is such a stamp; commit counts of the 7 most recent activity days are refreshed on every run from one `git log` per folder; one failing transcript is recorded as failed and skipped; state is saved as the run goes; the time budget is also checked while reading and rendering; an undecodable `map.md` is read with replacement; `git` runs with no console window on Windows. The installer honors `CLAUDE_CONFIG_DIR` and registers hook commands with the absolute path of its own interpreter. Documented: `.brainia/` hides from git only.
- **Triggers**: `install.py --instance <path> --session-capture` registers a silent `SessionStart` hook in `~/.claude/settings.json` (opt-in, idempotent, `--check` writes nothing); `SETUP.md` gives the scheduled-task line for Windows and cron. Claude Code only: where Codex sessions were checked they were `.jsonl.zst`, unreadable with the Python 3.8 standard library.
- `global-hooks/guard-bulk-extraction.py` exempts only a `.md` file directly inside `.brainia/sessions/`, never a path with `llm memories` or ending `conversations.json`. The installer contract harness covers the new item.
- **Update**: `brainia-update.sh` delivers `scripts/session_capture.py` and its test; run `install.py` again to refresh the guard copy in `~/.claude/hooks/`. Your `vault/` is never modified.

## [6.1.0] - 2026-12-12

### Role packs retired

- **Retired (D35)**: the six role packs `fronts/code/profiles/{engineer,engineering-lead}.md` and `fronts/work/profiles/{product-manager,designer,marketer,founder}.md`. They were the job-title axis that fronts replaced, and the work ones belonged to the product chain retired in 6.0.0. `fronts/code.md` and `fronts/work.md` now declare `profiles: []`.
- The `profiles` field stays as a front-local mechanism: a front may declare a sub-profile whose file is `fronts/<id>/profiles/<name>.md`, and the validator and `scripts/front.py` accept it. No shipped front uses it.
- **Rewritten from behavior (D32, D35)**: `fronts/_profile-template.md`, `CONTRIBUTING.md`, `global-hooks/README.md` and the comments of `.gitignore` (the ignore patterns are unchanged).
- `TO-DO.md` no longer lists a planned alternative mentor engine.
- **Update**: `brainia-update.sh` lists the six role-pack files in `RETIRED_FILES`; an unedited copy is removed on update and an edited one is kept and reported as a warning. Your `vault/` is never modified.

## [6.0.0] - 2026-12-12

### Stage 3: retirements and clean-room rewrites

Breaking: commands are retired, so this is a major release.

- **Retired (D28)**: `/daily-brief`, `/comprehensive-analysis` and `/auto-research`. A wide research sweep is delegated per harnessing doctrine (`MarcoPolo` when harnessing is installed) or done inline.
- **Retired (D30)**: the seven work-front skills `team-brief`, `create-user-story`, `generate-prd`, `generate-release-notes`, `export-open-issues`, `publish-to-confluence` and `update-knowledge-base`. The work front stays as a life domain with no skills of its own and no commands of its own.
- **Retired (D31)**: the six `worker-*` agents, `docs/workers.md` and the `agent_mode` profile key. `AGENTS.md` now says only that delegation follows harnessing doctrine when installed (a worker writes to the session scratchpad and returns a path, the lead does every vault write) and is otherwise inline. `brief-people-updater` is renamed `people-updater` (`.claude/agents/people-updater.md`).
- **Clean-room rewrites (D32)** of the core skills, the people agent and template, the starters, `brainia-update.sh` and the validator and hook scripts, written from behavior rather than from the upstream text.
- **License notice kept (D33)**: the upstream MIT notice stays in `LICENSE`.
- **Privacy**: `/braindump` keeps your raw text as written except that a client's or patient's real name becomes its alias and a third party's health, family or financial details are left out; `/meeting-transcript` never records a third party's sensitive details.
- **Fixes**: a light vault is one whose instance root has no `BRAINIA-VERSION` file, in every skill; `people-updater` carries `model: sonnet`; the guard script keeps the text the installer uses to recognise it, so later guard updates apply.
- Role profiles lose the retired skills and the "Suggested Agent Mode" section; `docs/commands.md` drops the retired rows and the work-front command table; the plugin manifest and marketplace entry list 9 skills.
- **Update**: `brainia-update.sh` removes the shipped files of the retired items it knows about and delivers `people-updater.md`. From 5.6.0 and earlier this takes two `--force` runs: the first is made by your old script, which does not know the retired files, and the validator may list them between the runs; the second run removes them. A retired file you edited is kept, and the validator reports it as a warning naming the file, not a failure. If you had activated the work front, `scripts/front.py status` now prints a line telling you to run `scripts/front.py deactivate work`. Your `vault/` is never modified; an old `vault/me/daily/briefs/` stays where it is, yours to keep or delete.

## [5.6.0] - 2026-12-12

### Stage 2: light mode

- **`install.py --instance <dir> --light`** creates only the vault skeleton (`map.md`, `entities.md`, the four routing folders), `06-templates/` and the container's `AGENTS.md` block, plus a `CLAUDE.md` shell when Claude Code is detected or `--claude-md` asks for it. No mentor charter, no surfaces, no framework copy, no guard hook. Idempotent, `--check` writes nothing, an existing `AGENTS.md` with no brainia block is left alone (`obstructed`). The contract harness covers it.
- **`LIGHT.md`**: the same tree by hand for an assistant with only a folder connector, what to do if it cannot write, the one line for the assistant's instructions, and the `AGENTS.md` block the installer also uses. Updating is re-reading the repository.
- **The block states the write boundary, sources and sensitive data** (inside the folder open and never copy, outside reference only; without a hook it is an instruction).
- **Three note types** `process-`, `context-`, `analysis-YYYY-MM-DD-` and a project hub template that collects processes, constraints, state, sources and to do; **`todo.md`** per project or front with plain `- [ ]`.
- **Entities**: one canonical note per person, organization or client with `type` and `aliases`, and `vault/entities.md` consulted by name or alias first. `brief-people-updater` resolves through it and, in light mode, only proposes.
- **Existing instances** (5.5.0 or earlier) get the framework files by `brainia-update.sh` or `/update-brainia` as usual, plus the starters this release adds (`vault/entities.md` and the seven templates: the six new ones and the people profile) **only if absent, never overwritten**. The script now reads the file lists from the upstream copy of itself, so a run delivers what the new release names. An instance still holding the 5.5.0 script knows only the old list: its first run replaces the script, a second run (`/update-brainia` checks again and says so) delivers `LIGHT.md` and the starters. Your `vault/` is never modified.
- **Installer hardening**: `--light` refuses the clone, a brainia instance or a folder in, above or around one, a folder called `vault` and symlinks; a changed brainia block in your `AGENTS.md` is only reported unless `--update-block`; another module's block (harnessing's) gets the brainia block appended; CRLF and non-UTF-8 files are handled; `--check` is verified byte-identical by the contract harness.
- **Light to full** is documented, not automated: the layout is the same, and the steps are in README.
- **Project interview** in `/onboarding`: one question at a time, lands as hub, typed notes, source pointers and `todo.md`.

## [5.5.0] - 2026-12-12

### Stage 1 of the cleanup: one native surface, markdown links, no COG residue

- **The Gemini, Kiro and Cursor adaptations are retired.** `GEMINI.md`, `.gemini/`,
  `.kiro/`, `.cursorrules` and `.cursor-plugin/` are gone. `AGENTS.md` is the common surface
  and Claude Code stays the native one. They covered 7 of the 12 skills and drifted from the
  Claude versions. The gate step that compared names across surfaces keeps only what still
  has a second copy to check (manifest, `docs/commands.md`, versions, front packs), and the
  provenance check and `.surface-provenance.json` are removed with the surfaces they
  stamped. `docs/AGENT-SUPPORT.md` is reduced to the two surfaces that remain.
- **Vault links are standard markdown.** `[[path|Name]]` becomes `[Name](relative/path.md)`
  in the skills, agents, templates, docs and the vault skeleton, and `worker-file-ops`
  now requires the markdown form. Source citations read
  `[Source: [note](path/to/note.md) | YYYY-MM-DD | confidence: high]`. The Obsidian Tasks emoji
  date format stays. Frontmatter is described as YAML frontmatter, not Obsidian-compatible.
- **Obsidian is an optional viewer** in the README, `SETUP.md`, the onboarding welcome and
  closing text, and the project-note naming reason (a recognizable file name, not graph labels).
- **COG residue removed.** Welcome and footer lines no longer say COG, the upstream issue and
  discussion links and funding file are gone, `[CUSTOMIZE: ...]` markers are plain
  placeholders, and examples with concrete names (a project in the onboarding and tests,
  companies in `auto-research`) are generic. The licence and copyright notices are untouched.
- **Plugin author is the project** (`buistack`, no personal email); the gstack and gbrain
  descriptions and keywords are gone from the manifests and from the worker and people docs
  (the README keeps them as acknowledged inspiration). The instance is documented as
  `brainia-<yourname>/` everywhere. The iCloud steps no longer assume Obsidian.
  `docs/commands.md` describes the idea step as an inline interview instead of naming external skills.
- Updating: `bash brainia-update.sh` brings the changes. Files removed from the framework
  (`.gemini/`, `.kiro/`, `.cursorrules`, `.cursor-plugin/`, `GEMINI.md`,
  `.surface-provenance.json`, `scripts/check_surface_provenance.py`) are no longer updated
  and may be deleted from an instance by hand.

## [5.4.3] - 2026-12-11

### Older entries read true on their own; section citations are checked

- **The 5.0.0 to 5.4.0 entries no longer state as fact that `/update-brainia` updated an
  instance or brought `docs/*.md`.** Each clause is rewritten in place and marked
  "corrected in 5.4.3" (the skill worked only from 5.4.1; `bash brainia-update.sh` did before),
  instead of leaving the false sentence with a note after it.
- **`devaing`'s `doc_lint.py` also checks section citations in prose.** Precision over
  recall, so a correct document never turns the gate red. A citation is checked only when a
  markdown document is grammatically bound to it: `DOC section "X"`, `DOC's "X" section`,
  `the "X" section of/in DOC`, `section "X" of/in DOC`, and in Spanish `la sección / el
  apartado "X" de/del/en DOC`, where DOC is a path ending in `.md` or a bare ALL-CAPS name of
  3+ characters that resolves to one (README, SETUP, CHANGELOG...; `readme` and `UI` are not
  documents). A bare name counts only where the noun phrase ends (`of SETUP.`), so `the SETUP
  wizard` is a plain word, the object of of/in/de/del/en must itself be a document, and a path
  followed by `-`, a word character or a further extension (`README.md-like`, `a.md.bak`) is
  not one, while a sentence-final `README.md.` is. A sentence that merely mentions a document (`Open README.md and click the
  "Settings" section in the app`) is ordinary prose. Quotes may be straight or curly,
  guillemets or backticks, and single quotes that are not apostrophes. A quoted
  URL or file name is never a section name. X must be a heading of the named document (any
  one of several), resolved against the scan, the citing file's folder and the repo root,
  so a file outside the scan is read and a missing `.md` file is reported.
  `<!-- doc-lint: ignore-section -->` in the sentence allows a deliberate mention of an old
  title. It caught a stale citation: `TO-DO.md` pointed at `CLAUDE.md` for "Front packs",
  which is now the "Front Packs" section of `docs/configuration.md` <!-- doc-lint: ignore-section -->. Cases, including the
  prose that must not be flagged, are in `test_doc_lint.py`, run by the existing gate step.

## [5.4.2] - 2026-12-11

### Documentation fixes

- **`docs/configuration.md` cited a README heading that no longer exists** ("Keeping COG
  Updated", now "Keeping brainia Updated"). It now names the current section.
- **No user-facing text presents the update path or greets the user as COG any more:** the
  welcome note and onboarding guide ("Keeping brainia Updated"), the Kiro onboarding power,
  the six front profiles ("Keep your brainia framework current"), `docs/configuration.md`,
  the "Welcome to Brainia!" first-run line of braindump, daily-brief, url-dump and scout, the
  onboarding entry in `.claude-plugin/plugin.json`, and the titles of the work-front skills.
  Credit and history (the engine credit, the licence, old changelog entries) still say COG.
- **`devaing`'s `doc_lint.py` now checks anchors.** Besides that a link target exists, a
  `#anchor` on a link to a markdown file in the scan, or on a same-file `(#x)` link, must match
  an ATX or setext heading or an explicit `id=` /
  `name=` in that file. The heading text is reduced the way GitHub renders it before slugging
  (inline and reference links to their text, real HTML tags dropped before entities are decoded, `*` and word-edge `_` emphasis
  dropped, repeats suffixed -1, -2); code spans in headings keep their literal text (`List<T>` anchors as `#listt`); a valid, closed YAML frontmatter block is not a heading (a leading `---` thematic break is); percent-encoding is decoded, and headings inside ``` or ~~~ fences do
  not count. Inline links, reference definitions (`[r]: target`, footnotes excluded) and
  `<a href>` are read. Not checked: anchors on non-markdown targets or files outside the
  scan, URLs, bare autolinks and other HTML.
- **`devaing/scripts/gate/test_doc_lint.py` and a gate step, "Documentation lint tests",** hold
  every heading-to-anchor rule and link case found in review, so a regression fails in CI.
- **Older entries (5.0.0 to 5.4.0)** that say `/update-brainia` updates an instance carry a
  correction pointing at 5.4.1.

## [5.4.1] - 2026-12-11

### update-brainia drives the update script instead of redoing it

- **The update-brainia skill (and its Gemini and Kiro ports) did not work inside buistack.**
  It added the original COG repository as `upstream` and read every file at the root of
  that repository, so in buistack, where brainia is the `brainia/` folder, it failed at the
  version check; and it stopped whenever versions matched. 5.4.0 said the skill brought the
  new `docs/` pages; inside buistack it never could. The skill now runs
  `brainia-update.sh` (`--check`, `--dry-run`, then `--force` or the interactive mode),
  which resolves the remote and the `brainia/` prefix and compares every framework file,
  not only the version.
- **An instance whose `upstream` points at the COG repository** (set by the old skill) gets
  told so, and how to move it, before anything else.
- **`brainia-update.sh` is executable in git.** It was stored as `100644`, so
  `./brainia-update.sh`, as every doc writes it, failed on a fresh clone with
  "Permission denied". The same for `scripts/validate-agent-surface.sh`. An update rewrites a
  file's contents but keeps its local mode, so an existing instance keeps both as 644: the
  skill calls `bash brainia-update.sh`, and the script now runs the validator through `bash`
  instead of skipping it as "not found".
- **Every doc and message now says `bash brainia-update.sh` and
  `bash scripts/validate-agent-surface.sh`,** not `./`. An instance made before 5.4.1 keeps
  both files as 644, so `./` fails there with "Permission denied". (The 5.4.0 and older
  entries keep the old form as history.)
- **`brainia-update.sh` repairs the mode itself.** At start it makes itself and the
  validator executable if they are not, silently and without ever failing on it, and an
  updated file is made executable when upstream stores it as `100755`.
- **The version check sees files removed from `FRAMEWORK_FILES`.** It read the list from the
  working tree only, so a change that edited a shipped file and dropped it from the list in
  the same commit needed no bump. It now uses the union of the list at the base commit and
  in the working tree.
- **`SETUP.md` Method 3 (manual git)** still taught the COG way, with the COG remote and
  root-level paths. It now reads each file at `brainia/<file>` in buistack.
- **`FRAMEWORK_FILES` was incomplete and stale.** It lacked `scripts/front.py`, the three
  `scripts/check_*.py`, `.surface-provenance.json`, `hooks/test_*.py`, `global-hooks/README.md`
  and every front pack and profile under `fronts/`, so a change to them reached no
  instance and never asked for a version bump; and it named seven work-front skills that
  moved to `fronts/work/skills/` and `.github/MARKETPLACE.md`, which do not exist. It is now
  exactly the tracked files minus an explicit exclusion list.
- **New gate check, `scripts/check_framework_files.py`.** Fails when `FRAMEWORK_FILES`
  names an untracked file, or a tracked file is neither listed nor excluded by exact path
  (with its reason) in the check. A new file, even under `vault/`, fails until classified.
- **The version check counts everything `install.py` ships,** starters included (the
  vault skeleton, `06-templates/`, `.gitignore`, `TO-DO.md`, `.github/FUNDING.yml`), not only
  `FRAMEWORK_FILES`. Editing the mentor charter without a bump used to pass.
- **Starters are never updated.** `vault/fronts/people/README.md`,
  `06-templates/people-profile-template.md` and `.gitignore` were in `FRAMEWORK_FILES`
  although the docs promise `vault/fronts/`, `06-templates/` and your `.gitignore` are never
  touched. They are starters now: copied once into a new instance, yours afterwards, so a
  change to one reaches new instances only. `SETUP.md`, `docs/` and the script say so.
- **README no longer promises approval for every overwrite.** It describes both paths:
  `--force` backs up each replaced file, interactive mode asks per file.
- **Updating from a version before 5.4.1.** Such an instance runs its first update with its
  own old script and list, so `--force` overwrites `.gitignore`, `vault/fronts/people/README.md`
  and `06-templates/people-profile-template.md` (leaving `.backup-<timestamp>` copies) and prints
  "Validator not found". Do not ask the agent first: its old skill adds the COG repository as
  `upstream`. The steps are in the "Updating from a version before 5.4.1" section of
  `SETUP.md`: point `upstream` at buistack if it points anywhere else, replace the script
  only after the new one was extracted successfully (a failed fetch leaves the old script
  intact), then update as usual; if already updated, restore the three files from the
  oldest `.backup-<timestamp>` of each.
- **`brainia-update.sh` refuses to downgrade.** In every mode it stops, changing nothing, when
  the upstream `BRAINIA-VERSION` is lower than the instance's (compared number by number), and
  names the remote URL, both versions and the next step: bring that fork up to date, or point
  `.brainia-update.local` at buistack. A stale fork would otherwise replace every file, the script
  included, with older ones. There is no override flag: a deliberate downgrade is a manual
  `git show`.
- **`SETUP.md` and the README FAQ agree** on what each update path backs up: `--force` backs
  up every replaced file, interactive mode only on `b`.
- **`SETUP.md` "Keeping COG Updated"** and the README (its heading and the "Update COG"
  trigger phrase) now say brainia.
- **When the upstream version cannot be read,** the script names the path and remote it
  tried instead of blaming the connection.

## [5.4.0] - 2026-12-11

### The always-loaded instructions fit in 770 words

`AGENTS.md` (7,051 words) plus `CLAUDE.md` loaded in every session and in every sub-agent that
starts cold, about 13,000 tokens before the first call. They are now about 700 words together
(about 1,200 tokens), and a gate step keeps them under 770.

- `AGENTS.md` keeps the rules that must always hold: identity, front and project, where things
  go (the routing rule), the write boundary, brain-first and citation, workers, integrations.
- The rest moved, unchanged where it was prose that still applies, to `docs/commands.md`,
  `docs/vault-structure.md`, `docs/workers.md` and `docs/configuration.md`, read when a task
  needs them. The per-command description was dropped: it already lives in each `SKILL.md`, and
  `docs/commands.md` keeps one line per command with where its output lands.
- `brainia-update.sh` now brings `docs/*.md` into an instance (the `update-brainia` skill
  could not inside buistack before 5.4.1; corrected in 5.4.3).
  An instance on an older version keeps its long `AGENTS.md` until it updates. This is a
  minor release so the version moves: the skill stops at "versions match", and on 5.3.0 it
  would have told an instance it was up to date and never brought the new pages.
- `validate-agent-surface.sh` checks `docs/commands.md` for every core command, no longer
  `AGENTS.md`. The machine-global guard hook's deny message points at `docs/workers.md`, so an
  installed copy reports itself stale until `python install.py` is run again.

## [5.3.0] - 2026-12-07

### Every team-mode sub-agent is a named worker, and analysis has a worker of its own

A minor release: one new worker definition and retyped team modes. Nothing an existing
instance has is lost; its next update brings the new worker and the changed skills.

- **`worker-analyst` is the seventh worker.** Bounded, intermediate analysis over
  the sources a prompt names (vault files, `gh` read commands, read-only MCP queries, web),
  read-only on its sources, with its own scratchpad file as its only write.
  It produces assessments, patterns, connections, scores and fit notes, each tied to its
  evidence and labelled as input for the lead's synthesis. It never writes to the vault,
  never mutates an external system, never produces the final deliverable and never addresses
  the user. It carries its model tier in its YAML like the other six, and writes to the
  session scratchpad.
- **Team modes no longer spawn untyped sub-agents.** Eleven skills described analyst
  sub-agents of their own (most as `subagent_type: general-purpose`), which inherit the
  lead's top-tier model and were never covered by a worker's YAML. Each now names a worker
  by what the work is: pure extraction to `worker-data-collector`, web search and source
  gathering to `worker-researcher`, anything that assesses, scores, judges fit, finds
  patterns or recommends to `worker-analyst`. Affected: `comprehensive-analysis`,
  `meeting-transcript`, `auto-research`, `braindump`, `daily-brief`,
  `knowledge-consolidation`, `scout`, `url-dump`, `weekly-checkin`, `front-sync` and the
  work front's `team-brief`.
- **Synthesis and the deliverable stay with the lead.** In `auto-research` the thread
  template drops "Implications for [user's context]" and keeps findings, evidence,
  perspectives and sources (with recorded facts per source: publisher, type, affiliation or
  funding, date); the implications and the confidence levels are drawn in the lead's Phase 3. In `knowledge-consolidation` the "synthesis agent" is gone: the lead
  combines the per-domain pattern files. In `meeting-transcript` the lead hands the workers
  the transcript as a file path in the scratchpad. `front-sync` reads through
  `worker-data-collector` only, no longer `worker-file-ops`.
- **`AGENTS.md` "Dispatch" is rewritten.** The paragraph on inline sub-agents, which told the
  lead to give each one a model at dispatch, is replaced: team modes dispatch named workers,
  judgment goes to `worker-analyst`, synthesis and every vault write stay with the lead.
  Worker counts and tables are updated in `AGENTS.md`, `README.md`, `SETUP.md`, `CLAUDE.md`,
  `.cursorrules`, both plugin manifests and `marketplace-entry.json`; `brainia-update.sh`
  gains the new file.

Updating: `bash brainia-update.sh` brings the worker, the skills and
`AGENTS.md` (`/update-brainia` did not work inside buistack before 5.4.1; corrected in 5.4.3). No path or layout changes. The Gemini and Kiro ports of the changed skills carry
no team-mode text (they only read `agent_mode`), so they were reviewed and re-stamped
unchanged.

## [5.2.0] - 2026-12-06

### brainia has its own installer, and installing is no longer the same verb as updating

A minor release: one new script and one script that became a shim. Nothing an existing machine
or instance has is lost, but an instance gets there in two update runs (below).

- **`install.py` is the install verb.** It conforms to harnessing's install contract: no
  network, no prompts, one line per item naming its state (`ok`, `written`, `updated`,
  `absent`, `stale`, `obstructed`, `skipped`), a second run that says "no change" per item,
  and `--check`, which writes nothing and exits non-zero while anything is incomplete. It
  never touches what it does not own. Item 1 is the machine-global guard hook, as before,
  now reported as two lines (the script and its registration in `~/.claude/settings.json`)
  so drift in either shows. An invalid `settings.json` is `obstructed` and left as it is;
  repairing a stale registration removes only the guard's own handler, never the other
  handlers beside it. Item 2 is the instance, with `--instance <path>`: created by copying
  the framework folder when the path is absent or empty, recognised by its contents
  (`BRAINIA-VERSION` next to `brainia-update.sh`) and never by its name, reported `stale`
  and left alone when it is at another version (an instance newer than the clone is told to
  update the clone, not to run the updater), `obstructed` when the path holds something
  else. A guard script already at the install path that this installer did not write is
  `obstructed` too, and the registration is then not written. Without `--instance` the instance is `skipped`, and a missing `~/.claude` is
  `skipped` too: neither makes the install incomplete.
- **`brainia-update.sh` stays the update verb.** It still only syncs an instance's
  framework files from an upstream, and never installs. Its file list gains `install.py`,
  so instances receive it. **Its default upstream moves to buistack**: the default
  `BRAINIA_REMOTE_URL` is now `https://github.com/builes-carlos/buistack.git` and the default
  `BRAINIA_REMOTE_PATH_PREFIX` is `brainia/` (the remote name stays `upstream`), because brainia
  now lives in that repository as a folder. An instance that relied on the old default, the
  original flat COG repo, now needs a `.brainia-update.local` next to the script to keep
  updating from there (`BRAINIA_REMOTE_URL="https://github.com/huytieu/COG-second-brain.git"` and
  `BRAINIA_REMOTE_PATH_PREFIX=""`), or `git remote set-url upstream
  https://github.com/builes-carlos/buistack.git` to move to the new default. SETUP.md documents
  the file and its four `BRAINIA_*` variables. A remote that already exists keeps the URL it was
  added with, and the script now warns when that differs from the one it would use.
- **`global-hooks/install.py` is a shim** that runs `install.py` and forwards its arguments,
  so `python global-hooks/install.py` keeps working. Its output is now `install.py`'s.
- **The Quick Start creates the instance with the installer** instead of `cp -r`:
  `python buistack/brainia/install.py --instance AI-Coached-Life/brainia-<yourname>`, then
  `git init` in it. The result is the same folder, minus the local state listed in the next
  item. `git init` is now written into the steps because `brainia-update.sh` only runs inside
  a git repository; `install.py` never runs git, and its stale-instance message says the same.
  SETUP.md Step 1 now follows the same steps (it used to clone the whole repository as `Brain/`),
  and README and SETUP no longer call the cloned repository the Brain.
- **The instance copy has one structural rule.** `install.py` copies the folder it sits in, so it
  must be the framework clone. If the `vault/` of that folder contains any file the framework does
  not ship (the list is `VAULT_SKELETON` in `install.py`, equal to `git ls-files vault` in
  `brainia/`, checked by a test), the instance item is `obstructed` and copies nothing. That covers
  any note, the profile files, the pre-5.0 layout and new Obsidian settings alike. The copy itself
  leaves out local state: `.git`, `.env*`, `.claude/settings.local.json`, `CLAUDE.local.md`,
  `.brainia-update.local`, `fronts/.activated.json`, `__pycache__`, `.trash/`, `tmp/`, `*.tmp`,
  `.DS_Store`, `Thumbs.db` and Obsidian's gitignored workspace, cache and plugin files. Nothing
  wider than that is promised. The guard hook item works as before from any folder.
- **The gate runs brainia's tests.** `python -m unittest discover -s hooks` (from `brainia/`)
  now runs in CI, and covers the installer's states the contract harness does not reach.

Updating: an existing instance runs `bash brainia-update.sh` as usual, **twice** (`/update-brainia` did not work inside buistack before 5.4.1; corrected in 5.4.3).
The first run replaces the update script itself but still works from the old file list, so it
delivers the `global-hooks/install.py` shim and not `install.py`; the second brings `install.py`
(checked against a 5.1.0 instance and a local upstream). Until then the shim answers that the
update must be run again. After that, `python install.py --check` from the instance
says whether the machine's guard hook is current. An existing machine needs nothing: the hook
script and its registration are unchanged since 5.1.0, so a machine that took the 5.1.0 step
reports `ok`, and any other is repaired by running `python install.py` once. A new machine uses
the Quick Start command above in place of `cp -r`. No path or layout changes.

## [5.1.0] - 2026-12-06

### brainia defers dispatch to harnessing's doctrine, and a front's delegation has one place

A minor release: the worker output path moves and the machine-global guard hook changes its
message, so an existing machine has one step to take (below). Nothing breaks for an instance.

- **Worker Agents no longer carries its own routing table.** The "Model Routing" table is
  gone. When harnessing is installed, its doctrine governs which agent is dispatched, how
  long it lives and which model tier it runs on; `AGENTS.md` says how to detect it and what the
  default is without it. The six workers are described as task workers on the working model,
  outside harnessing's crew roles, under harnessing's dispatch rules like any sub-agent. What
  stays is brainia's own: what each worker does, and the Worker Output Rule. Analyst
  sub-agents that a skill's team mode defines inline get a model at dispatch instead of
  inheriting the lead's.
- **The worker output path is the session scratchpad.** The six worker definitions, `front-sync`,
  the worker template and `guard-bulk-extraction.py` write to the session scratchpad instead of
  `/tmp`, as `AGENTS.md` already said, and `AGENTS.md` now defines the term once.
  `CONTRIBUTING.md` no longer carries a model rule by version name.
- **From idea to memory.** `AGENTS.md` gains a short passage that walks the path of work
  that is not code, from evaluating the idea to the vault, so brainia answers it alone.
- **A front's delegation is declared once.** With brainia installed, the front pack
  `fronts/<id>.md` (field `methodology`) is the declaration; harnessing's front layer file is
  not written alongside it, or only points at it. Without brainia, harnessing's template is
  the declaration. `fronts/_template.md` says so, and the onboarding skill points at the
  pack instead of restating how to detect a front's tool.

Updating: `bash brainia-update.sh` brings the skills, agents and `AGENTS.md` (`/update-brainia` did not work inside buistack before 5.4.1; corrected in 5.4.3).
The machine-global guard hook is installed by copy, so an existing machine needs
`python global-hooks/install.py` run again to get the new hook message. No path or layout
changes.

## [5.0.1] - 2026-12-06

### One rule for where a project's private knowledge lives, shared with harnessing

- **Vault Structure names the `CLAUDE.local.md` side.** What the agent must have loaded in every
  session of a project (credentials, account names, standing directives) stays in that
  project's `CLAUDE.local.md`, gitignored when the folder is a repo. A directive that rests on
  something sensitive about someone is written without the reason. The project's knowledge itself is in the vault.
- **Sessions find the vault through the container.** One line in the container root's
  `AGENTS.md`, with a `CLAUDE.md` shell, names the vault and where each project's knowledge is.
  Claude Code loads it from every parent folder, so no project needs its own pointer.
  A project with no row in `map.md` gets one from a session opened in the instance.
- **Sources with sensitive data stay where they are**, and a person's profile stays in
  `fronts/people/`, linked from the project instead of repeated.
- **State is split by kind.** `map.md` and Vault Structure read a project's technical state
  from the `CONTEXT.md` of its repo; the state of its business lives in its hub note.
- **It cites harnessing instead of being a second rule.** harnessing's layer contract now
  states the split in full (`structure/README.md`, "Where a project's private knowledge lives"),
  with a branch for when no vault exists. Vault Structure is the vault's side of it.

No skill, path or layout changes. One manual step for a `5.0.0` instance: add the vault line
to the container root's `AGENTS.md`, with a `CLAUDE.md` shell next to it, if it is not there. Only the
`map.md` scaffold changed wording, and an instance's own `map.md` is content, never updated.

## [5.0.0] - 2026-12-05

### The vault is organised by project, and the framework stops copying project state

**Breaking.** The numbered vault folders are gone, so a `4.x` instance does not work as-is until
its vault is moved to the new layout. Hence the major bump. The framework itself updates
without it (see "Updating" below).

### What changed

- **New vault layout.** `me/` (profile, interests, integrations, daily briefs and check-ins,
  mentorship, timeline), `inbox/`, `projects/<slug>/` (one flat folder per project, type and
  date in the file name), `cross/` (consolidated, patterns, stacks), `fronts/<front>/` (loose
  topics per life domain, with `fronts/people/`) and `map.md`. The scaffold in `vault/` ships
  the new tree. `fronts/<front>/` folders are not pre-created: they appear with the first topic.
- **One routing rule** in every skill that decides a destination: a project listed in
  `vault/map.md` goes to `projects/<slug>/`, a life domain to `fronts/<front>/`, several
  projects to `cross/`, anything unknown to `inbox/`. `weekly-checkin` reads `projects/*/` and
  `fronts/*/` as well as `cross/` and `inbox/`.
- **`map.md`** is a template with four columns: slug, working folders, relationship, vault
  path. It carries no state; a project's state is read from its `CONTEXT.md`.
- **A project is a unit apart from the fronts.** The rule that the software front is "execution
  only" and that a venture "spans several fronts" is replaced: a project owns everything of its
  own, business included, and its memory lives in `vault/projects/<slug>/`. The Vault Structure
  rule keeps ".md knowledge lives ONLY in the vault" but draws the line by type and by reader:
  private `.md` knowledge goes in the vault, sources and artifacts stay in the sibling folder,
  and what a project commits for its collaborators (`CONTEXT.md`, `docs/`, `adr/`) stays in the
  repo. The "reference layer, never a storage drawer" rule becomes "never move working folders
  or raw sources into the vault".
- **`front-sync` no longer copies state.** Part A (State Sync, which distilled `CONTEXT.md` into
  a vault note) is retired and replaced by a read-only report of which projects have the
  artifacts a front declares in `reads_back`. Part B writes only promotions to `vault/cross/`:
  stack findings to `cross/stacks/<slug>.md`, universal ones as a proposal marked pending
  approval in `cross/consolidated/engineering-principles-framework.md`. A project-level
  finding stays in the project's own file. The software front reads `CONTEXT.md` and
  `CHECKPOINTS.md` live instead of copying them.
- **`hooks/guard-vault-writes.py`**, a `PreToolUse` hook that denies Edit, Write,
  MultiEdit and NotebookEdit outside the `vault/` of the repo it is installed in. The instance registers it in
  its own `.claude/settings.json` (see `AGENTS.md`, "Write boundary"). Bash, Codex and Gemini are
  instruction only. It is tested in the framework repo: `python -m unittest discover -s hooks`.
- **Project hub note** is named after the project (`vault/projects/<slug>/<Project Name>.md`). Onboarding no longer creates `PROJECT-OVERVIEW.md`, which contradicted the convention already in `AGENTS.md`. The `biz` front now holds only business themes that belong to no project.
- **Front packs:** `writes_to` points at the new folders (`vault/fronts/<id>/`; `code` and `work`
  write to `vault/projects/`).
- **Skills and ports.** Every path in the core skills, the work front's skills, the agents, the
  Gemini and Kiro ports, `.cursorrules` and the docs follows the new layout. The Gemini and Kiro
  ports were reviewed one by one and re-stamped in `.surface-provenance.json`.

### Updating

- `scripts/front.py` accepts `vault/me/MY-PROFILE.md` as the profile and, through the whole 5.x
  line, the old `vault/00-inbox/MY-PROFILE.md` too, printing a pending-migration note instead of
  claiming the checkout is not an instance.
- `brainia-update.sh` ships the new people README path and the new hook, and finishes with a
  pending-migration warning when the upstream is 5.x and the instance still has the old layout.
  It does not stop: stopping would leave the instance unable to receive the fix.
- Run no Brainia skill between the update and the move of the vault. The skills look for the
  profile in `vault/me/`; with the old layout they send you to `/onboarding`, which would build
  the new tree on top of the old one.
- `brainia-update.sh` exports `MSYS_NO_PATHCONV=1`: under Git Bash on Windows it used to skip every dot-prefixed framework file without a word.
- `.gitignore` ignores `tmp/`.

### Not in this release

Instinct-style writing (a small always-loaded profile, dated facts, aliases) touches the same
skills and would force the ports to be re-stamped again. It goes in `5.1`; `5.0.0` is paths and
rules only.

## [4.0.0] - 2026-08-04

### Life fronts replace the job-title axis

**Breaking.** This is the first release where Brainia is a different framework from COG rather than a
rename of it. Anyone upgrading from a `3.x` COG install will find role packs gone, seven skills
relocated, and every skill's frontmatter changed. Hence the major bump: keeping `3.5.0` would have
claimed a compatibility that does not exist.

### The problem this release fixes

The core personalized by asking what the user does for a living. It knew six job titles, all of them
from a software company, and anyone matching none of them was assigned `role_pack: custom` and
offered "core skills only". A nurse, a teacher or a lawyer answered honestly and received the
smallest version of the product. On top of that, the core shipped a PM and delivery toolchain to
everyone regardless of whether they write software.

### Two rules that now define the core

1. **The core never asks what the user does for a living.** Fronts are detected from the filesystem.
   There is no job-title taxonomy, no questionnaire, and no reduced tier.
2. **The core contains no domain tooling.** Anything domain-specific belongs to a front, either as
   front-owned skills or delegated to an external tool.

### Added

- **`fronts/`** — one optional pack per life front, declaring `sibling`, `writes_to`, `methodology`,
  `reads_back`, `skills`, `profiles` and `integrations`. The filesystem is the source of truth for
  which fronts exist; a front with no pack is valid and never "unconfigured".
- **`scripts/front.py`** — `list`, `status`, `activate`, `deactivate`, with `--dry-run`, `--force`
  and `--container`. Front-owned skills are staged under `fronts/<id>/skills/` and copied into
  `.claude/skills/` only on activation. It refuses to delete a locally modified copy without
  `--force`, and it shows only the fronts the container actually has.
- **`front-sync` skill** — distills the artifacts a front declares in `reads_back` into the vault and
  corrects claims the source now contradicts, so execution feeds the brain without the brain owning
  execution. Skips linked git worktrees and flags unversioned units instead of trusting them.
- **`fronts/code.md`** — the worked delegation example. The software front hands off to
  [devaing](https://github.com/builes-carlos/buistack/tree/main/devaing) and Brainia carries no development tooling.
- **Validator coverage for fronts** — pack parsing, declaration-versus-disk agreement in both
  directions, and a lint that fails if job-title identifiers return to the core.

### Changed

- **12 core skills**, all `front: all`. Skill frontmatter uses `front:` instead of `roles:`.
- **Onboarding** resolves fronts from sibling folders into `active_fronts`. The brain is identified
  by its contents, never by its folder name, so an instance may be called anything.
- **Identity is Brainia**: plugin id `brainia`, `BRAINIA-VERSION`, `brainia-update.sh`,
  `/update-brainia`, `brainia-<name>` Kiro powers. COG remains named only where it is the engine or
  upstream history. Attribution to the engine's author is unchanged.
- **Install and report pointers** target this repo. `marketplace-entry.json` previously declared
  upstream as its `source`, so installing "Brainia" installed COG.

### Moved

- The six role packs became front-local profiles under `fronts/<id>/profiles/`. `.claude/roles/` is
  gone.
- `create-user-story`, `generate-prd`, `generate-release-notes`, `export-open-issues`,
  `update-knowledge-base`, `publish-to-confluence` and `team-brief` moved to `fronts/work/skills/`.

### Fixed

- The agent-surface validator failed on Windows because Python writes CRLF to stdout, so every
  shipped skill was reported missing. Inherited from upstream.
- `scout` was never declared in the plugin manifest. Inherited from upstream.

### Deferred

Selective import of COG 3.9's agnostic pieces (`.agents/`, `memory-hygiene`, `daily-journal`). Its
V-model development harness and design skills are deliberately excluded: they are the domain tooling
this release removed. See `TO-DO.md`.

---

## [3.5.0] - 2026-04-16

### Specialist Sessions, People CRM & Worker Agents

COG now includes a worker agent architecture (inspired by [garrytan/gstack](https://github.com/garrytan/gstack) specialist sessions and [garrytan/gbrain](https://github.com/garrytan/gbrain) knowledge patterns), a people CRM system with tiered enrichment for progressive team knowledge, and operational protocols that make multi-agent workflows faster and more reliable.

### Added

#### Worker Agent Architecture (`.claude/agents/`)
- **`worker-data-collector`** — Structured extraction from GitHub, Slack, Jira, Linear, or file system (Sonnet)
- **`worker-researcher`** — Web research with source citations and evidence extraction (Sonnet)
- **`worker-file-ops`** — Vault file operations, metadata updates, profile maintenance (Sonnet)
- **`worker-executor`** — Pre-approved mutations: Jira transitions, Linear updates, API calls (Sonnet)
- **`worker-publisher`** — Publishing to Slack, Confluence, Notion, webhooks (Sonnet)
- **`brief-people-updater`** — Batch-update people profiles from meetings, briefs, and Slack data (Sonnet)

#### People CRM System
- **`vault/05-knowledge/people/README.md`** — People CRM documentation with design principles, file naming, citation format
- **`06-templates/people-profile-template.md`** — Two-layer profile template (Compiled Truth + append-only Timeline)
- Progressive, evidence-based profiles built from meetings, Slack, PRs, and daily interactions
- Mandatory source citations with confidence levels (high/medium/low)

#### Operational Protocols in CLAUDE.md
- **Model Routing** — Sonnet workers for data collection/publishing, Opus lead for reasoning/synthesis
- **Worker Output Rule** — Workers write to `/tmp/` files and return only a status + path (eliminates slow token generation)
- **Brain-First Knowledge Protocol** — Read `vault/05-knowledge/` before answering people/project/strategy questions
- **Citation Rule** — Source attribution required for factual statements in durable notes

### Changed (includes v3.4.1 packaging fixes)

- **`README.md`** — Added Worker Agents section, People CRM section, updated vault structure and mermaid diagrams, added agent support matrix
- **`AGENTS.md`** — Added Worker Agents documentation, People CRM commands, updated vault structure with people/ and agents/
- **`SETUP.md`** — Added worker agents and people CRM to directory structure, updated skill counts
- **`CLAUDE.md`** — Major additions: model routing, worker output rule, brain-first protocol, citation rule, knowledge system in vault structure
- **`CONTRIBUTING.md`** — Added agent contribution guidelines and coding conventions for `.claude/agents/`
- **`.claude-plugin/plugin.json`** — Bumped version, added agents metadata, updated architecture description
- **`marketplace-entry.json`** — Bumped version to 3.5.0
- **`cog-update.sh`** — Added 8 new framework files (6 agents + people README + profile template)
- **`COG-VERSION`** — Bumped 3.4.0 → 3.5.0
- **`docs/AGENT-SUPPORT.md`** — Canonical support matrix for all agent surfaces
- **`scripts/validate-agent-surface.sh`** — Release/install validator
- **`.github/MARKETPLACE.md`** — Rewritten for current package model

### Design Decisions
- **gstack-inspired specialist lanes**: Capture, Synthesis, Publishing, Team Intelligence, Repo Maintenance — clear operating gears instead of one generic agent session
- **Sonnet for I/O, Opus for thinking**: Workers handle data-heavy tasks cheaply and in parallel; the lead session does reasoning and editorial judgment
- **File-based worker output**: Writing to `/tmp/` then reading is instant; generating thousands of tokens as agent output takes minutes
- **People profiles are append-only**: Timeline history is never rewritten — only the Compiled Truth section updates as understanding evolves
- **Citation-first culture**: Every factual claim in knowledge notes traces to a source with confidence level

## [3.4.0] - 2026-03-12

### PM Workflow Skills & Auto-Research

COG now includes a complete product management workflow (6 skills) and a deep strategic research engine. PM skills cover the full lifecycle from PRD to release notes to knowledge base maintenance, with multi-tracker support (Linear, GitHub Issues, Jira) and optional Confluence/Notion publishing.

### Added

#### Auto-Research Skill
- **`auto-research`** — Deep strategic research engine inspired by Karpathy's autoresearch
  - Decomposes strategic questions into 5-7 parallel research threads
  - Spawns parallel agents (team mode) for simultaneous web research
  - Synthesizes into actionable analysis with scenarios, options, and recommendations
  - Always includes emerging tech thread for pre-mainstream concepts
  - Saves to `vault/05-knowledge/research/`

#### PM Workflow Skills (6 new skills)
- **`create-user-story`** — Create user stories with duplicate checking
  - Multi-tracker: Linear (MCP), GitHub Issues (`gh` CLI), Jira (API)
  - Standard As a/I want/So that format with Given/When/Then acceptance criteria
  - Automatic duplicate detection before creation
- **`generate-prd`** — Draft product requirement documents
  - Standard sections: Problem, Goals, Non-goals, User workflows, Requirements, Risks, Metrics
  - Approval gate before any external publishing
  - Saves to `vault/04-projects/[project]/PRDs/`
- **`generate-release-notes`** — Generate release notes from any source
  - GitHub milestones, Linear cycles, or manual input
  - Auto-categorizes: Enhancements, Technical Improvements, Bug Fixes
  - Saves to `vault/04-projects/[project]/releases/`
- **`export-open-issues`** — Audit and export open issues
  - Multi-tracker support with stale issue detection
  - Priority distribution and assignee load analysis
  - Saves structured report to `vault/04-projects/[project]/audits/`
- **`publish-to-confluence`** — Publish vault markdown to Confluence
  - Create or update pages with approval gate
  - Requires Confluence integration active
- **`update-knowledge-base`** — Maintain product knowledge base
  - Accepts feature updates, release data, or both
  - Cross-references PRDs and release notes
  - Optional Confluence/Notion sync with approval

#### Skill Metadata
- All 7 new skills have `roles` and `integrations` fields in YAML frontmatter
- PM skills: `roles: [product-manager, engineering-lead, founder]`
- Auto-research: `roles: [product-manager, engineering-lead, founder, all]`

### Changed

#### Documentation
- **`README.md`** — Added PM Workflow Skills section, Strategic Research section, updated mermaid diagrams, vault structure (17 skills), roadmap
- **`AGENTS.md`** — Added 7 new skill commands with full documentation, PM Workflow lifecycle description
- **`SETUP.md`** — Updated skill counts (10 → 17), updated directory structure
- **`GEMINI.md`** — Updated available skills list
- **`CLAUDE.md`** — Updated skill count to 17
- **`CONTRIBUTING.md`** — No structural changes needed (existing conventions apply)
- **`CHANGELOG.md`** — This entry

#### Version & Metadata
- **`COG-VERSION`** — Bumped 3.3.0 → 3.4.0
- **`.claude-plugin/plugin.json`** — Bumped version, updated skill count to 17, added 7 new skills
- **`marketplace-entry.json`** — Bumped version to 3.4.0
- **`cog-update.sh`** — Added 7 new skills to FRAMEWORK_FILES array

### Design Decisions
- **Multi-tracker architecture**: PM skills check `MY-INTEGRATIONS.md` and work with Linear, GitHub, or Jira — graceful degradation when trackers are unavailable
- **Approval gates**: Publishing to external services (Confluence, Notion) always requires explicit user confirmation
- **Vault-first output**: All PM artifacts save to vault (`vault/04-projects/`, `vault/05-knowledge/`) before any external publishing
- **PM lifecycle flow**: Skills designed as a pipeline: Research → PRD → Stories → Development → Release Notes → KB Update

---

## [3.3.0] - 2026-02-25

### Role Packs & Integration Discovery

COG now matches your role during onboarding to personalize skill recommendations and integration suggestions. A PM and an engineer see different skill priorities. New roles can be added by dropping a file.

### Added

#### Role Packs (`.claude/roles/`)
- **7 role pack files** — each defines per-role skill recommendations and integration needs:
  - `_template.md` — starter for custom roles
  - `product-manager.md` — skills: team-brief, comprehensive-analysis, meeting-transcript, daily-brief, braindump, etc. Integrations: GitHub, Linear, Slack, PostHog, Notion, HackMD
  - `engineering-lead.md` — engineering-focused with team management emphasis. Integrations: GitHub, Linear, Slack, PostHog
  - `engineer.md` — individual contributor focus. Integrations: GitHub
  - `designer.md` — design and UX research focus. Integrations: Slack, Notion
  - `founder.md` — all skills, all integrations recommended
  - `marketer.md` — growth and content focus. Integrations: Slack, Notion, PostHog
- Each role pack contains YAML frontmatter with `role_id`, `display_name`, and `aliases` for fuzzy matching during onboarding

#### Onboarding Enhancements
- **Step 5.5 — Role Pack Matching**: After extracting role text, scans `.claude/roles/*.md` for matching `role_id` or `aliases`. Presents role-specific skill and integration recommendations
- **Step 5.6 — Integration Discovery**: Presents role pack's recommended integrations with role-specific explanations. Generates `vault/00-inbox/MY-INTEGRATIONS.md` with Active/Disabled sections
- **Updated MY-PROFILE.md template**: Now includes `role_pack` in YAML frontmatter
- **Updated WELCOME-TO-COG.md template**: New "Skills for Your Role" section with role-ordered skills, and "Your Integrations" section

#### Skill Metadata
- All 10 skills now have `roles` and `integrations` fields in YAML frontmatter
  - Core skills (onboarding, braindump, daily-brief, etc.): `roles: [all]`
  - Team skills (team-brief, comprehensive-analysis): `roles: [product-manager, engineering-lead, founder]`
  - Meeting-transcript: `roles: [product-manager, engineering-lead, founder, designer]`

#### Framework Configuration
- **`CLAUDE.md`** rewritten as universal framework file with Role Packs and Integration Preferences sections (no longer personal config)

### Changed

#### Documentation
- **`README.md`** — Added "Role Packs" section, updated vault structure diagram with `.claude/roles/`, updated roadmap
- **`SETUP.md`** — Updated skill counts, added role packs to onboarding output, added MY-INTEGRATIONS.md
- **`AGENTS.md`** — Updated onboarding command with role matching and integration discovery, added team intelligence skills, updated vault structure and configuration section
- **`GEMINI.md`** — Updated vault structure with role packs and integrations file
- **`CONTRIBUTING.md`** — Updated skill frontmatter convention to include `roles` and `integrations` fields, added role pack contribution guidelines
- **`CHANGELOG.md`** — This entry

#### Version & Metadata
- **`COG-VERSION`** — Bumped 3.2.0 → 3.3.0
- **`.claude-plugin/plugin.json`** — Bumped version, updated skill count to 10, added `rolePacks: 7` metadata
- **`marketplace-entry.json`** — Bumped version to 3.3.0
- **`cog-update.sh`** — Added 7 role pack files, CLAUDE.md, and 3 team intelligence skills to FRAMEWORK_FILES array

### Design Decisions
- **File-based role packs**: New roles added by dropping a `.md` file — no code changes needed
- **Alias-based matching**: Fuzzy matching via aliases handles variations like "PM", "product lead", "head of product"
- **Integration discovery during onboarding**: Rather than skills failing at runtime, integrations are configured upfront
- **CLAUDE.md as framework file**: Moves from personal config to universal instructions that work for any user

---

## [3.2.0] - 2026-02-09

### Upstream Update System

Users who fork or clone COG can now safely pull framework updates (skills, docs, scripts) without risking merge conflicts with their personal content.

### Added

#### Update Tooling
- **`cog-update.sh`** — Interactive bash script for updating framework files
  - `--check`: See available updates without making changes
  - `--dry-run`: Preview what would change
  - `--force`: Update all framework files at once
  - Interactive mode: Per-file prompts with diff, backup, and skip options
- **`/update-cog` skill** — Available in all 4 agent formats:
  - `.claude/skills/update-cog/SKILL.md` (Claude Code)
  - `.kiro/powers/cog-update/POWER.md` (Kiro)
  - `.gemini/commands/update-cog.toml` + `.gemini/skills/update-cog.md` (Gemini CLI)
  - `AGENTS.md` updated with `/update-cog` command (OpenAI Codex, others)
- **`COG-VERSION`** — Single-line version tracking file (currently `3.2.0`)

#### Content/Framework Separation
- **`.gitkeep` files** in all 15 content directories — preserves directory structure in upstream while `.gitignore` excludes user content
- **`.gitignore` rewrite** — Content folder ignores now active by default with `.gitkeep` whitelisting

#### Directory Structure Preservation
- `.gitkeep` added to: `vault/00-inbox/`, `vault/01-daily/`, `vault/01-daily/briefs/`, `vault/01-daily/checkins/`, `vault/02-personal/`, `vault/02-personal/braindumps/`, `vault/03-professional/`, `vault/03-professional/braindumps/`, `vault/04-projects/`, `vault/05-knowledge/`, `vault/05-knowledge/consolidated/`, `vault/05-knowledge/patterns/`, `vault/05-knowledge/timeline/`, `vault/05-knowledge/booklets/`, `06-templates/`

### Changed

#### Documentation
- **`README.md`** — Added "Keeping COG Updated" section, FAQ entries for updates, updated roadmap
- **`SETUP.md`** — Added comprehensive "Keeping COG Updated" section with all 3 update methods
- **`AGENTS.md`** — Added `/update-cog` command, version & updates configuration section
- **`GEMINI.md`** — Added `/update-cog` to available skills list
- **`CONTRIBUTING.md`** — Added version bump protocol to "Before You Start" section
- **`CHANGELOG.md`** — This entry

#### Integration
- **`.claude-plugin/plugin.json`** — Added update-cog skill, bumped version to 3.2.0
- **`marketplace-entry.json`** — Bumped version to 3.2.0
- **`.claude/skills/onboarding/SKILL.md`** — Added "Keeping COG Updated" to welcome guide template
- **`.kiro/powers/cog-onboarding/POWER.md`** — Added update mention to wrap-up section

### Removed
- **`example-vault/`** — Removed empty directory (contained only `.DS_Store`), replaced by `.gitkeep` files

### Design Decisions
- **Remote name `cog-upstream`**: Works for both fork and clone users without conflicting with `origin`
- **`git checkout <remote>/<branch> -- <file>`**: Surgical file replacement with zero conflict risk
- **Self-updating script**: `cog-update.sh` is in the framework file list, so it updates itself
- **Active .gitignore**: Content folder ignores are on by default so new users get safe defaults

---

## [3.1.0] - 2026-02-03

### Obsidian Tasks Plugin Integration

Tasks generated by COG skills now use the Obsidian Tasks emoji format, making them queryable in Tasks dashboards, daily notes, and date-based filters.

### Added

#### Obsidian Tasks Emoji Format
- All task items now include `📅 YYYY-MM-DD` due dates calculated from context
- **braindump**: "Immediate (24-48 hours)" → tomorrow's date, "Short-term (1-2 weeks)" → +1 week
- **daily-brief**: "Immediate Actions (Today/This Week)" → today or end of week
- **url-dump**: Practical takeaways → +1 week, Evaluation tasks → progressive dates (3 days to 2 weeks)
- **weekly-checkin**: Next steps and carry forward items → next week dates

### Changed

#### Skill Templates Updated
- `.claude/skills/braindump/SKILL.md` - Action Items section with calculated due dates
- `.claude/skills/daily-brief/SKILL.md` - Opportunities & Recommendations with due dates
- `.claude/skills/url-dump/SKILL.md` - Practical Takeaways and Evaluation Status with due dates
- `.claude/skills/weekly-checkin/SKILL.md` - Next Steps and Carry Forward Items with due dates

#### Kiro Powers Updated
- `.kiro/powers/cog-braindump/POWER.md` - Matching emoji date format
- `.kiro/powers/cog-daily-brief/POWER.md` - Matching emoji date format
- `.kiro/powers/cog-url-dump/POWER.md` - Matching emoji date format
- `.kiro/powers/cog-weekly-checkin/POWER.md` - Matching emoji date format

#### Documentation Updated
- `agents.md` - Universal documentation now mentions Obsidian Tasks format
- `README.md` - Added Obsidian Tasks compatibility to features
- `SETUP.md` - Added optional Obsidian Tasks plugin recommendation

### Example Output

Before:
```markdown
### Immediate (24-48 hours)
- [ ] Check regional availability
```

After:
```markdown
### Immediate (24-48 hours)
- [ ] Check regional availability 📅 2026-02-04
```

### Benefits

- Tasks now appear in Obsidian Tasks dashboard queries
- "Due today", "Due this week" filters work correctly
- Daily notes can pull in relevant tasks automatically
- Full compatibility with Tasks plugin workflows

### Reference

- [Obsidian Tasks Emoji Format](https://publish.obsidian.md/tasks/Reference/Task+Formats/Tasks+Emoji+Format)

---

## [3.0.0] - 2026-01-19

### Multi-Agent Support - COG Goes Agentic

This release transforms COG from a Claude Code-only system to a truly agent-agnostic second brain that works with multiple AI platforms.

### Added

#### Multi-Agent Architecture
- **`agents.md`** - Universal agent documentation for OpenAI and other agents
  - Documents all 6 skills with triggers, purposes, and outputs
  - Works with any AI that reads markdown
  - Includes vault structure and quick start guide

- **`.kiro/powers/`** - Native Kiro support with 6 powers
  - `cog-onboarding/POWER.md` - Profile setup
  - `cog-braindump/POWER.md` - Thought capture
  - `cog-daily-brief/POWER.md` - News intelligence
  - `cog-weekly-checkin/POWER.md` - Weekly reflection
  - `cog-knowledge-consolidation/POWER.md` - Framework building
  - `cog-url-dump/POWER.md` - URL bookmarking

#### New Skill
- **url-dump** - Quick capture URLs with automatic content extraction
  - Fetches and extracts content from URLs
  - Auto-categorizes into booklets (articles, tools, reference, etc.)
  - Generates insights and key takeaways
  - Saves to `vault/05-knowledge/booklets/` or project resources

### Changed

#### Rebranding
- **COG = Cognition + Obsidian + Git** (previously Claude + Obsidian + Git)
- Positioned as "agentic second brain" rather than Claude-specific
- Updated all documentation to reflect multi-agent support

#### Documentation Updates
- **README.md** - Complete rewrite for multi-agent support
  - New prerequisites section with agent options
  - Updated directory structure showing all agent formats
  - Agent-agnostic installation instructions
  - FAQ updated for multi-agent questions

- **SETUP.md** - Multi-agent setup instructions
  - Separate setup steps for Claude Code, Kiro, and other agents
  - Updated troubleshooting for each agent type
  - Skill customization guide for all formats

- **CONTRIBUTING.md** - Multi-format contribution guidelines
  - How to add skills in all agent formats
  - Coding conventions for each format
  - Keep-in-sync guidance

### Architecture

#### Skill Formats
COG skills are now defined in three parallel formats:

| Format | Location | Agent |
|--------|----------|-------|
| SKILL.md | `.claude/skills/[name]/` | Claude Code |
| POWER.md | `.kiro/powers/cog-[name]/` | Kiro |
| agents.md | Root directory | OpenAI, others |

#### Benefits
- **Agent flexibility**: Use whichever AI agent you prefer
- **Future-proof**: Easy to add support for new agents
- **Consistent experience**: Same 6 skills across all platforms
- **No lock-in**: Switch agents without losing functionality

### Migration Guide

If upgrading from v2.x:

1. **Pull new files**:
   ```bash
   git pull origin main
   ```

2. **New files added automatically**:
   - `agents.md` - Universal documentation
   - `.kiro/powers/` - Kiro support
   - `.claude/skills/url-dump/` - New skill

3. **No breaking changes** - All existing skills and content remain compatible

---

## [2.0.0] - 2025-10-17

### Major Architecture Overhaul

This release represents a complete restructuring of COG to follow proven subagent architecture patterns, emphasizing separation of concerns and configuration-as-knowledge principles.

### Added

#### Onboarding System
- **New `/onboarding` command** - First-run setup that personalizes COG in ~2 minutes
  - Asks 6 essential questions: name, role, interests, news sources, projects, competitive watchlist
  - Creates readable markdown profile files in vault
  - No JSON configuration files - everything is human-readable markdown

#### Configuration as Knowledge
- **`vault/00-inbox/MY-PROFILE.md`** - User's basic info, role, and active projects
- **`vault/00-inbox/MY-INTERESTS.md`** - Topics of interest and preferred news sources
- **`vault/03-professional/COMPETITIVE-WATCHLIST.md`** - Companies/people to track
- **`vault/04-projects/[project]/PROJECT-OVERVIEW.md`** - Per-project overview documents
- **`vault/00-inbox/WELCOME-TO-COG.md`** - Personalized welcome guide (auto-generated)

All configuration is now part of the knowledge base - searchable, linkable, and editable like any other note.

#### Subagent Architecture
- **`.claude/subagents/brain-dump-analyst.md`** - Specialized subagent for braindump analysis
  - Stream-of-consciousness processing
  - Domain classification
  - Theme extraction
  - Competitive intelligence detection
  - Structured output generation

- **`.claude/subagents/news-curator.md`** - Specialized subagent for news curation
  - Verified news research (7-day freshness requirement)
  - Multi-source cross-referencing
  - Strategic relevance analysis
  - Personalized briefing generation

### Changed

#### Command Architecture
Commands are now **thin orchestration layers** that delegate to specialized subagents:

**`/braindump` - Redesigned**
- Collects user's stream-of-consciousness input
- Asks for domain classification
- **Delegates ALL processing to brain-dump-analyst subagent**
- Confirms completion and shows summary
- No longer handles analysis directly

**`/daily-brief` - Redesigned**
- Reads user profile files (MY-PROFILE.md, MY-INTERESTS.md)
- **Delegates ALL news curation to news-curator subagent**
- Confirms completion and shows executive summary
- No longer searches or curates news directly

**`/weekly-checkin` - Simplified**
- Guided conversational reflection
- Direct document generation based on user responses
- Pattern identification through conversation
- No template dependency

#### Configuration Philosophy
- **Before**: Hidden JSON config files (`.claude/config/user-config.json`)
- **After**: Markdown notes in vault that are part of knowledge base
- Benefits:
  - Human-readable and directly editable
  - Searchable in Obsidian
  - Linkable from other notes
  - Version controlled with Git
  - Can include personal notes and context

### Removed

- **Deleted `templates/` directory entirely**
  - `templates/braindump-template.md`
  - `templates/daily-brief-template.md`
  - `templates/weekly-checkin-template.md`

- **Removed JSON configuration system**
  - `.claude/config/` directory and all JSON files

- **Eliminated template dependencies**
  - All content now dynamically generated based on context
  - Templates were static; dynamic generation is more flexible

### Architecture Benefits

#### Separation of Concerns
- **Commands**: Simple orchestrators that handle user interaction and delegation
- **Subagents**: Complex processors with detailed analysis frameworks and verification protocols
- Clear responsibility boundaries make system easier to understand and extend

#### Maintainability
- Commands are now < 200 lines (vs 250+ before)
- Complex logic isolated in specialized subagents
- Changes to analysis logic don't affect command structure
- Easy to add new subagents without modifying commands

#### Transparency
- All configuration visible and editable as markdown notes
- No hidden JSON files to debug
- User can see exactly what COG knows about them
- Configuration becomes part of their thinking/knowledge

#### Extensibility
- New subagents can be added by creating new `.md` files in `.claude/subagents/`
- Commands can delegate to multiple subagents as needed
- Subagents can collaborate by reading each other's outputs

### Documentation

- **README.md** - Updated to reflect:
  - Subagent architecture explanation
  - Simplified installation (no templates to copy)
  - 2-minute onboarding flow
  - Configuration-as-knowledge philosophy

- **New CHANGELOG.md** - This file, documenting all changes

### Migration Guide

If upgrading from v1.x:

1. **Remove old configuration**:
   ```bash
   rm -rf .claude/config/
   ```

2. **Remove templates**:
   ```bash
   rm -rf templates/
   ```

3. **Pull new structure**:
   ```bash
   git pull origin main
   ```

4. **Run onboarding**:
   ```
   /onboarding
   ```
   This will create your new markdown-based profile.

5. **Your existing notes are safe** - Only `.claude/` structure changed, all your braindumps, briefs, and check-ins remain unchanged.

### Technical Details

#### File Changes
- Modified: `.claude/commands/braindump.md`
- Modified: `.claude/commands/daily-brief.md`
- Modified: `.claude/commands/weekly-checkin.md`
- Modified: `README.md`
- Added: `.claude/commands/onboarding.md`
- Added: `.claude/subagents/brain-dump-analyst.md`
- Added: `.claude/subagents/news-curator.md`
- Deleted: `templates/` (entire directory)
- Deleted: `.claude/config/` (entire directory)

#### Breaking Changes
- **Configuration format changed** - Old JSON configs no longer used
- **Template system removed** - Commands that relied on templates now generate content dynamically
- **Subagent delegation required** - Commands expect subagents to exist in `.claude/subagents/`

#### Backward Compatibility
- **Existing markdown files unchanged** - All your notes, briefs, braindumps remain compatible
- **Command names unchanged** - `/braindump`, `/daily-brief`, etc. work the same from user perspective
- **Directory structure unchanged** - `vault/00-inbox/`, `vault/01-daily/`, etc. remain the same

### Philosophy

This release embraces two key principles:

1. **Configuration is Knowledge** - Your preferences, interests, and setup are part of your second brain, not hidden config files.

2. **Commands Orchestrate, Subagents Process** - Commands handle user interaction and context gathering; specialized subagents handle complex analysis, verification, and generation.

These principles make COG more transparent, maintainable, and aligned with the "second brain" philosophy of making all knowledge visible and editable.

---

## [1.0.0] - 2025-10-15

### Initial Release

- Basic COG structure with commands and templates
- Brain dump, daily brief, and weekly check-in functionality
- Template-based content generation
- JSON configuration system

---

**Note**: This changelog follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/) format and [Semantic Versioning](https://semver.org/).
