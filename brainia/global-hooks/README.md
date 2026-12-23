# global-hooks

Machine-wide hooks for Claude Code. They apply in every session on the machine, not only in a
folder that carries brainia. The vault-write guard is different: it lives in `.framework/hooks/` and an
instance opts into it.

## guard-bulk-extraction.py

A PreToolUse hook on the Read tool. It denies a read of a raw export of another assistant's
conversation history, because such a file can be megabytes of text and reading it whole spends
the session on noise. A path matches when it contains the folder name `llm memories` or when its
file name is `conversations.json`; case and slash style do not matter. The denial tells the
model to pull the signal out with a short script, save a small findings file in the session
scratchpad and read that instead, delegating a wide sweep per harnessing doctrine when
harnessing is installed.

A session archive (see `.framework/docs/vault-structure.md`, session capture), a `.md` file directly inside a
`.brainia/sessions/` folder, is exempt: reading the one or two archives a question cites is not a
bulk extraction. The exemption never covers a path that holds `llm memories` or ends
`conversations.json`.

Everything else passes in silence: other tools, other paths and a malformed payload. The hook
never gets in the way of normal work.

## Installing it

Run `python .framework/install.py` from the instance (`python install.py` from the `brainia/` folder of a clone). It copies the script to `~/.claude/hooks/` and
registers it in `~/.claude/settings.json` as a PreToolUse hook with matcher `Read`. It reports
the script and the registration as separate lines, since either can drift alone. Other
settings, other hooks and other handlers in the same matcher block are left as they are. A file
already at the install path that is not this guard is reported as obstructed and nothing is
registered. Without `~/.claude` there is nothing to install into. Safe to re-run.

`.framework/global-hooks/install.py` only forwards to `.framework/install.py`, so older commands keep working.

## Test

`.framework/hooks/test_guard_bulk_extraction.py` covers the denial, the silences and the malformed input;
`.framework/hooks/test_install.py` covers installing and registering. Run both from the `brainia/` folder of a clone:

    HOME=$(mktemp -d) python3 -m unittest discover -s hooks

The empty `HOME` keeps the tests away from a real `~/.claude`.
