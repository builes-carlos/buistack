# 0003. One exception to the freeze: onboarding sorts notes that already exist

- **Status:** accepted, built in brainia 8.2.0. An exception to [0002](0002-frozen-and-projects-with-steps.md), which stays in force.
- **Date:** 2026-12-27

## Context

brainia had no way in for a person whose notes are older than it. The installer refuses a
folder that already holds files, `/update-brainia` never touches notes, and `/onboarding`
with a profile in place edits only what it is asked to. The rule that notes live in the
vault and files stay in their own folder was written for the agent, and nothing applied it
to what was already there.

[0002](0002-frozen-and-projects-with-steps.md) freezes the product and rules out new
migrations. This gap affects a vault in use, so it is not a hypothetical one.

## Decision

- `/onboarding` gains one section of text that sorts notes that already exist: an inventory
  by name, a table the person approves, then copies.
- No script, no new command and no new module. Every collection of old notes is different,
  so the judgment stays with the agent and the approval with the person.
- The write boundary does not change. What has to move outside the instance is given to the
  person as a command.

## Consequences

- The freeze holds for everything else. The next exception needs its own record.
- An instance gets this through `/update-brainia`, and only then runs `/onboarding`.
- Being text, it is not enforced or tested. If it fails on a real vault, the text is fixed.
