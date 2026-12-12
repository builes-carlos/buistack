#!/usr/bin/env python3
"""
Machine installer for brainia: the install verb, as harnessing/install-contract.md
defines it. Idempotent, local only, no prompts.

This is NOT the update verb. `brainia-update.sh` (and the `/update-brainia` skill)
fetches framework files from an upstream into an instance. This script never does
that and never overwrites an instance: it puts brainia onto this machine.

Two independent items, each safe to re-run:

  1. Guard hook (Claude Code only): copies global-hooks/guard-bulk-extraction.py
     into ~/.claude/hooks/ and registers it as a PreToolUse(Read) hook in
     ~/.claude/settings.json, so it applies in every session on the machine, not
     only in the project that happens to carry brainia. Reported as two lines, the
     script and the registration, because either can drift without the other.
     Unrelated settings (permissions, env, other hooks, even other handlers in the
     same matcher block) are never touched. A script already at the install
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
     .brainia-update.local, fronts/.activated.json, __pycache__, *.pyc, *.pyo, .trash/, tmp/,
     *.tmp, *.bak, *.backup-*, .DS_Store, Thumbs.db, and Obsidian's gitignored
     vault/.obsidian/workspace*, cache/, plugins/ and community-plugins.json. That is the
     whole guarantee: nothing wider is claimed about what else an instance may hold.
     Registering the instance's opt-in vault-write hook (hooks/guard-vault-writes.py) is
     not part of this installer. brainia-update.sh needs the instance to be a git repo: run
     `git init` in it (this script does not run git).

Light mode (`--instance <path> --light`, D26): for a person with a folder and an assistant, not a
machine. Writes only inside <path>, never into the clone, and copies no framework: the vault
skeleton (map.md, entities.md and the four routing folders), 06-templates/*.md and the
container's AGENTS.md. The AGENTS.md block is the text between the brainia markers in
LIGHT.md, the same text a person without a shell pastes. <path> may already hold the
person's own files: nothing existing is ever overwritten, except the text between the
markers of an AGENTS.md this installer wrote (a changed block is `stale`, repaired on a
run). An AGENTS.md with no markers is `obstructed`: it is the person's, and changing it
needs their confirmation, so the block is theirs to add. A CLAUDE.md shell (`@AGENTS.md`)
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
  python install.py --check [--instance <path> [--light]]       # report only, write nothing
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent

HOOK_NAME = "guard-bulk-extraction.py"
HOOK_SRC = HERE / "global-hooks" / HOOK_NAME
HOOK_MATCHER = "Read"
HOOK_STATUS_MESSAGE = "Guarding against raw bulk-export reads"
# In the first docstring line of every version of the guard script. A file at the
# install path without it is not ours, whatever else it is.
HOOK_OWNERSHIP_MARKER = b"blocks the Read tool on raw LLM-export artifacts"

VERSION_FILE = "BRAINIA-VERSION"
# What makes a folder a brainia instance. Both are framework files, so every
# instance carries them, and neither depends on what the folder is called.
INSTANCE_MARKERS = (VERSION_FILE, "brainia-update.sh")

# Every file the framework ships under vault/, relative to this folder: the skeleton an
# instance starts from, and exactly `git ls-files vault` run in brainia/ (a unit test
# compares them, so this list cannot drift silently). Anything else under vault/ is
# somebody's own content.
VAULT_SKELETON = frozenset({
    "vault/.obsidian/app.json",
    "vault/.obsidian/appearance.json",
    "vault/.obsidian/core-plugins.json",
    "vault/.obsidian/graph.json",
    "vault/cross/.gitkeep",
    "vault/entities.md",
    "vault/fronts/people/README.md",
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
    and private state, generated files, and the gitignored Obsidian state. `rel` is the
    path relative to this folder, split into parts.
    """
    name = rel[-1]
    if name in _EXCLUDED_NAMES or (is_dir and name in _EXCLUDED_DIRS):
        return True
    if any(fnmatch.fnmatch(name, g) for g in _EXCLUDED_GLOBS):
        return True
    if rel in ((".claude", "settings.local.json"), ("fronts", ".activated.json")):
        return True
    if len(rel) > 2 and rel[:2] == ("vault", ".obsidian"):
        return (rel[2].startswith("workspace")
                or rel[2] in ("cache", "plugins", "community-plugins.json"))
    return False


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


def _is_guard(handler: dict) -> bool:
    return HOOK_NAME in str(handler.get("command", ""))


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
            "command": f'python "{dst.as_posix()}"',
            "statusMessage": HOOK_STATUS_MESSAGE,
        }],
    })


