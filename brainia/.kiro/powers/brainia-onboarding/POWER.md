---
name: "brainia-onboarding"
displayName: "Brainia Onboarding"
description: "Personalize Brainia second brain for your workflow - creates profile, interests, and watchlist files with guided setup"
keywords: ["onboarding", "setup Brainia", "setup profile", "get started", "configure Brainia", "personalize", "my profile"]
---

# Brainia Onboarding Power

Welcome new users and collect essential information to personalize their Brainia second brain experience.

## When This Power Activates

- User mentions "onboarding", "setup", or "get started"
- User is new and hasn't completed onboarding yet
- User wants to update their profile or add new projects

## Core Principle: Smart, Low-Friction Onboarding

**The onboarding MUST feel like a natural conversation, NOT a form.**

- Ask open-ended questions, never numbered option lists
- Ask as few questions as possible - infer from natural responses
- Never ask redundant questions - if info was already given, don't re-ask
- Parse intelligently - extract name, occupation (if mentioned), interests, projects, watchlist from a single paragraph if the user provides them
- Occupation is optional free text only - never ask for it, never gate skills or recommendations on it
- Confirm your interpretation rather than asking the question fresh

## Onboarding Steps

### 1. Check for Existing Profile

Look for `vault/me/MY-PROFILE.md` in the vault:
- If exists: Ask "What would you like to update? Just tell me what needs changing." (no numbered menus)
- If not found: Proceed with full onboarding

### 2. Single Open-Ended Prompt

Instead of asking 6 sequential questions, start with ONE open-ended message:

```
Welcome to Brainia - your self-evolving second brain!

Tell me a bit about yourself - your name, what you do, and what topics you're most interested in staying sharp on. Feel free to share as much or as little as you'd like.
```

### 3. Intelligent Extraction

From the user's response, extract:
- **Name** (required) - from self-introduction patterns
- **Occupation** (optional) - from job/activity mentions, only if shared; never required, never gates anything
- **Interests** (required, 2-3 minimum) - from topic mentions, also infer from context shared
- **News Sources** (optional) - from source mentions, skip if not mentioned
- **Projects** (optional) - from project mentions, skip if not mentioned
- **Competitive Watch** (optional) - from company/person mentions, skip if not mentioned
- **Active Fronts** (auto-detected) - never asked as a question; scan the sibling folders next to `Brain/` and match them against `fronts/*.md`, then store the result as `active_fronts`

### 4. Smart Follow-Up (Only If Needed)

Only ask a follow-up if required fields (name, interests) are missing. Ask ONE question covering all gaps. Never ask about optional fields the user didn't mention.

### 5. Confirm and Create

Show a brief summary of what was captured. Also ask about agent mode:
- **Solo mode** (default): Handle everything in a single conversation
- **Agent team mode**: Delegate to specialist sub-agents for deeper results (works best with Claude Code)

Default to `solo` if user doesn't express a preference. Store as `agent_mode: solo|team` in MY-PROFILE.md frontmatter.

### 6. Generate Profile Documents

Create these markdown files:

**`vault/me/MY-PROFILE.md`** - Basic profile with name, occupation (if shared), active fronts, active projects
**`vault/me/MY-INTERESTS.md`** - Topics and preferred news sources
**`vault/me/COMPETITIVE-WATCHLIST.md`** - Only if they mentioned competitors
**`vault/projects/[project-slug]/[Project Name].md`** (hub note, named after the project) - Only if they mentioned projects (and add a row for each to `vault/map.md`)

### 7. Create Directory Structure

```
vault/me/daily/briefs/, checkins/
vault/me/mentorship/
vault/inbox/
vault/projects/[project-slug]/
vault/cross/
vault/fronts/people/
vault/map.md
06-templates/
```

Never create the numbered folders of the pre-5.0 layout. `vault/fronts/<front>/` appears with the first topic for that front.

### 8. Generate Welcome Guide and Wrap Up

Create `vault/inbox/WELCOME-TO-BRAINIA.md` with quick start instructions. Suggest a natural next action (braindump or daily brief) without presenting a numbered menu.

Also mention that brainia can be kept up to date: "When new brainia versions are released, run `/update-brainia` or `bash brainia-update.sh` to safely update skills and docs without touching your personal content."

## Success Criteria

- MY-PROFILE.md created in vault/me/
- MY-INTERESTS.md created in vault/me/
- Project directories created if applicable
- Welcome guide created
- User understands next steps

## Configuration Philosophy

All configuration is stored as readable markdown files:
- Human-readable and editable
- Version controlled with Git
- Searchable in Obsidian
- Linkable from other notes

**Run this first** if you're new to Brainia.
