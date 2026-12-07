# Brainia: Agentic Second Brain - Universal Agent Commands

This document defines the available commands/skills for AI agents interacting with Brainia, a self-evolving agentic second brain built on the COG engine (Cognition + Obsidian + Git).

**Compatible with:** OpenAI agents, Claude (via this file), and any AI that reads markdown.

> **Note:** Claude Code users should use `.claude/skills/` and Kiro users should use `.kiro/powers/` for native support. This file serves as universal documentation for all other agents.

## Assistant identity

The product is **Brainia**; **COG** is the engine it runs on (gbrain later). The user names their assistant during onboarding. Read `assistant_name` from `vault/me/MY-PROFILE.md` and use it as your own name when you greet the user, sign off, or refer to yourself. If the field is absent, default to **Brainia**. This is the product-facing name only — `COG` stays as-is in prose that names the engine or upstream history (e.g. the `COG-second-brain` upstream repo, `Keeping COG Updated`).

## Fronts — the user's top-level unit

A **front** is a **life domain**, the highest level at which the user organizes their life. It is NOT a project and NOT a tool. When the user asks about their "fronts", answer at the life-domain level — never with a list of projects inside one.

> **Fronts are dynamic, not static.** Like the domains of a human mind, they shift as the user's interests change and they learn new things. Whatever fronts get created at onboarding are **suggestions only**, never a fixed taxonomy. Fronts are added, renamed, merged, and dropped over the life of the second brain. When a new front folder appears, treat it as the model working as intended — never block on it or demand "ratification" of the set.

