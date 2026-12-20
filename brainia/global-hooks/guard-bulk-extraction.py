#!/usr/bin/env python3
"""Hook for PreToolUse: blocks the Read tool on raw LLM-export artifacts.

A raw export of another assistant's conversation history can be megabytes of text. Reading
it into a reasoning session burns the context on noise. This hook denies a Read of such a
file and tells the model to pull the signal out with a script instead.

Matches a path that contains the folder name "llm memories" or whose base name is
conversations.json (case and slash style ignored). Anything else, a malformed payload
included, passes by silence: the hook never gets in the way of normal work.

A session archive, a .md file directly inside a .brainia/sessions/ folder, is not an export:
reading the one or two archives a question cites is the lazy distillation brainia asks for,
not a bulk extraction. The exemption is narrow on purpose. It never applies to a path that
contains "llm memories", and a name ending conversations.json is never an archive. Today
no path it exempts would be denied anyway; it states the intent and keeps it true if the
deny rules ever widen.
"""
import json
import re
import sys

REASON = (
    "This path is a raw export of LLM conversation history, too large and too noisy to read "
    "into the session. Extract the signal with a script instead: write a short script that "
    "filters the export and saves a small findings file in the session scratchpad, then read "
    "that file. For a wide sweep, delegate the extraction per harnessing doctrine (MarcoPolo "
    "if it is installed); otherwise extract it with a script yourself."
)


def is_session_archive(norm: str) -> bool:
    """A .md file directly inside a .brainia/sessions/ folder, outside any "llm memories"
    folder. `norm` is the lower-cased path with forward slashes."""
    return ("llm memories" not in norm
            and re.search(r"(?:^|/)\.brainia/sessions/[^/]+\.md$", norm) is not None)


def is_export(path: str) -> bool:
    norm = path.replace("\\", "/").lower()
    if is_session_archive(norm):
        return False
    return "llm memories" in norm or norm.rsplit("/", 1)[-1] == "conversations.json"


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if payload.get("tool_name") != "Read":
            return 0
        path = str((payload.get("tool_input") or {}).get("file_path") or "")
    except Exception:
        return 0
    if is_export(path):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": REASON,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
