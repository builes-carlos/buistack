# Brainia Setup Guide

Complete step-by-step instructions for setting up your Brainia agentic second brain, running on the COG engine (Cognition + Obsidian + Git).

## Quick Start (Easiest Way)

### What You Need

1. **AI Agent** (choose one or more):
   - [Claude Code](https://claude.ai/download) - Uses `.claude/skills/` (12 core skills, full native surface)
   - [Kiro](https://kiro.dev/) - Uses `.kiro/powers/` (7 core native powers)
   - [Gemini CLI](https://github.com/google-gemini/gemini-cli) - Uses `GEMINI.md` + `.gemini/commands/` (7 core native commands)
   - Any OpenAI-compatible or markdown-reading agent - Uses `AGENTS.md`
2. **Obsidian** ([Download here](https://obsidian.md/)) - Recommended (optional)
3. **Git** - Already on your system if you can run clone commands

### Installation (2 Steps)

**Step 1: Create your instance from the clone, as the brain of your life container**

Your second brain is one folder of an `AI-Coached-Life` container: your instance, named `brainia-<yourname>` (any name works, it is found by its contents). It is the only required folder besides the container root. Every life front is a physical sibling folder of it (`Code/`, `Strategy/`, `Health/`, and so on; they vary per person).
```bash
git clone https://github.com/builes-carlos/buistack.git
mkdir AI-Coached-Life
python buistack/brainia/install.py --instance AI-Coached-Life/brainia-<yourname>
cd AI-Coached-Life/brainia-<yourname>
git init
```

`install.py` copies the framework folder to the instance (the copy is on purpose: the clone is the
framework and gets updated from upstream, the instance is where your content lives) and, on Claude
Code, installs the machine-global guard hook. It names every write, a second run reports "no
change" per item, and `--check` writes nothing and exits non-zero while something is incomplete.
Without `--instance` it installs the hook alone. Run it from the clone. If the `vault/` of the folder holding `install.py` contains any file the framework does not ship, the instance item is `obstructed` and copies nothing. The copy itself leaves out local state: `.git`, `.env*`, `.claude/settings.local.json`, `CLAUDE.local.md`, `.brainia-update.local`, `fronts/.activated.json`, `__pycache__`, `.trash/`, `tmp/`, `*.tmp`, `.DS_Store`, `Thumbs.db` and Obsidian's gitignored workspace, cache and plugin files. Nothing wider than that is promised.

`git init` is part of this step: `brainia-update.sh` only runs inside a git repository, and the
history of your own vault lives there too. `install.py` never runs git. Two scripts, two verbs:
`install.py` installs, `brainia-update.sh` syncs an existing instance's framework files from
upstream and never installs anything.

**Where updates come from, and `.brainia-update.local`.** By default the updater fetches
`main` of `https://github.com/builes-carlos/buistack.git` under remote name `upstream`, and reads
the framework files from that repository's `brainia/` folder. To update from a fork, another
repository or the original flat COG repo, create `.brainia-update.local` next to
`brainia-update.sh` (gitignored, never copied by `install.py`, never overwritten by an update) with any
of these four variables:
```bash
BRAINIA_REMOTE_NAME="upstream"
BRAINIA_REMOTE_URL="https://github.com/<you>/<fork>.git"
BRAINIA_REMOTE_PATH_PREFIX="brainia/"   # "" for a repository whose root is the framework itself
BRAINIA_BRANCH="main"
```
A remote that already exists keeps the URL it was added with (the updater warns when it differs
from `BRAINIA_REMOTE_URL`); move it with `git remote set-url <name> <url>`.

**Step 2: Open your AI agent and run onboarding**

**Claude Code:**
```bash
code .
# Ask: "Run onboarding"
```

**Kiro:**
- Open the folder in Kiro
- Say "onboarding" or "setup Brainia"
- Kiro will activate the brainia-onboarding power

**Other Agents:**
- Point the agent to `AGENTS.md` for skill documentation
- Ask it to run the onboarding workflow

That's it! You now have a working second brain.

**What just happened?**
- Your instance is the `Brain/` of your `AI-Coached-Life` container, the second brain
- Brainia now exposes a clear multi-agent support matrix:
  - `.claude/skills/` - 12 core Claude Code skills (domain-agnostic)
  - `.kiro/powers/` - 7 Kiro powers (core workflows)
  - `.gemini/commands/` + `.gemini/skills/` - 7 Gemini CLI commands (core workflows)
  - `AGENTS.md` + `docs/commands.md` - documented commands for Codex and other agents
- Onboarding will create your personalized directory structure
- You can validate the packaged agent surfaces anytime with `bash scripts/validate-agent-surface.sh`

**Optional: Use with Obsidian**

If you want to view/edit your notes in Obsidian:
1. Open Obsidian
2. Click "Open folder as vault"
3. Select the `AI-Coached-Life/Brain` folder
4. Done! Now you have both Claude Code AI features AND Obsidian's visual interface

**Recommended: Install Obsidian Tasks Plugin**

Brainia generates tasks with [Obsidian Tasks emoji format](https://publish.obsidian.md/tasks/Reference/Task+Formats/Tasks+Emoji+Format) (`📅 YYYY-MM-DD`). To use task dashboards and date-based queries:
1. Open Obsidian Settings → Community plugins
2. Browse and install "Tasks" plugin
3. Enable the plugin
4. Brainia tasks will now appear in your Tasks queries (due today, due this week, etc.)

## First Use

### Day 1: Personalize Brainia

**In Claude Code, ask:** "Run onboarding"

Onboarding will ask you:
- Your name
- What you do (optional free text, gates nothing)
- Topics you're interested in (3-5 areas)
- Where you get your news
- Active projects (optional)
- Companies/people to track (optional)

**Takes 2 minutes. Everything is stored as markdown files you can edit.**

Onboarding creates:
- `vault/me/MY-PROFILE.md` - Your info, active fronts, and projects
- `vault/me/MY-INTERESTS.md` - Topics for daily briefs
- `vault/me/MY-INTEGRATIONS.md` - Active/disabled external service integrations
- `vault/me/COMPETITIVE-WATCHLIST.md` - Tracking list (if any)
- Project folders in `vault/projects/`, each with a row in `vault/map.md`

**Front-based personalization:** Brainia detects your fronts from the sibling folders next to `Brain/` and orders skill and integration recommendations by your active fronts. See `fronts/*.md` for the available front packs.

### Test Your Setup

**Try your first braindump:**
Ask Claude: "I need to braindump"

Share any thoughts on your mind. The system will:
- Capture your raw thoughts
- Analyze themes and patterns
- Extract action items
- Save to the folder the routing rule picks (project, life domain, `cross/` or `inbox/`)

**Get your first daily brief:**
Ask Claude: "Give me my daily brief"

Brainia will generate personalized news based on your interests.

### Week 1: Build the Habit

Use these skills daily:
- **Morning:** "Give me my daily brief" - Get personalized intelligence
- **Throughout day:** "I need to braindump" - Capture thoughts
- **Evening:** Open Obsidian to review your braindumps

### Week 2: Start Reflecting

After a week of braindumps:
- **Weekly:** "Weekly review" or "Weekly checkin" - Pattern analysis
- **Monthly:** "Consolidate my knowledge" - Build frameworks

## Understanding the Directory Structure

Your second brain is the `Brain/` of an `AI-Coached-Life` container. `Brain/` is the only required folder besides the container root. Every life front is a physical sibling folder of `Brain/`; which ones exist varies per person:

```
AI-Coached-Life/               # your whole life, AI-coached   (required)
├── Brain/                     # the second brain: your instance, any name   (required)
├── Code/                      # software front — building and shipping
├── Strategy/                  # strategy front — ventures, intel, GTM
├── Health/                    # health front
└── ...                        # whatever fronts your life has
```

### Where your rules live

If you use an AI assistant with layered instruction files (e.g. Claude Code's `CLAUDE.md`), keep each kind of rule in exactly one place. COG only owns the `Brain/CLAUDE.md` layer:

| Layer | File | Holds |
|-------|------|-------|
| Personal | `~/.claude/CLAUDE.md` (global) | Rules about *you*, true in every project: authorization, commit/push policy, communication style, security defaults. |
| Workspace | `AI-Coached-Life/CLAUDE.md` (container) | Rules specific to this container: its structure, who you are to work with. |
| Engine | `Brain/CLAUDE.md` (your instance) | COG framework only: the seven workers and their output rule (dispatch and model tier defer to harnessing when installed), brain-first protocol, vault structure. |

**Do not copy your personal rules (authorization, commits, communication) into `Brain/CLAUDE.md`.** It is overwritten on every `brainia-update.sh` / `/update-brainia`, and duplicating them across layers creates drift. The COG `CLAUDE.md` is intentionally free of personal/workspace policy.

Inside `Brain/`, after running onboarding, you'll have this structure:

```
AI-Coached-Life/Brain/         # the second brain folder
├── AGENTS.md                  # Universal agent documentation
├── .claude/
│   ├── agents/                # 7 worker agent definitions
│   └── skills/                # 12 core Claude Code skills
│       ├── onboarding/
│       ├── braindump/
│       ├── daily-brief/
│       ├── weekly-checkin/
│       ├── knowledge-consolidation/
│       ├── url-dump/
│       ├── auto-research/
│       ├── comprehensive-analysis/
│       ├── meeting-transcript/
│       ├── scout/
│       └── update-brainia/
├── fronts/                    # front packs (optional per front)
│   ├── code.md
│   ├── work.md
│   ├── code/profiles/         # engineer, engineering-lead
│   └── work/
│       ├── profiles/          # product-manager, designer, marketer, founder
│       └── skills/            # create-user-story, generate-prd, generate-release-notes,
│                               # export-open-issues, publish-to-confluence, update-knowledge-base, team-brief
├── .kiro/
│   └── powers/                # 7 Kiro powers (core workflows)
│       ├── brainia-onboarding/
│       ├── brainia-braindump/
│       ├── brainia-daily-brief/
│       ├── brainia-weekly-checkin/
│       ├── brainia-knowledge-consolidation/
│       ├── brainia-url-dump/
│       └── brainia-update/
├── .gemini/
│   ├── commands/              # 7 Gemini CLI commands (core workflows)
│   └── skills/                # Detailed Gemini command playbooks
├── CLAUDE.md                  # Framework instructions (front packs, integrations)
├── hooks/                     # Hooks the instance registers (guard-vault-writes.py)
├── vault/me/                        # Profile, interests, integrations, mentorship (created by onboarding)
│   ├── daily/                       # Daily briefs and check-ins
│   │   ├── briefs/
│   │   └── checkins/
│   ├── mentorship/
│   └── timeline/
├── vault/inbox/                     # What cannot be classified yet
├── vault/projects/                  # One flat folder per project (created by onboarding)
├── vault/cross/                     # What touches several projects
│   ├── consolidated/
│   └── patterns/
├── vault/fronts/                    # Loose topics per life domain, one folder per front id
│   └── people/                      # People CRM profiles
├── vault/map.md                     # Projects: slug, working folders, relationship, vault path
└── 06-templates/              # Markdown templates (incl. people profile)
```

## Optional: Advanced Configuration

### Git Version Control

Your instance is a Git repo once you ran `git init` in it (Step 1). To track your changes:

**Track your personal changes:**
```bash
git add .
git commit -m "Updated my braindumps and profiles"
```

**Create your own GitHub backup:**
```bash
# Add your own GitHub repo (the instance has no `origin` yet; keep the `upstream` remote the updater uses)
git remote add origin https://github.com/yourusername/my-second-brain.git
git push -u origin main
```

**Keep `.gitignore` updated:**
The repo includes a `.gitignore` that excludes Obsidian cache files. If you notice unwanted files being tracked, add them:
```bash
echo "unwanted-folder/" >> .gitignore
git add .gitignore
git commit -m "Update gitignore"
```

### iCloud Sync (Apple Devices)

Want your second brain on iPhone, iPad, and Mac?

**Step 1: Move to iCloud**
```bash
# Move the AI-Coached-Life container to the iCloud Obsidian folder
mv AI-Coached-Life ~/Library/Mobile\ Documents/iCloud~md~obsidian/Documents/
```

**Step 2: Update Obsidian**
- Open Obsidian on Mac
- "Open folder as vault" → Navigate to iCloud location
- Select the `AI-Coached-Life/Brain` folder

**Step 3: Install Obsidian Mobile**
- Install Obsidian on iPhone/iPad
- Open the same vault
- iCloud will sync automatically

**Step 4: Claude Code on Mac**
```bash
cd ~/Library/Mobile\ Documents/iCloud~md~obsidian/Documents/AI-Coached-Life/Brain
code .
```

Now your braindumps sync across all Apple devices!

### Customizing Your Interests

**Option 1: Edit directly**
Open `vault/me/MY-INTERESTS.md` and edit the topics and sources.

**Option 2: Re-run onboarding**
In Claude Code, ask: "Run onboarding" and select "Update interests"

### Adding Projects

**Option 1: Via onboarding**
In Claude Code, ask: "Run onboarding" → "Add new projects"

**Option 2: Manual**
Create project folder manually:
```bash
mkdir -p vault/projects/my-new-project
```

Then create the hub note `vault/projects/my-new-project/My New Project.md`, named after the project (the project folder is flat: braindumps, research and the rest go in it with the type and date in the file name), and add a row for it to `vault/map.md`:
```markdown
---
type: project-overview
project: My New Project
created: 2025-01-15
status: active
---

# My New Project

## What is this project?
[Brief description]

## Current Status
[What phase you're in]

## Next Steps
- [ ] Action 1
- [ ] Action 2
```

Update `vault/me/MY-PROFILE.md` to include the new project in your active projects list.

## Customizing Skills

Want to customize how Brainia works? Skills are defined in multiple formats for different agents.

### For Claude Code

**Edit existing skills:**
```bash
code .claude/skills/braindump/SKILL.md
```

Each `SKILL.md` file contains:
- `name` and `description` (tells Claude when to invoke)
- `When to Invoke` section (trigger patterns)
- `Process Flow` (detailed instructions)

**Create new skills:**
```bash
mkdir -p .claude/skills/my-skill
touch .claude/skills/my-skill/SKILL.md
```

### For Kiro

**Edit existing powers:**
```bash
code .kiro/powers/brainia-braindump/POWER.md
```

Each `POWER.md` file contains:
- `name`, `displayName`, `description`, `keywords` in frontmatter
- Onboarding and steering instructions in body

**Create new powers:**
```bash
mkdir -p .kiro/powers/my-power
touch .kiro/powers/my-power/POWER.md
```

### For Other Agents

Edit `docs/commands.md` to add or modify skill documentation. `AGENTS.md` points to it and stays small because it is loaded in every session.

### Keeping Skills in Sync

When you modify a skill, update every shipped surface that claims to support it:
1. `.claude/skills/[name]/SKILL.md` - Claude Code (required)
2. `docs/commands.md` - Universal documentation (required)
3. `.claude-plugin/plugin.json` - Marketplace/package manifest (required)
4. `.kiro/powers/cog-[name]/POWER.md` - Kiro (if that surface supports the skill)
5. `.gemini/commands/[name].toml` + `.gemini/skills/[name].md` - Gemini CLI (if that surface supports the skill)
6. `README.md` / `SETUP.md` / `docs/AGENT-SUPPORT.md` - support matrix docs when counts or support levels change

After changes, run:
```bash
bash scripts/validate-agent-surface.sh
```

## Troubleshooting

### Skills Not Recognized

**Problem:** Agent doesn't recognize skill invocations

**Solutions for Claude Code:**
1. Check `.claude/skills/` folder exists in your Brainia folder
2. Verify each skill folder has a `SKILL.md` file
3. Make sure you're running Claude Code from the `Brain/` folder root
4. Try restarting Claude Code

**Solutions for Kiro:**
1. Check `.kiro/powers/` folder exists
2. Verify each power folder has a `POWER.md` file
3. Try mentioning specific keywords from the power's `keywords` list

**Solutions for Other Agents:**
1. Ensure `AGENTS.md` exists in the root folder
2. Point the agent to read `AGENTS.md` for available commands
3. Run `bash scripts/validate-agent-surface.sh` to confirm packaged docs and manifests are aligned

### Files Saving to Wrong Location

**Problem:** Braindumps or briefs save to unexpected directories

**Solutions:**
1. Make sure you're in the `Brain/` folder when running Claude Code
2. Check that all required directories exist (run onboarding if you haven't yet)
3. The directory structure should match the layout shown above

### Obsidian Not Showing Files

**Problem:** Files created by Brainia don't appear in Obsidian

**Solutions:**
1. In Obsidian, make sure you opened the `Brain/` folder as a vault
2. Try refreshing Obsidian (Cmd/Ctrl+R)
3. Check Obsidian settings → Files & Links → "Excluded files" doesn't block Brainia files

### iCloud Sync Issues

**Problem:** Changes don't sync across devices

**Solutions:**
1. Check iCloud Drive is enabled in System Settings
2. Ensure Obsidian mobile points to the same iCloud vault
3. Wait a few minutes - iCloud can be slow
4. Check available iCloud storage space
5. Try turning iCloud sync off and on again

### Git Conflicts

**Problem:** Git shows merge conflicts

**Solutions:**
Brainia files are just markdown - conflicts are easy to resolve:
1. Open the conflicted file in a text editor
2. Look for `<<<<<<<`, `=======`, and `>>>>>>>` markers
3. Keep the version you want, delete conflict markers
4. Save the file
5. Run: `git add [filename] && git commit -m "Resolved conflict"`

## Daily Workflow Examples

### Morning Routine (5 minutes)
```
In Claude Code:
"Give me my daily brief"

Review the intelligence, note any actions needed
```

### Throughout the Day
```
Whenever you have thoughts:
"I need to braindump"

Just dump your thoughts - no structure needed
The system will analyze and organize automatically
```

### End of Week (30 minutes)
```
Friday afternoon:
"Weekly review" or "Let's do my weekly checkin"

Reflect on patterns, plan next week
```

### Monthly (1 hour)
```
First of the month:
"Consolidate my knowledge" or "Build frameworks from my notes"

Analyze accumulated braindumps, build frameworks
```

## Keeping brainia Updated

When new brainia versions are released (new skills, improved docs, bug fixes), you can safely update framework files without touching your personal content.

### Method 1: AI Agent (Recommended)

**An instance made before 5.4.1: do not ask the agent yet.** It would run the old skill, which adds the original COG repository as `upstream` and compares versions only. Do [Updating from a version before 5.4.1](#updating-from-a-version-before-541) first; after that the agent works as described here.

Ask any supported agent:
```
"Update brainia" or /update-brainia
```

The agent runs `brainia-update.sh` for you and does not redo its work with its own git
commands:
1. Checks for updates (`bash brainia-update.sh --check`) and stops if there is nothing new
2. Previews what would change (`bash brainia-update.sh --dry-run`)
3. Asks how to apply: all at once (`--force`, each replaced file first copied to
   `<file>.backup-<timestamp>`), or file by file, which needs a terminal, so you run
   `bash brainia-update.sh` yourself
4. Reports the new version and the files updated, and suggests a commit

### Method 2: Shell Script

```bash
# Check for available updates (no changes made)
bash brainia-update.sh --check

# Preview what would change (no changes made)
bash brainia-update.sh --dry-run

# Interactive update — prompts for each file
bash brainia-update.sh

# Update everything without prompting
bash brainia-update.sh --force

# Run packaging/support-surface validation only
bash brainia-update.sh --validate

# Or run the validator directly
bash scripts/validate-agent-surface.sh
```

### Method 3: Manual Git

brainia is the `brainia/` folder of buistack, not the root of a repository, so `git checkout
upstream/main -- <file>` would write each file one level off. Read each file at its path
in the remote and write it at its path in the instance:

```bash
# One-time setup: add the upstream remote
git remote add upstream https://github.com/builes-carlos/buistack.git

# Fetch latest
git fetch upstream main

# Update one file: remote path brainia/<file>, local path <file>. Written to a temporary
# file first, so a failed read leaves your file as it was.
git show upstream/main:brainia/<file> > <file>.new && mv <file>.new <file> || rm -f <file>.new

# Commit the update
git add -A && git commit -m "Update brainia framework to v$(cat BRAINIA-VERSION)"
```

Methods 1 and 2 do this for every changed framework file, so prefer them. There are two ways to apply an update, and Method 1 offers both. All at once (`--force`): every file it replaces is first copied to `<file>.backup-<timestamp>`, and nothing asks you first. File by file (`bash brainia-update.sh`, in a terminal): for each changed file you answer Enter or `y` (replace, no backup), `n` (keep yours), `d` (see the diff first) or `b` (back it up, then replace).

### Updating from a version before 5.4.1

An instance made before 5.4.1 runs its first update with its own old `brainia-update.sh`, whose file list still includes `.gitignore`, `vault/fronts/people/README.md` and `06-templates/people-profile-template.md`, and whose `--force` prints "Validator not found". So replace the script itself first, then update as usual. Do not ask the agent yet: the old skill adds the original COG repository under the name `upstream`, and fetching from it would not find the new script.

Each block below does one thing, so paste only the ones for your case. First see where `upstream` points (this only reads):

```bash
git remote get-url upstream
```

**1. It prints a fork you keep on purpose.** Do not repoint it, and do not write `.brainia-update.local` yet (if you already did, delete the `BRAINIA_REMOTE_*` lines it holds for now). First read the fork's version, which only reads. If the fork keeps brainia at its root, use `upstream/main:BRAINIA-VERSION`:

```bash
git fetch upstream main
git show upstream/main:brainia/BRAINIA-VERSION
```

**1a. It prints 5.4.1 or later.** The fork can serve the update. Tell the updater about it in `.brainia-update.local` (see the top of `brainia-update.sh`), with the fork's URL and its prefix (`brainia/`, or an empty string for a fork whose root is brainia), then take the new script from the fork (use your prefix in the path; the script replaces the old one only if the extraction worked) and update:

```bash
cat >> .brainia-update.local <<'EOF'
BRAINIA_REMOTE_URL="<your fork's URL>"
BRAINIA_REMOTE_PATH_PREFIX="brainia/"
EOF
git show upstream/main:brainia/brainia-update.sh > brainia-update.sh.new \
  && mv brainia-update.sh.new brainia-update.sh || rm -f brainia-update.sh.new
bash brainia-update.sh --force      # or `bash brainia-update.sh` for file by file
```

**1b. It prints an older version, or either command failed** (the fork has no brainia, or no `main`). The fork cannot serve this update, and using it would give you the old script and overwrite your starters. Run this one update from buistack instead, without touching `upstream` and with no `.brainia-update.local`: it takes the script from buistack with a one-off fetch, then updates through a second remote named `buistack` that it adds.

```bash
git fetch https://github.com/builes-carlos/buistack.git main
git show FETCH_HEAD:brainia/brainia-update.sh > brainia-update.sh.new \
  && mv brainia-update.sh.new brainia-update.sh || rm -f brainia-update.sh.new
BRAINIA_REMOTE_NAME=buistack BRAINIA_REMOTE_URL=https://github.com/builes-carlos/buistack.git \
  BRAINIA_REMOTE_PATH_PREFIX=brainia/ bash brainia-update.sh --force
```

Until the fork is current, write a `.brainia-update.local` pointing at buistack, so a later plain `bash brainia-update.sh` or `/update-brainia` updates from buistack (the script also refuses to apply an upstream whose version is older than yours, and says so):

```bash
cat >> .brainia-update.local <<'EOF'
BRAINIA_REMOTE_NAME="buistack"
BRAINIA_REMOTE_URL="https://github.com/builes-carlos/buistack.git"
BRAINIA_REMOTE_PATH_PREFIX="brainia/"
EOF
```

The lines are appended, so what you already had in the file stays, and a later line wins over an earlier one: once the fork is current, delete these three lines to go back to it.

Then bring your fork up to date with buistack's `brainia/` folder, and once it holds 5.4.1 or later replace that file with the one of case 1a and, if you want, `git remote remove buistack`.

**2. It prints "No such remote".** Add buistack:

```bash
git remote add upstream https://github.com/builes-carlos/buistack.git
```

**3. It prints another URL that you do not keep on purpose** (the COG repository, for example). Repoint it:

```bash
git remote set-url upstream https://github.com/builes-carlos/buistack.git
```

**4. It already prints `https://github.com/builes-carlos/buistack.git`.** Change nothing.

**For cases 2, 3 and 4,** get the new script. It is written to a temporary file and replaces the old one only if the extraction worked, so a failed fetch leaves your current script as it was:

```bash
git fetch upstream main
git show upstream/main:brainia/brainia-update.sh > brainia-update.sh.new \
  && mv brainia-update.sh.new brainia-update.sh || rm -f brainia-update.sh.new
```

**Then, in every case,** update as usual:

```bash
bash brainia-update.sh --force      # or `bash brainia-update.sh` for file by file
```

If you already updated with the old script, those three files were overwritten and the originals are beside them as `.backup-<timestamp>`. Restore them from the oldest backup of each, because if the old script ran more than once the newer backups already hold overwritten content:

```bash
ts=$(date +%Y%m%d-%H%M%S)
for f in .gitignore vault/fronts/people/README.md 06-templates/people-profile-template.md; do
  cp "$f" "$f.pre-restore-$ts"
  cp "$(ls -1 "$f".backup-* | head -n 1)" "$f"
done
```

Each file as it is now is first kept as `<file>.pre-restore-<timestamp>`, so nothing you wrote after the old update is lost.

### What Gets Updated vs What Doesn't

| Updated (framework files) | Never touched (your content) |
|---|---|
| Skills (`.claude/skills/`, `.kiro/powers/`, `.gemini/`) | `vault/me/` (profile, briefs, check-ins, mentorship) |
| Docs (`README.md`, `SETUP.md`, `AGENTS.md`, etc.) | `vault/inbox/` (unclassified notes) |
| Scripts (`brainia-update.sh`), hooks (`hooks/`) | `vault/projects/` (project folders) |
| Config (`.claude-plugin/plugin.json`, `marketplace-entry.json`) | `vault/cross/` (several projects) |
| Version (`BRAINIA-VERSION`) | `vault/fronts/` (loose topics per life domain) |
| | `vault/map.md` (your project map) |
| | `06-templates/` (your templates) |
| | `.gitignore` (you edit it) |

The `vault/` skeleton, `06-templates/`, `.gitignore`, `TO-DO.md` and `.github/FUNDING.yml` are **starters**: `install.py --instance` copies them once into a new instance, and from then on they are yours, so an update never touches them. A change to a starter in a new release therefore reaches new instances only; an existing instance keeps what it has.

### Checking Your Version

```bash
cat BRAINIA-VERSION
# or ask any agent: "What version of brainia am I running?"
```

## Getting Help

- **Brainia issues:** https://github.com/builes-carlos/buistack/issues
- **COG engine (upstream):** [issues](https://github.com/huytieu/COG-second-brain/issues) · [discussions](https://github.com/huytieu/COG-second-brain/discussions) — for the engine underneath, not for Brainia itself
- **Updates:** Watch this repo for improvements

## Next Steps

Once you're comfortable:

1. ✅ Use Brainia daily for 2 weeks to build the habit
2. ✅ Customize skills to match your workflow
3. ✅ Set up Git backup to your own GitHub
4. ✅ Try iCloud sync for multi-device access
5. ✅ Explore knowledge consolidation features
6. ✅ Share your improvements with the community

---

**Welcome to Brainia!** Your agentic second brain is ready to learn and evolve with you—powered by whichever AI agent you choose.
