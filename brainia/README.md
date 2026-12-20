# Brainia

Brainia is one person's second brain. It does three things: it captures what you think and learn, consolidates it into something you can reuse, and recalls it when you or your agent need it. The knowledge is a folder of plain markdown (the vault); the skills are instructions an agent follows to keep that folder in order.

## How it is organized

- A **front** is a life domain: code, strategy, health, finances, learning. Each is a sibling folder next to the brain. Fronts are read from your filesystem, change over time, and are never a fixed list. Brainia never asks what you do for a living and gives everyone the same core.
- A **project** is a unit apart from the fronts: a business, a product, a plan. It owns everything of its own, and its memory is `vault/projects/<slug>/`, listed in `vault/map.md`.
- The brain is the folder that holds `vault/me/MY-PROFILE.md`. It is the engine across every front, not a front itself.

Knowledge is `.md` and lives only in `vault/`. Sources (PDFs, spreadsheets, exports, code) stay in their own folder and notes cite them by path. One routing rule picks where a note lands: a project in `map.md`, else a life domain under `vault/fronts/`, else `vault/cross/` when it spans projects, else `vault/inbox/`. Every durable fact carries an inline source. Full layout: [docs/vault-structure.md](docs/vault-structure.md).

## Commands

| Command | Use it to |
|---|---|
| `/onboarding` | Set up your profile, detect your fronts and interview a first project. Run it first. |
| `/braindump` | Capture raw thoughts and have them routed. |
| `/weekly-checkin` | Review the week across domains. |
| `/knowledge-consolidation` | Turn scattered notes into frameworks and patterns. |
| `/url-dump` | Save a link with its extracted content. |
| `/scout` | Judge whether a URL or tool is worth saving; it saves nothing. |
| `/meeting-transcript` | Turn a transcript into decisions and action items. |
| `/front-sync` | Report which projects hold the artifacts a front reads back, and promote durable findings from them. |
| `/update-brainia` | Bring framework files up to date, never touching your content. |

Where each command writes and where its procedure lives: [docs/commands.md](docs/commands.md). Writing software is devaing's job; a front can hand off to it.

## Full and light mode

**Full** copies the framework into an instance you own, with the skills, the front packs, the mentor charter and a write-boundary hook for Claude Code. **Light** is for a person with a folder and an assistant, with or without a shell: it creates only the vault skeleton, the templates and an `AGENTS.md` block in your folder, and copies no framework. The vault is the same in both. Setup for each: [SETUP.md](SETUP.md); the by-hand light route: [LIGHT.md](LIGHT.md).

Going from light to full adds machinery and moves no notes. Install the full instance, copy your light `vault/` over its `vault/` (and your `06-templates/`), keep your folder's `AGENTS.md` for the container if you want it, and run `/onboarding`, which writes the profile and detects fronts without touching existing notes.

## Nothing said in a project is lost

An optional, mechanical capture archives each Claude Code session that ran in a project listed in `map.md`, with no model call, and keeps one line per active day in the project's `activity.md`. The assistant reads the archives only when you ask about the project, then writes the decision and its why into the hub. Setup: [SETUP.md](SETUP.md#session-capture-optional).

## Obsidian is optional

The vault is markdown, so any editor or none will do. Obsidian is a good viewer for the links and the `- [ ]` tasks, and nothing in brainia depends on it.

## Privacy

Third parties' sensitive data (health, money or identity records of clients or patients) is never stored in a note or an instruction file. A client's or patient's real name never enters the vault: use an alias, and keep the key from alias to person outside it. A source that holds such data stays in its folder. Your own data is yours to decide; none of it belongs in this public repository.

## Keeping brainia Updated

From the instance, run `/update-brainia`, or `bash brainia-update.sh --check` to see what changed, `--dry-run` to list the files, and `--force` to apply. Your `vault/`, `06-templates/` and `.gitignore` are never overwritten. An instance made before 5.4.1 needs the steps in [SETUP.md](SETUP.md#updating-from-a-version-before-541) first. Details are in [SETUP.md](SETUP.md).

## With harnessing and devaing

Brainia works alone. If harnessing is installed, its doctrine governs how work is dispatched, and a wide sweep can be delegated to its agents; otherwise the skills do the work inline. If devaing is installed, the Code front hands software building to it and brainia reads each project's `CONTEXT.md` and `CHECKPOINTS.md` live. Each module suggests the others and none requires them. See the [buistack README](../README.md).

## Agents

Claude Code loads the skills natively. Any other agent reads [AGENTS.md](AGENTS.md) and [docs/commands.md](docs/commands.md): see [docs/AGENT-SUPPORT.md](docs/AGENT-SUPPORT.md).

## Credits and license

Brainia began as a fork of [COG](https://github.com/huytieu/COG-second-brain) by Huy Tieu, released under the MIT license; the original copyright notice is kept in [LICENSE](LICENSE), and the framework has since been rewritten around fronts, projects and light mode. gstack and gbrain are acknowledged only as inspiration; no code or text is taken from them. MIT, see [LICENSE](LICENSE). History is in [CHANGELOG.md](CHANGELOG.md).
