<!--
Template: personal root layer.
Exists when more than one area is in play, or when a vault is installed.
Copy this to the container root as `AGENTS.md`, next to a `CLAUDE.md` shell
that imports it with `@AGENTS.md` (`templates/project/CLAUDE.md` is the
shell; Claude Code asks once per project, in an interactive terminal session,
before it loads that import), and fill in the table. Delete this comment
block once filled in.

What this file holds: a pointer to the areas, and to the vault when one
is installed, nothing else.
What it never holds: method. Method lives in harnessing's doctrine, loaded
from wherever the install put the pointer, not repeated here.
-->

# Areas

This machine separates life and work into areas. Each area is a sibling
folder; this file only says which areas exist and where each one's own
rules live. Nothing about how to work lives here.

| Area | Path | Delegates to |
|---|---|---|
| <!-- e.g. Code --> | <!-- e.g. Code/ --> | <!-- e.g. devaing, per project --> |
| <!-- e.g. Health --> | <!-- e.g. Health/ --> | <!-- e.g. brainia area pack --> |

<!-- with a vault installed, keep this line: -->
Each project's private knowledge lives in `<path to the vault>/projects/<slug>/`
(the vault is the brainia instance folder, or `vault/` in a light folder);
the slug is the project's row in `<path to the vault>/map.md`.

See `<path to harnessing instance>/` for the machine-wide doctrine pointer
and hook registration, and each area's own file for what it owns.
