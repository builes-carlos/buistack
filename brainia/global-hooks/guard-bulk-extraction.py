#!/usr/bin/env python3
"""Hook for PreToolUse: denies Read on a raw conversation export from another assistant.

A raw export of another assistant's conversation history can be megabytes of text. Reading
it into a reasoning session burns the context on noise. This hook denies a Read of such a
file and tells the model to pull the signal out with a script instead.

Matches a path that contains the folder name "llm memories" or whose base name is
conversations.json (case and slash style ignored). Anything else, a malformed payload
included, passes by silence: the hook never gets in the way of normal work.
"""
import json
import sys

REASON = (
    "This path is a raw export of LLM conversation history, too large and too noisy to read "
    "into the session. Extract the signal with a script instead: write a short script that "
    "filters the export and saves a small findings file in the session scratchpad, then read "
    "that file. For a wide sweep, delegate the extraction per harnessing doctrine (MarcoPolo "
    "if it is installed); otherwise extract it with a script yourself."
)


def is_export(path: str) -> bool:
    norm = path.replace("\\", "/").lower()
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