def install_guard_hook(check: bool) -> list[Step]:
    claude_dir = Path.home() / ".claude"
    if not claude_dir.is_dir():
        return [Step("guard hook", "skipped",
                     f"no {claude_dir}: Claude Code is not installed here, so there is "
                     f"nothing to install into (the guard only exists for Claude Code)")]

    if not HOOK_SRC.is_file():
        return [Step("guard hook", "absent",
                     f"{HOOK_SRC} not found in this clone, so nothing can be installed or "
                     f"verified; whatever is installed is left exactly as it is")]

    steps: list[Step] = []
    dst = claude_dir / "hooks" / HOOK_NAME
    settings_path = claude_dir / "settings.json"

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
    if shutil.which("python") is None:
        # A fact about the machine this installer cannot repair, so a note and not a
        # state: it would otherwise keep every later run incomplete forever.
        NOTES.append("`python` is not on PATH and the registered hook runs as `python`: "
                     "the guard stays inert until it is")
    return steps


# ------------------------------------------------------------ item 2: instance

def _is_instance(path: Path) -> bool:
    return path.is_dir() and all((path / m).is_file() for m in INSTANCE_MARKERS)


def _unshipped_vault_files(folder: Path) -> list[str]:
    """Files under folder/vault that the framework does not ship, sorted. Empty for the
    framework clone. Anything here is somebody's own content (notes, a profile, the
    pre-5.0 layout, new Obsidian settings), whatever it is called and wherever it sits.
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
    return (folder / VERSION_FILE).read_bytes().decode("utf-8-sig").strip()


def install_instance(raw_path: str | None, check: bool) -> list[Step]:
    if raw_path is None:
        return [Step("instance", "skipped",
                     "not requested; pass --instance <path> to create one")]

    dest = Path(raw_path).expanduser().resolve()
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


def _copy_instance(dest: Path) -> None:
    """Copy into a sibling work folder, check it, then move it into place, so an
    interrupted copy never leaves something that looks like an instance.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    work = dest.parent / f".{dest.name}.installing-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    try:
        shutil.copytree(HERE, work, ignore=_copy_ignore)
        if not _is_instance(work):
            raise RuntimeError(f"the copy at {work} is not recognisable as an instance")
        if dest.is_dir():
            dest.rmdir()  # empty, checked by the caller
        os.replace(work, dest)
    finally:
        shutil.rmtree(work, ignore_errors=True)



# ------------------------------------------------------------ light mode (D26)

LIGHT_SPEC = HERE / "LIGHT.md"
LIGHT_START = "<!-- brainia:start -->"
LIGHT_END = "<!-- brainia:end -->"
# Copied from the clone, only when absent: starters, the person's from then on.
LIGHT_VAULT_COPIES = ("vault/map.md", "vault/entities.md")
# The routing rule's four folders, kept alive by an empty file (a connector or a viewer may
# drop an empty folder). Written empty, never copied from the clone.
LIGHT_VAULT_KEEP = ("vault/inbox/.gitkeep", "vault/projects/.gitkeep",
                    "vault/cross/.gitkeep", "vault/fronts/.gitkeep")
CLAUDE_SHELL = "# CLAUDE.md\n\n@AGENTS.md\n"

def light_block() -> str | None:
    """The AGENTS.md block: the text from the start marker to the end marker in LIGHT.md,
    markers included. One source, so the installer and a person pasting by hand agree."""
    if not LIGHT_SPEC.is_file():
        return None
    text = LIGHT_SPEC.read_text(encoding="utf-8")
    a, b = text.find(LIGHT_START), text.find(LIGHT_END)
    if a < 0 or b < a:
        return None
    return text[a:b + len(LIGHT_END)]


def _light_group(name: str, dest: Path, wanted: dict[str, bytes], check: bool) -> Step:
    """Files created only when absent. Whatever exists is left exactly as it is, content
    included: these are starters, so a present file is current whatever it says."""
    missing = []
    for rel in wanted:
        target = dest / rel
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
        return Step(name, "absent", f"would write {len(missing)} of {len(wanted)}: {shown}")
    try:
        for rel in missing:
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            (dest / rel).write_bytes(wanted[rel])
    except OSError as e:
        return Step(name, "obstructed", f"could not write under {dest}: {e}")
    return Step(name, "written", f"wrote {len(missing)} of {len(wanted)}: {shown}")


def _light_agents(dest: Path, block: str, check: bool) -> Step:
    name = "container AGENTS.md"
    target = dest / "AGENTS.md"
    if target.exists() and not target.is_file():
        return Step(name, "obstructed", f"{target} exists and is not a file")
    if not target.is_file():
        if check:
            return Step(name, "absent", f"would write {target}")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("# AGENTS.md\n\n" + block + "\n", encoding="utf-8", newline="\n")
        except OSError as e:
            return Step(name, "obstructed", f"could not write {target}: {e}")
        return Step(name, "written", f"wrote {target}")
    text = target.read_bytes().decode("utf-8-sig")
    a, b = text.find(LIGHT_START), text.find(LIGHT_END)
    if a < 0 or b < a:
        return Step(name, "obstructed",
                    f"{target} is the person's and carries no brainia block. Not touching it: "
                    f"changing it needs their confirmation, and the block to add is in LIGHT.md")
    have = text[a:b + len(LIGHT_END)]
    if have == block:
        return Step(name, "ok", f"no change, brainia block current in {target}")
    if check:
        return Step(name, "stale", f"the brainia block in {target} differs from LIGHT.md; "
                    f"would replace the text between the markers and nothing else")
    try:
        target.write_text(text[:a] + block + text[b + len(LIGHT_END):], encoding="utf-8",
                          newline="")
    except OSError as e:
        return Step(name, "obstructed", f"could not write {target}: {e}")
    return Step(name, "updated", f"replaced the brainia block in {target}; the rest is untouched")


