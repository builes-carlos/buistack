---
name: onboarding
description: First-run setup for Brainia. Builds the profile, resolves life fronts from the filesystem, records integrations, scaffolds projects and interviews a project into the vault.
front: all
integrations: []
---

# Onboarding

Run once at the start, and again to change the profile or add a project. Triggers: `/onboarding`, "setup brainia", "get started", "setup my profile", "organize my business", "interview me". Other skills suggest it when they find no profile. It should feel like a conversation, not a form. A light vault (no `BRAINIA-VERSION` beside `vault/`) uses only "Project interview" below.

## How to talk

- Open with one invitation and ask for the minimum. No numbered menus and no option lists. Never ask again what was already said; one sentence may hold a name, projects and tools, so parse it and confirm your reading instead of re-asking.
- Required: the person's name. Interests are optional and never block. Ask at most one combined follow-up for a missing required item; never chase optional ones.
- Never ask what the person does for a living, and never gate or reduce features by occupation. Store an occupation only if they volunteer it, as free text. Vary the examples you give so they are not all software or product roles.
- Confirm what you captured in a line, ask what to call the assistant (default Brainia), proceed on "looks good" and apply corrections without confirming again.
- If a profile exists, do not overwrite it and do not show a menu: ask one open question about what to change, edit only that, keep the rest. If they start fresh, first archive the old one to `vault/me/archive/MY-PROFILE-YYYY-MM-DD.md`.

## Steps

0. On Claude Code, first run `python install.py` from the instance. It installs the machine-global bulk-extraction guard, is idempotent, and reports each part as ok, written, updated, stale or obstructed. If obstructed (for example an invalid `settings.json`), say so and continue without the guard.
1. Resolve fronts from the filesystem. List the sibling folders of the brain at the container root, skipping dotfiles. The brain is the sibling that holds `vault/` and `.claude/skills/`, identified by contents and never by name; it is not a front. Every other sibling is a front, odd names included: do not filter by judgment. Match each against `front_id` and `aliases` in `fronts/*.md`, case-insensitively; a folder with no pack is still a front, never "unconfigured". Show the detected set for correction, not approval, and store it as `active_fronts`.
   - A pack's `skills`: offer them, never activate unasked and never for an inactive front (activating means copying into `.claude/skills/`).
   - A pack's `methodology`: check whether the external tool exists, report, never install; say where to get it if missing.
   - A pack's `profiles`: never surfaced or required.
   - If an active front declares `reads_back`, say that `/front-sync` reports on it read-only and offer to run it once; never run it unasked.
2. Integrations. If active packs declare `integrations`, ask which the person uses and whether there are others; otherwise ask one open, optional question. Write `vault/me/MY-INTEGRATIONS.md` (`type: integrations`, `created`, `tags`) with an Active section (service and how Brainia uses it) and a Disabled section (declined or unmentioned, and ElevenLabs unless requested). Moving a line between them changes behavior.
3. Profile files in `vault/me/`:
   - `MY-PROFILE.md`: frontmatter `type: profile`, `created`, `onboarding_completed: true`, `assistant_name`, `active_fronts`, `tags`. Body: name, occupation only if volunteered, active fronts, created date, assistant name, active projects as links to their hub notes (or a line saying none yet), related files, free notes.
   - `MY-INTERESTS.md` only if they named interests: `type: interests`, `created`, `tags`, the topics, and sources if given.
4. Per project: `vault/projects/<slug>/<Project Name>.md` as the hub, named after the project (never README or index), from `06-templates/project-hub-template.md`; `todo.md` from `06-templates/todo-template.md` with plain `- [ ]`; flat typed notes as they come (`process-`, `context-`, `analysis-YYYY-MM-DD-`, `braindump-`, `url-`, `meeting-`, `research-`); and one new row in `vault/map.md` with slug, working folders, relationship and vault location. `vault/map.md` and `vault/entities.md` already exist; never recreate them.
5. Scaffold what is missing: `vault/me/` with `daily/checkins/` and `timeline/`; `vault/inbox/`, `vault/projects/`, `vault/cross/`, `vault/fronts/people/`; `06-templates/`. Create `vault/me/mentorship/` only if the person asks for the mentor (it is opt-in; the charter and threads ship as starters and light mode never has them). Never create the pre-5.0 numbered folders, and no folder only a retired feature used. `vault/fronts/<front_id>/` appears only when its first topic does.
6. Write `vault/inbox/WELCOME-TO-BRAINIA.md` (`type: guide`, `created`, `tags`), replacing the shipped starter. It greets the person by name and assistant name; links the profile files; lists the commands (`/braindump`, `/weekly-checkin`, `/knowledge-consolidation`, `/url-dump`, `/scout`, `/meeting-transcript`, `/front-sync`, `/update-brainia`); has one block per active front (pack skills and methodology status, and pack-less fronts listed like any other); summarizes integrations and projects; gives a quick start (a braindump, then a weekly review); says how the profile is used; and says how to update (`/update-brainia`, `bash brainia-update.sh --check`, `cat BRAINIA-VERSION`, personal content never touched). It may be archived once they are comfortable. Preferences are plain notes the person can edit.
7. Wrap up: say what you created and suggest one or two next actions, no menu.

If a folder cannot be created, say which and give the manual steps, then continue. If the person leaves midway, save a partial profile marked incomplete and resume from the last finished step next time.

## Project interview

Used from step 4, on "organize my business" or "interview me", and in light mode. It works inline and needs no other skill.

Ask one open question at a time, starting with what the project is and who it serves. Follow each branch to its end: how it is done, what limits it, where it stands, where the records are, what worries them. Skip branches they say do not apply, offer no option lists, and stop when they say enough, saying what remains open.

Write as you go: `process-<slug>.md`, `context-<slug>.md`, `analysis-YYYY-MM-DD-<slug>.md`, the hub linking them with state and sources, every action as `- [ ]` in `todo.md`, and a `vault/map.md` row. Sources are pointers, never copies: cite a folder or a generic description, never a file name that identifies a person, and reference but do not open anything outside the folder you were given. Look each person, organization or client up in `vault/entities.md` by name or alias; link it if found, and if not, propose the note and write it only on a yes. A client's or patient's real name becomes an alias and never appears in notes, paths or the index. Record no sensitive third-party data. Finish with a two-line confirmation and do not interview again.

## Done means

A profile with `active_fronts` and `assistant_name`; the integrations file; fronts resolved from the filesystem and confirmed, pack-less ones included; project hubs created; the welcome note present; the person knows what to do next, was never asked their occupation, and lost no feature because of it.
