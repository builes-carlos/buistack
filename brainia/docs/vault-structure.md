# Vault structure, areas and people

Read this when a task needs the full layout of the vault, how an area differs from a
project, where a source or a person's profile goes, or what the write boundary allows.
`AGENTS.md` carries the short rules; this is the full text behind them.

## Areas — the user's top-level unit

An **area** is a **life domain**, the highest level at which the user organizes their life. It is NOT a project and NOT a tool. When the user asks about their "areas", answer at the life-domain level — never with a list of projects inside one.

> **Areas are dynamic, not static.** Like the domains of a human mind, they shift as the user's interests change and they learn new things. Whatever areas get created at onboarding are **suggestions only**, never a fixed taxonomy. Areas are added, renamed, merged, and dropped over the life of the second brain. When a new area folder appears, treat it as the model working as intended — never block on it or demand "ratification" of the set.

- Each area is a physical sibling folder of `Brain/` (see Vault Structure). Which areas exist varies per person **and changes over time for the same person**; always treat the set as open. Common starting ones: software (`Code/`), `Strategy/`, `Career/`, `People/`, `Finances/`, `Health/`, `Learning/`, `Personal/`.
- **A project is a unit apart from the areas.** It owns everything of its own, business included (partners, equity, strategy, the user's own pay), and its memory lives in `projects/<slug>/`. Areas hold only the loose topics that belong to no project. The software area (`Code/`) covers building and shipping plus the discovery that feeds the build; the project's private knowledge is not in the folder, it is in its vault folder.
- **Brain is not an area.** It is the engine that thinks across every area.

**Consequence when sweeping the user's data** (LLM exports, notes, transcripts): route signal by life domain. What looks like "personal noise" (a medical appointment, a CV, a course, an investment) is usually the substance of the Health / Finances / Career areas, not noise. If the signal belongs to a known project (one listed in `map.md`), it goes to the project before the area.

## Vault Structure

This repo is the brain of an `AI-Coached-Life` container (your instance, `brainia-<yourname>/`; `Brain/` below names that role), the engine for a person's whole life. It is the only required folder besides the container root.

> **`Brain/` is a role, not a required name.** The install docs name it `brainia-<yourname>/`, but the folder name belongs to the user: `brainia-alex/`, `mi-cerebro/`, anything. **Never identify the brain by its name.** Identify it by its contents: the sibling that holds `me/MY-PROFILE.md`. A name check silently turns the brain into an eleventh area and misresolves the container for anyone who did not use the default name.

Every life area is a **physical sibling folder** of `Brain/` (`Code/`, `Strategy/`, `Health/`, … — they vary per person). **`.md` knowledge lives ONLY in the vault, the notes in `Brain/`.** Instructions for agents (`AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`) are not knowledge and live outside the vault, at the folder they instruct. The boundary between the vault and the sibling folders goes by type and by reader, not by "distilled versus raw":

- **Private `.md` knowledge goes in the vault:** notes, research, verdicts, negotiation, drafts, working notes. When it belongs to a project it goes in that project's own folder, `projects/<slug>/`.
- **Sources and artifacts stay in the sibling folder:** PDFs, decks, datasets, exports, records, code. A vault note cites them (`[Source: ../../People/<x>/file.pdf | YYYY-MM-DD | confidence]`) instead of duplicating them. A source holding third parties' sensitive data (patient records, for instance) stays there too, and no note or instruction file quotes that data.
- **What a project commits in its own repo for its collaborators stays in that repo:** `CONTEXT.md`, `docs/`, `adr/`. Brainia reads those live, where they are, and never copies the technical state of a project into the vault.
- **What the agent must have loaded in every session of a project stays in that project's `CLAUDE.local.md`** (gitignored when the folder is a repo): credentials, account names and standing directives. A directive may rest on something sensitive about someone: write the directive without the reason (do not assign work to this person for now), and the reason is not written down anywhere new, vault included. `CLAUDE.local.md` is a Claude Code file; for agents with no local instruction file that loads on its own, this tier is a known gap. The project's knowledge itself is in the vault.
- **Sessions find the vault through the container.** One line in the `AGENTS.md` at the container root names this instance's folder as the vault and says that each project's knowledge is in its `projects/<slug>/`, with the slug in its `map.md`. Next to it goes a `CLAUDE.md` shell that imports it with `@AGENTS.md` (the `@` is what loads it), because Claude Code loads `CLAUDE.md` from every parent folder. It asks the person to approve that import once per project, the first time an interactive terminal session opens there; from then on every Claude Code session in that project reads the line, and no project needs a pointer of its own. Onboarding does not write these files and a session opened in this instance cannot (see Write boundary): the user adds them once, by hand or from a session opened at the container root. A project outside the container is not under that line; it carries it itself, in `CLAUDE.local.md` if the folder is a repo (the vault's path is personal, and committed files are read by collaborators), in `AGENTS.md` if it is not. An agent that stops reading at its repo root and does not load `CLAUDE.local.md` has no place that is both loaded and uncommitted, the same known gap as above. A project with no row in `map.md` gets one from a session opened in this instance, since that is where the vault is written from (see Write boundary).
- **A person's profile lives in `areas/people/`.** A project's notes record that person's role in the project and link to the profile instead of repeating it.

This is the vault's side of a rule the whole stack shares. If harnessing is installed, its layer contract states it in full (`structure/README.md`, "Where a project's private knowledge lives"), including what a project does when no vault exists.

Brain is the engine that thinks across every area — it is not itself an area.

> **HARD RULE — never move working folders or raw sources into the vault.** The vault takes `.md` knowledge, including the primary material of a project (verdicts, research, negotiation, working notes), but never a working folder, a source file or a raw artifact. When a working artifact is misplaced, the fix is to move it to the correct area sibling **outside** Brain — never into the vault. Before choosing a destination for any file, decide: working artifact/source → an area sibling outside Brain; private `.md` knowledge → the vault; what collaborators read in a repo → that repo.

**One routing rule decides where a new note lands**, and every skill that picks a destination uses it:

1. It belongs to a project listed in `map.md` → `projects/<slug>/`
2. It belongs to a life domain → `areas/<area>/`, with the same id as the area's pack
3. It touches several projects → `cross/`
4. You cannot tell → `inbox/`

A project's folder is flat: the type and the date go in the file name (`braindump-`, `url-`, `meeting-`, and the three business types below), not in subfolders. `map.md` has one row per project: slug, working folders, relationship, vault path. It carries no state: a project's technical state is read from the `CONTEXT.md` of its repo when needed, and the state of its business lives in its hub note.

Inside the instance, your vault is everything at the root that is not hidden or an agent file:

```
AI-Coached-Life/brainia-<yourname>/
├── me/                    # What is the user's and nobody else's
│   ├── MY-PROFILE.md          # User profile: name, active areas, active projects (created by onboarding)
│   ├── MY-INTERESTS.md        # User interests (created by onboarding)
│   ├── MY-INTEGRATIONS.md     # Active/disabled integrations (created by onboarding)
│   ├── daily/
│   │   └── checkins/          # Weekly check-ins
│   ├── mentorship/            # Mentor charter and mentorship notes
│   └── timeline/              # Thinking evolution
├── inbox/                 # Landing zone for what cannot be classified yet
├── projects/              # One flat folder per project listed in map.md
│   └── [project-slug]/
│       ├── <ProjectName>.md       # hub note, named after the project
│       └── activity.md            # one line per active day, written by session_capture.py
├── cross/                 # What touches two or more projects
│   ├── entities/              # Organizations and clients, one note each (created with the first)
│   ├── consolidated/          # Frameworks and reports
│   ├── patterns/              # Identified patterns
│   └── stacks/                # Stack findings promoted by area-sync
├── areas/                 # Your notes: loose topics of a life domain, one folder per area id
│   ├── people/                # People CRM profiles (one note per person)
│   └── <area>/                # Created with the first topic, never in advance
├── templates/             # Document templates (incl. people profile)
├── entities.md            # Index of entities by name and alias, read before creating one
├── map.md                 # Projects: slug, working folders, relationship, vault path
├── AGENTS.md, CLAUDE.md   # The rules agents load
├── .claude/               # Skills, the people-updater agent, settings
└── .framework/            # Everything else brainia ships
    ├── areas/                 # Area packs, optional per area (+ area-owned skills and profiles)
    ├── global-hooks/          # The machine-global guard hook (guard-bulk-extraction.py) and a shim to install.py
    ├── hooks/                 # Framework hooks the instance registers (guard-vault-writes.py)
    ├── scripts/               # area.py, the migrations, session_capture.py, the validators
    ├── docs/                  # This file and the others
    └── install.py             # The install verb: guard hook into ~/.claude, and --instance to create an instance
```

Your notes (`me/`, `inbox/`, `projects/`, `cross/`, `areas/`, `map.md`, `entities.md`) are never touched by updates, nor are `templates/` and `.gitignore`: they are starters, copied once into a new instance and yours from then on. A starter a release adds (`entities.md`, the note-type templates) is created in an existing instance by the update only if it is absent, and never overwritten. Framework files (`.claude/`, `AGENTS.md`, `.framework/`) are updated via `.framework/brainia-update.sh` or `/update-brainia`.

### Note types for business work

Three core types, each with a template in `templates/` (`process-template.md`, `context-template.md`, `analysis-template.md`):

| Type | File name | Holds |
|---|---|---|
| process | `process-<slug>.md` | how something is done, as it is done today |
| context | `context-<slug>.md` | constraints and stable facts that change slowly |
| analysis | `analysis-YYYY-MM-DD-<slug>.md` | a diagnosis as of its date; a later one is a new file |

The project's hub note (`templates/project-hub-template.md`) links its processes, constraints, state, sources and to do, and holds little else. Pending work is `todo.md` in the project folder (or in `areas/<area>/` for an area), with plain `- [ ]` checkboxes: they work in any viewer, and Obsidian Tasks can read them because it is plain text.

### Entities

A person, organization or client that appears in more than one note has one canonical note, with `type` (`person`, `organization` or `client`) and `aliases` in its frontmatter. People live in `areas/people/`, organizations and clients in `cross/entities/`. `entities.md` is the index (name, type, aliases, note): read it by name **and** alias before creating a note, so one entity under two spellings stays one note and two people with one name stay two. Other notes link to the entity note and do not repeat it. A third party's sensitive data (health, money, identity) is never recorded; name them by alias.

### Light mode

For a person with a folder and an assistant, with or without a shell. `python brainia/install.py --instance <folder> --light`, from a clone of buistack (or `.framework/LIGHT.md`, done by hand), creates only `vault/` with `map.md`, `entities.md` and the four routing folders, `06-templates/`, and the folder's `AGENTS.md` with the light block (read order, write boundary, sources, entities); a `CLAUDE.md` shell only when Claude Code is detected or asked for. `/weekly-checkin` and `/knowledge-consolidation` create `vault/me/daily/checkins/` and `vault/me/timeline/` when run. It is the same vault as the full mode, one level down in `vault/`: no mentor charter, no surfaces, no framework copy, no hook. Without a hook the write boundary is an instruction, and the block says so. Updating is re-reading this repository: the person's files are never touched. Automatic people notes are off: the assistant proposes every new entity note and the person confirms. `people-updater` tells the two apart by `BRAINIA-VERSION`, in `.framework/` (or at the root of an instance that has not migrated): present, a full instance; absent, a light vault.

### Session capture and lazy distillation

The "why" of a decision, a pivot above all, is usually said aloud in an agent conversation and dies with the session unless someone asks for it to be written down. Brainia keeps it in two steps and spends model tokens only on the second.

**Capture: mechanical, no model call.** `.framework/scripts/session_capture.py` (standard library only, Python 3.8+, Windows and POSIX) reads Claude Code transcripts, `<config>/projects/*/*.jsonl`, where `<config>` is `CLAUDE_CONFIG_DIR` or `~/.claude`. A session counts only if the working directory recorded inside its records (never the lossy folder name Claude Code gives the transcript) falls inside a working folder of a project in `map.md`; the folders are read from the table and are relative to the container (the instance's parent, or `--container`). Everything else is skipped, a session opened in a folder above a registered one included, since which project it was about cannot be known (the plain run counts them). No row is ever added to `map.md` by the script, because a slug taken from a folder name could put a client's real name into the vault. For each counted session it writes:

- `<working folder>/.brainia/sessions/<YYYY-MM-DD>-claude-<short id>.md`: the user and assistant text turns, nothing else (no tool calls, tool results, thinking or attachments). Each turn is one transcript record with its own `### <role> <stamp>` heading, so "the turns after a moment" is exact. A stamp is ISO 8601 to the second in the machine's local time with its UTC offset (`2026-12-18T15:40:12-05:00`): the offset makes it an instant, so a DST change or a move to another time zone cannot put a later turn before an earlier stamp. **Compare stamps as instants, never as strings.** A record's text is cut at 12000 characters. The front matter has `days:`, the stamp of the last turn on each local day the session has turns on. The file name carries the session's start date, and a session resumed on a later day keeps its file.
- Redaction runs on every turn before the write. It is a fixed list of patterns, each bounded so that none can backtrack badly, and it is deliberately over-eager. It covers: keys and tokens with known prefixes (`sk-`, Stripe `sk_`/`rk_`/`pk_` live and test and `whsec_`, GitHub `gh?_` and `github_pat_`, GitLab `glpat-`, Slack `xox?-`, AWS `AKIA`/`ASIA`, Google `AIza`, `npm_`, `hf_`, SendGrid `SG.`); JWTs (an `eyJ` header, short segments too); Slack and Discord webhook URLs; private key blocks; the value of `Authorization`, `Cookie` and `Set-Cookie` headers; bearer tokens of 16 or more characters; credentials inside connection strings; an assignment `name = value` or `name: value` (value of 4 or more characters, or quoted) whose name contains `password`, `passwd`, `pwd`, `secret`, `token`, `credential`, `contraseña`, or ends in `key` (`OPENAI_KEY`, `AccountKey`, `Ocp-Apim-Subscription-Key`, `api_key`), or is `pass`; prose of the form "password | passwd | passphrase | contraseña | secret | token | api key | access key | private key | secret key" followed by `is`, `was`, `es` or `era` (and an optional colon) and the next word; and bare hex strings of 64 or more characters (a 40-hex git SHA is kept). `mysql -pSECRET` on a command line is too ambiguous and is not touched. The list is not a guarantee, so treat an archive as private. `.brainia/` holds its own `.gitignore` containing `*`, so git never sees it, in a repo the person does not own either; the project's own `.gitignore` and tracked files are never edited. That hides it from git only: a Docker build context, an `rsync` or a zip of the project folder still includes the archives, so add `.brainia/` to a `.dockerignore` or the equivalent when the folder is built, copied or shared.
- `projects/<slug>/activity.md`: a typed flat note with one line per active day, newest first: `- YYYY-MM-DD | N commits | last <stamp> | `path`, `path``. The count comes from `git log`, one call per repo, a commit seen in two places counted once. A working folder that is not a repo of its own counts the repos nested in it, three levels down at most, vendored and build folders and linked worktrees (`.git` is a file there) skipped; inside a parent repo only the commits touching the folder count. The count is left out when there is no repo, and is `?` while a run that ran out of time has not computed it yet; a later run fills it. It is recomputed on every run for the most recent 7 activity days, so a commit made after the day's last turn is still counted; out of time, a known count is kept. The paths are every archive with turns on that day, relative to the container, so a session resumed the next day is on both days, and `last` is the stamp of the day's last turn in them (the latest instant). It is rebuilt from the archives on every run that touches the project, and when it is missing or holds a `?`, so a re-run adds no duplicate. The `Vault path` cell is written `projects/<slug>/`, from the vault (a leading `vault/` is accepted), bare, in backticks or as a markdown link. A row of `map.md` with no vault folder (`no vault`, or any other location, which the plain run counts) still gets its archives, but nothing is written in the vault for it and no folder is created there. It says that something happened and where the words are, and nothing more. The hub is never touched.

Each file is rewritten whole through a temp file and an atomic replace, and only when its bytes would change, which makes a second run a no-op and two runs at once harmless. A state file, `.framework/tmp/session-capture.json` in the instance (`tmp/` is already ignored and never copied or updated), remembers each transcript's size, modification time and archive so a run parses only what changed, and is saved as the run goes, so a killed run keeps its progress. A transcript that raises an error is recorded as failed and skipped until it changes, so one bad file never blocks the ones after it. It is not trusted blindly: an archive or `activity.md` that was deleted is rebuilt, and a change in `map.md`, including a working folder that now exists and did not, reprocesses everything. Deleting the file is safe. Only transcripts modified in the last 30 days are looked at, which is Claude Code's default cleanup period; the archives outlive the transcripts.

It runs from two triggers, both the same command. A Claude Code `SessionStart` hook (`python <instance>/.framework/scripts/session_capture.py --hook`, registered by `install.py --instance <path> --session-capture`) prints nothing, because hook output becomes context and would cost tokens in every session; it never fails the session, always exits 0 and stops after about ten seconds, checking the budget while it reads and renders a transcript, before each `git log` and between transcripts, and leaves the rest to the next run. An OS scheduled task (commands in [SETUP.md](../SETUP.md)) runs it daily and catches what a session start missed. `SessionEnd` is not used: it is unreliable, and every run catches up whatever earlier ones missed.

Codex is not covered. On the one machine where its folder was inspected (`<codex home>/sessions/YYYY/MM/DD/`, `CODEX_HOME` or `~/.codex`) every session was a `.jsonl.zst` file and none a plain `.jsonl`; the standard library cannot decompress zstd before Python 3.14, so on the Python this framework promises (3.8) they cannot be read, and no plain file was there to check a reader against. Sessions of any other agent are not covered either.

**Distillation: lazy, only when asked.** The brain-first rule in `AGENTS.md` has one step. The hub keeps `Distilled through: <stamp>` in its State section (the project hub template has it): the stamp, with its UTC offset, of the newest session turn already read for decisions. Before answering about a project, compare each day's `last` in `activity.md` with it **as instants**, not as strings: lines with different offsets sort wrongly as text. If a `last` is later, read only the turns whose stamp is later than the hub's in the archives that line cites (each turn has its own stamp; a session resumed on a later day is cited on that day too), write what was decided with its why into the hub (a source line per fact, and the alias rule for any client), and set the stamp to the newest turn read, copied exactly, even when nothing was decided, so the same turns are never read twice and turns added after a distillation, on the same day or after, are never missed. A hub with no stamp yet is read for the three newest days only, and the agent asks before going further. Tokens are spent on a question, once. This is the deliberate difference from tools that distill every session eagerly with a model.

Reading the one or two archives a question cites is not bulk extraction. The `guard-bulk-extraction.py` hook stays on for raw LLM-account exports; it exempts only a `.md` file directly inside a `.brainia/sessions/` folder, and never a path that holds `llm memories` or ends `conversations.json`. A sweep over many archives still goes through a script and a scratchpad findings file, as that hook's message says.

The script is not an agent session, so the write boundary below does not apply to it: its only writes outside the vault and `.framework/tmp/` are `.brainia/` inside working folders that `map.md` lists, and it never creates a working folder that is missing.

### Write boundary

A session opened in a brainia instance writes only inside that instance, and never in its hidden root entries (`.framework/`, `.claude/`, `.git/`, `.obsidian/`...) or its root agent instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`). `templates/` is yours and writable. Sessions opened in a project write that project's repo as always, and its own folder `projects/<slug>/` in the vault, which they reach through the slug in the vault's `map.md`.

For Claude Code the boundary has teeth. `.framework/hooks/guard-vault-writes.py` is a `PreToolUse` hook that denies Edit, Write, MultiEdit and NotebookEdit when the target path resolves outside that boundary in the instance it is installed in (relative paths are resolved against the session cwd; `..` and symlinks are resolved first). It ships with the framework and the update brings it into the instance, but the instance registers it itself, in its own `.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          { "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.framework/hooks/guard-vault-writes.py\" 2>/dev/null || python \"$CLAUDE_PROJECT_DIR/.framework/hooks/guard-vault-writes.py\"" }
        ]
      }
    ]
  }
}
```

The command tries `python3` and falls back to `python`, so it works where only one of them exists. It loads only for sessions opened in that instance. The hook is tested in the framework repo (`python -m unittest discover -s hooks`, run from its `brainia/` folder), and so is the installer.

**A brain session cannot write outside that boundary at all**, and that includes the agent's own auto-memory and scratchpad folders: with the hook on, those writes are denied too. Keep notes in the vault, or run that work from a session opened elsewhere. A worker delegated under harnessing doctrine writes to the session scratchpad, so in a brain session with the hook on the work is done inline.

**Bash and other agents are instruction only.** A hook on Edit and Write cannot see a shell redirect (`echo > ../Code/x` passes), and Codex and other agents do not run Claude Code hooks. For them the boundary is this paragraph and nothing else, a known gap.

---

## People CRM

Brainia tracks the people you work with using progressive, evidence-based profiles stored in `areas/people/`.

**Profile structure:** Each person has a two-layer file:
1. **Compiled Truth** (top) — current best understanding, updated as evidence changes
2. **Timeline** (bottom) — append-only dated entries with source citations

**Tiered enrichment** — profiles auto-escalate:
- **Tier 3 (Stub):** 1 mention → name, role, one-line context
- **Tier 2 (Moderate):** 3+ mentions → executive snapshot, working style, strengths
- **Tier 1 (Full):** 8+ mentions or direct meeting → complete profile

**Citation format:** Every observation must include:
`[Source: [note](path/to/source-note.md) | YYYY-MM-DD | confidence: high|medium|low]`

Look the person up in `entities.md` by name or alias first. Create a profile with the template at `templates/people-profile-template.md` or run the `people-updater` agent for batch updates (in a light vault, one with no `BRAINIA-VERSION` at its root or in `.framework/`, it only proposes, under `vault/` with templates in `06-templates/`). Never record sensitive data about a third party.

---
