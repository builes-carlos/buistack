# Contributing to brainia

Brainia is the operating system of one person's life: capture, consolidate and recall, with
areas for life domains and projects for units of work. A change belongs here when it serves
that. Execution machinery for any domain belongs to an external tool an area points at (code is
devaing's), not to brainia.

## What exists

Paths in this file are those of the source folder, `brainia/`. An instance keeps `.claude/`,
`AGENTS.md` and `CLAUDE.md` at its root; the installer and the updater put `vault/X` at `X`,
`06-templates/X` at `templates/X` and everything else at `.framework/X`. Text in shipped files
names the installed paths.

- Skills in `.claude/skills/<name>/SKILL.md`: onboarding, braindump, weekly-checkin,
  knowledge-consolidation, url-dump, scout, meeting-transcript, area-sync, update-brainia.
- One agent, `people-updater`, in `.claude/agents/`.
- Area packs in `areas/<id>.md`, from `areas/_template.md`. An area may own staged skills in
  `areas/<id>/skills/` and local profiles in `areas/<id>/profiles/`
  (`areas/_profile-template.md`); none ships today.
- Always-loaded rules in `AGENTS.md` and `CLAUDE.md`; on-demand reading in `docs/`.
- Scripts in `scripts/` (`area.py`, `migrate_areas.py`, `migrate_layout.py`, `validate-agent-surface.sh`, `check_framework_files.py`,
  `check_version_bump.py`, `layout.py`, `fileops.py`, `session_capture.py`), the installer `install.py`, the updater `brainia-update.sh`, and the
  hooks in `hooks/` (the vault-write guard) and `global-hooks/` (see its README).
- Tests in `hooks/test_*.py`.

## Rules for a skill or agent

- Frontmatter has `name` and `description`; keep the description to one sentence. The gate caps
  all announced skill and agent descriptions together, so a long one costs every session.
- Obey the rules in `AGENTS.md`: the routing rule, source citations, entities, privacy and the
  write boundary. A skill states what it produces and where, not a prescribed route where the
  order does not matter.
- A new command appears in `docs/commands.md` and in the plugin manifest; the validator checks
  that they agree.
- Keep `AGENTS.md` and `CLAUDE.md` within the gate's word cap; detail goes in `docs/`.

## Writing rules

English, plain and direct. Say what and why. No capitalised emphasis words, no marketing tone,
no emoji, no em dashes. Vault links are plain markdown links. Dates come from the system clock.
A client's or patient's real name never enters the vault or an example.

## Before you open a change

Run these from the repository root with an empty home, so nothing touches a real `~/.claude`:

    HOME=$(mktemp -d) python3 devaing/scripts/gate/doc_lint.py
    cd brainia
    bash scripts/validate-agent-surface.sh
    HOME=$(mktemp -d) python3 -m unittest discover -s hooks
    python3 scripts/check_framework_files.py
    python3 scripts/check_version_bump.py <base-commit>

The gate runs the same checks, plus the manifest parse, the context footprint caps and the
no-compiled-files and no-byte-order-mark checks.

- `validate-agent-surface.sh` checks the manifests, shipped skills, docs and area packs against
  each other, including that every declared profile has its file and no profile file is orphaned.
- `check_framework_files.py` fails when `FRAMEWORK_FILES` in `brainia-update.sh` and the tracked
  files disagree. A new file goes in `FRAMEWORK_FILES` or is classified as not delivered; a
  removed one moves to `RETIRED_FILES`.
- A behavior change comes with a test in `hooks/`.

## Version bump

Any change to a file a new instance receives needs a higher `BRAINIA-VERSION`, because instances
tell releases apart by it. Bump `BRAINIA-VERSION`, `.claude-plugin/plugin.json` and
`marketplace-entry.json` together and add a `CHANGELOG.md` entry. Retiring or removing a command,
skill or agent is a breaking change, so a major bump; added or retired behavior that keeps
commands is a minor bump; a fix is a patch. Old changelog entries are history and are not edited.

## Ideas from other projects

Other projects may be cited as inspiration, never as a source. Do not copy their text, skills or
code. State the behavior you want in your own terms, then write it from that statement without
opening the original while you write. Where derived text remains, its copyright and license
notice stays in `LICENSE`.
