---
name: braindump
description: Capture raw thoughts into a filed, lightly analyzed note. Use for "braindump", "get this out of my head", "write down ideas".
area: all
integrations: []
---

# Braindump

Paths are from the instance root. In a light vault (no `BRAINIA-VERSION` file in the instance root, nor in its `.framework/`) notes are under `vault/` and templates in `06-templates/`.

Take unstructured thoughts (typed, rambling, dictated) and file them with the least friction possible. Use the name in `assistant_name` from `me/MY-PROFILE.md` as your own, Brainia by default. If the profile is missing, offer `/onboarding` once and carry on with generic defaults.

## Capture

Ask one open question and collect the text without judging or filtering it. The raw text is kept as the person wrote it, not summarized away or edited, with two exceptions: a client's or patient's real name is replaced by its alias, and a third party's sensitive details (health, family, finances) are left out.

## Route

Apply the routing rule from `AGENTS.md`: a project listed in `map.md` goes to `projects/<slug>/`, a life domain to `areas/<area>/`, several projects to `cross/`, anything unclear to `inbox/`. Create the folder on first use. If the person has projects, offer them as the choice. When classification confidence is low, or two readings of the text conflict, or context is missing, ask one question rather than guess; otherwise decide and say where it went. Use life-domain names for `domain` (personal, professional, project-specific, mixed), not job vocabulary.

## Analyze

From the text only, extract: 3 to 5 themes, supporting ideas, questions raised, decisions being weighed, action items, key insights with the evidence for each, links to earlier notes (look in the vault for related braindumps, projects and knowledge notes), tone and energy, a sensitivity level, and a stated confidence for the classification and the analysis. A wide sweep of the vault for connections may be delegated per harnessing doctrine (MarcoPolo if harnessing is installed), otherwise do it inline.

## Write

File: `braindump-YYYY-MM-DD-HHMM-<slug>.md` in the routed folder. Take date and time from the system clock (`date`), never invent them.

Frontmatter (valid YAML, strings double-quoted, arrays of quoted strings): `type: braindump`, `domain`, `project` (only for a project), `date`, `created`, `themes`, `tags`, `status: captured`, `energy_level`, `emotional_tone`, `confidence`. `/knowledge-consolidation` later flips the status to `consolidated`.

Body sections: raw thoughts; analysis (themes, ideas, questions, decisions); insights and implications; action items; connections; classification reasoning and privacy level; confidence notes. Action items are task lines, `- [ ] text 📅 YYYY-MM-DD`, split by horizon: about 24 to 48 hours and about 1 to 2 weeks, with dates computed from today. When the note is routed to a project, append the same items to that project's `todo.md`. Facts that go beyond the person's own words carry the inline citation `[Source: [note](path) | YYYY-MM-DD | confidence: high|medium|low]`.

## Privacy and entities

- Flag sensitive content (health, money, third parties) about the person with a privacy level and never quote it into instruction files; a third party's sensitive details are not recorded at all. Clients and patients appear by alias only; a real name never enters the vault, not even in the file name. Store no sensitive data about third parties.
- Look people and organizations up in `entities.md` by name or alias before treating them as new, and link to the canonical note rather than creating another. Propose any new entity note and wait for a yes.
- When a person is mentioned repeatedly or with new facts, hand the observation to the `people-updater` agent (`.claude/agents/people-updater.md`) to update their people note. Someone with no note gets one only when they appear in more than one note and the person says yes. In a light vault there may be no agent to run: write the proposed update in your reply, and apply it only after the person confirms.

## Close

Confirm the path written, say briefly what the note captured, and suggest a next step when one is useful, for example looking for patterns across braindumps, `/weekly-checkin`, or `/knowledge-consolidation`. In a light vault those commands may not exist; suggest only what the instance has.
