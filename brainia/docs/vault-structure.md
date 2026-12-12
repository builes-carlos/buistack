# Vault structure, fronts and people

Read this when a task needs the full layout of the vault, how a front differs from a
project, where a source or a person's profile goes, or what the write boundary allows.
`AGENTS.md` carries the short rules; this is the full text behind them.

## Fronts — the user's top-level unit

A **front** is a **life domain**, the highest level at which the user organizes their life. It is NOT a project and NOT a tool. When the user asks about their "fronts", answer at the life-domain level — never with a list of projects inside one.

> **Fronts are dynamic, not static.** Like the domains of a human mind, they shift as the user's interests change and they learn new things. Whatever fronts get created at onboarding are **suggestions only**, never a fixed taxonomy. Fronts are added, renamed, merged, and dropped over the life of the second brain. When a new front folder appears, treat it as the model working as intended — never block on it or demand "ratification" of the set.

- Each front is a physical sibling folder of `Brain/` (see Vault Structure). Which fronts exist varies per person **and changes over time for the same person**; always treat the set as open. Common starting ones: software (`Code/`), `Strategy/`, `Career/`, `People/`, `Finances/`, `Health/`, `Learning/`, `Personal/`.
- **A project is a unit apart from the fronts.** It owns everything of its own, business included (partners, equity, strategy, the user's own pay), and its memory lives in `vault/projects/<slug>/`. Fronts hold only the loose topics that belong to no project. The software front (`Code/`) covers building and shipping plus the discovery that feeds the build; the project's private knowledge is not in the folder, it is in its vault folder.
- **Brain is not a front.** It is the engine that thinks across every front.

**Consequence when sweeping the user's data** (LLM exports, notes, transcripts): route signal by life domain. What looks like "personal noise" (a medical appointment, a CV, a course, an investment) is usually the substance of the Health / Finances / Career fronts, not noise. If the signal belongs to a known project (one listed in `vault/map.md`), it goes to the project before the front.

## Vault Structure

This repo is the brain of an `AI-Coached-Life` container (your instance, `brainia-<yourname>/`; `Brain/` below names that role), the engine for a person's whole life. It is the only required folder besides the container root.

> **`Brain/` is a role, not a required name.** The install docs name it `brainia-<yourname>/`, but the folder name belongs to the user: `brainia-alex/`, `mi-cerebro/`, anything. **Never identify the brain by its name.** Identify it by its contents: the sibling that holds `vault/me/MY-PROFILE.md`. A name check silently turns the brain into an eleventh front and misresolves the container for anyone who did not use the default name.

Every life front is a **physical sibling folder** of `Brain/` (`Code/`, `Strategy/`, `Health/`, … — they vary per person). **`.md` knowledge lives ONLY in `Brain/vault/`.** Instructions for agents (`AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`) are not knowledge and live outside the vault, at the folder they instruct. The boundary between the vault and the sibling folders goes by type and by reader, not by "distilled versus raw":

- **Private `.md` knowledge goes in the vault:** notes, research, verdicts, negotiation, drafts, working notes. When it belongs to a project it goes in that project's own folder, `vault/projects/<slug>/`.
- **Sources and artifacts stay in the sibling folder:** PDFs, decks, datasets, exports, records, code. A vault note cites them (`[Source: ../../People/<x>/file.pdf | YYYY-MM-DD | confidence]`) instead of duplicating them. A source holding third parties' sensitive data (patient records, for instance) stays there too, and no note or instruction file quotes that data.
- **What a project commits in its own repo for its collaborators stays in that repo:** `CONTEXT.md`, `docs/`, `adr/`. Brainia reads those live, where they are, and never copies the technical state of a project into the vault.
- **What the agent must have loaded in every session of a project stays in that project's `CLAUDE.local.md`** (gitignored when the folder is a repo): credentials, account names and standing directives. A directive may rest on something sensitive about someone: write the directive without the reason (do not assign work to this person for now), and the reason is not written down anywhere new, vault included. `CLAUDE.local.md` is a Claude Code file; for agents with no local instruction file that loads on its own, this tier is a known gap. The project's knowledge itself is in the vault.
- **Sessions find the vault through the container.** One line in the `AGENTS.md` at the container root names this instance's vault and says that each project's knowledge is in `vault/projects/<slug>/`, with the slug in `vault/map.md`. Next to it goes a `CLAUDE.md` shell that imports it with `@AGENTS.md` (the `@` is what loads it), because Claude Code reads `CLAUDE.md`, not `AGENTS.md`, and loads it from every parent folder: every Claude Code session in every project then reads the line, and no project needs a pointer of its own. Onboarding does not write these files and a session opened in this instance cannot (see Write boundary): the user adds them once, by hand or from a session opened at the container root. A project outside the container is not under that line; it carries it itself, in `CLAUDE.local.md` if the folder is a repo (the vault's path is personal, and committed files are read by collaborators), in `AGENTS.md` if it is not. An agent that stops reading at its repo root and does not load `CLAUDE.local.md` has no place that is both loaded and uncommitted, the same known gap as above. A project with no row in `map.md` gets one from a session opened in this instance, since that is where the vault is written from (see Write boundary).
- **A person's profile lives in `vault/fronts/people/`.** A project's notes record that person's role in the project and link to the profile instead of repeating it.

This is the vault's side of a rule the whole stack shares. If harnessing is installed, its layer contract states it in full (`structure/README.md`, "Where a project's private knowledge lives"), including what a project does when no vault exists.

Brain is the engine that thinks across every front — it is not itself a front.

> **HARD RULE — never move working folders or raw sources into the vault.** The vault takes `.md` knowledge, including the primary material of a project (verdicts, research, negotiation, working notes), but never a working folder, a source file or a raw artifact. When a working artifact is misplaced, the fix is to move it to the correct front sibling **outside** Brain — never into the vault. Before choosing a destination for any file, decide: working artifact/source → a front sibling outside Brain; private `.md` knowledge → the vault; what collaborators read in a repo → that repo.

**One routing rule decides where a new note lands**, and every skill that picks a destination uses it:

1. It belongs to a project listed in `vault/map.md` → `vault/projects/<slug>/`
2. It belongs to a life domain → `vault/fronts/<front>/`, with the same id as the front's pack
3. It touches several projects → `vault/cross/`
4. You cannot tell → `vault/inbox/`

A project's folder is flat: the type and the date go in the file name (`braindump-`, `competitive-`, `url-`, `meeting-`, `research-`, `prd-`, and the three business types below), not in subfolders. `vault/map.md` has one row per project: slug, working folders, relationship, vault path. It carries no state: a project's technical state is read from the `CONTEXT.md` of its repo when needed, and the state of its business lives in its hub note.

Inside the instance:

```
AI-Coached-Life/brainia-<yourname>/
├── .claude/agents/        # Worker agent definitions (7)
├── fronts/                # Front packs, optional per front (+ front-owned skills and profiles)
├── global-hooks/          # The machine-global guard hook (guard-bulk-extraction.py) and a shim to install.py
├── hooks/                 # Framework hooks the instance registers (guard-vault-writes.py)
├── install.py             # The install verb: guard hook into ~/.claude, and --instance to create an instance
├── vault/
│   ├── me/                # What is the user's and nobody else's
│   │   ├── MY-PROFILE.md      # User profile with role pack (created by onboarding)
│   │   ├── MY-INTERESTS.md    # User interests (created by onboarding)
│   │   ├── MY-INTEGRATIONS.md # Active/disabled integrations (created by onboarding)
│   │   ├── COMPETITIVE-WATCHLIST.md
│   │   ├── daily/
│   │   │   ├── briefs/        # Daily intelligence briefs
│   │   │   └── checkins/      # Weekly check-ins
│   │   ├── mentorship/        # Mentor charter and mentorship notes
│   │   └── timeline/          # Thinking evolution
│   ├── inbox/             # Landing zone for what cannot be classified yet
│   ├── projects/          # One flat folder per project listed in map.md
│   │   └── [project-slug]/
│   │       └── <ProjectName>.md   # hub note, named after the project
│   ├── cross/             # What touches two or more projects
│   │   ├── entities/          # Organizations and clients, one note each (created with the first)
│   │   ├── consolidated/      # Frameworks and reports
│   │   ├── patterns/          # Identified patterns
│   │   └── stacks/            # Stack findings promoted by front-sync
│   ├── fronts/            # Loose topics of a life domain, one folder per front id
│   │   ├── people/            # People CRM profiles (one note per person)
│   │   └── <front>/           # Created with the first topic, never in advance
│   ├── entities.md        # Index of entities by name and alias, read before creating one
│   └── map.md             # Projects: slug, working folders, relationship, vault path
└── 06-templates/          # Document templates (incl. people profile)
```

Content directories (`vault/me/`, `vault/inbox/`, `vault/projects/`, `vault/cross/`, `vault/fronts/`, `vault/map.md` and `vault/entities.md`) are never touched by updates, nor are `06-templates/` and `.gitignore`: they are starters, copied once into a new instance and yours from then on. A starter a release adds (`vault/entities.md`, the note-type templates) is created in an existing instance by the update only if it is absent, and never overwritten. Framework files (skills, agents, `fronts/`, `hooks/`, `AGENTS.md`, per-agent surfaces such as `.kiro/powers/` and `.gemini/commands/`) are updated via `brainia-update.sh` or `/update-brainia`.

### Note types for business work

Three core types, each with a template in `06-templates/` (`process-template.md`, `context-template.md`, `analysis-template.md`):

| Type | File name | Holds |
|---|---|---|
| process | `process-<slug>.md` | how something is done, as it is done today |
| context | `context-<slug>.md` | constraints and stable facts that change slowly |
| analysis | `analysis-YYYY-MM-DD-<slug>.md` | a diagnosis as of its date; a later one is a new file |

The project's hub note (`06-templates/project-hub-template.md`) links its processes, constraints, state, sources and to do, and holds little else. Pending work is `todo.md` in the project folder (or in `vault/fronts/<front>/` for a front), with plain `- [ ]` checkboxes: they work in any viewer, and Obsidian Tasks can read them because it is plain text.

### Entities

A person, organization or client that appears in more than one note has one canonical note, with `type` (`person`, `organization` or `client`) and `aliases` in its frontmatter. People live in `vault/fronts/people/`, organizations and clients in `vault/cross/entities/`. `vault/entities.md` is the index (name, type, aliases, note): read it by name **and** alias before creating a note, so one entity under two spellings stays one note and two people with one name stay two. Other notes link to the entity note and do not repeat it. A third party's sensitive data (health, money, identity) is never recorded; name them by alias.

### Light mode

For a person with a folder and an assistant, with or without a shell. `python install.py --instance <folder> --light` (or `LIGHT.md`, done by hand) creates only `vault/` with `map.md`, `entities.md` and the four routing folders, `06-templates/`, and the folder's `AGENTS.md` with the light block (read order, write boundary, sources, entities); a `CLAUDE.md` shell only when Claude Code is detected or asked for. It is the same vault as the full mode: no mentor charter, no surfaces, no framework copy, no hook. Without a hook the write boundary is an instruction, and the block says so. Updating is re-reading this repository: the person's files are never touched. Automatic people notes are off: the assistant proposes every new entity note and the person confirms. `brief-people-updater` tells the two apart by `BRAINIA-VERSION` in the folder that holds `vault/` (present: full instance; absent: light vault).

### Write boundary

A session opened in a brainia instance writes only inside that instance's `vault/`. Sessions opened in a project write that project's repo as always, and its own folder `vault/projects/<slug>/`, which they reach through the slug in `vault/map.md`.

For Claude Code the boundary has teeth. `hooks/guard-vault-writes.py` is a `PreToolUse` hook that denies Edit, Write, MultiEdit and NotebookEdit when the target path resolves outside the `vault/` of the repo it is installed in (relative paths are resolved against the session cwd; `..` and symlinks are resolved first). It ships with the framework and `brainia-update.sh` brings it into the instance, but the instance registers it itself, in its own `.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          { "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/hooks/guard-vault-writes.py\" 2>/dev/null || python \"$CLAUDE_PROJECT_DIR/hooks/guard-vault-writes.py\"" }
        ]
      }
    ]
  }
}
```

The command tries `python3` and falls back to `python`, so it works where only one of them exists. It loads only for sessions opened in that instance. The hook is tested in the framework repo (`python -m unittest discover -s hooks`, run from the `brainia/` folder), and so is the installer.

**A brain session cannot write outside `vault/` at all**, and that includes the agent's own auto-memory and scratchpad folders: with the hook on, those writes are denied too. Keep notes in the vault, or run that work from a session opened elsewhere. That includes team mode: its workers write their results to the session scratchpad, so in a brain session with the hook on a skill runs solo.

**Bash and other agents are instruction only.** A hook on Edit and Write cannot see a shell redirect (`echo > ../Code/x` passes), and Codex and other agents do not run Claude Code hooks. For them the boundary is this paragraph and nothing else, a known gap.

---

## People CRM

Brainia tracks the people you work with using progressive, evidence-based profiles stored in `vault/fronts/people/`.

**Profile structure:** Each person has a two-layer file:
1. **Compiled Truth** (top) — current best understanding, updated as evidence changes
2. **Timeline** (bottom) — append-only dated entries with source citations

**Tiered enrichment** — profiles auto-escalate:
- **Tier 3 (Stub):** 1 mention → name, role, one-line context
- **Tier 2 (Moderate):** 3+ mentions → executive snapshot, working style, strengths
- **Tier 1 (Full):** 8+ mentions or direct meeting → complete profile

**Citation format:** Every observation must include:
`[Source: [note](path/to/source-note.md) | YYYY-MM-DD | confidence: high|medium|low]`

Look the person up in `vault/entities.md` by name or alias first. Create a profile with the template at `06-templates/people-profile-template.md` or run the `brief-people-updater` agent for batch updates (in a light vault, one with no `BRAINIA-VERSION` beside `vault/`, it only proposes). Never record sensitive data about a third party.

---