- Each front is a physical sibling folder of `Brain/` (see Vault Structure). Which fronts exist varies per person **and changes over time for the same person**; always treat the set as open. Common starting ones: software (`Code/`), `Strategy/`, `Career/`, `People/`, `Finances/`, `Health/`, `Learning/`, `Personal/`.
- **A project is a unit apart from the fronts.** It owns everything of its own, business included (partners, equity, strategy, the user's own pay), and its memory lives in `vault/projects/<slug>/`. Fronts hold only the loose topics that belong to no project. The software front (`Code/`) covers building and shipping plus the discovery that feeds the build; the project's private knowledge is not in the folder, it is in its vault folder.
- **Brain is not a front.** It is the engine that thinks across every front.

**Consequence when sweeping the user's data** (LLM exports, notes, transcripts): route signal by life domain. What looks like "personal noise" (a medical appointment, a CV, a course, an investment) is usually the substance of the Health / Finances / Career fronts, not noise. If the signal belongs to a known project (one listed in `vault/map.md`), it goes to the project before the front.

## From idea to memory

How work that is not code moves through Brainia. The order is the usual one, but capture and consolidation run continuously, alongside the other steps, not after them.

1. **Evaluate the idea:** `office-hours`, if installed.
2. **Understand the domain:** `grill-me`, if installed.
3. **Research a market or an expansion:** `/auto-research`.
4. **Capture:** `/braindump`, `/meeting-transcript`, `/url-dump`.
5. **Consolidate what was learned:** `/knowledge-consolidation` and `/weekly-checkin`.
6. **Execute:** whatever the front's pack declares in `methodology` (`fronts/<id>.md`): an external tool for a front that has one, nothing for a business without software.

A step whose skill is not installed is skipped, which is information, not an error. Everything lands in the vault by the routing rule in Vault Structure. When harnessing is installed, its README holds the full map of stages and owners.

## Brain-First Knowledge Protocol (MUST APPLY)

Before answering any question about people, projects, strategy, decisions, or historical context:
1. Read relevant notes from `vault/cross/` and `vault/fronts/` first (especially `vault/fronts/people/` for people questions).
2. If project-specific, also read related files in `vault/projects/<project>/` (the slug is in `vault/map.md`).
3. Only then synthesize an answer.

If the user corrects a factual statement, write/update the correction in the relevant knowledge note immediately.

### Citation Rule
For factual statements written into durable notes (anything under `vault/projects/`, `vault/fronts/` or `vault/cross/`, people profiles, consolidated docs), include source attribution inline:

`[Source: [[path/to/note]] | YYYY-MM-DD | confidence: high|medium|low]`

Use one citation per distinct factual claim block where practical.

## Integration Preferences

Before using any external integration in a skill, check `vault/me/MY-INTEGRATIONS.md`:

- **Active integrations**: Use normally.
- **Disabled integrations**: Skip silently. Do not attempt to call their tools, do not suggest setting them up, do not mention them in output.
- **Unknown integrations** (not listed in either section): Ask the user if they want to set it up. If they say no, add it to the Disabled section.

## Available Commands

### /onboarding

**Description:** Personalize Brainia for your workflow - creates profile, interests, and watchlist files with a smart, conversational setup.

**Triggers:**
- `/onboarding`
- "onboarding"
- "setup Brainia"
- "setup my profile"
- "get started"

**Purpose:** Welcome new users and collect essential information to personalize their Brainia experience through natural conversation - not sequential form-filling. Creates profile documents stored as markdown files within the vault.

**How it works:**
1. Asks ONE open-ended question: "Tell me about yourself - name, role, and what you're interested in"
2. Intelligently parses the response to extract name, interests, projects, news sources, and competitive watchlist. Occupation is optional free text if volunteered, and it gates nothing
3. Only asks a follow-up if required info (name, interests) is still missing. **It never asks what the user does for a living**
4. Asks about agent mode preference (solo vs team) during confirmation
5. Confirms extracted info before creating files
6. Resolves fronts from the filesystem: matches the sibling folders next to `Brain/` against `front_id` and `aliases` in `fronts/*.md`. A sibling with no pack is still a front
7. Discovers integrations — presents whatever the active fronts declare, asks which tools the user already uses
8. Creates `vault/me/MY-PROFILE.md` with active_fronts, agent_mode, and preferences
9. Creates `vault/me/MY-INTERESTS.md` with topics for daily briefs
10. Creates `vault/me/MY-INTEGRATIONS.md` with active/disabled integrations
11. Optionally creates project structures in `vault/projects/` (with a row in `vault/map.md`) and `vault/me/COMPETITIVE-WATCHLIST.md` (only if mentioned)
12. Generates a welcome guide with the core skills plus one block per active front

**Agent modes:**
- **Solo** (default): All skills handle everything directly in one conversation
- **Team**: Skills delegate research and analysis to named workers (see Worker Agents) for deeper results; the lead writes to the vault and does the synthesis (works best with Claude Code)

**Design principle:** Never ask redundant questions. Never show numbered option menus. Infer what you can from context.

**Run this first** if you're new to Brainia.

---

### /braindump

**Description:** Quick capture of raw thoughts with intelligent domain classification and competitive intelligence extraction.

**Triggers:**
- `/braindump`
- "braindump"
- "brain dump"
- "capture thoughts"
- "write down ideas"
- "get thoughts out of my head"

**Purpose:** Transform raw thoughts into strategic intelligence through quick capture, systematic analysis, pattern recognition, and domain-aware insight extraction with minimal user friction.

**What it does:**
1. Accepts stream-of-consciousness input (any format)
2. Classifies content by domain (personal/professional/project-specific)
3. Extracts themes, questions, decisions, and action items
4. Generates strategic insights and pattern recognition
5. Auto-extracts competitive intelligence if watchlist exists
6. Saves structured output to the folder the routing rule picks

**Output locations** (the one routing rule):
- Project listed in `vault/map.md`: `vault/projects/[project-slug]/`
- Life domain: `vault/fronts/[front]/`
- Several projects: `vault/cross/`
- Unknown: `vault/inbox/`

---

### /daily-brief

**Description:** Generate personalized news intelligence with verified sources (7-day freshness requirement).

**Triggers:**
- `/daily-brief`
- "daily brief"
- "news"
- "what's happening"
- "morning brief"
- "daily news"

**Purpose:** Find verified, relevant news for personalized daily briefings with strict verification standards and strategic relevance analysis tailored to user's specific interests and projects.

**What it does:**
1. Reads user interests from `vault/me/MY-INTERESTS.md`
2. Searches for news within last 7 days only
3. Verifies sources with credibility assessment (Tier 1/2/3)
4. Analyzes strategic relevance to user's role and projects
5. Identifies opportunities and threats
6. Generates comprehensive briefing with sources

**Output location:** `vault/me/daily/briefs/daily-brief-YYYY-MM-DD.md`

**Key features:**
- All news must be from last 7 days (mandatory)
- Minimum 2 credible sources per claim
- Confidence levels explicitly stated
- Action items and recommendations included

---

### /weekly-checkin

**Description:** Cross-domain pattern analysis and strategic reflection for weekly review.

**Triggers:**
- `/weekly-checkin`
- "weekly checkin"
- "weekly check-in"
- "weekly review"
- "reflect on my week"
- "week reflection"

**Purpose:** Comprehensive weekly review and analysis integrating insights across all domains (personal, professional, projects) with pattern recognition and strategic planning.

**What it does:**
1. Scans recent braindumps, briefs, and check-ins
2. Guides user through reflection questions
3. Reviews each domain (personal, professional, projects)
4. Identifies patterns across the week
5. Helps set priorities for next week
6. Generates structured check-in document

**Output location:** `vault/me/daily/checkins/weekly-checkin-YYYY-MM-DD.md`

**Covers:**
- Overall week assessment and rating
- Personal wellness and growth
- Professional accomplishments
- Project progress for each active project
- Cross-domain patterns and insights
- Forward planning with priorities

---

### /knowledge-consolidation

**Description:** Build frameworks from scattered insights across all braindumps and notes.

**Triggers:**
- `/knowledge-consolidation`
- "consolidate knowledge"
- "build frameworks"
- "synthesize insights"
- "extract patterns"

**Purpose:** Transform scattered insights from braindumps, daily briefs, and check-ins into coherent frameworks and "single source of truth" knowledge documents through pattern recognition and systematic synthesis.

**What it does:**
1. Scans vault for unprocessed content (braindumps, briefs, check-ins)
2. Applies pattern recognition (frequency, temporal, domain correlation)
3. Identifies contradictions and cross-cutting patterns
4. Develops actionable frameworks from patterns
5. Updates existing frameworks or creates new ones
6. Generates consolidation report
7. Marks processed braindumps as consolidated

**Output locations:**
- Frameworks: `vault/cross/consolidated/[framework-name]-framework.md`
- Patterns: `vault/cross/patterns/pattern-[name].md`
- Timeline: `vault/me/timeline/[topic]-evolution-YYYY-MM.md`
- Reports: `vault/cross/consolidated/consolidation-YYYY-MM-DD.md`

---

### /url-dump

**Description:** Quick capture URLs with automatic content extraction, insights, and categorization into knowledge booklets.

**Triggers:**
- `/url-dump`
- "url dump"
- "save this link"
- "bookmark this"
- "save for later"
- Pasting a URL

**Purpose:** Transform raw URLs into structured, insightful knowledge entries through intelligent content extraction, categorization, and integration with the user's knowledge base.

**What it does:**
1. Validates and fetches URL content
2. Extracts title, author, date, main content
3. Auto-categorizes (articles, tools, reference, research, etc.)
4. Generates summary and key insights
5. Assesses relevance to user interests/projects
6. Creates structured bookmark file

**Categories:**
- Articles & Blogs
- Tools & Resources
- Reference & Documentation
- Research & Papers
- Inspiration & Design
- Videos & Media
- News & Updates
- Project-Specific

**Output locations** (the one routing rule):
- Life domain: `vault/fronts/[front]/booklets/[category]/[title-slug]-YYYY-MM-DD.md` (default front: `learning`)
- Project listed in `vault/map.md`: `vault/projects/[project-slug]/`
- Several projects: `vault/cross/`
- Unclear: `vault/inbox/`

---

### /team-brief

> **Owned by the Work front, not the core.** Lives in `fronts/work/skills/` and is only available
> once the Work front is activated.

**Description:** Generate a daily team intelligence brief by cross-referencing Linear, Slack, GitHub, PostHog, meetings, and braindumps — then sync the resulting intelligence back into Linear.

**Triggers:**
- `/team-brief`
- "team brief"
- "what did we ship?"
- "daily team update"
- "summarize the team's progress"

**Purpose:** Build an evidence-backed operating brief for product and engineering leads by combining multiple sources of truth, highlighting blockers and momentum, and writing the most important updates back to Linear.

**What it does:**
1. Pulls active initiatives, projects, and issues from Linear
2. Cross-references GitHub PRs, Slack discussions, meetings, PostHog, and braindumps
3. Summarizes shipped work, in-progress work, risks, and signals that matter
4. Writes initiative status updates and issue/project sync-backs into Linear where appropriate
5. Produces a concise brief with a Linear sync report

**Output location:** `team-brief-YYYY-MM-DD.md` in the folder the routing rule picks (a project listed in `vault/map.md` goes to `vault/projects/<slug>/`; a life domain to `vault/fronts/<front>/`; several projects to `vault/cross/`; unknown to `vault/inbox/`)

---

### /meeting-transcript

**Description:** Process meeting transcripts into structured decisions, action items, and strategic themes.

**Triggers:**
- `/meeting-transcript`
- "process this meeting"
- "analyze this transcript"
- "summarize this meeting"
- "meeting notes from transcript"

**Purpose:** Turn noisy transcripts into clean decision records, action items, and key strategic signals without losing the substance of the conversation.

**What it does:**
1. Cleans transcript noise and identifies speakers/topics
2. Extracts decisions, action items, unresolved questions, and strategic themes
3. Highlights stakeholder concerns, alignment, and follow-up needs
4. Formats the result into a reusable meeting note

**Output location:** `meeting-YYYY-MM-DD-[slug].md` in the folder the routing rule picks (a project listed in `vault/map.md` goes to `vault/projects/<slug>/`; a life domain to `vault/fronts/<front>/`; several projects to `vault/cross/`; unknown to `vault/inbox/`)

---

### /comprehensive-analysis

**Description:** Run a deep 7-day product, team, and strategy analysis for weekly reviews, board prep, or planning.

**Triggers:**
- `/comprehensive-analysis`
- "weekly analysis"
- "board prep"
- "comprehensive analysis"
- "deep weekly review"

**Purpose:** Synthesize the last week across product, engineering, customer signals, and strategy into a single high-signal analysis for leaders.

**What it does:**
1. Reviews recent team briefs, meetings, project artifacts, and external signals
2. Identifies what shipped, what changed, what is blocked, and what needs leadership attention
3. Surfaces trends, risks, opportunities, and recommended actions
4. Produces an executive-ready synthesis with confidence levels and open questions

**Output location:** `comprehensive-analysis-YYYY-MM-DD.md` in `vault/cross/` (it spans several projects and domains), or in the folder the routing rule picks when it covers a single project or domain

---

### /scout

**Description:** Evaluate URLs and tools — check vault coverage, assess relevance, recommend save or skip.

**Triggers:**
- `/scout`
- "scout this"
- "evaluate this"
- "should I save this?"
- "is this relevant?"

**Purpose:** Lightweight triage that sits between "ignore" and `/url-dump`. Checks existing vault coverage, assesses relevance to your profile and interests, and recommends save or skip.

**What it does:**
1. Accepts URL(s) or tool name(s)
2. Searches the entire vault for existing coverage (duplicates, mentions)
3. If new — fetches content, detects type (tool, article, repo, research, news, reference)
4. Assesses relevance against your profile (projects, role, tech stack) and interests
5. Recommends **Save** (hands off to `/url-dump` with pre-filled category) or **Skip** (explains why)
6. Supports batch mode (multiple URLs in one invocation)

**Boundary with `/url-dump`:** Scout evaluates ("should I save this?"). URL-dump saves ("save this now"). If you already know you want to save, use `/url-dump` directly.

---

### /front-sync

**Description:** Report, read-only, which projects have the artifacts an active front declares in `reads_back`, and mine `mines_durable` artifacts for durable findings, promoting stack and universal ones into `vault/cross/`.

**Triggers:**
- `/front-sync` (all active fronts) or `/front-sync <front_id>`
- "sync my fronts", "which projects have a CONTEXT.md", "what durable findings came out of my projects"
- Before answering a question that depends on a project's state, to see whether its `CONTEXT.md` can be trusted (the state itself is read live from the repo)

**What it does:**
1. Reads `active_fronts` from `vault/me/MY-PROFILE.md`
2. For each active front, reads its pack's `sibling`, `reads_back` and `mines_durable` declarations. Filenames are never hardcoded; the pack is the contract
3. Locates the declared artifacts in the sibling folder, one set per unit of work (the software front has one per project)
4. Reports, per unit, which declared artifacts are present, old or missing. It writes nothing for this part: technical state is read live from the repo and never copied into the vault
5. Mines each front's `mines_durable` artifacts for durable findings (gotchas, stack traps, litigated decisions) that pass an admission filter, and proposes a scope for each: project, stack or universal
6. Writes only promotions, into `vault/cross/`: stack findings to `vault/cross/stacks/<slug>.md` after the user confirms, universal ones as a proposal marked pending approval in `vault/cross/consolidated/engineering-principles-framework.md`. A project-level finding stays where it already lives

**Hard boundaries:** read-only on the sibling folder; never copies a source artifact into the vault (see the Vault Structure rules); never does the front's work; never writes a doctrine. If a front's artifacts are stale, the fix is to run that front's methodology, not to have Brainia guess.

**Output location:** none for the state report. Promotions go to `vault/cross/stacks/` and `vault/cross/consolidated/`

---

### /update-brainia

**Description:** Check for and apply upstream COG framework updates without touching personal content.

**Triggers:**
- `/update-brainia`
- "update COG"
- "check for updates"
- "get latest COG version"
- "upgrade COG"
- "new COG version"

**Purpose:** Safely update framework files (skills, docs, scripts) from the official upstream repository while leaving all personal content untouched.

**What it does:**
1. Reads `BRAINIA-VERSION` to determine current version
2. Adds/fetches the `upstream` remote from the official repo
3. Compares each framework file against upstream
4. Detects customizations and offers per-file keep/overwrite/backup
5. Applies updates via surgical `git checkout` (no merge conflicts)
6. Reports updated files and suggests committing

**Shell script alternative:**
```bash
./brainia-update.sh           # Interactive
./brainia-update.sh --check   # Check for updates
./brainia-update.sh --dry-run # Preview changes
./brainia-update.sh --force   # Update all without prompting
```

**Safety:** Content folders (`vault/me/`, `vault/inbox/`, `vault/projects/`, `vault/fronts/`, `vault/cross/`, `vault/map.md`) are NEVER touched. Only framework files (skills, docs, scripts) are updated.

**Updating is not installing.** `brainia-update.sh` syncs an existing instance's framework files from upstream. Putting brainia on a machine (creating an instance from a clone, installing the machine-global guard hook) is `python install.py`, which has no network step and never overwrites an instance: given one at another version, it reports it stale and points here. The updater only runs inside a git repository, so a new instance gets `git init` once, by hand: the installer never runs git.

---

### /auto-research

**Description:** Deep strategic research engine — decomposes questions into parallel research threads, spawns multiple agents, and synthesizes into actionable strategic analysis.

**Triggers:**
- `/auto-research`
- "research [topic]"
- "investigate [question]"
- "strategic analysis"
- "deep dive into [topic]"

**Purpose:** Take a high-level strategic question, decompose it into 5-7 parallel research threads, investigate each with real web sources, and synthesize findings into an actionable strategic analysis with scenarios and recommendations.

**What it does:**
1. Decomposes the question into independent research threads (market forces, historical precedent, player analysis, technology trajectory, emerging tech, contrarian view, etc.)
2. Presents decomposition for user approval before launching research
3. Spawns parallel research agents (team mode) or runs sequential research passes (solo mode)
4. Each thread searches 8-12 high-quality sources via web search
5. Synthesizes all threads into a unified strategic analysis with scenarios, options, and recommendations
6. Saves to vault with executive summary

**Output location:** `research-YYYY-MM-DD-[slug].md` in the folder the routing rule picks (a project listed in `vault/map.md` goes to `vault/projects/<slug>/`; a life domain to `vault/fronts/<front>/`; several projects to `vault/cross/`; unknown to `vault/inbox/`)

**Key features:**
- No hallucinated sources — every claim traces to real web search results
- Emerging tech thread always included — surfaces pre-mainstream concepts
- Contrarian view section challenges consensus
- Confidence levels and gaps explicitly stated

---

### PM Workflow Skills — owned by the Work front, not the core

> **These are not core commands.** They live in `fronts/work/skills/` and only exist in
> `.claude/skills/` once the Work front is activated. If the user has no Work front, do not
> offer them, do not mention them, and do not treat their absence as a broken install.
> See "Front Packs" for how activation works.

The following 6 skills form a complete product management lifecycle:
**Research** → **PRD** → **Stories** → Development → **Release Notes** → **Knowledge Base**

### /create-user-story

**Description:** Create user stories with duplicate checking across Linear, GitHub Issues, or Jira.

**Triggers:**
- `/create-user-story`
- "create a user story"
- "create a story for"
- "new user story"

**Purpose:** Create well-structured user stories in your project tracker with automatic duplicate detection, standard As a/I want/So that format, and Given/When/Then acceptance criteria.

**What it does:**
1. Accepts problem statement and solution from user
2. Checks active integrations (Linear, GitHub, Jira) in `vault/me/MY-INTEGRATIONS.md`
3. Searches for potential duplicate issues in the active tracker
4. If duplicates found, stops and shows candidates
5. If no duplicates, creates story with user story format and acceptance criteria
6. Saves a copy to `vault/projects/[project]/`

**Output:** Issue created in active tracker + local copy in vault

---

### /generate-prd

**Description:** Draft product requirement documents with an approval gate before publishing.

**Triggers:**
- `/generate-prd`
- "generate a PRD"
- "draft PRD"
- "product requirements"

**Purpose:** Generate structured PRDs from problem context, save to vault, and optionally publish to Confluence/Notion with explicit human approval.

**What it does:**
1. Collects problem statement, goals, user context from user
2. Reads existing project context from `vault/projects/[project]/` and `vault/cross/`
3. Drafts PRD with standard sections (Problem, Goals, Non-goals, User workflows, Functional requirements, Iterations, Dependencies, Risks, Success metrics)
4. Saves to `vault/projects/[project]/prd-[slug]-YYYY-MM-DD.md`
5. Presents summary and asks for explicit approval before any publishing
6. Only publishes to Confluence/Notion if user explicitly approves

**Output location:** `vault/projects/[project]/prd-[slug]-YYYY-MM-DD.md`

---

### /generate-release-notes

**Description:** Generate release notes from GitHub milestones, Linear cycles, or manual input.

**Triggers:**
- `/generate-release-notes`
- "generate release notes"
- "release notes for"
- "what shipped in"

**Purpose:** Compile release notes by pulling completed issues/PRs from your tracker, categorizing into enhancements, improvements, and bug fixes.

**What it does:**
1. Identifies release scope (GitHub milestone, Linear cycle, or manual list)
2. Fetches all completed issues/PRs in the release
3. Categorizes into Enhancements, Technical Improvements, Bug Fixes
4. Generates formatted release notes markdown
5. Saves to `vault/projects/[project]/`
6. Optionally publishes to Confluence with approval

**Output location:** `vault/projects/[project]/release-notes-[version]-YYYY-MM-DD.md`

---

### /export-open-issues

**Description:** Audit and export open issues from any project tracker.

**Triggers:**
- `/export-open-issues`
- "export open issues"
- "issue audit"
- "open issues report"

**Purpose:** Generate a structured audit of all open issues from your active tracker for review, grooming, or stakeholder reporting.

**What it does:**
1. Checks active integrations for available trackers
2. Fetches all open issues with metadata (assignee, priority, labels, dates)
3. Generates summary statistics and categorized breakdown
4. Identifies stale issues, unassigned work, and priority imbalances
5. Saves structured report to vault

**Output location:** `vault/projects/[project]/audit-open-issues-YYYY-MM-DD.md`

---

### /publish-to-confluence

**Description:** Publish any vault markdown file to Confluence.

**Triggers:**
- `/publish-to-confluence`
- "publish to Confluence"
- "push to Confluence"

**Purpose:** Publish a local markdown file from the vault to a Confluence page (create or update), with explicit approval before publishing.

**What it does:**
1. Accepts path to local markdown file
2. Requires Confluence integration to be active
3. Converts markdown to Confluence-compatible format
4. Creates new page or updates existing page
5. Returns published page URL

**Requires:** Confluence integration active in `vault/me/MY-INTEGRATIONS.md`

---

### /update-knowledge-base

**Description:** Maintain product knowledge base from releases, features, and project changes.

**Triggers:**
- `/update-knowledge-base`
- "update knowledge base"
- "update KB"
- "sync knowledge base"

**Purpose:** Keep your product knowledge base in `vault/projects/[project]/` current by incorporating release data, feature updates, and project changes.

**What it does:**
1. Reads the project's current knowledge base files, `vault/projects/[project]/kb-*.md`
2. Accepts feature updates and/or release version as input
3. Cross-references with project PRDs and release notes in `vault/projects/[project]/`
4. Updates knowledge base with factual, thorough changes
5. Optionally syncs to external wiki (Confluence/Notion) with approval

**Output location:** `vault/projects/[project]/kb-<domain>-<topic-slug>.md`

---

## Worker Agents

Brainia includes 7 specialized worker agents (`.claude/agents/`) that handle data-heavy tasks and bounded intermediate analysis while the lead session handles reasoning and synthesis. All seven run on the working model and the lead runs on the top of the range (harnessing's tier terms, never version names). They are task workers, outside harnessing's five crew roles (`Gaudi`, `MarcoPolo`, `Faber`, `Testarossa`, `Janus`), which stay for building, verifying and reconnaissance. Harnessing's dispatch rules apply to them as to any sub-agent: the final judgment stays with the lead (a `worker-analyst` supplies bounded, evidence-tied assessments as input, never the conclusion), and state-changing work (`worker-executor`, `worker-publisher`) runs only when pre-approved. Inspired by [garrytan/gstack](https://github.com/garrytan/gstack) specialist sessions and [garrytan/gbrain](https://github.com/garrytan/gbrain) knowledge patterns.

| Agent | What it does | When it's used |
|---|---|---|
| **worker-data-collector** | Structured extraction from GitHub, Slack, Jira, Linear, or files | Meeting content extraction, vault searches, front-sync reading |
| **worker-researcher** | Web research with source citations and evidence | Auto-research threads, daily brief sourcing |
| **worker-analyst** | Bounded, read-only analysis over named sources: assessments, patterns, scores and fit notes tied to evidence, as input for the lead's synthesis | Team-mode analysis in team briefs, comprehensive analysis, meeting transcripts, knowledge consolidation |
| **worker-file-ops** | Vault reads/writes, metadata, profile updates | Profile maintenance, file moves |
| **worker-executor** | Pre-approved mutations (Jira transitions, Linear updates) | Team brief sync-back, issue management |
| **worker-publisher** | Publishing to Slack, Confluence, Notion, webhooks | Brief publishing, wiki sync |
| **brief-people-updater** | Batch-update people profiles from meetings/briefs | After team briefs, meeting processing |

**Key rule:** Workers write results to a file in the session scratchpad (the agent's temporary folder for the session, or any temporary folder for an agent that has none) and return only a short status + file path. The lead session reads the file for synthesis (see Worker Output Rule below).

### Dispatch

How agents get dispatched (roles, when a fresh agent is worth its cost, how long one lives, which model tier runs what) is harnessing's to declare. **When harnessing is present, its doctrine governs all of it.** Detect it, never assume it. It is present when either holds: a loaded instruction file carries the `<!-- harnessing:start -->` block, or the doctrine was injected at the start of the session. On Claude Code, an installed `harnessing-init` skill (`~/.claude/skills/harnessing-init/`) is one more signal. Each worker definition in `.claude/agents/` carries its tier in its YAML (the concrete model name the runtime needs), so the tier is changed there, never in a prompt.

**Without harnessing**, the default is: the lead, on the top of the range, does the thinking, synthesis and writing; the workers, on the working model, move data.

**Team modes dispatch named workers.** Every sub-agent a skill's team mode spawns is one of the workers above, passed as `subagent_type`, so its tier comes from its YAML and never from a prompt or from the lead's model. The assignment follows the work: pure data extraction goes to `worker-data-collector`, web search and source gathering to `worker-researcher`, and anything that assesses, scores, judges fit, finds patterns or recommends to `worker-analyst`. Mechanical file operations may go to `worker-file-ops`. Judgment that decides what the user sees stays with the lead: the final synthesis and the final deliverable, and every write to the vault, are the lead's. A worker's analysis is input to that synthesis, never the deliverable.

### Worker Output Rule (always apply)

Workers must **write results to a file** and return only a short status + file path. Never have a worker return large text as output.

| Output size | What to do |
|------------|------------|
| < 2K tokens | Return inline (short status, confirmation, error) |
| >= 2K tokens | Write to a file named `{task-slug}-{context}.md` in the session scratchpad, return its path |

**Why:** generating thousands of tokens as agent output is sequential and extremely slow. Writing to a file is instant. The orchestrator or next agent reads the file.

**Pattern:**
```
# Worker prompt must include:
"Write your results to {descriptive-name}.md in the session scratchpad and return ONLY a short status message with the file path."

# Worker returns:
"OK: <scratchpad>/slack-data.md (gathered 47 messages, 12 threads)"

# Orchestrator reads that file.
```

**Applies to:** all `worker-*` agents, all `brief-*` agents, any subagent that collects, extracts, or processes data.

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
`[Source: [[path/to/source-note]] | YYYY-MM-DD | confidence: high|medium|low]`

Create profiles manually using the template at `06-templates/people-profile-template.md` or run the `brief-people-updater` agent for batch updates.

---

## Vault Structure

This repo is the `Brain/` of an `AI-Coached-Life` container — the cognition engine for a person's whole life. `Brain/` is the only required folder besides the container root. The engine brand lives inside `Brain/` (COG today, gbrain later); the container itself is engine-agnostic.

> **`Brain/` is a role, not a required name.** The README clones it as `Brain/` for clarity, but the folder name belongs to the user: `brainia-alex/`, `mi-cerebro/`, anything. **Never identify the brain by its name.** Identify it by its contents: the sibling that holds `vault/me/MY-PROFILE.md`. A name check silently turns the brain into an eleventh front and misresolves the container for anyone who did not use the default name.

Every life front is a **physical sibling folder** of `Brain/` (`Code/`, `Strategy/`, `Health/`, … — they vary per person). **`.md` knowledge lives ONLY in `Brain/vault/`.** Instructions for agents (`AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`) are not knowledge and live outside the vault, at the folder they instruct. The boundary between the vault and the sibling folders goes by type and by reader, not by "distilled versus raw":

- **Private `.md` knowledge goes in the vault:** notes, research, verdicts (from `office-hours`, when installed), negotiation, drafts, working notes. When it belongs to a project it goes in that project's own folder, `vault/projects/<slug>/`.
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

A project's folder is flat: the type and the date go in the file name (`braindump-`, `competitive-`, `url-`, `meeting-`, `research-`, `prd-`), not in subfolders. `vault/map.md` has one row per project: slug, working folders, relationship, vault path. It carries no state: a project's technical state is read from the `CONTEXT.md` of its repo when needed, and the state of its business lives in its hub note.

Inside `Brain/`:

```
AI-Coached-Life/Brain/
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
│   │   ├── consolidated/      # Frameworks and reports
│   │   ├── patterns/          # Identified patterns
│   │   └── stacks/            # Stack findings promoted by front-sync
│   ├── fronts/            # Loose topics of a life domain, one folder per front id
│   │   ├── people/            # People CRM profiles
│   │   └── <front>/           # Created with the first topic, never in advance
│   └── map.md             # Projects: slug, working folders, relationship, vault path
└── 06-templates/          # Document templates (incl. people profile)
```

Content directories (`vault/me/`, `vault/inbox/`, `vault/projects/`, `vault/cross/`, `vault/fronts/` and `vault/map.md`) are never touched by updates. Framework files (skills, agents, `fronts/`, `hooks/`, `AGENTS.md`, per-agent surfaces such as `.kiro/powers/` and `.gemini/commands/`) are updated via `brainia-update.sh` or `/update-brainia`.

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

**Bash, Codex and Gemini are instruction only.** A hook on Edit and Write cannot see a shell redirect (`echo > ../Code/x` passes), and Codex and Gemini do not run Claude Code hooks. For them the boundary is this paragraph and nothing else, a known gap.

---

## Quick Start

1. **New user?** Run `/onboarding` first to set up your profile
2. **Capture thoughts?** Use `/braindump` anytime
3. **Morning routine?** Run `/daily-brief` for your intelligence briefing
4. **End of week?** Use `/weekly-checkin` to reflect
5. **Save a link?** Use `/url-dump` with the URL
6. **Evaluate a tool?** Use `/scout` to check relevance before saving
7. **Build knowledge?** Run `/knowledge-consolidation` periodically
8. **Process a meeting?** Use `/meeting-transcript` with the recording
9. **Deep review?** Use `/comprehensive-analysis` for a 7-day pass
10. **Strategic research?** Use `/auto-research` with your question
11. **Is a project's `CONTEXT.md` missing or old?** Run `/front-sync` for a read-only report (project state itself is read live from the repo)

Those are the core commands and they work for everyone. Anything beyond them belongs to a front:

- **Writing code?** The software front hands off to devaing. Start with `/devaing-director`. Brainia does not build software itself.
- **PM and delivery work?** Activate the Work front for `/create-user-story`, `/generate-prd`, `/generate-release-notes`, `/export-open-issues`, `/publish-to-confluence`, `/update-knowledge-base` and `/team-brief`.
- **Anything else?** Declare it in a front pack. See `fronts/_template.md`.

---

## Configuration

All configuration is stored as readable markdown files:
- `vault/me/MY-PROFILE.md` - Profile, role pack, agent mode, and active projects
- `vault/me/MY-INTERESTS.md` - Topics for news curation
- `vault/me/MY-INTEGRATIONS.md` - Active/disabled external service integrations
- `vault/me/COMPETITIVE-WATCHLIST.md` - Companies/people to track

Edit these files anytime - changes take effect immediately.

### Front Packs

Brainia personalizes by **front**, never by job title. Front packs live in `fronts/*.md`.

#### Two rules that define the core

1. **The core never asks what the user does for a living.** Fronts are detected from the filesystem — the sibling folders next to `Brain/`. There is no job-title taxonomy, no role questionnaire, and no reduced experience for someone whose work is not software. A nurse, a teacher and a staff engineer all get the same full core.
2. **The core contains no domain tooling.** Capture, synthesis and knowledge are core. Anything specific to one front belongs to that front: either as front-owned skills staged under `fronts/<id>/skills/`, or delegated to an external tool the front points at. The core never grows a domain harness.

#### How front resolution works

1. During onboarding, the sibling folders next to `Brain/` are matched against `front_id` and `aliases` in each front pack's YAML frontmatter.
2. The detected set is stored as `active_fronts` in `vault/me/MY-PROFILE.md` frontmatter.
3. When suggesting skills or workflows, order recommendations by the user's active fronts. Never surface a front the user does not have.

It never gives less to someone whose work is not software. A nurse, a teacher and a staff engineer all get the same full core.

Fronts are detected from the filesystem: the sibling folders next to `Brain/`. A front pack (`fronts/<id>.md`) is optional and declares:
- `writes_to` — which vault paths this front's knowledge lands in
- `skills` — front-owned skills under `fronts/<id>/skills/`, copied into `.claude/skills/` only on activation
- `methodology` — an external tool this front delegates execution to, plus how to detect it
- `reads_back` — artifacts Brainia reads live from the sibling folder and reports on with `front-sync`, never copying them into the vault
- `profiles` — optional sub-profiles for recommendation ordering inside that front

**The filesystem is the source of truth, not `fronts/`.** A sibling folder is a front whether or not a pack exists for it, and a front with no pack is never "unconfigured". The set is open and changes over time. A pack exists only when a front needs something declared: an external methodology, front-owned skills, front-local profiles, or a non-obvious `writes_to` mapping.

#### Delegation over ownership

When a front needs execution machinery, the pack names an external tool and Brainia hands off. The worked example is the software front: `fronts/code.md` delegates to **devaing** (<https://github.com/builes-carlos/buistack/tree/main/devaing>) and Brainia contains no development tooling. A methodology is always referenced by its public source, never by a local path that only exists on one machine. The handoff is two-way — Brainia reads the artifacts the external methodology already maintains (for devaing, each project's `CONTEXT.md` and `CHECKPOINTS.md`) at the moment it needs them, from the project's folder, and does not copy them into the vault. That is how execution feeds the brain without the brain owning execution.

#### Front-local profiles

A front may carry job-level sub-profiles under `fronts/<id>/profiles/` for recommendation ordering *inside* that front. These are reachable only when the front is active. Use `fronts/_profile-template.md` to add one. They are never a gate and never a prerequisite.

Two packs ship with content: `fronts/code.md` delegates to **devaing** (<https://github.com/builes-carlos/buistack/tree/main/devaing>) and reads each project's `CONTEXT.md` and `CHECKPOINTS.md` live from the project's folder; `fronts/work.md` owns the seven PM and delivery skills. Write your own from `fronts/_template.md`, and front-local profiles from `fronts/_profile-template.md`.

## Version & Updates

COG tracks its version in `BRAINIA-VERSION` (currently 5.3.0). To check for updates:
- Run `/update-brainia` in any supported agent
- Or use the shell script: `./brainia-update.sh --check`
- Validate packaged agent surfaces with `./scripts/validate-agent-surface.sh`

Updates only touch framework files (skills, docs, scripts) — your personal content is never modified.

---

## Task Format

All skills generate tasks with [Obsidian Tasks emoji format](https://publish.obsidian.md/tasks/Reference/Task+Formats/Tasks+Emoji+Format) for dashboard compatibility:

```markdown
- [ ] Action item 📅 YYYY-MM-DD
```

**Date calculation by context:**
- "Immediate (24-48 hours)" → tomorrow's date
- "Short-term (1-2 weeks)" → +1 week from today
- "Today/This Week" → today or end of week
- "Next Steps" → next Monday/Friday

This enables:
- Tasks dashboard queries ("due today", "due this week")
- Daily notes task views
- Date-based filtering and sorting

---

## Philosophy

Brainia follows these principles:
- **Verification-first:** All information sourced and verified
- **Transparency:** Confidence levels explicitly stated
- **Configuration as knowledge:** Preferences stored as editable notes
- **Self-evolving:** Patterns and frameworks grow over time
- **Low friction:** Quick capture, systematic organization
- **Obsidian Tasks compatible:** All tasks include emoji due dates
