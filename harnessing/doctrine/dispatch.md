# Launching an agent

Read before the first launch of a run. Who gets launched, how long it lives and on which
model are in [universal.md](universal.md). This file is how the launch is made.

## Claude Code

Use the `Agent` tool with the crew type as the session lists it: `faber`, or
`harnessing:faber` when harnessing is a plugin. Pass no `isolation` when the worktree
already exists or the work belongs in the current folder.

A live agent is continued with `SendMessage` to the id `Agent` returned. `SendMessage` may
be a deferred tool: load it first (`ToolSearch`, `select:SendMessage`). The id lasts as
long as the session. In a new session, or when the id is lost or the message fails, launch
a fresh agent. An agent that was replaced is never messaged again. A message carries
everything known when it is sent: a known failure is not held back to wait for a later
check.

## Other runtimes

One command takes the prompt on stdin and prints the report. The trade's project
configuration names it (`SUBAGENT_CLI` below); where it names none it is
`claude -p --model sonnet`. For Codex it is `codex exec`, for Aider `aider --message`.

A piped agent gets no role definition from the runtime, so the prompt carries it: the
role's file first (`agents/<role>.md`, beside the folder holding this one), then the rule
about idle gaps, then the task.

```bash
ROLE="$DOCTRINE/../agents/faber.md"   # testarossa.md for a check; DOCTRINE is this file's folder
SUBAGENT_CLI=${SUBAGENT_CLI:-claude -p --model sonnet}
REPORT=$( { cat "$ROLE"
  printf '\nDo not wait more than about five minutes without a tool call.\n\n'
  printf '%s\n' "$PROMPT"; } | $SUBAGENT_CLI )
```

A pipe cannot keep an agent alive: every call is a new invocation and nothing is reused. A
fix round is a new call that carries the original prompt and what failed.

`claude -p` denies whatever would need approval, file edits and `git commit` included, so
set the permission up before the first launch that edits: add `--permission-mode auto` to
the command (a classifier reviews each action), or allow edits, `git add`, `git commit`
and the project's test command in `permissions.allow` of `.claude/settings.json`. A quoted
`--allowedTools` rule does not work inside the configured command: the value is split on
spaces.

## Text someone else wrote

The text of an issue, a message or a page goes into a prompt or a command only through a
quoted heredoc (`<<'EOF'`) or a file, never inside double quotes: anyone can write an
issue, and the shell would run a `$(...)` or a backtick in it.

## Without the crew types

In a Claude Code session that lists no crew type, launch a plain agent, put harnessing's
`agents/<role>.md` (beside the folder holding this file) at the top of its prompt, and name
the working model on the call: `sonnet`. The same model is named for an agent type a
plugin provides that carries none.
