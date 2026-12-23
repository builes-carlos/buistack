---
name: harnessing-init
description: Set up a harnessing instance on this machine. Detects agents, existing structure, and other modules without asking. Asks exactly three questions and one confirmation. Use when the user wants to install harnessing, set up the agent doctrine on a new machine, or re-run setup after a prior partial install.
---

# harnessing-init

**Budget: three questions and one confirmation. Not one more.** brainia is
one line of the confirmation, never a question of its own. Everything
else in this skill is detection. If a step below is tempted to ask something
it can instead find out by looking at the filesystem, look instead of
asking.

## Step 0: Bootstrap check

```bash
ls ~/.claude/skills/harnessing-init 2>/dev/null && echo "bootstrapped" || echo "not bootstrapped"
```

If `not bootstrapped`, this skill is somehow running without having been
installed by `install.py` first (a user ran the SKILL.md directly from the
clone). Continue anyway, since running from the clone works, but note it in
the final report.

**From the harnessing plugin** (this skill's folder is under Claude Code's `plugins/`
folder), `not bootstrapped` is expected: there is nothing to report.

## Step 1: Detect, silently, before asking anything

Run every check below before producing any output.

**Where harnessing is.** `<harnessing>` below is the folder that holds this
module's `install.py`. Take the first that has one: two folders above this skill's
folder, links resolved (`python -c "import os,sys;print(os.path.realpath(sys.argv[1]))" "<this skill's folder>"`);
the folder above the one `~/.buistack/doctrine-path` names; the highest version
under `~/.claude/plugins/cache/*/harnessing/`.

**The person's name**, for the folder names proposed below:

```bash
git config user.name 2>/dev/null
```

If git is not installed or the name is unset, that returns nothing. It is not an
error and nothing gets installed: Question 2 asks for the name.

**Which agents are on this machine:**

```bash
for d in ~/.claude ~/.codex ~/.gemini; do
  [ -d "$d" ] && echo "present: $d"
done
```

Only the agents found here get files written to them in Step 6. This is not
a question, it decides scope, not the user's preference.

**Whether this is a re-run.** Find the harnessing instance first:

```bash
cat ~/.buistack/instance-path 2>/dev/null
grep -rl "harnessing:start" . 2>/dev/null | head -5
```

Without the first, look for `harnessing-*/profile.md` while walking up from the
current folder, siblings included. An instance, or a file carrying the harnessing
marker block, makes this a re-run. **Never ask the user to re-answer something a
prior run already answered and left on disk.** A re-run goes straight to Step 3,
and asks Questions 2 and 3 only for what is missing.

**Whether devaing is present:**

```bash
ls -d ~/.claude/skills/devaing-* 2>/dev/null
claude plugin list 2>/dev/null | grep devaing
```

Report it. harnessing-init never installs devaing: a trade is added by the person.

**Where brainia stands.** harnessing and brainia are the base, so this skill sets
brainia up by default. Read `<harnessing>/structure/README.md`, "The person's
notes", and the `brainia:` line of `modules.md` in the instance, if there is one.
Take the first row that matches:

| State | What Step 3 says | What Step 6 does |
|---|---|---|
| A vault found, by that section, in any of its layouts or in one it calls unclear | where it is | creates nothing, records its path |
| `brainia: declined` | that it was declined, and on what date | creates nothing unless the person asks for it |
| `brainia: <path>`, and nothing is there | that the recorded notes are gone, and asks to be told if they only moved | creates nothing unless the person asks; records the new path, or `declined` |
| None of the above | that none was found, and that it will create one | creates it unless the person says no |

**Where brainia's installer is.** Take the first that has an `install.py`:
`<harnessing>/../brainia`, the highest version under
`~/.claude/plugins/cache/*/brainia/`, then
`~/.claude/plugins/marketplaces/buistack/brainia`. With none, create nothing and
record nothing: Step 3 and the report give the commands,
`git clone https://github.com/builes-carlos/buistack.git` and
`python buistack/brainia/install.py --instance <folder>`.

**Which layers already exist, walking up the tree:**

