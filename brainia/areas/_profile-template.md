---
profile_id: my-profile
area_id: my-area
description: One sentence on the working context inside the area that this profile describes.
---

# Profile: My Profile

> Copy this file to `.framework/areas/<area_id>/profiles/<profile_id>.md`, then add `<profile_id>` to the
> `profiles` list in `.framework/areas/<area_id>.md`. The file name without `.md` must equal the entry in
> that list: `.framework/scripts/validate-agent-surface.sh` fails a declared profile that has no file and a
> file in `.framework/areas/<area_id>/profiles/` that no pack declares.

A profile is a sub-context inside one area, for example one kind of project the area covers.
It is optional, it is reachable only while its area is active, and it is never a gate or a
prerequisite: a person with no profile gets the same skills and the same vault. No shipped
area declares any.

## Frontmatter

| Field | Meaning |
|---|---|
| `profile_id` | The file name without `.md`, kebab-case. |
| `area_id` | The area that owns this profile; the pack file name without `.md`. |
| `description` | One sentence on when this profile applies. |

## Sections

Keep only the sections that say something.

- **Applies when**: what the person is doing inside the area that makes this profile the right one.
- **Leans on**: the existing skills, vault folders and entities that matter most in this context, in the order a recommendation should favour them. Link to them; do not copy their content.
- **Watch for**: the traps and routines specific to this context that a recommendation should surface.
- **Out of scope**: what this profile leaves to other areas or to an external tool named in the pack's `methodology`.

## What a profile never does

- It does not add skills. A skill belongs in the area's `skills` list, staged under `.framework/areas/<area_id>/skills/`.
- It does not ask what the person does for a living, and nothing in the core detects it.
- It does not hold personal facts. Those go to the vault with a source citation, as `AGENTS.md` describes.
