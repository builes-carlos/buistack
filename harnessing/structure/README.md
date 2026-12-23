# The `.md` hierarchy

Doctrine without the structure it lands on is a list of maxims. harnessing
declares the layer model and ships the templates. Each repo, vault, or
machine implements it by filling in the templates that apply, and skipping
the ones that don't.

## Declared by role, not by a fixed tree

The tree on any one machine is not universal: how many layers exist depends
on how the human organizes their life and work, an instance's shape differs
by framework, and names are per user. What is fixed is what each layer is
for. All layers below the project layer are optional. Project is not: it
always exists, because it is where an agent actually does the work, whether
that work is code or not.

| Layer | Exists when | Holds | Never holds |
|---|---|---|---|
| Personal root | More than one area is in play, or a vault is installed | A pointer to the areas, and to the vault when one is installed, nothing else | Method: that already lives in harnessing |
| Area | A domain of life or work is managed apart from the others | Which module it delegates execution to, and how to detect that module. With brainia installed this is declared once, in its area pack `.framework/areas/<id>.md` (field `methodology`), and the area's own folder carries no copy of it (see "Frontier with the modules that scaffold") | Rules that belong to one specific project |
| Workspace | Several projects share a machine | Machine and environment: caches, the automation browser, per-repo accounts, worktrees | Doctrine, and anything that would not travel to another machine |
| Project | Always | `CONTEXT.md` (domain, architecture, technical decisions, live constraints, and a short "How to resume" overwritten as the work happens, never a log), `AGENTS.md` (commands, where things live, the few project gotchas most tasks need; the rest go to `docs/agents/conventions-and-gotchas.md`, read on demand), `CLAUDE.md` as a shell that points at `AGENTS.md`, `CLAUDE.local.md` for what the agent needs loaded and cannot be committed, `docs/features/<feature>.md` | Method, any gotcha that would bite in any project on the same stack, and the project's private knowledge when a vault is installed (see "Where a project's private knowledge lives") |

Templates for each layer live in `templates/`: `templates/root-personal.md`,
`templates/area.md`, `templates/workspace.md`, and `templates/project/` for
the five project-level files.

**Which project template.** Work that is code (something built, tested and run)
uses `templates/project/`. Work that is not code (a business, a practice, a
household budget) uses `templates/project-nocode/`: an `AGENTS.md` and a
`CONTEXT.md` with what the project is, its sources as pointers, constraints,
current state, a short "How to resume" and what is never stored, and no commands, architecture or phase
backlog. Both use `templates/project/CLAUDE.md` as the shell. The no-code
Its `STEPS.md` is
optional, for work that repeats as a sequence: what each step reads, does and
writes, and the check that ends it. The no-code
variant also fits a folder shared with an assistant that has no git and no
`CLAUDE.local.md`: it is plain files, and third parties' sensitive data stays
in its source, never written into them. `templates/task-skill.md` is the
shape of a skill for a recurring task, placed at the layer it applies to.

## Three rules that make it work

These are the rules that break in practice, which is exactly why they are
worth stating rather than assuming.

- **A layer is chosen by where it reaches, never by where it is convenient to
  write.** This is the root rule. Every drift this framework has had to
  correct in its own construction was a case of violating it: a rule that
  belongs to the whole stack written into one module because that module
  already had an installer, a check that belongs to one repo written into
  the umbrella because the umbrella had a lint step running.
- **A layer never repeats the one above it.** A `CLAUDE.md` that copies out
  the method is guaranteed to drift: it is a shell and a pointer, nothing
  more. A passage duplicated across two layers will eventually contradict
  itself, and the layer above drifts silently because nobody notices the
  copy went stale.
- **A gotcha that would bite in any project on the same stack is not a
  project's gotcha.** It belongs at whichever layer actually reaches every
  project it would bite. Admission filter, all three have to hold: it is not
  discoverable by reading the code, it generalizes past a single component,
  and the obvious approach is wrong.

## The loading mechanics

This is verifiable, and as of this writing it is not published anywhere else
in the stack.

- **`CLAUDE.md` loads from the current directory and every parent directory
  above it.** A rule placed at the workspace layer reaches every project under
  it; one placed inside a project reaches only that project. Claude Code reads
  `AGENTS.md` on its own only when there is no `CLAUDE.md` in the directory or
  above it; otherwise `AGENTS.md` arrives through the `@AGENTS.md` import of the
  shell next to it.
- **An import from a folder above the one the session opened in waits for the
  person's approval.** Claude Code asks once per project, the first time an
  interactive terminal session opens there. If it is declined, the file stays
  out and the question does not come back.
- **Skills load from the folder the session starts in and its parents, up to
  the root of the git repository.** One installed globally under
  `~/.claude/skills/` fires everywhere; one in a project's `.claude/skills/`
  fires in that project; one placed above the repository does not reach the
  sessions opened inside it. One in a subfolder loads when the agent first
  reads or edits a file there.
