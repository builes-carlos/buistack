# Brainia — A Second Brain for Your Whole Life, Not Your Job Title

**AI agents + plain markdown + Git**: a self-evolving second brain. No database, no vendor lock-in: just `.md` files that think. Any markdown viewer reads the vault, [Obsidian](https://obsidian.md/) among them, and none is required.

Two rules make it different from other agentic second brains:

1. **It never asks what you do for a living.** No job-title taxonomy, no role questionnaire, and no smaller product for people whose work is not software. A nurse, a teacher and a staff engineer get the same full core.
2. **The core carries no domain tooling.** Capture, synthesis and knowledge are core. Anything domain-specific belongs to a **front**, meaning one area of your life, and a front that needs real machinery points at an external tool rather than bundling one. The software front is the worked example: it hands off to [devaing](#fronts--where-domain-work-lives) and Brainia itself contains no development tooling at all.

[Quick Start](#quick-start) | [Skills](#skills) | [Features](#features-at-a-glance) | [FAQ](#faq) | [SETUP.md](SETUP.md)

> Runs on [Claude Code](https://claude.ai/download); any other agent that reads markdown can follow `AGENTS.md`
>
> Inspired by [Garry Tan's gstack](https://github.com/garrytan/gstack) and [gbrain](https://github.com/garrytan/gbrain)

```mermaid
graph LR
    A[You] -- natural language --> B[AI Agent]
    B -- runs --> C[12 Core Skills]
    C -- delegates to --> W[7 Worker Agents]
    C -- reads & writes --> D[.md Files]
    W -- reads & writes --> D
    B -- activates --> P[Front Packs]
    P -- hand off to --> X[External methodologies]
    P -- reads live from --> X
    D --> E[Git]
    D --> F[iCloud]
```

## Where this fits — your AI-coached life

This second brain is your instance, `brainia-<yourname>/`, inside a larger container: your whole life, coached by AI. These docs call it the brain (`Brain/` in prose): the engine that thinks across everything. Every life front is a **physical sibling folder** of it: they vary per person.

```
AI-Coached-Life/        # your whole life, AI-coached   (required)
├── brainia-<yourname>/ # the second brain: your instance   (required)
├── Code/               # software front — building and shipping
├── Strategy/           # strategy front — ventures, intel, GTM
├── Health/             # health front
└── ...                 # whatever fronts your life has
```

`Brain/` is the only required folder besides the container root. Sources, documentation, and artifacts live in each sibling folder; `.md` knowledge lives only in `Brain/vault/` and points back to them; instructions for agents stay with the project they instruct. A project is a unit apart from the fronts: it owns everything of its own, business included, and its memory lives in `vault/projects/<slug>/`. Fronts hold only the loose topics that belong to no project.

**Name it whatever you want.** `Brain/` above is just the clearest name for the role. Yours can be `my-brain/`, `segundo-cerebro/`, your own name, anything. Brainia finds the brain by its contents, never by its folder name, so nothing breaks if you rename it later.

**Your fronts are yours, and they move.** Which fronts exist varies per person and changes over the life of the brain: fronts get added, renamed, merged and dropped. The filesystem is the source of truth, not any registry inside `Brain/`. A new sibling folder is the model working as intended, never something to ratify. `fronts/` holds optional declarations for the fronts that need one, and Brain itself is never a front, it is the engine that thinks across all of them.

## Quick Start

**1. Clone the stack, then use the `brainia/` folder as your instance:**
```bash
git clone https://github.com/builes-carlos/buistack.git
mkdir AI-Coached-Life
python buistack/brainia/install.py --instance AI-Coached-Life/brainia-<yourname>
cd AI-Coached-Life/brainia-<yourname>
git init
```

`git init` is part of the setup, not an extra: `brainia-update.sh` only runs inside a git
repository, and the history of your own vault lives there too. `install.py` never runs git.
The updater pulls from buistack's `brainia/` folder by default; to update from a fork or
another repository, see `.brainia-update.local` in [SETUP.md](SETUP.md).

`install.py` does two things and names every write. It creates your instance (a copy of
the framework folder) and, on Claude Code, installs the machine-global guard hook into
`~/.claude`. Re-run it any time: a second run reports "no change" per item, `--check`
writes nothing and exits non-zero while something is incomplete, and it never overwrites an
instance that already exists. Without `--instance` it installs the hook alone. Run it from the clone. If the `vault/` of the folder holding `install.py` contains any file the framework does not ship, the instance item is `obstructed` and copies nothing. The copy itself leaves out local state: `.git`, `.env*`, `.claude/settings.local.json`, `CLAUDE.local.md`, `.brainia-update.local`, `fronts/.activated.json`, `__pycache__`, `.trash/`, `tmp/`, `*.tmp`, `.DS_Store`, `Thumbs.db` and Obsidian's gitignored workspace, cache and plugin files. Nothing wider than that is promised.

The copy is on purpose. `buistack/brainia` is the framework and it gets updated from
upstream; your instance is where your own content lives, and it is named
`brainia-<yourname>` so a glance tells the two apart. Two scripts, two verbs:
`install.py` puts brainia on this machine, and `brainia-update.sh` (or `/update-brainia`,
run from inside the instance) syncs an existing instance's framework files from upstream.

**2. Run onboarding in your agent:**

| Agent | Command | How it finds skills |
|---|---|---|
| Claude Code | `claude` in the instance folder → "Run onboarding" | `.claude/skills/` |
| Other agents (Codex, etc.) | Point at `AGENTS.md` → "Run onboarding" | `AGENTS.md` |

Done, Brainia is personalized and ready in ~2 minutes. See [SETUP.md](SETUP.md) for optional config (Git sync, iCloud, an Obsidian viewer, etc.).

## Light mode: a vault without the machinery

If you only want the vault (a folder, an assistant, no git, no scripts), use light mode: `python buistack/brainia/install.py --instance <your folder> --light`, or, with no shell, hand your assistant [LIGHT.md](LIGHT.md) and the buistack link. It creates `vault/`, `06-templates/` and the folder's `AGENTS.md`, with no mentor and no framework copy. It writes only what is absent and overwrites nothing; your `AGENTS.md` is yours, so a changed brainia block is only reported unless you pass `--update-block`. Updating is re-reading this repository.

Moving to the full mode is not automatic. The vault has the same layout, so the notes need no change, but the full instance is a separate folder: create one with `install.py --instance <container>/brainia-<yourname>`, copy your `vault/` and `06-templates/` files into it (keep yours where a file exists in both, such as `map.md`), and point the container's `AGENTS.md` at the new `vault/` path.

## Agent Support

Brainia ships a **full Claude Code surface**, with `AGENTS.md` as the common surface for Codex and other markdown-reading agents. It keeps no partial adaptations for other tools.

| Surface | Current support | Notes |
|---|---|---|
| Claude Code | 12 core skills + 7 worker agents + front packs | Full first-class surface |
| `AGENTS.md` + `docs/commands.md` | 12 documented core commands | Common surface for Codex and other agents |

Before publishing or updating framework files, run `bash scripts/validate-agent-surface.sh` to catch drift between manifests, docs, and shipped files. See [docs/AGENT-SUPPORT.md](docs/AGENT-SUPPORT.md) for the support table and contributor rules.

## Skills

### Core Skills — everyone, every front

These twelve ship in the core and behave the same whatever your fronts are. Nothing here presumes a job, an industry, or a toolchain.

| Skill | What it does | Try saying... |
|---|---|---|
| **onboarding** | Detect your fronts and set up your vault (run first!) | "Run onboarding" |
| **braindump** | Capture raw thoughts with intelligent classification | "I need to braindump" |
| **daily-brief** | Verified news intelligence (7-day freshness) | "Give me my daily brief" |
| **url-dump** | Save URLs with auto-extracted insights | "Save this URL" |
| **scout** | Triage a URL or tool before deciding to save it | "Is this worth saving?" |
| **weekly-checkin** | Cross-front pattern analysis | "Weekly review" |
| **comprehensive-analysis** | Deep 7-day analysis for reviews and planning (~8-12 min) | "Weekly analysis" |
| **meeting-transcript** | Turn a recording into decisions, action items, and dynamics | "Process this meeting" |
| **knowledge-consolidation** | Build frameworks from scattered notes | "Consolidate my knowledge" |
| **auto-research** | Decompose a question into parallel research threads | "Research the future of X" |
| **front-sync** | Read-only report of which projects have their `CONTEXT.md`, plus durable findings promoted to `vault/cross/` | "Sync my fronts" |
| **update-brainia** | Update framework files without touching your content | "Update brainia" |

### Fronts — where domain work lives

A **front** is one area of your life, and it is a physical sibling folder of `Brain/`. Fronts are detected from the filesystem, never from a questionnaire. A front pack (`fronts/<id>.md`) is **optional**: it exists only when a front needs to declare something, and a front with no pack at all is completely normal.

A pack can do two things the core deliberately will not do for you:

- **Own skills.** Staged under `fronts/<id>/skills/` and copied into `.claude/skills/` only when you activate that front. A front you do not have never installs anything.
- **Delegate to an external methodology.** The pack names the tool, how to detect it, and which of its artifacts Brainia reads live, without copying them into the vault.

Two packs ship with real content:

| Front | What it does |
|---|---|
| **`fronts/code.md`** | Delegates to **[devaing](https://github.com/builes-carlos/buistack/tree/main/devaing)**, an external framework for building products with AI. Brainia does not plan, build, review, or ship code. It hands off to `/devaing-director` and stops. It reads each project's `CONTEXT.md` and `CHECKPOINTS.md` live, where they are, and never copies them into the vault, which is how execution feeds the brain without the brain owning execution. |
| **`fronts/work.md`** | Owns the PM and delivery skills that used to sit in the core: `create-user-story`, `generate-prd`, `generate-release-notes`, `export-open-issues`, `update-knowledge-base`, `publish-to-confluence`, `team-brief`. They install only if you activate the Work front. |

Every other front (`health`, `finances`, `people`, `learning`, `career`, `strategy`, `biz`, `personal`) ships as a thin declaration with no tooling, which is the intended default rather than an omission. Write your own from `fronts/_template.md`.

### Worker Agents (Specialist Sessions)

Seven agents specialized by the kind of work they do (I/O and bounded intermediate analysis). They are a division of labour over vault work, not a second set of the generic roles: **how agents get dispatched at all, how long one lives, and which tier of model each runs on is [harnessing](https://github.com/builes-carlos/buistack/tree/main/harnessing)'s to declare**, and this table does not restate it.

All seven run on the working model and the lead on the top of the range (harnessing's tier terms). They are task workers, outside harnessing's five crew roles; harnessing's dispatch rules apply to them as to any sub-agent (the final judgment stays with the lead, state-changing work runs only when pre-approved).

| Agent | What it does |
|---|---|
| **worker-data-collector** | Structured extraction from GitHub, Slack, Jira, Linear |
| **worker-researcher** | Web research with source citations |
| **worker-analyst** | Bounded read-only analysis over named sources, as input for the lead's synthesis |
| **worker-file-ops** | Vault file operations, metadata, profiles |
| **worker-executor** | Pre-approved mutations (Jira, Linear, APIs) |
| **worker-publisher** | Publishing to Slack, Confluence, Notion |
| **brief-people-updater** | Batch-update people profiles from meetings/briefs |

> Workers write results to a file in the session scratchpad and return only a status + path. The lead reads the file for synthesis. This eliminates slow token generation in agent output.

### People CRM (Knowledge-Based Team Profiles)

Track the people you work with using progressive, evidence-based profiles in `vault/fronts/people/`. Profiles auto-escalate via tiered enrichment:

- **Tier 3 (Stub)** — 1 mention: name, role, one-line context
- **Tier 2 (Moderate)** — 3+ mentions: executive snapshot, working style, strengths
- **Tier 1 (Full)** — 8+ mentions or direct meeting: complete profile with all sections

Every observation includes a source citation with confidence level. Look a person up in `vault/entities.md` by name or alias before creating a profile. In a light vault (no `BRAINIA-VERSION` beside `vault/`) the agent only proposes a profile and you confirm. A client's or patient's real name never enters the vault: an alias does. See `vault/fronts/people/README.md` for details.

### Front-Local Profiles (Optional Recommendation Ordering)

A front may carry sub-profiles under `fronts/<id>/profiles/` that order recommendations *inside* that front. The software front ships `engineer` and `engineering-lead`; the Work front ships `product-manager`, `designer`, `marketer` and `founder`. Add your own from `fronts/_profile-template.md`.

These are reachable only when their front is active, they are never a gate, and they are never a prerequisite. If you never activate those fronts, Brainia never mentions a job title.

> **Front-owned skills and integrations degrade gracefully.** The Work front's skills work best with GitHub CLI (`gh`) plus Linear, Slack and PostHog MCP integrations, but start with one and add the rest over time. See [SETUP.md](SETUP.md) for configuration.

## The Evolution Cycle

```mermaid
graph TD
    A[Daily: Braindump thoughts] --> B[Daily: News intelligence]
    A --> T[Daily: Team intelligence brief]
    M[Meetings: Process transcripts] --> T
    T -- syncs back to --> L[Linear / GitHub]
    B --> C[Weekly: Pattern analysis]
    T --> CA[Weekly: Comprehensive analysis]
    C --> D[Monthly: Knowledge consolidation]
    CA --> D
    D -- Brainia learns your patterns --> A
    R[Strategic: Auto-research] --> P[PM: Generate PRD]
    P --> S[PM: Create user stories]
    S -- after development --> RN[PM: Release notes]
    RN --> KB[PM: Update knowledge base]
```

- **Daily capture** — braindump raw thoughts; Brainia classifies by domain and extracts action items
- **Daily intelligence** — personalized news briefings with verified, sourced news
- **Daily team brief** — cross-reference GitHub, Linear, Slack, PostHog, meetings into one brief with two-way sync
- **Meeting processing** — extract decisions, action items, and team dynamics from transcripts
- **Weekly reflection** — pattern analysis across all domains surfaces insights you'd miss
- **Weekly deep dive** — comprehensive analysis for board prep, retros, and strategic planning
- **Monthly synthesis** — scattered notes become consolidated frameworks and a knowledge base
- **Strategic research** — deep multi-agent investigation of strategic questions with real sources
- **PM workflow** — full product lifecycle from PRD to release notes to knowledge base updates

## Features at a Glance

| | | |
|---|---|---|
| **Self-Evolving** — Learns your patterns, auto-organizes content, builds frameworks | **Self-Healing** — Rename files or restructure; cross-references update automatically | **Verification-First** — Sources required, 7-day freshness, confidence levels on all analysis |
| **Privacy-First**: Local `.md` files, strict domain separation, no external servers | **Multi-Device**: iCloud sync to iPhone/iPad/Mac; Git for version history | **Task format**: `📅 YYYY-MM-DD` emoji dates, which the optional Obsidian Tasks plugin can query |
| **Plain files, one engine**: markdown vault, skills, workers | **Any agent**: Claude Code natively, anything that reads markdown through `AGENTS.md` | **Worker Agents**: workers handle I/O, the lead does the thinking |

## Your Vault

Your instance is `brainia-<yourname>/`, the brain of the container. Inside it:

```
AI-Coached-Life/brainia-<yourname>/   # the second brain (your instance)
├── .claude/skills/          # core skills, domain-agnostic only (12)
├── .claude/agents/          # Worker agent definitions (7)
├── fronts/                  # Front packs (optional per front)
│   ├── _template.md         # write your own front
│   ├── code.md              # delegates to devaing
│   └── work/                # front-owned skills + profiles
├── AGENTS.md                # Common agent docs
├── CLAUDE.md                # Framework instructions
├── hooks/                   # Hooks the instance registers (guard-vault-writes.py)
├── vault/me/                      # Profile, interests, integrations, mentorship
├── vault/me/daily/                # Briefs & check-ins
├── vault/inbox/                   # What cannot be classified yet
├── vault/projects/                # One flat folder per project (listed in map.md)
├── vault/cross/                   # What touches several projects
├── vault/fronts/                  # Loose topics per life domain
│   └── people/              # People CRM profiles (organizations and clients: vault/cross/entities/)
├── vault/entities.md              # Index of people, organizations and clients, by name and alias
├── vault/map.md                   # Projects: slug, working folders, relationship, vault path
└── 06-templates/            # Document templates
```

> **Real-world results:** 120+ braindumps processed, daily briefs with 95%+ source accuracy, 5 major strategic insights discovered — zero maintenance required.

## Keeping brainia Updated

brainia separates **framework files** (skills, docs, scripts) from **your content** (braindumps, profiles, notes). Updates never touch your personal data.

| Method | Command |
|---|---|
| AI Agent (any) | "Update brainia" or `/update-brainia` |
| Shell script | `bash brainia-update.sh` (interactive) &bull; `--check` &bull; `--dry-run` &bull; `--force`. It syncs framework files from upstream; putting brainia on a machine is `install.py` |
| Manual Git | `git fetch upstream main`, then per file the command below (not `git checkout`, which writes one level off in buistack); see [SETUP.md](SETUP.md) Method 3 |

The manual per-file command, which writes to a temporary file first so a failed read leaves your file alone:

```bash
git show upstream/main:brainia/<file> > <file>.new && mv <file>.new <file> || rm -f <file>.new
```

Check your version: `cat BRAINIA-VERSION`  
Validate packaged surfaces: `bash scripts/validate-agent-surface.sh`

## FAQ

<details><summary><strong>Why not just use Notion / Roam / Obsidian alone?</strong></summary>

Brainia adds self-evolving intelligence on top. It doesn't just store — it learns, analyzes, and synthesizes insights automatically.
</details>

<details><summary><strong>How much does it cost?</strong></summary>

Brainia is free and open-source (MIT). You only pay for your AI agent's API usage.
</details>

<details><summary><strong>Is my data private?</strong></summary>

Yes. Everything is local markdown files. The AI agent's API is only called when you invoke a skill. No data stored on external servers.
</details>

<details><summary><strong>Can I customize or add skills?</strong></summary>

Yes, edit any `SKILL.md` / `AGENTS.md` file. See [SETUP.md](SETUP.md) for details on creating new skills.
</details>

<details><summary><strong>Will updating overwrite my customizations?</strong></summary>

Not your content: `vault/` and `06-templates/` are never modified or overwritten, nor is `.gitignore`; the only thing an update adds there is a starter a release introduces (`vault/entities.md`, new templates), created if absent. A framework file you edited is another matter, because the updater compares each one with upstream and replaces any that differs, customized or not. There are two ways to apply it. All at once (`--force`, what `/update-brainia` runs if you ask for everything): every file it replaces is first copied to `<file>.backup-<timestamp>`, so nothing is lost, but nothing asks you first. File by file (`bash brainia-update.sh`, in a terminal): for each changed file you answer Enter or `y` (replace, no backup), `n` (keep yours), `d` (see the diff first) or `b` (back it up, then replace). Run `--dry-run` first to see the list. An instance made before 5.4.1 must not ask the agent first (its old skill adds the original repository as `upstream` and compares versions only): it must first replace its own `brainia-update.sh` with the current one and point `upstream` at buistack, or its old list overwrites `.gitignore`, `vault/fronts/people/README.md` and `06-templates/people-profile-template.md`; the steps are in [SETUP.md](SETUP.md#updating-from-a-version-before-541).
</details>

<details><summary><strong>What if I don't use Git?</strong></summary>

Git is optional but recommended for version history. Brainia works fine with just iCloud sync.
</details>

## Roadmap

- [x] ~~Common `AGENTS.md` surface for other agents~~ (Gemini, Kiro and Cursor adaptations retired in 5.5.0)
- [x] ~~Upstream update system~~ (shipped in v3.2)
- [x] ~~Role packs & integration discovery~~ (shipped in v3.3, **superseded by front packs** in Brainia)
- [x] ~~Fronts architecture: agnostic core, optional front packs, delegation to external methodologies~~
- [x] ~~PM workflow skills & auto-research~~ (shipped in v3.4)
- [x] ~~Worker agents, people CRM & specialist sessions~~ (shipped in v3.5)
- [ ] Web interface for knowledge graph visualization
- [ ] Mobile-first commands (friendly to phone-sized viewers)
- [ ] Team collaboration features (with privacy preservation)
- [ ] Integration with calendar/task management tools

## Contributing & Support

| | | |
|---|---|---|
| [Contribute](CONTRIBUTING.md) | [Report a Brainia bug](https://github.com/builes-carlos/buistack/issues) | [MIT License](LICENSE) |

Bugs in Brainia belong in this repo's issues.

## Acknowledgments & Inspiration

Built with [Claude Code](https://claude.ai/code). Notes read well in any markdown viewer, [Obsidian](https://obsidian.md/) among them.

**Key inspirations:**
- [**Garry Tan's gstack**](https://github.com/garrytan/gstack): specialist sessions, clear operating gears, repo-local skill distribution. Its explicit separation of modes inspired how Brainia splits worker agents by kind of work.
- [**Garry Tan's gbrain**](https://github.com/garrytan/gbrain): Compiled Truth + Timeline pattern, tiered enrichment for people profiles, brain-first lookup protocol. Its design inspired Brainia's people profiles and its look-in-the-vault-first habit.
- **Zettelkasten** — atomic, interlinked notes as the foundation of knowledge
- **Building a Second Brain (Tiago Forte)** — PARA organization, progressive summarization
- **GTD (David Allen)** — capture everything, process systematically

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=builes-carlos/buistack&type=date&legend=top-left)](https://www.star-history.com/#builes-carlos/buistack&type=date&legend=top-left)

---

**TL;DR:** Clone, run onboarding, braindump daily. Brainia evolves with you — just `.md` files, any AI agent, zero maintenance.
