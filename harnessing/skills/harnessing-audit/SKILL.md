---
name: harnessing-audit
description: Audit structure and installation against harnessing's doctrine. Never audits code. Checks that .md files sit at the right layer, that no layer duplicates another, that the instance is where the convention says, and that the doctrine is actually being injected. Use when the user wants to check drift in their agent-facing docs, verify a harnessing install, or asks whether their structure has rotted.
---

# harnessing-audit

Audits **structure and installation**, never code. Runs the same way over a
single software repo, a vault, or the whole personal-root container: the
checks below are about where things live and whether the install is real,
not about what a codebase does.

Auditing code artifacts against software doctrine is devaing's job, not this
skill's. Its optional CI gate checks that docs change along with the code,
that links resolve and, when the project configures it, that acceptance
criteria are in EARS.

## Why this exists

Structure drifts again the moment nobody watches it, so each check below runs
from this skill instead of from someone's memory.

## Checks

Run each of the following. Report every hit with the file paths involved,
not a summary count.

### C1: Layer placement

For each `.md` file this audit can reach, determine what layer it is
actually written at (personal root, area, workspace, or project, per
`structure/README.md`) and what its content claims to be. Flag a file whose
content belongs at a different layer than the one it lives at, for example
a workspace-wide gotcha sitting inside one project's `AGENTS.md`, or method
that belongs in harnessing's doctrine written inline in a project file. A
project that is not code is held to `templates/project-nocode/`, not to
`templates/project/`: do not flag it for lacking commands, architecture or a
phase backlog, and do flag third parties' sensitive data written into it.

### C2: Upward duplication

For every pair of layers in a parent-child relationship, look for rules
stated in both. This is the check most likely to fire: a layer repeating the
one above it is the single most common way this structure rots. Any hit is
worth reporting even if the two copies still agree today, since a duplicate
that agrees today is a contradiction waiting for one side to be edited
without the other.

**Compare claims, never strings.** A grep will miss almost everything that
matters here, and this is the failure mode this check was written for. The
copies are routinely in different languages, paraphrased, or split between a
principle and its instrumentation. Read both documents end to end and ask
whether they answer the same question, not whether they share a line.

[Why: the memory hygiene rule lived in four files at once, in two languages,
and a literal grep found none of the pairs. Two documents answering "where
does each document live" with different taxonomies and no statement of which
one wins were likewise invisible to text matching.]

**Include the files that no layer names.** The always-loaded contract files
of each agent (`~/.codex/AGENTS.md`, `~/.claude/CLAUDE.md`, `~/.gemini/GEMINI.md`)
and the harnessing instance itself are in reach of every session but are not
one of the four layers, so a sweep organized by layer walks right past them.

### C3: Stale derivation

