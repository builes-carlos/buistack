# Brainia Weekly Check-in Playbook

## Goal
Comprehensive weekly review integrating insights across all domains with pattern recognition.

## Pre-Flight
1. Read `vault/me/MY-PROFILE.md` for name, role, projects, agent_mode
2. Scan recent content from the past week:
   - `vault/projects/*/` (each project listed in `vault/map.md`) and `vault/fronts/*/` (each life domain): reading only one of them reports "nothing new" without an error
   - `vault/cross/` and `vault/inbox/` (several projects, unsorted)
   - `vault/me/daily/briefs/` (daily briefs from this week)

## Steps

### 1. Gather Context
Read all braindumps, briefs, and notes from the past 7 days.

### 2. Guide Reflection
Ask the user conversational reflection questions:
- How was your week overall? (energy, mood, productivity)
- What went well? What was challenging?
- Any breakthroughs or insights?

### 3. Domain Review
For each active domain, summarize:
- **Personal**: Wellness, growth, personal goals
- **Professional**: Accomplishments, challenges, learnings
- **Projects** (each): Progress, blockers, next steps

### 4. Pattern Recognition
Identify patterns across the week:
- Recurring themes across braindumps
- Cross-domain connections
- Energy and productivity patterns
- Evolving priorities

### 5. Forward Planning
Help set priorities for next week:
- Top 3 priorities
- Action items with dates: `- [ ] Task 📅 YYYY-MM-DD`
- Carry-over items from this week

### 6. Generate Check-in
Save to `vault/me/daily/checkins/weekly-checkin-YYYY-MM-DD.md` with:
```yaml
type: weekly-checkin
created: YYYY-MM-DD
week_rating: N/10
domains_reviewed: [list]
tags: ["#weekly-checkin", "#reflection"]
```
