# Configuration, updates and conventions

Read this when a task touches the user's profile files, front packs, updates, the task
format, or the assistant's name and integrations.

## Assistant identity

The product is **Brainia**. The user names their assistant during onboarding. Read `assistant_name` from `vault/me/MY-PROFILE.md` and use it as your own name when you greet the user, sign off, or refer to yourself. If the field is absent, default to **Brainia**. The update section is `Keeping brainia Updated`, in `README.md` and `SETUP.md`.

## Integration Preferences

Before using any external integration in a skill, check `vault/me/MY-INTEGRATIONS.md`:

- **Active integrations**: Use normally.
- **Disabled integrations**: Skip silently. Do not attempt to call their tools, do not suggest setting them up, do not mention them in output.
- **Unknown integrations** (not listed in either section): Ask the user if they want to set it up. If they say no, add it to the Disabled section.

## Configuration

All configuration is stored as readable markdown files:
- `vault/me/MY-PROFILE.md` - Profile, active fronts and active projects
- `vault/me/MY-INTERESTS.md` - Topics the user cares about (optional)
- `vault/me/MY-INTEGRATIONS.md` - Active/disabled external service integrations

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
- `profiles` — optional sub-profiles inside that front; empty in every shipped pack

**The filesystem is the source of truth, not `fronts/`.** A sibling folder is a front whether or not a pack exists for it, and a front with no pack is never "unconfigured". The set is open and changes over time. A pack exists only when a front needs something declared: an external methodology, front-owned skills, front-local profiles, or a non-obvious `writes_to` mapping.

#### Delegation over ownership

When a front needs execution machinery, the pack names an external tool and Brainia hands off. The worked example is the software front: `fronts/code.md` delegates to **devaing** (<https://github.com/builes-carlos/buistack/tree/main/devaing>) and Brainia contains no development tooling. A methodology is always referenced by its public source, never by a local path that only exists on one machine. The handoff is two-way — Brainia reads the artifacts the external methodology already maintains (for devaing, each project's `CONTEXT.md` and `CHECKPOINTS.md`) at the moment it needs them, from the project's folder, and does not copy them into the vault. That is how execution feeds the brain without the brain owning execution.

#### Front-local profiles

A front may carry sub-profiles of its own under `fronts/<id>/profiles/<name>.md`, one per working context inside that front, declared in the pack's `profiles` field. They are reachable only when the front is active and are never a gate or a prerequisite. No shipped front declares any; add one with `fronts/_profile-template.md`.

Two packs ship with content: `fronts/code.md` delegates to **devaing** (<https://github.com/builes-carlos/buistack/tree/main/devaing>) and reads each project's `CONTEXT.md` and `CHECKPOINTS.md` live from the project's folder; `fronts/work.md` is a life domain with no skills of its own. Write your own from `fronts/_template.md`, and a front-local profile from `fronts/_profile-template.md`.

## Version & Updates

brainia tracks its version in `BRAINIA-VERSION` (read it with `cat BRAINIA-VERSION`). To check for updates:
- Run `/update-brainia` in any supported agent
- Or use the shell script: `bash brainia-update.sh --check`
- Validate packaged agent surfaces with `bash scripts/validate-agent-surface.sh`

Updates only touch framework files (skills, docs, scripts) — your personal content is never modified. Starters (the `vault/` skeleton, `06-templates/`, `.gitignore`) are copied once into a new instance and are yours from then on, so a change to one reaches new instances only.

---

## Task Format

Pending work lives in `todo.md`, one per project or front, with plain `- [ ]` checkboxes. Skills that generate tasks use the [Obsidian Tasks emoji format](https://publish.obsidian.md/tasks/Reference/Task+Formats/Tasks+Emoji+Format) (optional viewer; the format stays plain text):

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
- **Task format:** Plain `- [ ]` checkboxes; tasks a skill generates add an emoji due date, which Obsidian Tasks can query if you use it