- **Claude Code's auto-memory is kept per git repository, or per folder
  outside git, and it does not cascade.** Every subfolder and worktree of one
  repository shares it. A session opened in another repository, or in a folder
  above, does not find it, and renaming the folder a memory is indexed under
  orphans it silently, with no warning from the tool. This is the reason
  almost nothing durable can live only in auto-memory: it has to be written to
  a versioned `.md` at the layer that reaches, or to the vault through
  `area-sync`, or it is gone the moment a folder moves.

## Where instances live

harnessing declares this convention; it is not enforced by any script,
because enforcing it would mean owning paths that belong to whichever module
is scaffolding at the time.

- **Framework clones live together, outside the project tree.** A framework
  is not a product being built, it is a tool the human installed, so it does
  not belong next to client or personal projects. Anything from a third
  party that is read for reference and never run belongs in a `_ref/`
  folder, underscored so it sorts to the top of a listing and reads at a
  glance as not-a-project.
- **Each instance lives at the layer that matches its own scope**, not at a
  fixed depth. A framework with one instance per machine (its scope is the
  whole human, or the whole workspace) lives at the personal-root or
  workspace layer. A framework with many instances (its scope is one
  project at a time) has its instance live inside each project.
- **An instance is named `<framework>-<user>`, framework first.** The
  framework name goes first because it is what gets read first and what
  keeps instances of different frameworks sorted together in any listing.
  The user's name goes second because instances of the same framework
  belonging to different people is the case that actually needs
  disambiguating, and the framework name is what a stranger reading the
  listing needs to recognize before anything else.

## The person's notes

brainia keeps what a person knows as plain files. Every skill that reads or writes
them, in any module, follows this section and carries no detection of its own.

**Finding the vault.** `<vault>` is the folder that holds the notes. Take the first
of these that answers, and confirm on disk that the folder exists:

1. The line the personal root layer carries (see "How a session finds the vault").
2. The `brainia:` line of `modules.md` in the harnessing instance, when it names a
   path. The instance is the folder `~/.buistack/instance-path` names; without that
   file, look for `harnessing-*/profile.md` while walking up.
3. Walk up from the working folder, looking in each folder and its siblings:

| What is there | What it is | `<vault>` |
|---|---|---|
| `.framework/BRAINIA-VERSION`, no `vault/` | a brainia instance | that folder |
| `vault/` with `BRAINIA-VERSION` beside it | an instance that has not migrated | `vault/` |
| `vault/map.md`, with neither `.framework/` nor `BRAINIA-VERSION` beside `vault/` | a light folder | `vault/` |

The `brainia/` folder of a buistack clone (the folder above it holds
`.claude-plugin/marketplace.json`) fits the second row and is not a vault: it is the
framework's source. Skip it.

A layout that fits none of these rows (`.framework/` beside `vault/`, notes both at
the root and in `vault/`, more than one brain, no `projects/`) is unclear: ask the
person, never guess and never treat it as absent. In an instance that has not
migrated, say so before writing and offer the update first (`/update-brainia` there;
before brainia 5.4.1, the steps in brainia's `SETUP.md`).

**What to read when work starts.** Only what the work needs: `map.md`, to find the
project's row by working folder or name; then that project's hub in
`projects/<slug>/` and its `todo.md`; `areas/<area>/` when the question is about a
life domain. Ask the person only what these do not answer. Nothing from the vault is
copied into a committed file unless the project's collaborators may read it.

**Where each thing is written.**

| What | Where |
|---|---|
| A project's private knowledge | `<vault>/projects/<slug>/`, the slug from `map.md` |
| Pending work of a project | `todo.md` in that folder |
| A loose topic of a life domain | `<vault>/areas/<area>/` |
| What spans several projects | `<vault>/cross/` |
| A person, organization or client | one note each, in `areas/people/` or `cross/entities/`, proposed before it is written |
| Anything that fits none of the above | `<vault>/inbox/` |

The shape of each note, sources and aliases included, is the vault's own: its
`AGENTS.md` and templates.

**Without brainia** work goes on and nothing fails: the project's private knowledge
stays in the project, out of git, and an `office-hours` verdict goes to the harnessing
instance, both as the next two sections say. The only skill that installs brainia is
`harnessing-init`, inside its confirmation.

## Where a project's private knowledge lives

A project produces four kinds of material beyond its method. They split by who
reads them, not by how polished they are:

- **Sources** (documents, spreadsheets, exports, records, code) stay in the
  project's own folder, where they were made. Nothing copies them anywhere. A
  source that holds third parties' sensitive data (patient records, for
  instance) is no exception: it stays where it is, and no note or instruction
  file quotes that data.
- **What the project's collaborators may read** (`CONTEXT.md`: domain,
  architecture, technical decisions, live constraints; `AGENTS.md`; `docs/`;
  ADRs) is committed in the project's repo. That is where they look, and it
  travels with the code. Partners and ownership, the internal position toward a
  client, and anything about a person they should not see never count as "may
  read", whatever the folder.
- **What the agent must have loaded in every session opened in the project**
  goes in `CLAUDE.local.md`, kept out of git when the folder is a repo:
  credentials, account names (unless the workspace layer already maps accounts
  per repo), and standing directives that only work if they load on their own
  (how to position yourself when drafting for a client, a question closed for
  good). A directive may rest on something sensitive about someone: write the
  directive without the reason (do not assign work to this person for now), and
  the reason is not written down anywhere new.
  `CLAUDE.local.md` is a Claude Code file; for an agent with no local
  instruction file that loads on its own, this tier is a known gap.
