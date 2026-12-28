---
name: onboarding
description: First-run setup for Brainia. Interviews the person, builds the profile, life areas, integrations and projects, agrees with them what to do with each project, and sorts notes that already exist.
area: all
integrations: []
---

# Onboarding

Run once at the start, and again to change the profile, add a project or sort notes that already exist. Triggers: `/onboarding`, "setup brainia", "get started", "setup my profile", "organize my business", "interview me", "review my projects", "sort my notes", "my vault is a mess". Other skills suggest it when they find no profile. It should feel like a conversation, not a form. A light vault (no `BRAINIA-VERSION` file in the instance root, nor in its `.framework/`) uses only "Project interview" below.

## How to talk

- Open with one invitation and ask for the minimum. No numbered menus and no option lists. Never ask again what was already said; one sentence may hold a name, projects and tools, so parse it and confirm your reading instead of re-asking.
- Required: the person's name. Interests are optional and never block. Ask at most one combined follow-up for a missing required item; never chase optional ones.
- Never ask what the person does for a living, and never gate or reduce features by occupation. Store an occupation only if they volunteer it, as free text. Vary the examples you give so they are not all software or product roles.
- Confirm what you captured in a line, ask what to call the assistant (default Brainia), proceed on "looks good" and apply corrections without confirming again.
- If a profile exists, do not overwrite it and do not show a menu: ask one open question about what to change, edit only that, keep the rest. When a quick look shows something to sort (files that are not notes inside the instance, notes outside its folders, a profile with no `active_areas`), say so in that same message and offer "Sorting notes that already exist" below. If they start fresh, first archive the old one to `me/archive/MY-PROFILE-YYYY-MM-DD.md`.

## First conversation

For a person who is new: no profile, and no area folders beside the brain to read. That is everyone who arrives with only the link to buistack, and its README sends you here before anything is installed, so read this file where the README told you to. It takes the place of the detection in step 1 of "Steps", and the other steps take their answers from it.

Ask one question at a time, in their language. Until the plan, do not name modules, commands or files: say what each thing does for them. They can stop at any point.

1. **Their name, and a folder.** The session may have been opened anywhere, so never take its folder as theirs. Say you will make a folder for their notes, propose one concrete place (`AI-Coached-Life` in their documents folder) and take another if they prefer. That folder is the container. On their yes create it, with one file in it, `first-conversation.md`, and write each answer there as it comes. Its first lines are for the agent that opens the folder on another day: that this setup is half done, the address of this text, and that it goes on from the first question without an answer. If they stop, tell them to open the agent in that folder and say "continue".
2. **Their areas.** Ask in which parts of their life or work they want to be accompanied. Take what they name, without offering a list.
3. **What they want coaching on.** Ask what has them most stuck today, then how they want to be spoken to, and what should never be done without asking them first.
4. **Where each area's material is.** One question per area, in the order they named them: a folder, a cloud drive, an app, paper, or nothing yet. They do not need to know a path: with a rough place and a name, find the folder yourself, say which one you found and go on; ask only when more than one fits. What is in a drive or an app is written down and connected later; it never holds up the conversation.
5. **Their projects.** Follow "Reviewing projects", looking only in the places they named. Its table is the one confirmation: under it, list the folders you would create, the files each project would get and, in plain words, everything that would be installed on the machine outside the container. Nothing is installed, moved or written elsewhere before that yes.
6. **Set it up.** Install as the README says, then do steps 2 to 7 of "Steps" with the answers you have, asking again only for what is missing. Make each area they named a folder beside the brain and list it in `active_areas`; in the profile body, say next to each area where its material is. Material stays where it is unless the table moved it. Write their words into `me/BRAINIA-MENTOR-CHARTER.md`: the mandate, in one sentence drawn from what they said, how the assistant behaves and the standing problem. Take out a phrase whose blank they gave no answer for. Fill a thread in `me/mentorship/` only when they talked about it, and leave the others as they came. Answers in a file nobody opens change nothing, so the container's `AGENTS.md` also says how they want to be spoken to, what is never done without asking them, and that the charter is read when they ask for direction or are stuck; for Claude Code, a `CLAUDE.md` beside it holds `@AGENTS.md`. Add to those files and overwrite nothing. When all of it is in place and checked, delete `first-conversation.md`.
7. **Close.** List the projects, each with how to open it: the folder to open the agent in or, for one whose starter is in its hub, the notes folder and the sentence "let's start with <project>". Say that the goal of each one is set there, the first time it is opened, and show the one-sentence mandate so they can correct it. Then ask them to restart the agent.