```bash
dir="$PWD"
while [ "$dir" != "/" ] && [ "$dir" != "$(dirname "$dir")" ]; do
  for f in AGENTS.md CLAUDE.md; do
    [ -f "$dir/$f" ] && echo "found: $dir/$f"
  done
  dir="$(dirname "$dir")"
done
```

On Windows, walk up with the equivalent of `Split-Path` instead of
`dirname`; the loop's job is the same regardless of shell.

Also list sibling directories of the current one, since a personal-root or
area layer usually shows up as a sibling, not a parent, of wherever this
skill was invoked from.

**Which `.md` files already exist at each candidate layer:**

For every layer identified above, check whether its file already has
content (not a placeholder) before proposing to touch it. **Never overwrite
one that exists.** Record it as "already there" for the confirmation in
Step 3.

## Step 2: Question 1: profile

```
What language and register should agents use with you, and are there any
hard constraints they should never cross without asking first (e.g. never
touch a production database, never message a third party on your behalf)?
```

Store the answer. Do not ask follow-ups here; whatever level of detail comes
back is what goes in the profile file. `profile/_template.md` (from this
clone) is the shape; more can be added to the instance's profile file later
by hand, this question does not need to extract everything up front.

## Step 3: Propose the tree, then confirm (the one confirmation)

Based on Step 1's detection, propose a concrete shape, not an open question:

```
Here is what I found:
  - <N> agent(s) on this machine: <list>
  - devaing: <present at <path> | not found>
  - brainia: <the line for its state, from the Step 1 table>
  - Existing layers: <list what Step 1 found, or "none">

I'll set up harnessing at <proposed layer, e.g. "the workspace root,
Code/AGENTS.md and Code/CLAUDE.md"> and put your instance at
<proposed instance path>.

<only when no notes were found and nothing is recorded:>
I'll also set up brainia, a folder where your notes are kept as plain files,
at <instance parent>/brainia-<name>, list it in <that parent>/AGENTS.md, and
register its guard hook in ~/.claude (it stops an agent from reading a raw chat
export whole). Say "no brainia" to skip it: I'll write that down and not
propose it again. I looked only around this folder: if you already keep notes
somewhere else, tell me where and I'll use those instead.

Sound right, or should it go somewhere else?
```

With no name from Step 1, write `brainia-<your name>` and say the next question
asks for the name. If the person says where their notes already are, that is the
vault found: record it and create nothing.

Wait for a yes or a correction. If corrected, use the corrected path for
everything below. "No brainia" declines brainia and accepts the rest. This is the
only confirmation in the budget: it is not a second profile question, it is
ratifying or adjusting what detection already found. It never covers session
capture (see "Session capture" below).

brainia's parent folder is the person's container: the folders beside brainia
become its areas. When there is or will be a brainia instance, that folder's
`AGENTS.md` and `CLAUDE.md` (the personal root layer) belong to the tree
proposed here.

## Step 4: Question 2: instance location and name

Skip if the re-run path in Step 1 already recovered this.

With no name from Step 1, ask for it as part of the question below.

```
Where should your harnessing instance live, and what should it be called?
Default: <parent of the confirmed layer>/harnessing-<git user.name, lowercased
and hyphenated>
```

Only the name and the location are being asked. **How the folder gets stored and
backed up is the user's business**: a git repo, a synced drive, a folder and nothing
else. Do not ask, do not recommend, and do not assume one.

Offer the default as a plain enter. Store the confirmed path as
`<instance_path>`.

## Step 5: Question 3: the SessionStart hook

```
Register a Claude Code SessionStart hook that injects the condensed
doctrine into every session on this machine, regardless of which project
is open? This writes to ~/.claude/settings.json (merged, nothing else in
that file is touched). (y/n, default y)
```

Running from the harnessing plugin, skip this question: the plugin already registers
both hooks.

Claude Code only. If no `~/.claude` was detected in Step 1, skip this
question entirely, there is nothing to register a hook into.

## Step 6: Scaffold

This is where state actually changes. Everything above was detection and
confirmation.

