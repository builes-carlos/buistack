---
profile_id: my-profile
front_id: my-front
description: One sentence on the working context inside the front that this profile describes.
---

# Profile: My Profile

> Copy this file to `fronts/<front_id>/profiles/<profile_id>.md`, then add `<profile_id>` to the
> `profiles` list in `fronts/<front_id>.md`. The file name without `.md` must equal the entry in
> that list: `scripts/validate-agent-surface.sh` fails a declared profile that has no file and a
> file in `fronts/<front_id>/profiles/` that no pack declares.

A profile is a sub-context inside one front, for example one kind of project the front covers.
It is optional, it is reachable only while its front is active, and it is never a gate or a
prerequisite: a person with no profile gets the same skills and the same vault. No shipped
front declares any.

## Frontmatter

| Field | Meaning |
|---|---|
| `profile_id` | The file name without `.md`, kebab-case. |
| `front_id` | The front that owns this profile; the pack file name without `.md`. |
| `description` | One sentence on when this profile applies. |

## Sections

Keep only the sections that say something.

- **Applies when**: what the person is doing inside the front that makes this profile the right one.
- **Leans on**: the existing skills, vault folders and entities that matter most in this context, in the order a recommendation should favour them. Link to them; do not copy their content.
- **Watch for**: the traps and routines specific to this context that a recommendation should surface.
- **Out of scope**: what this profile leaves to other fronts or to an external tool named in the pack's `methodology`.

## What a profile never does

- It does not add skills. A skill belongs in the front's `skills` list, staged under `fronts/<front_id>/skills/`.
- It does not ask what the person does for a living, and nothing in the core detects it.
- It does not hold personal facts. Those go to the vault with a source citation, as `AGENTS.md` describes.