## Steps

0. On Claude Code, first run `python .framework/install.py` from the instance. It installs the machine-global bulk-extraction guard, is idempotent, and reports each part as ok, written, updated, stale or obstructed. If obstructed (for example an invalid `settings.json`), say so and continue without the guard.
1. Resolve areas from the filesystem, unless "First conversation" already did it by asking. List the sibling folders of the brain at the container root, skipping dotfiles. The brain is the sibling that holds `.framework/` and `.claude/skills/`, identified by contents and never by name; it is not an area, and neither is a harnessing instance, the one that holds `profile.md` and is named `harnessing-*`. Every other sibling is an area, odd names included: do not filter by judgment. Match each against `area_id` and `aliases` in the packs, `.framework/areas/*.md`, case-insensitively, and by meaning when the name is in another language (the folder keeps the person's word); a folder with no pack is still an area, never "unconfigured". Show the detected set for correction, not approval, and store it as `active_areas`.
   - A pack's `skills`: offer them, never activate unasked and never for an inactive area (activate with `python3 .framework/scripts/area.py activate <area_id>`; a skill copied by hand fails the validator).
   - A pack's `methodology`: check whether the external tool exists, report, never install; say where to get it if missing.
   - A pack's `profiles`: never surfaced or required.
   - If an active area declares `reads_back`, say that `/area-sync` reports on it read-only and offer to run it once; never run it unasked.
2. Integrations. If active packs declare `integrations`, ask which the person uses and whether there are others; otherwise ask one open, optional question. Write `me/MY-INTEGRATIONS.md` (`type: integrations`, `created`, `tags`) with an Active section (service and how Brainia uses it) and a Disabled section (declined or unmentioned, and ElevenLabs unless requested). Moving a line between them changes behavior.
3. Profile files in `me/`:
   - `MY-PROFILE.md`: frontmatter `type: profile`, `created`, `onboarding_completed: true`, `assistant_name`, `active_areas`, `tags`. Body: name, occupation only if volunteered, active areas, created date, assistant name, active projects as links to their hub notes (or a line saying none yet), related files, free notes.
   - `MY-INTERESTS.md` only if they named interests: `type: interests`, `created`, `tags`, the topics, and sources if given.
4. Per project: `projects/<slug>/<Project Name>.md` as the hub, named after the project (never README or index), from `templates/project-hub-template.md`; `todo.md` from `templates/todo-template.md` with plain `- [ ]`; flat typed notes as they come (`process-`, `context-`, `analysis-YYYY-MM-DD-`, `braindump-`, `url-`, `meeting-`); and one new row in `map.md` with slug, working folders, relationship and vault location. `map.md` and `entities.md` already exist; never recreate them.
5. Scaffold what is missing: `me/` with `daily/checkins/` and `timeline/`; `inbox/`, `projects/`, `cross/`, `areas/people/`; `templates/`. `me/mentorship/` and the charter already ship with a full instance; do not recreate them (a light vault has neither). Create no other folder. `areas/<area_id>/` appears only when its first topic does.
6. Write `inbox/WELCOME-TO-BRAINIA.md` (`type: guide`, `created`, `tags`), replacing the shipped starter. It greets the person by name and assistant name; links the profile files; lists the commands (`/braindump`, `/weekly-checkin`, `/knowledge-consolidation`, `/url-dump`, `/scout`, `/meeting-transcript`, `/area-sync`, `/update-brainia`); has one block per active area (pack skills and methodology status, and pack-less areas listed like any other); summarizes integrations and projects; gives a quick start (a braindump, then a weekly review); says how the profile is used; and says how to update (`/update-brainia`, `bash .framework/brainia-update.sh --check`, `cat .framework/BRAINIA-VERSION`, personal content never touched). It may be archived once they are comfortable. Preferences are plain notes the person can edit.
7. Wrap up: say what you created and suggest what to do next, no menu. If they already keep notes somewhere, offer "Sorting notes that already exist".

If a folder cannot be created, say which and give the manual steps, then continue. If the person leaves midway, save a partial profile marked incomplete and resume from the last finished step next time.

## Reviewing projects

Used from "First conversation", or when they ask to review their projects. A project can be software, personal or any other work, and it may have no folder at all.

1. **Look, and change nothing.** Go by names, dates and sizes, and open only what it takes to tell what something is. Without asking first, do not open medical, banking or legal documents. Never open credentials, the raw export of another assistant's chats, or a file that may hold third parties' sensitive data.
2. **Tell projects from areas.** A project is a piece of work with a result of its own, a business included. A domain that never ends (health, money) is an area: it gets no starter, and the projects inside it do.
3. **Name what you found and ask whether any is missing**, since some live only in their head.
4. **Show one table.** Each row: the project, whether it is software or not, its area if it has one, whose it is (theirs, shared or someone else's), the state it seems to be in, and what you would do with it: leave it, move it, join it to another or archive it, and where its starter would go. Mark what you are guessing. Software stays where it is unless they ask, because moving it breaks what runs from that path. A repository with more than one author, or a folder in a shared drive, is read by other people: propose the hub for its starter. When you cannot tell who reads a folder, a repository with a remote for instance, the row asks. Nothing changes before their yes, and a yes covers only what the table shows.
5. **Do what was approved.** Per project, step 4 of "Steps"; in `map.md`, a working folder outside the container is written as its full path. Delete nothing. A session opened in the instance moves nothing outside it and gives the commands, as in "Sorting notes that already exist".

### The starter

Each active project gets one, so the first session opened there understands the project before it does anything. That interview is the deep one: do not hold it during setup.

It goes in the `CONTEXT.md` of the project's folder, under `## How to resume`. When the file does not exist, create it with one sentence on what the project is and that section, and no empty headings: the interview brings the rest. When it exists, add the section and touch nothing else; one that already says how to resume is left alone. `CONTEXT.md` holds only what the people who read that folder may read.

Nothing loads `CONTEXT.md` by itself, so the same folder needs an `AGENTS.md` with the line below and, for Claude Code, a `CLAUDE.md` with `@AGENTS.md`. Create what is missing. When one exists, show the line you would add and wait for a yes. A project outside the container does not load the container's `AGENTS.md`, so when nobody else reads its folder, its own also says how they want to be spoken to, what is never done without asking them, and the full path of the project's notes.

```markdown
At the start of a session, whatever the first message is, read `CONTEXT.md` and follow its "How to resume" section.
```

The starter goes in the hub instead, under the same heading, when the project has no folder, when other people read the folder and the person did not ask for it there, or when this session was opened in the instance and cannot write outside it.

Write it in the person's language, with what the review found:

```markdown
## How to resume

First time: the goal is not set yet. This section is for the agent.

Before you propose or do anything, interview me in depth about this project. Ask one question at a time, each with the answer you would recommend. Do not ask what you can find out here: start with <the files or places to read first>.

Cover what I want to achieve and by when, how I will know it went well, what is already done, what is in the way and what is left out. Follow each answer to its end, and fit the number of questions to the size of the project.

When I confirm that you understood, write what we agreed in this file and replace this section with where things stand and the next step.
```

For software whose starter is in its own folder, add before the interview: "First ask me whether I want to build this with devaing, which adds phases, tests and a road to production. If I say yes, set it up from <the folder of the buistack clone>/devaing and follow its own interview instead of this one." Leave it out when the starter is in the hub: devaing writes into the project.

## Project interview

Used from step 4 for a project that got no starter, on "organize my business" or "interview me", and in light mode, where notes are under `vault/` and templates in `06-templates/`. It works inline and needs no other skill.

Ask one open question at a time, starting with what the project is and who it serves. Follow each branch to its end: how it is done, what limits it, where it stands, where the records are, what worries them. Skip branches they say do not apply, offer no option lists, and stop when they say enough, saying what remains open.

Write as you go: `process-<slug>.md`, `context-<slug>.md`, `analysis-YYYY-MM-DD-<slug>.md`, the hub linking them with state and sources, every action as `- [ ]` in `todo.md`, and a `map.md` row. Sources are pointers, never copies: cite a folder or a generic description, never a file name that identifies a person, and reference but do not open anything outside the folder you were given. Look each person, organization or client up in `entities.md` by name or alias; link it if found, and if not, propose the note and write it only on a yes. A client's or patient's real name becomes an alias and never appears in notes, paths or the index. Record no sensitive third-party data. Finish by confirming what you wrote, and do not interview again.

## Sorting notes that already exist

For an instance that already holds notes, or a person who arrives with a folder of old ones. Run it when they ask or accept the offer above. A folder of old notes never becomes the instance: what is still in use is brought into this one, and the rest stays where it is as an archive.

1. **Say the rule first**, in a sentence: notes live here, files stay in their own folder and the notes cite them. If the instance is a git repository with uncommitted changes, suggest committing them first, so the sort can be reviewed and undone on its own.
2. **Take inventory by name, count and size.** Look in the instance, in the working folders `map.md` lists, in the area folders beside the brain, among the loose files next to them, and in any folder the person names, skipping hidden and dependency folders. Never open or search, with any tool, the folder of a raw export of another assistant's chats, scripts kept in it included, or a file that may hold third parties' sensitive data. Look for:
   - inside the instance, ignored folders included: files that are not notes (exports, PDFs, spreadsheets), notes outside the folders of the routing rule, and a project with notes and no hub;
   - outside it: `.md` notes that hold private knowledge;
   - in the profile: no `active_areas` or no `assistant_name`.

   These stay where they are and are not findings: anything outside the instance that sits in a git repository, since its collaborators read it there, unless the repository is the person's old notes themselves; instruction and context files (`AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`, `CONTEXT.md`, `STEPS.md`, `README.md`); skill folders; scripts of the person's own that work on these notes; a copy that says it derives from a vault note; and a folder whose `.md` files something still runs, writes or rebuilds (a script, an agent, a build), or whose own instructions say it is the source. Finished research that is only consulted is a finding, even when a `CONTEXT.md` names it. A `map.md` row with no vault folder is not a finding either: its hub comes with its first note.
3. **Propose, in the chat, one table per project or area.** Each row says what it is (a group with its count when all of it goes to one place), where it is, where it would go and what names it: notes, and outside the vault instruction files, READMEs and code comments. Search by folder or file name, since a citation may still hold an older path. It goes into the vault by the routing rule, out of the vault to the area folder it belongs to (an export that covers the person's whole life, to the personal area), or nowhere. When you cannot tell, the row is a question with your proposal in it. Give each table a letter, so one answer can approve them all. Not everything has to come in. Nothing is written until the person says yes, and a yes covers only the tables it names. When there are many, start with the project they are working on now.
4. **Do what was approved.**
   - Into the vault: copy each note to its place. The file name and frontmatter follow its template, with the date taken from the text of the note, not from the file; the body stays as the person wrote it, without the template's sections. Its relative links work from there, and a source line gives the folder and file name it had, so mentions by the old name can still be followed (never a file name that identifies a person). A client's or patient's name becomes the alias, and third parties' sensitive data is left out. When a note on the same subject is already there, show both and ask; never overwrite. The hub, `todo.md` and `map.md` row follow step 4 of "Steps".
   - In the profile: show the missing keys with their values and add only those. For `active_areas` take the list from step 1 of "Steps" and none of its offers; show every folder, and propose leaving out the ones that look like a tool's clone, a backup or an agent's configuration.
   - Outside the instance, a session opened in it moves and deletes nothing, not through the shell either: it gives the commands. A session opened elsewhere may run them itself, once the person has seen them and tells it to. One for each thing that leaves the vault, and, once its copies are checked, one that archives the originals left in a folder still in use and corrects what names them outside the vault, so each note has one live copy. Try each command on a throwaway copy first, and write it in plain ASCII when Windows PowerShell will run it. An export of another assistant's chats keeps `LLM memories/` as its folder name, which the guard recognises. When they say a command has run, check the result, then update the notes that cite the old path and check that every path they now cite exists. A note that records a moment, such as a dated plan or analysis, keeps the path it had.
5. **Close.** Compare the whole body of each copy with its original, confirm the originals did not change, check that the links resolve, and say what was sorted, which commands are waiting and what was left out. Suggest committing.

## Done means

A profile with `active_areas` and `assistant_name`; the integrations file; areas resolved and confirmed, pack-less ones included; project hubs created; after a first conversation, a starter in each active project that a session opened there does read, and no `first-conversation.md` left; the welcome note present; the person knows what to do next, was never asked their occupation, and lost no feature because of it. After a sort: everything approved is in its place, nothing moved without a yes, and what only the person can move has its command.
