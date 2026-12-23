#!/usr/bin/env python3
"""
PreToolUse guard: an instance session writes only its person's notes.

A brainia instance holds the memory of every project under projects/, and sessions opened in
the instance are meant to touch nothing else: the code repos of those projects, the sibling
area folders and the instance's own framework files are not theirs to write. Text
instructions say so; this is the tooth that makes it true for Claude Code's file tools.

Registered by the instance in its own .claude/settings.json (see AGENTS.md, "Write
boundary"), so it loads only when a session is opened in the instance.

Denies Edit, Write, MultiEdit and NotebookEdit outside the boundary, which depends on the
layout of the instance this file is installed in. That instance is found from this file's
own location, never from the environment or the session. A relative target is resolved
against the session cwd from the hook payload, and `..` and symlinks are resolved before
the check, so a path that climbs out is judged by where it lands.

  installed (the framework is in .framework/): anywhere in the instance except its hidden
      root entries (.framework/, .claude/, .git/, ...) and the agent instruction files there
  before the 8.0 migration (vault/ beside the framework): only inside vault/
  while that migration is unfinished: each top-level name in the one place it has now,
      vault/<name> while that exists, <name> at the root once it does not

What it does NOT cover, and is therefore instruction only: Bash (`echo > x`), Codex and
other agents. A hook on Edit/Write cannot see a shell redirect.

While vault/fronts/ (the pre-7.0 name) exists it also denies writes under vault/areas/,
and says how to migrate. Once vault/areas/ exists it denies writes under vault/fronts/: a
note still there is waiting to be moved, so the reason says to finish the migration;
any other write is pointed at vault/areas/.

It also blocks what a brain session would legitimately write outside the instance, such as
the agent's own auto-memory or scratchpad. That is the boundary, not a bug.

Allow-by-silence: anything that is not a judged tool, or cannot be parsed,
prints nothing and exits 0, so a malformed payload never breaks the tool flow.

Stdlib only.
"""
import json
import os
import sys
from typing import Optional

sys.dont_write_bytecode = True
_FOLDER = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
# The second is for a copy the migration kept at hooks/ because something outside runs it there.
sys.path[:0] = [os.path.join(_FOLDER, "scripts"), os.path.join(_FOLDER, ".framework", "scripts")]
try:
    import layout
except ImportError:  # half an update: decide() then holds the narrowest boundary it can
    layout = None

JUDGED_TOOLS = {"Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path",
                "NotebookEdit": "notebook_path"}


# The agents' instruction files: at an instance root they are the framework's.
INSTRUCTIONS = ("agents.md", "claude.md", "gemini.md", "claude.local.md", "agents.override.md")


def installed_root() -> str:
    """The instance this hook is installed in: <root>/.framework/hooks/guard-vault-writes.py,
    or <root>/hooks/ before the 8.0 migration."""
    framework = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    return os.path.dirname(framework) if os.path.basename(framework) == ".framework" else framework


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
    real = resolve(target, payload.get("cwd") or "")
    resolved = os.path.normcase(real)
    migrate = ""
    if layout is None:
        if not os.path.isdir(os.path.join(root, "vault")):
            return (f"Blocked: the write guard's helper scripts/layout.py is missing, so {target} "
                    "cannot be judged. Run `bash .framework/brainia-update.sh --force`.")
    elif os.path.lexists(os.path.join(root, layout.MARKER)):
        return decide_moving(target, real, root)
    elif str(layout.framework_of(root)) != root:
        return decide_installed(target, real, root)
    elif layout.pending(root):
        migrate = (" The vault/ folder is going away: run "
                   f"`{layout.command(root, 'migrate_layout.py')}` to preview, then "
                   f"`{layout.command(root, 'migrate_layout.py', '--apply')}`.")
    vault = os.path.normcase(os.path.realpath(os.path.join(root, "vault")))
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
        "to vault/projects/<slug>/ (slug in vault/map.md)." + migrate
    )


def _below(real: str, root: str) -> Optional[list]:
    """The names of a resolved path below the instance, or None when it is not inside."""
    base = os.path.realpath(root)
    if not inside(os.path.normcase(real), os.path.normcase(base)):
        return None
    return os.path.relpath(real, base).split(os.sep)


def _protected(names: list) -> bool:
    """A hidden entry at the root, or an instruction file there, however Windows lets it be
    spelled (case, a trailing dot or space, a stream suffix)."""
    first = names[0]
    if os.name == "nt":
        first = first.split(":")[0].rstrip(". ") or names[0]
    return first.startswith(".") or len(names) == 1 and first.casefold() in INSTRUCTIONS


def _outside(target: str, root: str) -> str:
    return (
        f"Blocked: a session in this instance writes only its notes, inside {root} and never "
        f"in the hidden folders or instruction files at its root. {target} is not one. Project "
        "code and sibling folders are written from a session opened there; project memory "
        "goes to projects/<slug>/ (slug in map.md)."
    )


def decide_installed(target: str, real: str, root: str) -> Optional[str]:
    names = _below(real, root)
    if names is None or _protected(names):
        return _outside(target, root)
    if names[0].casefold() == "vault" and not os.path.lexists(os.path.join(root, "vault")):
        return (f"Blocked: this instance has no vault/ folder any more, so writing {target} "
                f"would bring it back. Write {os.path.join(root, *names[1:])} instead.")
    return None


def decide_moving(target: str, real: str, root: str) -> Optional[str]:
    """The migration stopped half way: a note is written where its folder is now, so that no
    write starts a second copy."""
    finish = (" Finish the migration first: run "
              f"`{layout.command(root, 'migrate_layout.py', '--apply')}`.")
    names = _below(real, root)
    if names is None:
        return _outside(target, root) + finish
    old = names[0].casefold() == "vault"
    if old:
        names = names[1:]
    if not names or _protected(names):
        return _outside(target, root) + finish
    in_vault = os.path.lexists(os.path.join(root, "vault", names[0]))
    templates = {"templates": "06-templates", "06-templates": "06-templates"}.get(names[0].casefold())
    if templates and not old:
        unmoved = os.path.isdir(os.path.join(root, templates))
        if names[0].casefold() == "06-templates":
            return None if unmoved else f"Blocked: {target} has moved to templates/." + finish
        return None if not unmoved else f"Blocked: templates are still in 06-templates/." + finish
    if old:
        return None if in_vault else (
            f"Blocked: {names[0]} has left vault/, so writing {target} would start a second "
            f"copy. Write {os.path.join(root, *names)} instead." + finish)
    packs = names[0].casefold() == "areas" \
        and os.path.isfile(os.path.join(root, "areas", "_template.md"))
    if in_vault or packs:
        return (f"Blocked: {names[0]} has not been moved out of vault/ yet, so writing {target} "
                "would split it." + finish)
    return None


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
