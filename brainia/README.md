# Brainia

Brainia is one person's second brain. It does three things: it captures what you think and learn, consolidates it into something you can reuse, and recalls it when you or your agent need it. The knowledge is a folder of plain markdown (the vault); the skills are instructions an agent follows to keep that folder in order.

## How it is organized

- An **area** is a life domain: code, strategy, health, finances, learning. Each is a sibling folder next to the brain. Areas are read from your filesystem, change over time, and are never a fixed list. Brainia never asks what you do for a living and gives everyone the same core.
- A **project** is a unit apart from the areas: a business, a product, a plan. It owns everything of its own, and its memory is `projects/<slug>/`, listed in `map.md`.
- The brain is the folder that holds `me/MY-PROFILE.md`. It is the engine across every area, not an area itself.

Knowledge is `.md` and lives only in the vault, which in an instance is its root (`me/`, `areas/`, `projects/`, `cross/`, `inbox/`, `map.md`, `entities.md`). Sources (PDFs, spreadsheets, exports, code) stay in their own folder and notes cite them by path. One routing rule picks where a note lands: a project in `map.md`, else a life domain under `areas/`, else `cross/` when it spans projects, else `inbox/`. Every durable fact carries an inline source. Full layout: [docs/vault-structure.md](docs/vault-structure.md).

## Commands

| Command | Use it to |
|---|---|
| `/onboarding` | Set up your profile and areas, review your projects, interview you about one and sort notes you already have. Run it first. |
| `/braindump` | Capture raw thoughts and have them routed. |
| `/weekly-checkin` | Review the week across domains. |
| `/knowledge-consolidation` | Turn scattered notes into frameworks and patterns. |
| `/url-dump` | Save a link with its extracted content. |
| `/scout` | Judge whether a URL or tool is worth saving; it saves nothing. |
| `/meeting-transcript` | Turn a transcript into decisions and action items. |
| `/area-sync` | Report which projects hold the artifacts an area reads back, and promote durable findings from them. |
| `/update-brainia` | Bring framework files up to date, never touching your content. |

Where each command writes and where its procedure lives: [docs/commands.md](docs/commands.md). Writing software is devaing's job; an area can hand off to it.

## Full and light mode

**Full** puts the framework, in `.framework/` and `.claude/`, into an instance you own, with the skills, the area packs, the mentor charter and a write-boundary hook for Claude Code. **Light** is for a person with a folder and an assistant, with or without a shell: it creates only the vault skeleton, the templates and an `AGENTS.md` block in your folder, and copies no framework. The vault is the same in both: a light folder keeps it in `vault/`, an instance at its root. Setup for each: [SETUP.md](SETUP.md); the by-hand light route: [LIGHT.md](LIGHT.md).

Going from light to full adds machinery and moves no notes. Install the full instance, copy what is inside your light `vault/` to the instance root (and your `06-templates/` into `templates/`), keep your folder's `AGENTS.md` for the container if you want it, and run `/onboarding`, which writes the profile and detects areas without touching existing notes.

## Nothing said in a project is lost

An optional, mechanical capture archives each Claude Code session that ran in a project listed in `map.md`, with no model call, and keeps one line per active day in the project's `activity.md`. The assistant reads the archives only when you ask about the project, then writes the decision and its why into the hub. Setup: [SETUP.md](SETUP.md#session-capture-optional).

## Any editor

The vault is plain markdown: any editor or viewer works.

## Privacy

Third parties' sensitive data (health, money or identity records of clients or patients) is never stored in a note or an instruction file. A client's or patient's real name never enters the vault: use an alias, and keep the key from alias to person outside it. A source that holds such data stays in its folder. Your own data is yours to decide; none of it belongs in this public repository.

## Keeping brainia Updated

From the instance, run `/update-brainia`, or `bash .framework/brainia-update.sh --check` to see what changed, `--dry-run` to list the files, and `--force` to apply. Your notes, `templates/` and `.gitignore` are never overwritten. An instance made before 5.4.1 needs the steps in [SETUP.md](SETUP.md#updating-from-a-version-before-541) first. Details are in [SETUP.md](SETUP.md).

## With harnessing and devaing

harnessing and brainia are the base of buistack and neither requires the other. Setting harnessing up creates a brainia instance by default (`/harnessing-init`, unless you say no), and brainia also installs alone, as above. With harnessing, its doctrine governs how work is dispatched and a wide sweep can be delegated to its agents; otherwise the skills do the work inline. devaing, a trade that requires harnessing and not brainia, takes software building: the Code area hands it over, brainia reads each project's `CONTEXT.md` and `CHECKPOINTS.md` live, and devaing reads what your notes already say before it asks you. See the [buistack README](https://github.com/builes-carlos/buistack#readme).

## Agents

Claude Code loads the skills natively. Any other agent reads `AGENTS.md` and [docs/commands.md](docs/commands.md): see [docs/AGENT-SUPPORT.md](docs/AGENT-SUPPORT.md).

## Credits and license

Brainia began as a fork of [COG](https://github.com/huytieu/COG-second-brain) by Huy Tieu, released under the MIT license; the original copyright notice is kept in [LICENSE](LICENSE), and the framework has since been rewritten around areas, projects and light mode. gstack and gbrain are acknowledged only as inspiration; no code or text is taken from them. MIT, see [LICENSE](LICENSE). History is in [CHANGELOG.md](CHANGELOG.md).
