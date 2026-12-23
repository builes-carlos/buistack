<!--
Template: project layer, STEPS.md, optional, for work that is not code. Copy it
only when the project's work repeats as a sequence (a monthly close, a weekly
report). A project without one has no STEPS.md: do not invent a sequence to fill
it, and remove the line in AGENTS.md that points here. Delete this comment block
once filled in.

`reference/` holds what stays the same from run to run. `runs/<YYYY-MM-DD>/` holds
what one run produces, a new folder each time, never edited by a later run.
Private knowledge and third parties' sensitive data do not go into this file,
`reference/` or `runs/`: see "Where a project's private knowledge lives" in
harnessing/structure/README.md and "Never store" in AGENTS.md.
-->

# Steps

Run them in order. A step starts when the check of the one before it holds. Where
the current run stands is in `CONTEXT.md`, "How to resume".

## 1. <step name>

- **Reads, new this run:** <exact paths, e.g. `runs/<date>/<file>`>
- **Reads, every run:** <exact paths, e.g. `reference/<file>`>
- **Does:** <what is done, in a few lines>
- **Writes:** <exact paths under `runs/<date>/`>
- **Done when:** <the one check that ends it>