1. Create `<instance_path>/` if it does not exist.
2. Copy `profile/_template.md` into `<instance_path>/profile.md`, and fill
   in the sections from Step 2's answer.
3. For each layer confirmed in Step 3 that does not already have its file
   (Step 1 checked this): copy the matching template from
   `structure/templates/` and note it as scaffolded (for a project that is
   not code, `templates/project-nocode/` instead of `templates/project/`, its
   `STEPS.md` only if the work already repeats as a sequence; for
   a recurring task, offer `templates/task-skill.md`). For each layer that
   already had a file: leave it untouched, note it as "left as is".
4. Run the installer for each detected agent and confirmed layer:

```bash
python <harnessing>/install.py --path <confirmed layer path> \
  $([ "<hook answer>" = "n" ] && echo --skip-hook)
```

5. Record the instance, so a later run finds it from any folder:

```bash
mkdir -p ~/.buistack && printf '%s\n' "<instance_path, with forward slashes>" > ~/.buistack/instance-path
```

6. brainia. Read `<instance_path>/modules.md` first if it exists: Question 2 may
   have named an instance that already holds an answer, and it rules. When the state
   is "create it" and the person did not say no, first look at the folder that will
   hold brainia and at each folder in it: if one matches a row of "The person's
   notes", that is the vault, so record it, create nothing and say so. Otherwise run,
   without `--session-capture`, at the path Step 3 confirmed (an instance moved by
   Question 2 does not move it):

```bash
python <brainia installer folder>/install.py --instance "<container>/brainia-<name>"
```

   Relay every line that is not `ok` or `written`. Then write the answer to
   `<instance_path>/modules.md`, replacing any earlier `brainia:` line. It is one of:

```
brainia: <absolute path of the vault>
brainia: declined (YYYY-MM-DD)
```

   An install that failed writes no line. In the personal root `AGENTS.md`, fill
   in the line that names the vault (the template carries it). If that file already
   existed, leave it and give the person the line to add. Removing brainia later,
   by deleting its folder, breaks nothing in harnessing.

7. If this is a re-run (Step 1), migrate silently: update the doctrine
   pointer block in place (the installer already does this idempotently),
   and do not re-ask anything Step 1 already recovered.

## Step 7: Stop here

**Scaffold the folder and stop.** Do not run `git init`, do not create a remote, do
not set up sync.

How the instance gets stored is the user's decision and the framework has no opinion
about it. Some will version it, some will drop it in a synced drive, some will leave it
as a plain folder. Every one of those is correct, and each one carries a different
tradeoff about history and about who else can read it.

Creating a remote in particular is a state change with its own blast radius, a new repo
under the user's account, and it needs an explicit go rather than an inference from
"they ran init."

Report that the folder is scaffolded, say what is in it, and say that storage is theirs
to choose. The same holds for a brainia folder: it needs `git init` and a first
commit only to be updated later, so say that and run neither.

## Session capture

brainia can archive what is said in agent sessions. This skill never turns it on,
and no answer above counts as a yes to it: the report says it is off. Only if the
person then asks for it, ask this, as written:

```
Turn on session capture? It archives the text of your Claude Code sessions that
ran in a working folder of a project listed in map.md, going back 30 days and
from now on. Pasted text is included, other people's words too. Common secret
shapes are redacted and the rest is kept as written, in .brainia/sessions/
inside each of those folders. (y/n)
```

Only on an explicit yes, on a full instance:

```bash
python <brainia installer folder>/install.py --instance "<vault>" --session-capture
```

## Final report

```
harnessing instance: <instance_path>
Profile: written from your answer / already existed, left as is
Layers scaffolded: <list, or "none, everything already existed">
Layers left untouched (already had content): <list, or "none">
Agents configured: <list>
devaing: <present, not touched | not found>
brainia: <created at <path>; open your agent there and run /onboarding
          | found at <path>, not touched | declined, recorded | not installed: <commands>>
Session capture: <off, not asked for | left as it was>
SessionStart hook: registered / skipped (no y) / skipped (no ~/.claude) / provided by the plugin

Instance folder is local only. How it is stored is yours to choose.
```
