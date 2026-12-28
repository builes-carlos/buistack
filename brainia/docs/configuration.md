# Configuration, updates and conventions

Read this when a task touches the user's profile files, area packs, updates, the task
format, or the assistant's name and integrations.

## Assistant identity

The product is **Brainia**. The user names their assistant during onboarding. Read `assistant_name` from `me/MY-PROFILE.md` and use it as your own name when you greet the user, sign off, or refer to yourself. If the field is absent, default to **Brainia**. The update section is `Keeping brainia Updated`, in `README.md` and `SETUP.md`.

## Integration Preferences

Before using any external integration in a skill, check `me/MY-INTEGRATIONS.md`:

- **Active integrations**: Use normally.
- **Disabled integrations**: Skip silently. Do not attempt to call their tools, do not suggest setting them up, do not mention them in output.
- **Unknown integrations** (not listed in either section): Ask the user if they want to set it up. If they say no, add it to the Disabled section.

## Configuration

All configuration is stored as readable markdown files:
- `me/MY-PROFILE.md` - Profile, active areas and active projects
- `me/MY-INTERESTS.md` - Topics the user cares about (optional)
- `me/MY-INTEGRATIONS.md` - Active/disabled external service integrations

Edit these files anytime - changes take effect immediately.

### Area Packs

Brainia personalizes by **area**, never by job title. Area packs live in `.framework/areas/*.md`; the `areas/` folder at the root holds your notes.

#### Two rules that define the core

1. **The core never asks what the user does for a living.** Areas are detected from the filesystem — the sibling folders next to `Brain/`. There is no job-title taxonomy, no role questionnaire, and no reduced experience for someone whose work is not software. A nurse, a teacher and a staff engineer all get the same full core.
2. **The core contains no domain tooling.** Capture, synthesis and knowledge are core. Anything specific to one area belongs to that area: either as area-owned skills staged under `.framework/areas/<id>/skills/`, or delegated to an external tool the area points at. The core never grows a domain harness.

#### How area resolution works

1. During onboarding, a new person with no sibling folders is asked for their areas, and each one they name becomes a sibling folder. From then on, the sibling folders next to `Brain/` are matched against `area_id` and `aliases` in each area pack's YAML frontmatter.
2. The detected set is stored as `active_areas` in `me/MY-PROFILE.md` frontmatter.
3. When suggesting skills or workflows, order recommendations by the user's active areas. Never surface an area the user does not have.

It never gives less to someone whose work is not software. A nurse, a teacher and a staff engineer all get the same full core.

Areas are detected from the filesystem: the sibling folders next to `Brain/`. An area pack (`.framework/areas/<id>.md`) is optional and declares:
- `writes_to` — which vault paths this area's knowledge lands in
- `skills` — area-owned skills under `.framework/areas/<id>/skills/`, copied into `.claude/skills/` only on activation
- `methodology` — an external tool this area delegates execution to, plus how to detect it
- `reads_back` — artifacts Brainia reads live from the sibling folder and reports on with `area-sync`, never copying them into the vault
- `profiles` — optional sub-profiles inside that area; empty in every shipped pack

**The filesystem is the source of truth, not the packs.** A sibling folder is an area whether or not a pack exists for it, and an area with no pack is never "unconfigured". The set is open and changes over time. A pack exists only when an area needs something declared: an external methodology, area-owned skills, area-local profiles, or a non-obvious `writes_to` mapping.

#### Delegation over ownership

When an area needs execution machinery, the pack names an external tool and Brainia hands off. The worked example is the software area: `.framework/areas/code.md` delegates to **devaing** (<https://github.com/builes-carlos/buistack/tree/main/devaing>) and Brainia contains no development tooling. A methodology is always referenced by its public source, never by a local path that only exists on one machine. The handoff is two-way — Brainia reads the artifacts the external methodology already maintains (for devaing, each project's `CONTEXT.md` and `CHECKPOINTS.md`) at the moment it needs them, from the project's folder, and does not copy them into the vault. That is how execution feeds the brain without the brain owning execution.

#### Area-local profiles

An area may carry sub-profiles of its own under `.framework/areas/<id>/profiles/<name>.md`, one per working context inside that area, declared in the pack's `profiles` field. They are reachable only when the area is active and are never a gate or a prerequisite. No shipped area declares any; add one with `.framework/areas/_profile-template.md`.

Two packs ship with content: `.framework/areas/code.md` delegates to **devaing** (<https://github.com/builes-carlos/buistack/tree/main/devaing>) and reads each project's `CONTEXT.md` and `CHECKPOINTS.md` live from the project's folder; `.framework/areas/work.md` is a life domain with no skills of its own. Write your own from `.framework/areas/_template.md`, and an area-local profile from `.framework/areas/_profile-template.md`; a brain session does not write under `.framework/`, so add those files yourself or from a session opened elsewhere.

## Version & Updates

brainia tracks its version in `.framework/BRAINIA-VERSION` (read it with `cat .framework/BRAINIA-VERSION`). To check for updates:
- Run `/update-brainia` in any supported agent
- Or use the shell script: `bash .framework/brainia-update.sh --check`
- Validate packaged agent surfaces with `bash .framework/scripts/validate-agent-surface.sh`

Updates only touch framework files (skills, docs, scripts) — your personal content is never modified. Starters (the empty vault skeleton, `templates/`, `.gitignore`) are copied once into a new instance and are yours from then on, so a change to one reaches new instances only.

---

## Task Format

Pending work lives in `todo.md`, one per project or area, with plain `- [ ]` checkboxes. Skills that generate tasks use the [Obsidian Tasks emoji format](https://publish.obsidian.md/tasks/Reference/Task+Formats/Tasks+Emoji+Format) (the format stays plain text):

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
- **Task format:** Plain `- [ ]` checkboxes; tasks a skill generates add an emoji due date