For any upper-layer doc that summarizes or depends on a fact owned by a
feature-level doc (a `docs/features/<feature>.md`, a project's `CONTEXT.md`),
grep the upper doc for the old claim whenever the underlying fact has
visibly changed (a different value now written at the feature layer, a
section marked superseded). Flag the upper doc's stale copy.

### C4: Cross-layer rule duplication

Beyond the parent-child check in C2, look for the same rule stated in two
layers that are not in a direct parent-child relationship (two sibling
projects, an area and an unrelated project). A rule stated more than once
anywhere in reach of the same agent is a duplication regardless of which
two layers hold the copies.

### C5: Instance placement and naming

Locate every framework instance reachable from the audit root (a
`harnessing-*`, `brainia-*`, or similar folder). For each: confirm it sits
at the layer that matches its own scope (per the convention in
`structure/README.md`'s "Where instances live"), and confirm its name
follows `<framework>-<user>`, framework first. Flag a mismatched order (a
`<user>-<framework>` name) or an instance sitting at the wrong depth (for
example, one framework's instance nested inside another framework's
instance).

### C6: Hook registration and injection

Claude Code only. Run the installer's own check and report every line it marks
`missing`. It covers both hooks, the five role agents, the skill links and, in
the directory that holds it, the doctrine pointer:

```bash
python <path to the buistack clone>/harnessing/install.py --check
```

Run from Claude Code's plugin folder, `install.py` reports no skills, role agents or
hooks, because the plugin provides them: none of that is missing.

For each hook it opens the absolute paths in the registered command, which is
how the installer writes them. In a command edited by hand, with a relative
path, a variable or a Git Bash path, it cannot judge them and says `ok`: there,
confirm that the script and `condensed.md` exist. With a dead path to
`condensed.md` the session starts with no doctrine and no error.

### C7: Durable facts stuck in ephemeral storage

Look for signs that something durable (a gotcha, a decision, a recurring
trap) exists only in an agent's own auto-memory or in a session transcript,
never written to a versioned `.md` at the layer that reaches or synced to
the vault. Claude Code's auto-memory is plain markdown: read `MEMORY.md` and
the topic files next to it in `~/.claude/projects/<project>/memory/`, and
report each durable fact that has no versioned copy. For transcripts, and for
an agent whose memory this skill cannot read, ask the user whether anything
they consider "settled" only lives in a conversation they remember. Write what
turns up to the layer that reaches before closing the audit.

### C8: Stage ownership

Walk `harnessing/README.md`'s stage-to-owner map. For each stage, confirm
exactly one owner is installed and active for it, given which modules are
present on this machine. A trade installed without harnessing is a hit; brainia
absent is not. A stage whose owning module is not installed is exempt: report it
as information, not a hit. Flag a stage with zero owners (a gap: something in
the loop nobody currently handles) and a stage with two owners (a collision: two
skills both trying to run at the same point, which is how a stage ends up run
twice or run inconsistently depending on which skill fires first).

### C9: Duplicated skills

For every skill name reachable in this session, list where it comes from:
`~/.claude/skills/`, the `skills/` directory of each enabled plugin, and any
project-scoped `.claude/skills/`. Report any name that appears in more than
one place.

Two copies of a skill drift, and the one that wins is decided by resolution
order rather than by anyone's intent. Report it even when the two are
byte-identical today.

### C10: Installed copy against its source

An installer copies files out of a framework clone and into the agent's
directory. Those copies go stale silently: the clone moves on, the installed
copy stays at whatever version was current the day it was installed.

For each installed skill, diff it against its file in the clone. Report any
mismatch as a stale install, and say which side is newer.

[Why: an installed copy of a strategy document sat eleven weeks behind its
source, describing four skills when the installer shipped eight, and
naming one that no longer existed.]

### C11: A module still named after something dropped

`SOURCES.md` is the ledger of what the stack kept and what it dropped, with
the reason. Cross-check it both ways.

Anything it lists as dropped should not still be installed, enabled, or named
as an owner in the stage map. Anything the doctrine names as an owner should
appear in the ledger as kept.

This is how a reverted decision comes back: the ledger records the reversal
and nothing checks that the machine agrees with the ledger.

### C12: An instance still named after a predecessor framework

A framework that gets renamed leaves its old name inside instances that were
created before the rename. Check each instance's internal markers, the
version file and the update script, against the framework's current name.

Placement and folder naming are C5. This is the inside of the folder.

[Why: an instance still carried `COG-VERSION` and `cog-update.sh` long after
the framework it belonged to had finished renaming itself.]

### C13: What the installers keep, and brainia's answer

`~/.buistack/` is described in harnessing's `README.md`, "What it keeps on your
machine". Flag a `doctrine-path` or an `instance-path` naming a folder that does
not exist. In the instance's `modules.md`, flag a `brainia:` line naming a folder
that holds no vault, and a `brainia: declined` while a brainia instance is present.
`install.lock` as a file is normal. Report how much `backups/` holds and delete
none of it: those are the person's earlier copies.

### C14: Walk test

Run it on the project being audited. When the audit covers several, run it on the
ones the person names, asking which if they named none, and report a line for each.

Can an agent that has never seen the project find its way? Do not answer this
yourself after reading the project: launch a new `MarcoPolo`, with no other context,
and give it the path of the project's entry file (`AGENTS.md`) and this: "Open this
file. Say what project this is, what its current state is, and where you would go to
do its next step, reading at most two more files. `CONTEXT.md` beside it holds the
project's truth and state, ending in 'How to resume'. Name the files you read."

It fails when the agent
cannot answer one of the three, needs a third file, has to guess or search, or gives
an answer that the files on disk contradict. Report the question that failed and the
files read. A project with sensitive sources is walked through its notes, never by
opening those sources.

## Out of scope, and deliberately

**Contradictions inside one file.** Two passages of the same document
disagreeing is a content problem, not a structural one, and this skill audits
structure and installation. Report one if you trip over it, but do not build
the pass that hunts for them.

## Report format

```
harnessing-audit: <target>

C1  Layer placement       <N hits, or clean>
C2  Upward duplication    <N hits, or clean>
C3  Stale derivation      <N hits, or clean>
C4  Cross-layer dup       <N hits, or clean>
C5  Instance placement    <N hits, or clean>
C6  Hook registration     <ok | broken: reason>
C7  Durable-in-ephemeral  <N flagged, or clean>
C8  Stage ownership       <N gaps, N collisions, or clean>
C9  Duplicated skills     <N hits, or clean>
C10 Stale installed copy  <N hits, or clean>
C11 Dropped but present   <N hits, or clean>
C12 Predecessor name      <N hits, or clean>
C13 Machine state         <N hits, or clean>
C14 Walk test             <pass | fail: which question>

<for each hit: file path(s), one line describing what is wrong>
```

Do not propose fixes inline for every hit; list them. A structural fix
(moving a rule to a different layer, deduplicating a passage) is itself
enough of a change that it deserves its own confirmation before an agent
starts editing files across layers.
