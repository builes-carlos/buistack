#!/usr/bin/env python3
"""
Machine installer for brainia: the install verb, as harnessing/install-contract.md
defines it. Idempotent, local only, no prompts.

This is NOT the update verb. `brainia-update.sh` (and the `/update-brainia` skill)
fetches framework files from an upstream into an instance. This script never does
that and never overwrites an instance: it puts brainia onto this machine.

"~/.claude" below means Claude Code's config folder: CLAUDE_CONFIG_DIR when it is set, else
~/.claude, the same rule scripts/session_capture.py uses. Hook commands name the interpreter
running this installer by absolute path (a bare `python` does not exist on every machine).

Two independent items, each safe to re-run (a third is opt-in, see below):

  1. Guard hook (Claude Code only): copies global-hooks/guard-bulk-extraction.py
     into ~/.claude/hooks/ and registers it as a PreToolUse(Read) hook in
     ~/.claude/settings.json, so it applies in every session on the machine, not
     only in the project that happens to carry brainia. Reported as two lines, the
     script and the registration, because either can drift without the other.
     Unrelated settings (permissions, env, other hooks, even other handlers in the
     same matcher block) are never touched. A registration is this installer's only when
     its command has exactly the shape written here and the script it runs is ours or gone:
     one that only names the guard is left alone. A script already at the install
     path that this installer did not write (no mark of the guard in it) is obstructed and
     the registration is not written. Without ~/.claude there is nothing to
     install into: it says so and completes.
  2. Instance (optional, `--instance <path>`): a brainia instance is a copy of this
     folder, with your own content growing inside it. Created when the path is
     absent or an empty folder. Recognised by its contents (BRAINIA-VERSION next to
     brainia-update.sh), never by the folder's name. An instance at another version
     is reported as stale and left exactly as it is: syncing framework files is
     `brainia-update.sh`. A non-empty folder that is not an instance is obstructed
     and never touched. The copy must come from the framework clone. The rule
     is structural: if the vault/ of the folder holding this script contains any file the
     framework does not ship (VAULT_SKELETON below, the same as `git ls-files vault` in
     brainia/), the instance item is `obstructed` and copies nothing. The copy itself leaves
     out local and private state: .git, .env*, .claude/settings.local.json, CLAUDE.local.md,
     .brainia-update.local, areas/.activated.json, __pycache__, *.pyc, *.pyo, .trash/, tmp/,
     *.tmp, *.bak, *.backup-*, .DS_Store, Thumbs.db, and any .obsidian folder (an editor makes
     one in a clone it opens, and brainia ships none). That is the
     whole guarantee: nothing wider is claimed about what else an instance may hold.
     Registering the instance's opt-in vault-write hook (hooks/guard-vault-writes.py) is
     not part of this installer. brainia-update.sh needs the instance to be a git repo: run
     `git init` in it (this script does not run git).

Session capture (opt-in, `--instance <path> --session-capture`): registers a SessionStart hook in
~/.claude/settings.json that runs the instance's scripts/session_capture.py by absolute path.
The hook archives agent sessions of registered projects with no model call and prints nothing
(see docs/vault-structure.md). Reported as one line, `session capture hook`. It is never written
while the instance's script is not there yet (an instance behind this clone needs
brainia-update.sh first: `absent`), and only a handler this installer wrote is ever replaced,
judged as for the guard. The scheduled task that also covers it is documented in SETUP.md, never created here.

Light mode (`--instance <path> --light`, D26): for a person with a folder and an assistant, not a
machine. Writes only inside <path>, never into the clone, and copies no framework: the vault
skeleton (map.md, entities.md and the four routing folders), 06-templates/*.md and the
container's AGENTS.md. The AGENTS.md block is the text between the brainia markers in
LIGHT.md, the same text a person without a shell pastes. <path> may already hold the
person's own files: nothing existing is ever overwritten. The AGENTS.md is the person's, so
a changed brainia block is only reported `stale` unless `--update-block` is passed, an
AGENTS.md holding another module's block (harnessing's pointer) gets the brainia block
appended, and one with no managed block at all is `obstructed`: changing it needs their
confirmation, so the block is theirs to add. It refuses the clone, a brainia instance or a
folder inside or around one, a folder called vault, and any symlink below the folder. A CLAUDE.md shell (`@AGENTS.md`)
is written only when ~/.claude exists or `--claude-md` asks for it. No mentor charter, no
surfaces, and no guard hook (the machine's ~/.claude is not touched). Updating is re-reading the repo.

States reported per item, in the contract's vocabulary:
  ok          current: installed and correct
  written     was absent, installed now
  updated     was stale, repaired now
  absent      not installed (--check, or a run that could not install it)
  stale       installed but drifted from the source
  obstructed  something this installer does not own is in the way, never touched
  skipped     not applicable here (no ~/.claude, or no --instance asked for)

Depends on: Python 3.8+ (stdlib only, Windows and Linux). The registered hook runs
as `python`, so a machine without `python` on PATH gets a note that the hook stays
inert until it has one. Reports, never fails, on an absent dependency.

Exit status: 0 when every item that applies is ok (or was just written/updated),
1 when any is absent, stale or obstructed. 1 means the install is incomplete, not
that the installer crashed: every item still ran.

Usage:
  python install.py                              # the guard hook only
  python install.py --instance AI-Coached-Life/brainia-<yourname>
  python install.py --instance <folder> --light [--claude-md]   # light mode, see above
  python install.py --instance <folder> --session-capture       # also register the capture hook
  python install.py --check [--instance <path> [--light]]       # report only, write nothing
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / "scripts"))
import layout  # noqa: E402

HOOK_NAME = "guard-bulk-extraction.py"
HOOK_SRC = HERE / "global-hooks" / HOOK_NAME
HOOK_MATCHER = "Read"
HOOK_STATUS_MESSAGE = "Guarding against raw bulk-export reads"
# In the first docstring line of every version of the guard script. A file at the
# install path without it is not ours, whatever else it is.
HOOK_OWNERSHIP_MARKER = b"blocks the Read tool on raw LLM-export artifacts"

CAPTURE_SCRIPT = "session_capture.py"
CAPTURE_EVENT = "SessionStart"
CAPTURE_TIMEOUT = 30
# In the first docstring line of every version of the capture script.
CAPTURE_OWNERSHIP_MARKER = b"Brainia session capture"

# The interpreter as this installer has ever written it in a hook command.
_PYTHON = r'(?:python[\d.]*|py|"[^"]*")'

VERSION_FILE = "BRAINIA-VERSION"
# What makes a folder a brainia instance. Both are framework files, so every
# instance carries them, and neither depends on what the folder is called.
INSTANCE_MARKERS = (VERSION_FILE, "brainia-update.sh")

# Every file the framework ships under vault/, relative to this folder: the skeleton an
# instance starts from, and exactly `git ls-files vault` run in brainia/ (a unit test
# compares them, so this list cannot drift silently). Anything else under vault/ is
# somebody's own content.
VAULT_SKELETON = frozenset({
    "vault/cross/.gitkeep",
    "vault/entities.md",
    "vault/areas/people/README.md",
    "vault/inbox/WELCOME-TO-BRAINIA.md",
    "vault/map.md",
    "vault/me/BRAINIA-MENTOR-CHARTER.md",
    "vault/me/mentorship/career.md",
    "vault/me/mentorship/direction.md",
    "vault/me/mentorship/finances.md",
    "vault/me/mentorship/growth.md",
    "vault/projects/.gitkeep",
})

# Names that are local or private state or generated, anywhere in the tree.
_EXCLUDED_NAMES = frozenset({
    ".git", "__pycache__", ".DS_Store", "Thumbs.db", "CLAUDE.local.md",
    ".brainia-update.local",
})
_EXCLUDED_DIRS = frozenset({".trash", "tmp"})
_EXCLUDED_GLOBS = (".env*", "*.tmp", "*.pyc", "*.pyo", "*.backup-*", "*.bak")


def _excluded(rel: tuple[str, ...], is_dir: bool) -> bool:
    """True for what a copy leaves behind and the vault check does not count: local
    and private state, generated files, and an editor's .obsidian folder. `rel` is the
    path relative to this folder, split into parts.
    """
    name = rel[-1]
    if name in _EXCLUDED_NAMES or (is_dir and name in _EXCLUDED_DIRS):
        return True
    if any(fnmatch.fnmatch(name, g) for g in _EXCLUDED_GLOBS):
        return True
    # fronts/.activated.json: state a pre-7.0 clone may still hold, never to be copied.
    if rel in ((".claude", "settings.local.json"), ("areas", ".activated.json"), (layout.MARKER,),
               ("fronts", ".activated.json")):
        return True
    return name == ".obsidian"


def _copy_ignore(directory: str, names: list[str]) -> set[str]:
    base = Path(directory).relative_to(HERE).parts
    return {n for n in names if _excluded(base + (n,), (Path(directory) / n).is_dir())}

# A state that means the install is not complete.
INCOMPLETE = ("absent", "stale", "obstructed")

# Facts about the machine worth saying that no state describes (see install_guard_hook).
NOTES: list[str] = []


@dataclass
class Step:
    name: str
    status: str
    detail: str

    def line(self) -> str:
        return f"  [{self.status:<10}] {self.name}: {self.detail}"


def claude_dir() -> Path:
    """Where Claude Code reads its settings: CLAUDE_CONFIG_DIR when set, else ~/.claude (the
    same rule as scripts/session_capture.py's default_config_dir). A hook written anywhere
    else is never read."""
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() if env else Path.home() / ".claude"


def _interpreter() -> str:
    """The interpreter running this installer, as a quoted absolute path. A hook command
    that says `python` fails on machines that only have `python3`."""
    return f'"{Path(sys.executable).as_posix()}"'


def _same_bytes(a: Path, b: Path) -> bool:
    return a.read_bytes() == b.read_bytes()


# ---------------------------------------------------------------- item 1: hook

class _Obstructed(Exception):
    """settings.json is in a shape this installer will not guess its way through."""


def _read_settings(path: Path) -> dict:
    """Parse settings.json. An absent file is an empty one. utf-8-sig, because a
    PowerShell cmdlet writes a BOM and a BOM is not a reason to call valid JSON broken.
    """
    if not path.is_file():
        if path.exists():
            raise _Obstructed(f"{path} exists and is not a file")
        return {}
    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError) as e:
        raise _Obstructed(f"{path} is not valid JSON ({e})")
    if not isinstance(data, dict):
        raise _Obstructed(f"{path} does not hold a JSON object at the top level")
    return data


def _pre_tool_use(settings: dict, settings_path: Path) -> list:
    """The PreToolUse list, validated to the depth this installer reads and edits.
    Returns a detached empty list when there is none yet.
    """
    hooks = settings.get("hooks", {})
    if not isinstance(hooks, dict):
        raise _Obstructed(f"`hooks` in {settings_path} is not an object")
    pre = hooks.get("PreToolUse", [])
    if not isinstance(pre, list):
        raise _Obstructed(f"`hooks.PreToolUse` in {settings_path} is not a list")
    for block in pre:
        if not isinstance(block, dict) or not isinstance(block.get("hooks", []), list) \
                or not all(isinstance(h, dict) for h in block.get("hooks", [])):
            raise _Obstructed(f"`hooks.PreToolUse` in {settings_path} has an entry of an "
                              f"unexpected shape")
    return pre


def _runs_ours(handler: dict, path: str, tail: str, marker: bytes) -> bool:
    """True for a command of exactly the shape this installer writes whose script is ours or
    is gone. One that only names the script, or runs somebody else's file of that name, is
    theirs.
    """
    m = re.fullmatch(rf'{_PYTHON} "([^"]*{path})"{tail}', str(handler.get("command", "")))
    if not m:
        return False
    script = Path(os.path.expanduser(os.path.expandvars(m.group(1))))
    try:
        return not script.exists() or marker in script.read_bytes()
    except OSError:
        return False


def _is_guard(handler: dict) -> bool:
    return _runs_ours(handler, "/" + re.escape(HOOK_NAME), "", HOOK_OWNERSHIP_MARKER)


def _registration_drift(pre: list, dst: Path) -> list[str]:
    """What differs between the registered guard and the wanted one. Empty means
    current. The wanted one is exactly one handler, under matcher Read, whose command
    runs the installed copy (a different interpreter name is the user's call).
    """
    found = [(b, h) for b in pre for h in b.get("hooks", []) if _is_guard(h)]
    if not found:
        return ["not registered"]
    drift = []
    if len(found) > 1:
        drift.append(f"registered {len(found)} times")
    block, handler = found[0]
    if block.get("matcher") != HOOK_MATCHER:
        drift.append(f"matcher is {block.get('matcher')!r}, not {HOOK_MATCHER!r}")
    if handler.get("type") != "command":
        drift.append("handler type is not `command`")
    if dst.as_posix() not in str(handler.get("command", "")):
        drift.append(f"command does not run {dst}")
    return drift


def _register(pre: list, dst: Path) -> None:
    """Remove only the guard's handlers (and blocks that held nothing else), then add
    one fresh entry. Sibling handlers in a shared block survive.
    """
    kept = []
    for block in pre:
        handlers = block.get("hooks", [])
        remaining = [h for h in handlers if not _is_guard(h)]
        if len(remaining) != len(handlers):
            block["hooks"] = remaining
            if not remaining:
                continue
        kept.append(block)
    pre[:] = kept
    pre.append({
        "matcher": HOOK_MATCHER,
        "hooks": [{
            "type": "command",
            "command": f'{_interpreter()} "{dst.as_posix()}"',
            "statusMessage": HOOK_STATUS_MESSAGE,
        }],
    })


def install_guard_hook(check: bool) -> list[Step]:
    cdir = claude_dir()
    if not cdir.is_dir():
        return [Step("guard hook", "skipped",
                     f"no {cdir}: Claude Code is not installed here, so there is "
                     f"nothing to install into (the guard only exists for Claude Code)")]

    if not HOOK_SRC.is_file():
        return [Step("guard hook", "absent",
                     f"{HOOK_SRC} not found in this clone, so nothing can be installed or "
                     f"verified; whatever is installed is left exactly as it is")]

    steps: list[Step] = []
    dst = cdir / "hooks" / HOOK_NAME
    settings_path = cdir / "settings.json"

    # The script copy.
    if dst.exists() and not dst.is_file():
        steps.append(Step("guard script", "obstructed",
                          f"{dst} exists and is not a file, not touching it"))
    elif dst.is_file() and _same_bytes(dst, HOOK_SRC):
        steps.append(Step("guard script", "ok", f"no change, current at {dst}"))
    elif dst.is_file() and HOOK_OWNERSHIP_MARKER not in dst.read_bytes():
        steps.append(Step("guard script", "obstructed",
                          f"{dst} is a file this installer did not write, not touching it"))
    else:
        was_there = dst.is_file()
        if check:
            steps.append(Step("guard script", "stale" if was_there else "absent",
                              f"would {'update' if was_there else 'write'} {dst}"))
        else:
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(HOOK_SRC.read_bytes())
            except OSError as e:
                steps.append(Step("guard script", "obstructed", f"could not write {dst}: {e}"))
            else:
                steps.append(Step("guard script", "updated" if was_there else "written",
                                  f"copied {HOOK_NAME} to {dst}"))

    # The registration, never pointing settings at a script that is not there.
    if steps[-1].status == "obstructed":
        steps.append(Step("guard registration", "obstructed",
                          f"not written: it would run {dst}, which is not installed (see above)"))
        return steps
    try:
        settings = _read_settings(settings_path)
        pre = _pre_tool_use(settings, settings_path)
    except _Obstructed as e:
        steps.append(Step("guard registration", "obstructed", f"{e}; not touching it"))
        return steps

    drift = _registration_drift(pre, dst)
    if not drift:
        steps.append(Step("guard registration", "ok",
                          f"no change, PreToolUse({HOOK_MATCHER}) registered in {settings_path}"))
    elif check:
        state = "absent" if drift == ["not registered"] else "stale"
        steps.append(Step("guard registration", state,
                          f"{'; '.join(drift)}; would register in {settings_path}"))
    else:
        # `pre` is a detached list when settings had none: attach it before editing.
        pre = settings.setdefault("hooks", {}).setdefault("PreToolUse", pre)
        _register(pre, dst)
        try:
            settings_path.write_bytes(
                (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        except OSError as e:
            steps.append(Step("guard registration", "obstructed",
                              f"could not write {settings_path}: {e}"))
        else:
            steps.append(Step("guard registration",
                              "written" if drift == ["not registered"] else "updated",
                              f"{'; '.join(drift)}; registered PreToolUse({HOOK_MATCHER}) in "
                              f"{settings_path}"))
    bare = [h for b in pre for h in b.get("hooks", [])
            if _is_guard(h) and str(h.get("command", "")).startswith("python")]
    if bare and shutil.which("python") is None:
        # A fact about the machine this installer cannot repair (an older registration runs
        # `python`, and drift is judged by the script path only, so it is left as it is), so
        # a note and not a state: it would otherwise keep every later run incomplete forever.
        NOTES.append("`python` is not on PATH and the registered guard hook runs as `python`: "
                     "the guard stays inert until it is, or until its entry is removed from "
                     "settings.json and this installer is run again")
    return steps


# ------------------------------------------------------------ item 2: instance

def _is_instance(path: Path) -> bool:
    """Either layout: the markers at the root, or in .framework/."""
    return path.is_dir() and all((layout.framework_of(path) / m).is_file() for m in INSTANCE_MARKERS)


def _unshipped_vault_files(folder: Path) -> list[str]:
    """Files under folder/vault that the framework does not ship, sorted. Empty for the
    framework clone. Anything here is somebody's own content (notes, a profile, the
    pre-5.0 layout), whatever it is called and wherever it sits.
    What a copy leaves behind anyway (see _excluded) is not counted.
    """
    found = []
    for root, dirs, files in os.walk(folder / "vault"):
        base = Path(root).relative_to(folder).parts
        dirs[:] = [d for d in dirs if not _excluded(base + (d,), True)]
        for f in files:
            rel = base + (f,)
            if not _excluded(rel, False) and "/".join(rel) not in VAULT_SKELETON:
                found.append("/".join(rel))
    return sorted(found)


def _version_of(folder: Path) -> str:
    return (layout.framework_of(folder) / VERSION_FILE).read_bytes().decode("utf-8-sig").strip()


def install_instance(raw_path: str | None, check: bool) -> list[Step]:
    if raw_path is None:
        return [Step("instance", "skipped",
                     "not requested; pass --instance <path> to create one")]

    dest = Path(raw_path).expanduser().resolve()
    if HERE.name == layout.FRAMEWORK and dest != HERE.parent:
        return [Step("instance", "obstructed",
                     f"this is the framework of the instance at {HERE.parent}, not the "
                     f"framework clone: nothing is copied to {dest}; run install.py from the "
                     f"clone's brainia folder instead")]
    own = _unshipped_vault_files(HERE)
    if own:
        shown = ", ".join(own[:3]) + (f" and {len(own) - 3} more" if len(own) > 3 else "")
        return [Step("instance", "obstructed",
                     f"this folder ({HERE}) holds vault content the framework does not ship "
                     f"({shown}), so it is an instance in use. The copy must come from the "
                     f"framework clone: nothing is copied to {dest}; run install.py from the "
                     f"clone's brainia folder instead")]
    if not (HERE / VERSION_FILE).is_file():
        return [Step("instance", "absent",
                     f"{HERE / VERSION_FILE} not found in this clone, so there is no version "
                     f"to install or compare against; {dest} is left exactly as it is")]
    want = _version_of(HERE)

    if dest == HERE or HERE in dest.parents:
        return [Step("instance", "obstructed",
                     f"{dest} is the framework folder or inside it. An instance is a copy "
                     f"that lives outside the clone, so nothing is copied")]

    if dest.exists() and not dest.is_dir():
        return [Step("instance", "obstructed", f"{dest} exists and is not a folder")]
    for ancestor in dest.parents:
        if ancestor.exists():
            if not ancestor.is_dir():
                return [Step("instance", "obstructed",
                             f"{ancestor} exists and is not a folder, so {dest} cannot be "
                             f"created under it")]
            break

    if _is_instance(dest):
        have = _version_of(dest)
        if have == want and layout.pending(dest):
            return [Step("instance", "stale",
                         f"brainia {have} at {dest} still has the vault/ folder. From inside "
                         f"it, run {layout.command(dest, 'migrate_layout.py')} to preview, then "
                         f"add --apply")]
        if have == want:
            return [Step("instance", "ok", f"no change, brainia {have} at {dest}")]
        if _newer(have, want):
            return [Step("instance", "stale",
                         f"brainia {have} at {dest}, newer than this clone ({want}). The clone "
                         f"is what is behind: update it (git pull in the buistack clone), then "
                         f"run install.py again. The updater cannot help here")]
        return [Step("instance", "stale",
                     f"brainia {have} at {dest}, behind this clone ({want}). install.py "
                     f"never overwrites an instance: from inside it, run bash brainia-update.sh "
                     f"or /update-brainia to sync the framework files (the updater needs the "
                     f"instance to be a git repo: run `git init` in it if it is not)")]

    if dest.is_dir() and any(dest.iterdir()):
        return [Step("instance", "obstructed",
                     f"{dest} is not empty and is not a brainia instance (no "
                     f"{' next to '.join(INSTANCE_MARKERS)}), not touching it")]

    parents = [str(a) for a in reversed(dest.parents) if not a.exists()]
    also = f", creating the missing parent folder(s) {', '.join(parents)}" if parents else ""
    if check:
        return [Step("instance", "absent", f"would create brainia {want} at {dest}{also}")]

    try:
        _copy_instance(dest)
    except (OSError, RuntimeError) as e:
        return [Step("instance", "obstructed", f"could not create {dest}: {e}; nothing was "
                     f"left there by this run")]
    return [Step("instance", "written", f"copied this folder to {dest} (brainia {want}){also}")]


def _newer(a: str, b: str) -> bool:
    """True when version a is strictly newer than b. Unparseable parts compare as
    equal: the wording of the stale line is the only thing riding on this.
    """
    def key(v: str) -> tuple:
        return tuple(int(p) if p.isdigit() else 0 for p in v.split("."))
    return key(a) > key(b)


def _copy_installed(work: Path) -> None:
    """Every file of this folder at the place an installed instance keeps it."""
    for base, dirs, files in os.walk(HERE):
        skip = _copy_ignore(base, dirs + files)
        dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            if name in skip:
                continue
            source = Path(base) / name
            target = work / layout.installed_path(source.relative_to(HERE).as_posix())
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)


def _copy_instance(dest: Path) -> None:
    """Copy into a sibling work folder, check it, then move it into place, so an
    interrupted copy never leaves something that looks like an instance.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    work = dest.parent / f".{dest.name}.installing-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    try:
        _copy_installed(work)
        if not _is_instance(work):
            raise RuntimeError(f"the copy at {work} is not recognisable as an instance")
        if dest.is_dir():
            dest.rmdir()  # empty, checked by the caller
        os.replace(work, dest)
    finally:
        shutil.rmtree(work, ignore_errors=True)



# ---------------------------------------------------- item 3: session capture

def _is_capture(handler: dict) -> bool:
    return _runs_ours(handler, "/scripts/" + re.escape(CAPTURE_SCRIPT), " --hook",
                      CAPTURE_OWNERSHIP_MARKER)


def _capture_command(script: Path) -> str:
    return f'{_interpreter()} "{script.as_posix()}" --hook'


def _session_start(settings: dict, settings_path: Path) -> list:
    """The SessionStart list, validated like _pre_tool_use. Detached empty list if none."""
    hooks = settings.get("hooks", {})
    if not isinstance(hooks, dict):
        raise _Obstructed(f"`hooks` in {settings_path} is not an object")
    lst = hooks.get(CAPTURE_EVENT, [])
    if not isinstance(lst, list):
        raise _Obstructed(f"`hooks.{CAPTURE_EVENT}` in {settings_path} is not a list")
    for block in lst:
        if not isinstance(block, dict) or not isinstance(block.get("hooks", []), list) \
                or not all(isinstance(h, dict) for h in block.get("hooks", [])):
            raise _Obstructed(f"`hooks.{CAPTURE_EVENT}` in {settings_path} has an entry of "
                              f"an unexpected shape")
    return lst


def _capture_drift(lst: list, script: Path) -> list[str]:
    found = [h for b in lst for h in b.get("hooks", []) if _is_capture(h)]
    if not found:
        return ["not registered"]
    drift = []
    if len(found) > 1:
        drift.append(f"registered {len(found)} times")
    h = found[0]
    if h.get("type") != "command":
        drift.append("handler type is not `command`")
    if h.get("command") != _capture_command(script):
        drift.append(f"command does not run {script}")
    return drift


def _register_capture(lst: list, script: Path) -> None:
    """Remove only the capture handlers (and blocks that held nothing else), then add one."""
    kept = []
    for block in lst:
        handlers = block.get("hooks", [])
        remaining = [h for h in handlers if not _is_capture(h)]
        if len(remaining) != len(handlers):
            block["hooks"] = remaining
            if not remaining:
                continue
        kept.append(block)
    lst[:] = kept
    lst.append({"hooks": [{
        "type": "command",
        "command": _capture_command(script),
        "timeout": CAPTURE_TIMEOUT,
    }]})


def install_session_capture(raw_path: str | None, check: bool) -> list[Step]:
    name = "session capture hook"
    if raw_path is None:
        return [Step(name, "skipped", "not requested; pass --session-capture with --instance")]
    cdir = claude_dir()
    if not cdir.is_dir():
        return [Step(name, "skipped",
                     f"no {cdir}: Claude Code is not installed here, so there is "
                     f"nothing to install into")]
    dest = Path(raw_path).expanduser().resolve()
    script = layout.framework_of(dest) / "scripts" / CAPTURE_SCRIPT
    if not script.is_file():
        return [Step(name, "absent",
                     f"{script} does not exist yet, so nothing is registered (a hook pointing "
                     f"at a missing script would fail every session). Create the instance, or "
                     f"bring it to this version with brainia-update.sh, then run this again")]
    settings_path = cdir / "settings.json"
    try:
        settings = _read_settings(settings_path)
        lst = _session_start(settings, settings_path)
    except _Obstructed as e:
        return [Step(name, "obstructed", f"{e}; not touching it")]

    drift = _capture_drift(lst, script)
    if not drift:
        return [Step(name, "ok", f"no change, {CAPTURE_EVENT} runs {script} in {settings_path}")]
    if check:
        state = "absent" if drift == ["not registered"] else "stale"
        return [Step(name, state, f"{'; '.join(drift)}; would register in {settings_path}")]
    lst = settings.setdefault("hooks", {}).setdefault(CAPTURE_EVENT, lst)
    _register_capture(lst, script)
    try:
        settings_path.write_bytes(
            (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    except OSError as e:
        return [Step(name, "obstructed", f"could not write {settings_path}: {e}")]
    return [Step(name, "written" if drift == ["not registered"] else "updated",
                 f"{'; '.join(drift)}; registered {CAPTURE_EVENT} in {settings_path}")]


# ------------------------------------------------------------ light mode (D26)

LIGHT_SPEC = HERE / "LIGHT.md"
LIGHT_START = "<!-- brainia:start -->"
LIGHT_END = "<!-- brainia:end -->"
# Copied from the clone, only when absent: starters, the person's from then on.
LIGHT_VAULT_COPIES = ("vault/map.md", "vault/entities.md")
# The routing rule's four folders, kept alive by an empty file (a connector or a viewer may
# drop an empty folder). Written empty, never copied from the clone.
LIGHT_VAULT_KEEP = ("vault/inbox/.gitkeep", "vault/projects/.gitkeep",
                    "vault/cross/.gitkeep", "vault/areas/.gitkeep")
CLAUDE_SHELL = "# CLAUDE.md\n\n@AGENTS.md\n"

def light_block() -> str | None:
    """The AGENTS.md block: the text from the start marker to the end marker in LIGHT.md,
    markers included, with LF line endings. One source, so the installer and a person
    pasting by hand agree."""
    if not LIGHT_SPEC.is_file():
        return None
    text = LIGHT_SPEC.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    a, b = text.find(LIGHT_START), text.find(LIGHT_END)
    if a < 0 or b < a:
        return None
    return text[a:b + len(LIGHT_END)]


BOM = b"\xef\xbb\xbf"
# Any other module's managed block in an instruction file (harnessing's pointer, say).
_OTHER_BLOCK = re.compile(r"<!--\s*[\w.-]+:start\s*-->")


def _full_marker(folder: Path) -> bool:
    return (layout.framework_of(folder) / VERSION_FILE).is_file() \
        or (folder / "vault/me/MY-PROFILE.md").is_file()


def _holds_light_block(folder: Path) -> bool:
    f = folder / "AGENTS.md"
    try:
        return f.is_file() and LIGHT_START in f.read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return False


def _is_brainia_folder(folder: Path) -> bool:
    return _full_marker(folder) or _holds_light_block(folder)


def _clone_root() -> Path:
    """The buistack clone root when this brainia folder sits in one, else this folder."""
    up = HERE.parent
    if (up / ".git").exists() or (up / ".claude-plugin" / "marketplace.json").is_file():
        return up
    return HERE


def _light_refusal(dest: Path) -> str | None:
    """Why dest cannot take a light vault, or None. A light vault goes in the person's own
    folder: never in the clone or a parent of it, never in or around a brainia instance."""
    root = _clone_root()
    if dest == root or root in dest.parents or dest == HERE or HERE in dest.parents:
        return (f"{dest} is the framework clone or inside it; light mode writes into the "
                f"person's own folder, never the clone")
    if dest in HERE.parents:
        return f"{dest} holds this framework clone; choose a folder that does not contain it"
    if "vault" in dest.parts:
        return f"{dest} is inside a folder called vault; light mode goes in the folder that holds vault/"
    if _full_marker(dest):
        return f"{dest} is a full brainia instance; light mode is for a folder without one"
    for anc in dest.parents:
        if _is_brainia_folder(anc):
            return f"{anc} above {dest} is already a brainia folder; never nest one inside another"
    if dest.is_dir():
        try:
            for child in sorted(dest.iterdir()):
                if child.is_dir() and not child.is_symlink() and _is_brainia_folder(child):
                    return (f"{child} inside {dest} is already a brainia folder; use that one "
                            f"or choose another folder")
        except OSError as e:
            return f"cannot read {dest}: {e}"
    return None


def _symlink_below(dest: Path, target: Path) -> Path | None:
    p = target
    while p != dest and dest in p.parents:
        if p.is_symlink():
            return p
        p = p.parent
    return None


def _old_layout(dest: Path) -> str | None:
    """Why nothing naming vault/areas/ may be written yet: the vault still has fronts/."""
    if not os.path.lexists(dest / "vault" / "fronts"):
        return None
    script = HERE / "scripts" / "migrate_areas.py"
    return (f"{dest / 'vault' / 'fronts'} exists and fronts are now called areas; creating "
            f"areas/ would start a second tree. Preview with python \"{script}\" --root "
            f"\"{dest}\", then add --apply, and run this again")


def _light_group(name: str, dest: Path, wanted: dict[str, bytes], check: bool,
                 also: str = "") -> Step:
    """Files created only when absent. Whatever exists is left exactly as it is, content
    included: these are starters, so a present file is current whatever it says."""
    missing = []
    for rel in wanted:
        target = dest / rel
        link = _symlink_below(dest, target)
        if link is not None:
            return Step(name, "obstructed", f"{link} is a symlink, not following or touching it")
        for anc in [target, *target.parents]:
            if anc == dest.parent:
                break
            if anc.exists() and not (anc.is_file() if anc == target else anc.is_dir()):
                return Step(name, "obstructed", f"{anc} exists and is not "
                            f"{'a file' if anc == target else 'a folder'}, not touching it")
        if not target.exists():
            missing.append(rel)
    if not missing:
        return Step(name, "ok", f"no change, {len(wanted)} file(s) already in {dest}")
    shown = ", ".join(missing[:3]) + (f" and {len(missing) - 3} more" if len(missing) > 3 else "")
    if check:
        return Step(name, "absent", f"would write {len(missing)} of {len(wanted)}: {shown}{also}")
    try:
        for rel in missing:
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            (dest / rel).write_bytes(wanted[rel])
    except OSError as e:
        return Step(name, "obstructed", f"could not write under {dest}: {e}")
    return Step(name, "written", f"wrote {len(missing)} of {len(wanted)}: {shown}{also}")


def _read_instruction_file(target: Path):
    """(text, had_bom, eol) of a text file, or a string saying why it cannot be handled."""
    raw = target.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return f"{target} is not UTF-8 text, so it is not touched"
    return text, raw.startswith(BOM), ("\r\n" if "\r\n" in text else "\n")


def _write_instruction_file(target: Path, text: str, bom: bool) -> None:
    target.write_bytes((BOM if bom else b"") + text.encode("utf-8"))


def _append(text: str, addition: str, eol: str) -> str:
    sep = "" if text.endswith(("\n", "\r\n")) or not text else eol
    return text + sep + (eol if text else "") + addition.replace("\n", eol) + eol


def _light_agents(dest: Path, block: str, check: bool, update_block: bool) -> Step:
    name = "container AGENTS.md"
    target = dest / "AGENTS.md"
    link = _symlink_below(dest, target)
    if link is not None:
        return Step(name, "obstructed", f"{link} is a symlink, not following or touching it")
    if target.exists() and not target.is_file():
        return Step(name, "obstructed", f"{target} exists and is not a file")
    if not target.is_file():
        if check:
            return Step(name, "absent", f"would write {target}")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            _write_instruction_file(target, "# AGENTS.md\n\n" + block + "\n", False)
        except OSError as e:
            return Step(name, "obstructed", f"could not write {target}: {e}")
        return Step(name, "written", f"wrote {target}")
    got = _read_instruction_file(target)
    if isinstance(got, str):
        return Step(name, "obstructed", got + f". The block to add is between the brainia "
                    f"markers in {LIGHT_SPEC}")
    text, bom, eol = got
    a, b = text.find(LIGHT_START), text.find(LIGHT_END)
    try:
        if a >= 0 and b >= a:
            have = text[a:b + len(LIGHT_END)].replace("\r\n", "\n")
            if have == block:
                return Step(name, "ok", f"no change, brainia block current in {target}")
            if check or not update_block:
                return Step(name, "stale", f"the brainia block in {target} differs from "
                            f"LIGHT.md. Changing the person's file needs their confirmation: "
                            f"run again with --update-block to replace only the text between "
                            f"the markers, or paste the block from {LIGHT_SPEC}")
            _write_instruction_file(target, text[:a] + block.replace("\n", eol)
                                    + text[b + len(LIGHT_END):], bom)
            return Step(name, "updated", f"replaced the brainia block in {target}; the rest "
                        f"is untouched")
        if a >= 0:
            return Step(name, "obstructed", f"{target} has a brainia start marker with no end "
                        f"marker; fix it by hand, the block is in {LIGHT_SPEC}")
        if _OTHER_BLOCK.search(text):
            if check:
                return Step(name, "absent", f"{target} holds another module's block and no "
                            f"brainia block; would append the brainia block after it")
            _write_instruction_file(target, _append(text, block, eol), bom)
            return Step(name, "updated", f"appended the brainia block to {target}; the rest "
                        f"is untouched")
    except OSError as e:
        return Step(name, "obstructed", f"could not write {target}: {e}")
    return Step(name, "obstructed",
                f"{target} is the person's and carries no brainia block. Not touching it: "
                f"changing it needs their confirmation. The block to add is between the "
                f"brainia markers in {LIGHT_SPEC} (brainia/LIGHT.md in the repository): "
                f"paste it at the end of the file")


def _light_claude(dest: Path, asked: bool, check: bool) -> Step:
    name = "container CLAUDE.md"
    if not asked and not claude_dir().is_dir():
        return Step(name, "skipped", f"Claude Code not detected (no {claude_dir()}); pass --claude-md "
                    "to write the shell anyway")
    target = dest / "CLAUDE.md"
    link = _symlink_below(dest, target)
    if link is not None:
        return Step(name, "obstructed", f"{link} is a symlink, not following or touching it")
    if target.exists() and not target.is_file():
        return Step(name, "obstructed", f"{target} exists and is not a file")
    try:
        if target.is_file():
            got = _read_instruction_file(target)
            if isinstance(got, str):
                return Step(name, "obstructed", got)
            text, bom, eol = got
            if "@AGENTS.md" in text.split():
                return Step(name, "ok", f"no change, {target} already imports AGENTS.md")
            if _OTHER_BLOCK.search(text):
                if check:
                    return Step(name, "absent", f"would append the @AGENTS.md import to {target}")
                _write_instruction_file(target, _append(text, "@AGENTS.md", eol), bom)
                return Step(name, "updated", f"appended @AGENTS.md to {target}")
            return Step(name, "obstructed", f"{target} is the person's and does not import "
                        f"@AGENTS.md. Not touching it: add that line by hand")
        if check:
            return Step(name, "absent", f"would write {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        _write_instruction_file(target, CLAUDE_SHELL, False)
    except OSError as e:
        return Step(name, "obstructed", f"could not write {target}: {e}")
    return Step(name, "written", f"wrote {target}")


def install_light(raw_path: str, check: bool, claude_md: bool, update_block: bool = False):
    """A generator, so main prints each step as it completes: a later failure cannot hide
    an earlier write."""
    dest = Path(raw_path).expanduser().resolve()
    if HERE.name == layout.FRAMEWORK:
        yield Step("light vault", "obstructed",
                   f"this is the framework of an instance, which holds no starters to copy: "
                   f"nothing is written to {dest}; run install.py from the clone's brainia "
                   f"folder instead")
        return
    own = _unshipped_vault_files(HERE)
    if own:
        yield Step("light vault", "obstructed",
                   f"this folder ({HERE}) holds vault content the framework does not ship "
                   f"({own[0]}...), so it is an instance in use and not a source for starters; "
                   f"run install.py from the framework clone")
        return
    why = _light_refusal(dest) or _old_layout(dest)
    if why:
        yield Step("light vault", "obstructed", why)
        return
    if dest.exists() and not dest.is_dir():
        yield Step("light vault", "obstructed", f"{dest} exists and is not a folder")
        return
    for ancestor in dest.parents:
        if ancestor.exists():
            if not ancestor.is_dir():
                yield Step("light vault", "obstructed",
                           f"{ancestor} exists and is not a folder, so {dest} cannot be created")
                return
            break
    block = light_block()
    templates = sorted((HERE / "06-templates").glob("*.md"))
    sources = [HERE / r for r in LIGHT_VAULT_COPIES]
    if block is None or not templates or not all(s.is_file() for s in sources):
        yield Step("light vault", "absent",
                   f"LIGHT.md (with its brainia markers), 06-templates/*.md or "
                   f"{', '.join(LIGHT_VAULT_COPIES)} are missing from this clone, so nothing "
                   f"is written to {dest}")
        return
    made = [str(a) for a in reversed(dest.parents) if not a.exists()]
    if not dest.exists():
        made.append(str(dest))
    also = (f"; {'would create' if check else 'creating'} the missing folder(s) "
            f"{', '.join(made)}" if made else "")
    vault = {r: (HERE / r).read_bytes() for r in LIGHT_VAULT_COPIES}
    vault.update({r: b"" for r in LIGHT_VAULT_KEEP})
    tpl = {f"06-templates/{f.name}": f.read_bytes() for f in templates}
    vault_step = _light_group("light vault", dest, vault, check, also)
    yield vault_step
    yield _light_group("light templates", dest, tpl, check)
    if vault_step.status == "obstructed":
        # An AGENTS.md pointing at a vault that was not created would mislead the assistant.
        yield Step("AGENTS.md", "skipped", "not written: the light vault above is obstructed")
        return
    yield _light_agents(dest, block, check, update_block)
    yield _light_claude(dest, claude_md, check)


def light_next_steps(dest: Path) -> list[str]:
    return ["",
            "Next, two things for the person:",
            f"  1. Add this line to your assistant's instructions: Before answering, read "
            f"`AGENTS.md` in {dest.name}.",
            "  2. Tell the assistant to interview you into your first project (LIGHT.md, "
            "step 5: one question at a time, stop when you say enough)."]


# ------------------------------------------------------------------------ main

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true",
                        help="report only, write nothing, exit 1 if incomplete")
    parser.add_argument("--instance", metavar="PATH", default=None,
                        help="also create (or verify) a brainia instance at PATH")
    parser.add_argument("--light", action="store_true",
                        help="with --instance: light mode, the vault skeleton, templates and "
                             "the container AGENTS.md only; no framework copy, no guard hook")
    parser.add_argument("--session-capture", action="store_true",
                        help="with --instance: also register the SessionStart hook that runs "
                             "the instance's scripts/session_capture.py (opt-in)")
    parser.add_argument("--claude-md", action="store_true",
                        help="with --light: also write the CLAUDE.md shell, even when "
                             "Claude Code is not detected")
    parser.add_argument("--update-block", action="store_true",
                        help="with --light: replace a changed brainia block in an existing "
                             "AGENTS.md (that file is the person's: without this it is only "
                             "reported as stale)")
    # A console or pipe on a legacy code page cannot print every path, and a report that
    # raises stops the install halfway.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = parser.parse_args(argv)
    if args.update_block and not args.light:
        parser.error("--update-block only applies with --light")
    if args.light and args.instance is None:
        parser.error("--light needs --instance <folder>")
    if args.session_capture and (args.instance is None or args.light):
        parser.error("--session-capture needs --instance <folder> of a full instance "
                     "(not --light)")
    if args.claude_md and not args.light:
        parser.error("--claude-md only applies with --light")

    version = _version_of(HERE) if (HERE / VERSION_FILE).is_file() else "unknown version"
    print(f"brainia {version}, installer for the clone at {HERE}")
    print()

    # Each item prints as it finishes, so a write is named even if a later item fails.
    steps: list[Step] = []
    if args.light:
        # Not the guard hook: light mode writes only inside the folder, never ~/.claude.
        items = (lambda: install_light(args.instance, args.check, args.claude_md,
                                     args.update_block),)
    else:
        items = (lambda: install_guard_hook(args.check),
                 lambda: install_instance(args.instance, args.check))
        if args.session_capture:
            items += (lambda: install_session_capture(args.instance, args.check),)
    for item in items:
        for step in item():
            print(step.line(), flush=True)
            steps.append(step)
    for note in NOTES:
        print(f"  note: {note}")

    incomplete = [s for s in steps if s.status in INCOMPLETE]
    if args.check:
        if incomplete:
            print(f"\n--check: {len(incomplete)} item(s) not installed or out of date.")
            return 1
        print("\n--check: install is complete.")
        return 0

    if incomplete:
        print(f"\n{len(incomplete)} item(s) are not installed or out of date. See detail above.")
        return 1
    if args.light:
        print("\n".join(light_next_steps(Path(args.instance).expanduser().resolve())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
