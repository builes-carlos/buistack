# People

A personal CRM: one note per person you deal with, built slowly from evidence. Notes should be fair enough to show the person they describe.

## Principles

- Neutral and professional. No gossip, no judgments, no guesses about motives, no private life, no sensitive data (health, money, identity).
- Based on observation: what you saw in meetings, messages and work you captured.
- Progressive: a profile grows as you meet the person again.
- Append only: the timeline keeps every dated entry; profiles are never deleted or rewritten.

## Names

File name `<firstname>-<lastname>.md`, lowercase, hyphenated (`jane-doe.md`). For a client or patient use an alias such as `client-a`: their real name never enters the vault. Other spellings go in `aliases`.

## Two layers

1. Compiled truth: snapshot, role, working style, strengths, how to work well with them, open threads. Amended when the evidence changes.
2. Timeline: dated entries, append only.

Each entry ends with `[Source: [note](path) | YYYY-MM-DD | confidence: high|medium|low]`. High is direct observation or an explicit statement; medium is inferred over several interactions; low is a single data point or secondhand.

## How much to write

- A new note: a stub (name, role, one line of context).
- Three or more mentions across sources: add snapshot, working style and strengths.
- A direct meeting, or eight or more mentions: a full profile.

## Creating and updating

A person gets a note when they appear in more than one of yours and you say yes; until then, the note that mentions them is enough. Look the name and its aliases up in `entities.md` first, so one person stays one note. Then copy the people profile template (`templates/`, or `06-templates/` in a light folder), or let the `people-updater` agent do it: it folds observations from meeting transcripts, braindumps and other captured notes into profiles, append only and with citations. It proposes new notes and never creates one without your yes.
