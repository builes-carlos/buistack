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

- One mention: a stub (name, role, one line of context).
- Three or more mentions across sources: add snapshot, working style and strengths.
- A direct meeting, or eight or more mentions: a full profile.

## Creating and updating

Look the name and its aliases up in `vault/entities.md` first, so one person stays one note. Then copy `06-templates/people-profile-template.md`, or let the `people-updater` agent do it: it folds observations from meeting transcripts, braindumps and other captured notes into profiles, append only and with citations. In a light vault (no `BRAINIA-VERSION` beside `vault/`) it only proposes new notes and waits for your yes.
