---
area_id: my-area
display_name: My Area
aliases: []
sibling: MyArea/
writes_to: []
methodology: none
reads_back: []
skills: []
profiles: []
integrations: []
---

# Area Pack: My Area

> Copy this file, rename it to `your-area-id.md`, and customize the sections below.
> The `area_id` must be lowercase with hyphens. `aliases` are container sibling folder names
> (case-insensitive) that should resolve to this area.

## Field reference

| Field | Meaning |
|---|---|
| `area_id` | Stable id, kebab-case (e.g. `code`). |
| `display_name` | Human name (e.g. `Code`). |
| `aliases` | Container sibling folder names that map to this area. |
| `sibling` | The container-relative folder this area owns (e.g. `Code/`). |
| `writes_to` | Vault paths this area's knowledge lands in (e.g. `areas/my-area/`). |
| `methodology` | External tool this area delegates execution to, or `none`. This is the area's one declaration of delegation: harnessing's area layer file (`structure/templates/area.md`) is not written alongside it, or only points here. Without brainia, that template is the declaration. |
| `reads_back` | Artifacts `area-sync` reports on, read-only, in the sibling folder. Brainia reads them live and never copies them into the vault. |
| `mines_durable` | Artifacts `area-sync` mines for durable findings (gotchas, litigated decisions) instead of state. Optional; empty means this area has nothing beyond the state report. |
| `skills` | Area-owned skills staged under `.framework/areas/<id>/skills/`. Empty for most areas. |
| `profiles` | Optional sub-profiles inside the area (see `.framework/areas/_profile-template.md`). |
| `integrations` | Integrations that only make sense for this area. |

## What an area is

An area is a **life domain** — the highest level at which the user organizes their life. It is
NOT a project and NOT a tool. `Brain/` itself is not an area; it is the engine that thinks
across all of them.

## The two core rules

1. **The core never asks what the user does for a living.** Areas are detected from the
   filesystem — the presence of a sibling folder next to `Brain/` — never from an onboarding
   question about job or role. A new sibling folder appearing is the model working as intended.
2. **The core contains no domain tooling.** An area that needs execution machinery (build,
   ship, review) points its `methodology` field at an external tool that already does that job.
   It never bundles one. Brainia reads back the artifacts that tool produces; it does not
   replace the tool.

## This directory is not the registry of areas

**The filesystem is the source of truth for which areas exist, not the packs in `.framework/areas/`.** A sibling
folder next to `Brain/` is an area whether or not a pack file for it exists here.

A pack file in `.framework/areas/` is **optional** — it exists only when an area needs something declared:
an external `methodology` to delegate to, area-owned `skills`, area-local `profiles`, or a
non-obvious `writes_to` mapping. An area with no pack file works fine and must never be treated
as unconfigured, unratified, or invalid.

The set of areas is **open and mutable**: areas are added, renamed, merged, and dropped over
the life of the second brain, same as onboarding suggestions are never a fixed taxonomy. Nothing
in this directory may require ratifying the set, and no code path should reject or block on a
area that has no pack here.

## Notes

*Add any area-specific tips or context here.*
