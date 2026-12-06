# Brainia Onboarding Playbook

## Goal
Welcome the user and create their Brainia profile through natural conversation.

## Design Principle
Ask open-ended questions, not option menus. Infer what you can. Never ask redundant questions.

## Steps

### 1. Check for Existing Profile
- Look for `vault/me/MY-PROFILE.md`
- If exists: Ask "What would you like to update? Just tell me what needs changing."
- If not: Proceed with setup below

### 2. Single Open-Ended Prompt
```
Welcome to Brainia - your self-evolving second brain!

Tell me a bit about yourself - your name, what you do, and what topics you're most interested in staying sharp on. Feel free to share as much or as little as you'd like.
```

### 3. Extract from Response
Required: **Name**, **Interests** (2-3 minimum)
Optional (only if mentioned): **Occupation** (free text, never gates anything), News Sources, Projects, Competitive Watchlist
Active Fronts: auto-detected, never asked - scan sibling folders next to `Brain/` and match them against `fronts/*.md`, then store as `active_fronts`

### 4. Follow-Up (Only If Needed)
Only ask ONE follow-up if required fields are missing. Never ask about optional fields.

### 5. Ask About Agent Mode
During confirmation, ask:
- **Solo** (default): Handle everything directly in the conversation
- **Team**: Delegate to specialist sub-agents for deeper results

### 6. Confirm and Create
Show summary, wait for confirmation, then create:

**`vault/me/MY-PROFILE.md`** with frontmatter:
```yaml
type: profile
created: YYYY-MM-DD
onboarding_completed: true
agent_mode: solo
tags: ["#profile", "#config", "#brainia"]
```
Include: Name, Occupation (if shared), Active Fronts, Profile Created date, Agent Mode setting, Active Projects (if any)

**`vault/me/MY-INTERESTS.md`** with topics and preferred sources

**`vault/me/COMPETITIVE-WATCHLIST.md`** (only if they mentioned competitors)

**`vault/projects/[project-slug]/[Project Name].md`** (hub note, named after the project) for each mentioned project, plus a row for it in `vault/map.md` (slug, working folders, relationship, vault path)

### 7. Create Directory Structure
```
vault/me/ (daily/briefs/ + checkins/, mentorship/), vault/inbox/, vault/projects/, vault/cross/, vault/fronts/ (people/), vault/map.md, 06-templates/
```
Never create the numbered folders of the pre-5.0 layout. `vault/fronts/<front>/` appears with the first topic for that front.

### 8. Create Welcome Guide
Generate `vault/inbox/WELCOME-TO-BRAINIA.md` with quick start instructions.

### 9. Wrap Up
Suggest a natural next action (braindump or daily brief). No numbered menus.