- **The project's private knowledge** (partners and ownership, the internal
  position toward a client, each person's role in it, the state of the
  business, research, decisions and why) depends on whether a vault exists
  (`<vault>`, found as "The person's notes" says):
  - **If a vault is installed** and its `projects/` exists on disk: it goes to `<vault>/projects/<slug>/`,
    where the slug is the project's row in the vault's `map.md`. The vault is
    versioned, readable by no third party, and survives the project folder
    being renamed, cloned elsewhere or shared, which a gitignored file does
    not. A person's own profile, when the vault keeps one, lives where the
    vault keeps people, and the project's notes link to it instead of
    repeating it.
  - **If no vault is installed, or the vault has no `projects/`**: it
    stays out of git, in the project. What the agent needs every session goes
    in `CLAUDE.local.md`; the rest goes in a `notes/` folder (added to
    `.gitignore` in a repo) that `CLAUDE.local.md` points to, so the
    always-loaded file stays short. `CONTEXT.md` takes only what collaborators may read.

**How a session finds the vault.** The personal root layer, the one above every
project, names the vault and says that each project's knowledge is in
`<vault>/projects/<slug>/` with the slug in `<vault>/map.md`. It is an `AGENTS.md` with a
`CLAUDE.md` shell next to it that imports it with `@AGENTS.md`, the same shell
the project template ships: Claude Code loads `CLAUDE.md` from every parent
directory, and the shell brings in `AGENTS.md` once the person has approved the
import for that project (see the loading mechanics above). From then on every
Claude Code session in that project reads the line, and no project needs a
pointer of its own. When there is no personal root layer, the project carries
the line itself: in
`CLAUDE.local.md` if the folder is a repo, because the vault's path is personal
and the committed files are read by collaborators; in `AGENTS.md` if it is not.
An agent that stops reading at the repo root and does not load
`CLAUDE.local.md` has no place that is both loaded and uncommitted; that is the
same known gap as above. `harnessing-init` writes the root line when it creates
the file; otherwise the user writes it once, by hand or from a session opened at
the container root. A project with no row in
`map.md` gets one from a session opened in the vault, since that is where the
vault is written from.

**`office-hours` verdicts are the exception**, because an idea is usually not a
project yet: with a vault they follow this rule (or land in `<vault>/inbox/`
until the project exists), and without one they go to the harnessing instance,
never into the project's folder. The next section has the detail.

## Where an `office-hours` verdict lands

`office-hours` usually runs before a project exists, so it does not write into
a project's own docs; there is usually no project yet to write into. It also
diagnoses a business that is already running, and that business is a project. Its verdict
lands in the vault or in `reviews/`, so a "not yet" verdict always has a home
instead of evaporating with the conversation that produced it:

- **If a vault is installed** and `<vault>/projects/` exists on disk: if the idea is of a project already
  listed in the vault's `map.md`, the verdict goes to `<vault>/projects/<slug>/`.
  A running business that has no row yet is a project: the skill proposes the row
  and the folder, and writes there once the person confirms. An idea that is not a
  project yet goes to `<vault>/inbox/` and moves to
  `projects/<slug>/` the day the project exists. When the layout is unclear (see
  "The person's notes"), the skill asks instead of guessing.
- **If no vault is installed**, the verdict goes to
  `<harnessing instance>/reviews/office-hours-<date>-<slug>.md`, inside
  the `harnessing-<user>` instance the machine has. The verdict file is named
  `office-hours-<date>-<slug>.md` in every location. A business with third parties'
  sensitive data (patients, clients) is recorded in aggregate or by alias, in the
  vault and in `reviews/` alike. brainia is optional to
  harnessing, so a verdict has a home without it.

## Frontier with the modules that scaffold

brainia already scaffolds the container and the areas. devaing already
scaffolds a project (`CONTEXT.md`, `CHECKPOINTS.md`, `.devaing/`). If
harnessing also wrote those files, two scaffolders would fight over the same
path on every install.

An area's delegation has one place too. **If brainia is installed, its area pack
`.framework/areas/<id>.md` is the declaration** (field `methodology` names the module the area
delegates execution to, `none` when it delegates to nobody), and the area layer file
built from `templates/area.md` is not written, or is reduced to a line that points at
the pack. **If brainia is not installed, `templates/area.md` is the declaration**, in the
area's own folder. Detect brainia as "The person's notes" says and look for the pack inside the
instance: `.framework/areas/<id>.md`, or `areas/<id>.md` in one that has not migrated (in
a migrated one, `areas/` holds the person's notes, not packs). Never assume it,
and never write the same delegation in both places. An area with neither a pack nor a
`area.md` delegates to nobody.

So: **harnessing declares the contract for each layer and ships the
templates in this folder. Whoever is scaffolding uses them if they are
present.** harnessing's own scaffold, run by `harnessing-init`, only fills
gaps at layers no other module owns, and it never overwrites a file that
already exists, templated or not: it reports and moves on.
