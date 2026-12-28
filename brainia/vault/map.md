---
type: project-map
tags: ["#map", "#projects", "#brainia"]
---

# Project map

One row per project. Brainia looks a project up here to decide where a new note goes: a note that belongs to a project listed in this table lands in the folder named in its `Vault path` column. Onboarding adds a row when you list a project; add one by hand when you start a new one.

This table carries no state. A project's technical state is read from the `CONTEXT.md` of its repo when it is needed; the state of its business lives in its hub note.

| Slug | Working folders | Relationship | Vault path |
|---|---|---|---|

- **Slug:** the short id, kebab-case. It is also the folder name under `projects/`.
- **Working folders:** where the project's code and sources live, relative to the container root, or the full path when it is outside it. A project can have more than one. Write `none` if it has none. If a folder name carries a client's or patient's name, write its parent folder or the alias instead.
- **Relationship:** `own`, `cofounded`, `contract` or `archived`. An archived project keeps its folder and its row, so links to it keep working.
- **Vault path:** `projects/<slug>/`, relative to the vault (the folder holding this file), or `no vault` until the project has a note. Do not create empty folders for projects without one.

Example row: `my-project` | `Code/my-project` | `own` | `projects/my-project/`.