def _light_claude(dest: Path, asked: bool, check: bool) -> Step:
    name = "container CLAUDE.md"
    if not asked and not (Path.home() / ".claude").is_dir():
        return Step(name, "skipped", "Claude Code not detected (no ~/.claude); pass --claude-md "
                    "to write the shell anyway")
    target = dest / "CLAUDE.md"
    if target.exists() and not target.is_file():
        return Step(name, "obstructed", f"{target} exists and is not a file")
    if target.is_file():
        if "@AGENTS.md" in target.read_bytes().decode("utf-8-sig", "replace").split():
            return Step(name, "ok", f"no change, {target} already imports AGENTS.md")
        return Step(name, "obstructed", f"{target} is the person's and does not import "
                    f"@AGENTS.md. Not touching it: add that line by hand")
    if check:
        return Step(name, "absent", f"would write {target}")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(CLAUDE_SHELL, encoding="utf-8", newline="\n")
    except OSError as e:
        return Step(name, "obstructed", f"could not write {target}: {e}")
    return Step(name, "written", f"wrote {target}")


def install_light(raw_path: str, check: bool, claude_md: bool) -> list[Step]:
    dest = Path(raw_path).expanduser().resolve()
    own = _unshipped_vault_files(HERE)
    if own:
        return [Step("light vault", "obstructed",
                     f"this folder ({HERE}) holds vault content the framework does not ship "
                     f"({own[0]}...), so it is an instance in use and not a source for starters; "
                     f"run install.py from the framework clone")]
    if dest == HERE or HERE in dest.parents:
        return [Step("light vault", "obstructed",
                     f"{dest} is the framework folder or inside it; light mode writes into "
                     f"the person's own folder, never the clone")]
    if _is_instance(dest):
        return [Step("light vault", "obstructed",
                     f"{dest} is a full brainia instance; light mode is for a folder without one")]
    if dest.exists() and not dest.is_dir():
        return [Step("light vault", "obstructed", f"{dest} exists and is not a folder")]
    for ancestor in dest.parents:
        if ancestor.exists():
            if not ancestor.is_dir():
                return [Step("light vault", "obstructed",
                             f"{ancestor} exists and is not a folder, so {dest} cannot be created")]
            break
    block = light_block()
    templates = sorted((HERE / "06-templates").glob("*.md"))
    sources = [HERE / r for r in LIGHT_VAULT_COPIES]
    if block is None or not templates or not all(s.is_file() for s in sources):
        return [Step("light vault", "absent",
                     f"LIGHT.md (with its brainia markers), 06-templates/*.md or "
                     f"{', '.join(LIGHT_VAULT_COPIES)} are missing from this clone, so nothing "
                     f"is written to {dest}")]
    vault = {r: (HERE / r).read_bytes() for r in LIGHT_VAULT_COPIES}
    vault.update({r: b"" for r in LIGHT_VAULT_KEEP})
    tpl = {f"06-templates/{f.name}": f.read_bytes() for f in templates}
    return [_light_group("light vault", dest, vault, check),
            _light_group("light templates", dest, tpl, check),
            _light_agents(dest, block, check),
            _light_claude(dest, claude_md, check)]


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
    parser.add_argument("--claude-md", action="store_true",
                        help="with --light: also write the CLAUDE.md shell, even when "
                             "Claude Code is not detected")
    args = parser.parse_args(argv)
    if args.light and args.instance is None:
        parser.error("--light needs --instance <folder>")
    if args.claude_md and not args.light:
        parser.error("--claude-md only applies with --light")

    version = _version_of(HERE) if (HERE / VERSION_FILE).is_file() else "unknown version"
    print(f"brainia {version}, installer for the clone at {HERE}")
    print()

    # Each item prints as it finishes, so a write is named even if a later item fails.
    steps: list[Step] = []
    if args.light:
        # Not the guard hook: light mode writes only inside the folder, never ~/.claude.
        items = (lambda: install_light(args.instance, args.check, args.claude_md),)
    else:
        items = (lambda: install_guard_hook(args.check),
                 lambda: install_instance(args.instance, args.check))
    for item in items:
        done = item()
        for step in done:
            print(step.line(), flush=True)
        steps += done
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
