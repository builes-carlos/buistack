#!/usr/bin/env python3
"""
PreToolUse guard: an instance session writes only inside its own vault/.

A brainia instance holds the memory of every project under vault/projects/,
and sessions opened in the instance are meant to touch nothing else: the code
repos of those projects, the sibling area folders and the instance's own
framework files are not theirs to write. Text instructions say so; this is the
tooth that makes it true for Claude Code's file tools.

Registered by the instance in its own .claude/settings.json (see AGENTS.md,
"Write boundary"), so it loads only when a session is opened in the instance.

Denies Edit, Write, MultiEdit and NotebookEdit when the target path is not inside the
vault/ of the repo this file is installed in. That repo is found from this
file's own location (<repo>/hooks/guard-vault-writes.py), never from the
environment or the session. A relative target is resolved against the session
cwd from the hook payload, and `..` and symlinks are resolved before the
check, so a path that climbs out of vault/ is judged by where it lands.

What it does NOT cover, and is therefore instruction only: Bash (`echo > x`),
Codex and other agents. A hook on Edit/Write cannot see a shell redirect.

While vault/fronts/ (the pre-7.0 name) exists it also denies writes under vault/areas/,
and says how to migrate. Once vault/areas/ exists it denies writes under vault/fronts/: a
note still there is waiting to be moved, so the reason says to finish the migration;
any other write is pointed at vault/areas/.

It also blocks what a brain session would legitimately write outside vault/,
such as the agent's own auto-memory or scratchpad. That is the boundary, not a bug.

Allow-by-silence: anything that is not a judged tool, or cannot be parsed,
prints nothing and exits 0, so a malformed payload never breaks the tool flow.

Stdlib only.
"""
import json
import os
import sys
from typing import Optional

JUDGED_TOOLS = {"Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path",
                "NotebookEdit": "notebook_path"}


def installed_root() -> str:
    """The repo this hook is installed in: <repo>/hooks/guard-vault-writes.py."""
    return os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def resolve(path: str, cwd: str) -> str:
    """Absolute, normalised and symlink-resolved. Compare it through os.path.normcase."""
    if not os.path.isabs(path):
        path = os.path.join(cwd or os.getcwd(), path)
    return os.path.realpath(path)


def inside(path: str, folder: str) -> bool:
    """True when path is strictly inside folder."""
    try:
        return path != folder and os.path.commonpath([path, folder]) == folder
    except ValueError:  # different drives on Windows
        return False


def decide(payload: dict, root: str) -> Optional[str]:
    """Return a denial reason, or None to allow."""
    key = JUDGED_TOOLS.get(payload.get("tool_name"))
    if key is None:
        return None
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None  # nothing to judge; allow by silence
    target = tool_input.get(key)
    if not isinstance(target, str) or not target:
        return None
    vault = os.path.normcase(os.path.realpath(os.path.join(root, "vault")))
    real = resolve(target, payload.get("cwd") or "")
    resolved = os.path.normcase(real)
    if inside(resolved, vault):
        # One of vault/fronts/ (before 7.0) and vault/areas/ takes writes, never neither:
        # writing to the other would start a second tree.
        fronts = os.path.lexists(os.path.join(root, "vault", "fronts"))
        areas = os.path.lexists(os.path.join(root, "vault", "areas"))
        old = os.path.normcase(os.path.join(vault, "fronts"))
        if (areas or not fronts) and (resolved == old or inside(resolved, old)):
            base = os.path.realpath(os.path.join(root, "vault"))
            rest = os.path.relpath(real, base).split(os.sep)[1:]  # below fronts, as typed
            if os.path.lexists(os.path.join(base, "fronts", *rest)):
                return (
                    f"Blocked: {target} has not been moved yet: fronts are now called areas and "
                    "the migration has not finished, so writing it anywhere else would split "
                    "the note. Finish it first: run `python3 scripts/migrate_areas.py` to "
                    "preview, then `python3 scripts/migrate_areas.py --apply`, and write again."
                )
            new = os.path.join(base, "areas", *rest)
            return (
                f"Blocked: fronts are now called areas, so writing {target} would start a "
                f"second tree. Write {new} instead."
            )
        if fronts and not areas and inside(resolved, os.path.join(vault, "areas")):
            return (
                f"Blocked: this instance still keeps its areas in vault/fronts/, so writing "
                f"{target} would start a second tree. Run `python3 scripts/migrate_areas.py` "
                "to preview, then `python3 scripts/migrate_areas.py --apply`, and write again."
            )
        return None
    return (
        f"Blocked: a session in this instance writes only inside vault/ "
        f"({vault}). {target} resolves outside it. Project code and sibling "
        "folders are written from a session opened there; project memory goes "
        "to vault/projects/<slug>/ (slug in vault/map.md)."
    )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0  # never break tool flow on a parse error

    reason = decide(payload, installed_root())
    if reason is None:
        return 0

    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
