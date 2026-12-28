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
> What an area and a pack are: [docs/configuration.md](../docs/configuration.md).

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

## Notes

*Add any area-specific tips or context here.*
