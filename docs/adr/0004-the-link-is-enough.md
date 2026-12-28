# 0004. Second exception to the freeze: the link is enough to start

- **Status:** accepted, built in brainia 8.3.0. An exception to [0002](0002-frozen-and-projects-with-steps.md), which stays in force.
- **Date:** 2026-12-27

## Context

Nobody who arrives knows buistack, so the only thing they can be expected to bring is the
link. The root README sent an agent holding it to choose a module by need, install it and
restart, which asks the person about something they have never seen.

brainia's `/onboarding` was the closest thing to a way in, with three gaps. It read the
areas from the folders beside the brain, and a new person has none. It installed a mentor
charter full of blanks and never asked what the person wanted coaching on. And nothing
decided what to do with the projects they already had, or left each one ready to pick up.

## Decision

- **The link is enough.** The README takes an agent that was given nothing else straight
  into a conversation, with no module names and nothing to fill in.
- **The conversation belongs to brainia's onboarding**, not to `/harnessing-init`: it is
  about the person's life and work. harnessing is installed along with it, answered by the
  same conversation.
- **The person chooses the folder and names the areas and where their material is.** The
  folder a session happened to open in means nothing, so the agent looks only where it was
  told to.
- **One confirmation.** One table of projects, the folders to create and what lands on the
  machine. Nothing is installed or moved before that yes.
- **Two depths of interview.** Setup is light. The deep one happens in each project, the
  first time it is opened, because that is when its goal matters. It is written into the
  project as a starter and replaces itself with the next step when it ends.
- **The starter carries its own interview** instead of calling `grill-me`, a third party's
  skill that a new person does not have. A software project is offered devaing, whose setup
  holds that interview itself.

## Consequences

- It is text: no script, no new command, no new module. The write boundary does not move. A
  session opened inside an instance leaves the starter in the hub.
- Nothing loads `CONTEXT.md` by itself, so a project with a starter also needs the
  `AGENTS.md` line that sends a session to it, and Claude Code the `CLAUDE.md` shell.
- An agent with no access to the person's files cannot follow it, and keeps the light route.
- The freeze holds for everything else. The next exception needs its own record.
