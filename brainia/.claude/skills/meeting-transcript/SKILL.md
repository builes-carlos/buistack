---
name: meeting-transcript
description: Turn a meeting transcript or rough notes into a filtered note of decisions, action items and themes, then update the people involved.
area: all
integrations: []
---

# Meeting transcript

Paths are from the instance root. In a light vault (no `BRAINIA-VERSION` file in the instance root, nor in its `.framework/`) notes are under `vault/` and templates in `06-templates/`.

Turn a transcript or rough meeting notes into a structured note, then update the people involved. Use `assistant_name` from `me/MY-PROFILE.md` as your name (Brainia by default); a missing profile never blocks you.

## Intake

Take the text or file the person gives you. First decide whether it is a meeting or really a braindump (if the latter, continue with `/braindump`). Route with the rule in `AGENTS.md` using `map.md`: project to `projects/<slug>/`, life domain to `areas/<area>/`, several projects to `cross/`, unclear to `inbox/`. Read recent notes of that project or area for context. Match participants against `entities.md` by name or alias; link to the canonical note and propose new entity notes, waiting for a yes. Use integrations (code hosting, task tools) only if active in `me/MY-INTEGRATIONS.md`; otherwise skip silently. Never fabricate attendees, durations or deadlines.

## Filter

Drop side conversations, technical difficulties, abandoned thoughts, small talk, interruptions and inaudible bits. Keep everything else: decisions, action items, problem solving, planning, insights, concerns, substantive discussion. A long transcript may be split and swept by a delegate per harnessing doctrine (MarcoPolo if installed), otherwise process it inline in order: extract, then dynamics, then context.

## Extract

- Decisions with rationale, owner, timing and impact.
- Action items with owner, deadline, dependencies and success criterion.
- Key quotes, short.
- Unresolved issues with blockers and a proposed next step.
- Themes that had substantial discussion.
- A short read on dynamics (participation, how decisions were made, efficiency, tension), from observable patterns only and neutral in wording.

Connect decisions to existing priorities from the related notes. Flag, rather than invent: contradictory or suspicious statements, decisions with no rationale, actions without owner or deadline, incomplete information. State confidence. Tell the person at once about urgent action items.

## Write

File: `meeting-YYYY-MM-DD-<slug>.md` in the routed folder; dates and times come from the system clock. Frontmatter (valid YAML, strings quoted): `type: meeting-transcript`, `domain`, `project` (if any), `date`, `created`, `meeting_type` (1-on-1|team-meeting|planning|review|other), `participants`, `duration`, `content_filtered: true`, `accuracy_verified` (true|false|pending), `action_items_count`, `decisions_count`, `tags`, `status` (processed|needs-follow-up|action-required).

Sections: overview (date, participants and roles, purpose, duration, type); decisions; action items; themes; unresolved issues; dynamics. Action items are `- [ ] text 📅 YYYY-MM-DD` lines, also appended to the project's `todo.md`. Cite durable facts as `[Source: [note](path) | YYYY-MM-DD | confidence: high|medium|low]`.

## Privacy

Never record a third party's health, family or other sensitive details, in the notes, the key quotes or the participants list. In a personal meeting (a 1-on-1 about career, health or family) keep only what concerns the person and the work. Clients and patients appear by alias only, in the text, the quotes, the participants and the file name. Observations about people are neutral and work-related.

## People

For each participant with new, evidenced observations, hand them to the `people-updater` agent (`.claude/agents/people-updater.md`), which updates the canonical people note in `areas/people/`. For someone with no note who appears in more than one, it returns a proposal: show it to the person, and send it back to be created only on their yes. In a light vault, show the changes to an existing note too and wait for a yes. If the agent is not available there, write the proposal in your reply instead.

## Close

Confirm the path written, say briefly what the meeting settled and what is still open, and suggest a next step when one is useful.
