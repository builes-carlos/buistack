#!/usr/bin/env python3
"""
Idempotent installer for harnessing.

Four independent operations, each safe to re-run:

  1. Skills bootstrap: links the three harnessing skills into ~/.claude/skills/
                        so /harnessing-init, /harnessing-audit and /office-hours
                        exist as slash commands, and so the installed skill IS
                        the clone rather than a snapshot of it -- a `git pull`
                        updates the machine, nothing to fall out of date. A
                        symlink on Linux; a directory junction on
                        Windows, since `os.symlink` there needs Developer Mode
                        or admin and can't be relied on. If neither linking
                        method works, falls back to a plain copy and says so.
                        Claude Code only, Codex and Gemini have no equivalent
                        skill mechanism in this stack, they get the doctrine
                        pointer instead (operation 2).
  1b. Role agents:      copies the five crew roles into ~/.claude/agents/ as agent
                        types, so `Gaudi`, `MarcoPolo`, `Faber`, `Testarossa` and `Janus` are
                        names the harness itself knows rather than strings living
                        inside a prompt. Two things follow from that and neither is
                        cosmetic: the model each role runs on comes from its
                        definition instead of every call having to remember it, and
                        usage gets attributed per role, so the bill says which role
                        spent it. Copied rather than linked: these are single files,
                        and the linking used for skills is directory-only on Windows.
                        Claude Code only.
  2. Doctrine pointer: writes a short block into AGENTS.md, CLAUDE.md and
                        GEMINI.md at a given directory, between
                        `<!-- harnessing:start -->` / `<!-- harnessing:end -->`
                        markers, one file per agent detected on the machine.
  3. Hooks: registers two Claude Code hooks. A SessionStart hook injects
                        doctrine/condensed.md into context at the start of every
                        session, regardless of which directory the agent was
                        opened in. A PreToolUse hook matching the Agent tool
                        enforces the two dispatch rules doctrine text alone
                        wasn't enough for: it denies every Agent call whose model
                        is not determined (no `model` argument, or `inherit`, and
                        no model in the agent type's own definition; a model set
                        in the definition counts; `fork` is exempt), with a
                        role-specific reason for Faber, MarcoPolo, Testarossa and
                        Janus, and it asks (rather than silently allowing or
                        blocking) when a role already dispatched this session is
                        dispatched again.

Nothing a person wrote is lost. Ownership is decided by content, never by name: a file or
folder is a module's when it holds what some version of it published (its shipped.sha256).
Anything else at a managed path is reported and left alone; an installed copy someone
edited, the doctrine block it replaces and the settings.json it edits are saved under
~/.buistack/backups first. settings.json is edited in place, so what is not harnessing's
stays byte for byte. Nothing is written inside a buistack source folder, one run at a time
holds ~/.buistack/install.lock, and ~/.buistack/doctrine-path records where the doctrine is.

Stdlib only. Runs on Windows and Linux.

Usage:
  python install.py --check              # report only, write nothing, exit 1 if incomplete
  python install.py                      # run all operations; the doctrine pointer goes at cwd
  python install.py --path <dir>         # write the doctrine pointer at <dir> instead of cwd

The pointer is for a project. At or under this source tree (the folder holding this
file) it is never written, so the documented bootstrap from a fresh clone leaves the
clone clean; run it with --path <your project> to point a project at the doctrine.
  python install.py --skip-skills
  python install.py --skip-agents
  python install.py --skip-doctrine
  python install.py --skip-hook

Called directly by a human once, right after cloning, to bootstrap the
skills. Called again by /harnessing-init with --path set to whatever level
the user confirmed, and by re-runs of the skill to keep the install current.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCTRINE_DIR = HERE / "doctrine"
CONDENSED_DOCTRINE = DOCTRINE_DIR / "condensed.md"
UNIVERSAL_DOCTRINE = DOCTRINE_DIR / "universal.md"
SKILLS_DIR = HERE / "skills"
AGENTS_DIR = HERE / "agents"
HOOKS_SRC_DIR = HERE / "hooks"

MARKER_START = "<!-- harnessing:start -->"
MARKER_END = "<!-- harnessing:end -->"
DOCTRINE_HEADING = "## harnessing doctrine"
# condensed.md's own heading. The pointer names it so an agent can tell whether that text is
# already in its context; a test keeps the two equal.
CONDENSED_TITLE = "Doctrine, condensed"

# agent key -> (home marker dir, file this agent reads natively)
AGENT_FILES = {
    "claude": "CLAUDE.md",
    "codex": "AGENTS.md",
    "gemini": "GEMINI.md",
}
AGENT_HOME_MARKERS = {
    "claude": ".claude",
    "codex": ".codex",
    "gemini": ".gemini",
}

SKILL_NAMES = ["harnessing-init", "harnessing-audit", "office-hours"]
# The five crew roles, as agent types. Lowercase because that is what a
# `subagent_type` argument carries; the doctrine names them capitalised.
ROLE_AGENT_NAMES = ["gaudi", "marcopolo", "faber", "testarossa", "janus"]


@dataclass
class HookDef:
    event: str                       # the Claude Code hook event this registers under
    src: Path                        # source script in this clone
    installed_name: str              # filename copied into ~/.claude/hooks/
    matcher: str | None              # matcher value, or None to apply to every trigger
    build_command: "Callable[[Path], str]"  # installed script path -> command string
    prereq: Path | None = None       # a file that must exist for this hook to make sense


HOOK_DEFS = [
    HookDef(
        event="SessionStart",
        src=HOOKS_SRC_DIR / "inject_doctrine.py",
        installed_name="harnessing_inject_doctrine.py",
        matcher=None,
        build_command=lambda dst: f'python "{dst.as_posix()}" "{CONDENSED_DOCTRINE.as_posix()}"',
        prereq=CONDENSED_DOCTRINE,
    ),
    HookDef(
        event="PreToolUse",
        src=HOOKS_SRC_DIR / "guard_agent_dispatch.py",
        installed_name="harnessing_guard_agent_dispatch.py",
        matcher="Agent",
        build_command=lambda dst: f'python "{dst.as_posix()}"',
    ),
]


@dataclass
class Step:
    name: str
    status: str  # "written" | "updated" | "skipped" | "missing" | "ok"
    detail: str

    def line(self) -> str:
        return f"  [{self.status:<8}] {self.name}: {self.detail}"


# ── what an install keeps ────────────────────────────────────────────────────

_lock_depth = 0


def state_dir() -> Path:
    """Outside every agent's folder, so nothing kept here is loaded as a skill or an agent."""
    return Path.home() / ".buistack"


def lock_path() -> Path:
    return state_dir() / "install.lock"


def _lock(handle) -> None:
    if os.name == "nt":
        import msvcrt
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextlib.contextmanager
def install_lock():
    """One install at a time: two can meet, since every session start repairs links.
    Yields False when another run holds the lock. The system drops it with the process, so
    a killed run leaves nothing to clear.
    """
    global _lock_depth
    handle = None
    if not _lock_depth:
        try:
            state_dir().mkdir(parents=True, exist_ok=True)
            handle = open(lock_path(), "a+b")
        except OSError:
            pass   # no usable state folder: whatever needs it fails and says so
    if handle is not None:
        try:
            _lock(handle)
        except OSError:
            handle.close()
            yield False
            return
    _lock_depth += 1
    try:
        yield True
    finally:
        _lock_depth -= 1
        if handle is not None:
            handle.close()


def busy_message() -> str:
    return "another install is running; nothing changed. Run this again when it finishes"


def digest(data: bytes) -> str:
    """Line endings do not count: a checkout may turn LF into CRLF."""
    return hashlib.sha256(data.replace(b"\r", b"")).hexdigest()


def shipped_files(module: Path) -> list[tuple[str, str]]:
    """(digest, path in the module) for every version of every file the module has
    published: its shipped.sha256, written by scripts/gen_shipped.py.
    """
    try:
        lines = (module / "shipped.sha256").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [tuple(line.split(" ", 1)) for line in lines if line and not line.startswith("#")]


def is_published(data: bytes, module: Path, current: Path) -> bool:
    wanted = digest(data)
    return ((current.is_file() and digest(current.read_bytes()) == wanted)
            or any(d == wanted for d, _ in shipped_files(module)))


_backup_run: Path | None = None


def backup(path: Path, key: str, data: bytes | None = None) -> Path:
    """Save `path` (or `data`, a part of it) before it is replaced."""
    global _backup_run
    if _backup_run is None or state_dir() not in _backup_run.parents:
        _backup_run = state_dir() / "backups" / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
    dest = _backup_run / key
    n = 1
    while dest.exists():
        n += 1
        dest = _backup_run / f"{key}.{n}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(path.read_bytes() if data is None else data)
    return dest


def source_root(path: Path) -> Path | None:
    """The buistack source folder `path` resolves into, links followed, or None."""
    resolved = path.resolve()
    for folder in (resolved, *resolved.parents):
        for manifest, names in (("plugin.json", ("harnessing", "devaing", "brainia")),
                                ("marketplace.json", ("buistack",))):
            try:
                data = json.loads((folder / ".claude-plugin" / manifest).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and data.get("name") in names:
                return folder
    return None


def refusal(name: str, path: Path) -> "Step | None":
    root = source_root(path)
    if root is None:
        return None
    return Step(name, "missing", f"obstructed: {path} resolves into a buistack source folder "
                                 f"({root}); nothing is written there")


def write_file(dest: Path, data: bytes) -> None:
    """Whole or not at all: half a settings.json is a person's configuration lost. A link
    is followed, so it stays a link.
    """
    dest = dest.resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=dest.parent, prefix=f".{dest.name}.")
    os.close(handle)
    tmp = Path(name)
    try:
        tmp.write_bytes(data)
        if dest.is_file():
            shutil.copymode(dest, tmp)
        else:
            tmp.chmod(0o644)
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)


def failed(name: str, error: Exception) -> "Step":
    return Step(name, "missing", f"failed, and nothing else was skipped: {error}")


def record_doctrine(check: bool) -> list["Step"]:
    """Where a trade module, on any runtime, finds the doctrine."""
    path = state_dir() / "doctrine-path"
    wanted = DOCTRINE_DIR.as_posix().encode("utf-8")
    if path.is_file() and path.read_bytes() == wanted:
        return [Step("doctrine record", "ok", f"{path} names {DOCTRINE_DIR}")]
    if check:
        return [Step("doctrine record", "missing", f"would write {path}")]
    status = "updated" if path.is_file() else "written"
    write_file(path, wanted)
    return [Step("doctrine record", status, f"{path} names {DOCTRINE_DIR}")]


def detect_agents() -> dict[str, bool]:
    home = Path.home()
    return {agent: (home / marker).is_dir() for agent, marker in AGENT_HOME_MARKERS.items()}


def doctrine_pointer_block(target_dir: Path) -> str:
    try:
        rel = Path(
            __import__("os").path.relpath(DOCTRINE_DIR, target_dir)
        ).as_posix()
    except ValueError:
        # different drive on Windows, relpath can't cross it
        rel = DOCTRINE_DIR.as_posix()
    return (
        f"{MARKER_START}\n"
        "## harnessing doctrine\n\n"
        f"Read `{rel}/universal.md` before doing anything in this session, "
        f'unless the text headed "{CONDENSED_TITLE}" is already in your '
        "context: its rules are then in force, and you open the full text for "
        "the detail behind one of them or for a case they do not cover. The "
        "doctrine governs how work gets dispatched to an agent: agent roles, "
        "when a fresh one is worth its read-the-world cost, when review needs "
        "a clean context, how much rigor a change needs.\n\n"
        "Where harnessing's hook is installed, Claude Code's main session "
        "starts with the condensed version (see harnessing/hooks/).\n"
        f"{MARKER_END}\n"
    )


def read_exact(path: Path) -> str:
    """The file's text with its line endings as they are. read_text() turns them all into
    \\n, and writing that back converts the whole file to the platform's own."""
    return path.read_bytes().decode("utf-8")


def newline_of(text: str) -> str:
    """The line ending most of `text` uses, or the platform's when it has none."""
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    if not crlf and not lf:
        return os.linesep
    return "\r\n" if crlf > lf else "\n"


def replace_or_append_block(existing: str, block: str) -> tuple[str, bool]:
    """Return (new_content, changed). Never touches anything outside the markers, line
    endings included: `existing` comes from read_exact() and the block takes its endings.
    """
    nl = newline_of(existing)
    start = existing.find(MARKER_START)
    end = existing.find(MARKER_END)
    if start != -1 and end != -1 and end > start:
        end_full = end + len(MARKER_END)
        block = block.rstrip("\n")
        if existing[start:end_full].replace("\r\n", "\n") == block:
            return existing, False
        return existing[:start] + block.replace("\n", nl) + existing[end_full:], True
    if existing and not existing.endswith("\n"):
        existing += nl
    return existing + (nl if existing else "") + block.replace("\n", nl), True


def inherits_block(target_dir: Path, filename: str) -> Path | None:
    """Return the ancestor that already carries the doctrine block, if any.

    AGENTS.md and CLAUDE.md load the one in the working directory plus every
    parent, so a block at the container level already reaches every directory
    under it. Writing a second one further down would duplicate a rule across
    two layers, which is exactly what the doctrine forbids and what the audit
    is meant to catch. Reporting it as missing sends the reader to create the
    duplication.
    """
    for ancestor in target_dir.parents:
        candidate = ancestor / filename
        if candidate.is_file() and MARKER_START in candidate.read_text(encoding="utf-8"):
            return candidate
    return None


def install_doctrine_pointer(target_dir: Path, agents: dict[str, bool], check: bool) -> list[Step]:
    steps: list[Step] = []
    if not UNIVERSAL_DOCTRINE.is_file():
        steps.append(Step("doctrine pointer", "missing",
                           f"{UNIVERSAL_DOCTRINE} does not exist, nothing to point to"))
        return steps

    # The pointer is for a project that wants the doctrine. Written into this source tree it
    # would dirty a clone that the documented install is meant to leave clean (and the plugin
    # source is this folder), so a target at or under it is skipped, never written.
    # The buistack clone root (the folder holding .claude-plugin/marketplace.json next to this
    # module) is source too: `python harnessing/install.py` run from there must not write either.
    resolved = target_dir.resolve()
    if source_root(resolved) is not None:
        steps.append(Step("doctrine pointer", "ok",
                           "target is the buistack source tree itself; the doctrine lives here, "
                           "nothing written. Pass --path <your project> to point a project at it"))
        return steps
    if not resolved.is_dir():
        steps.append(Step("doctrine pointer", "missing",
                           f"--path {target_dir} is not an existing directory, nothing written"))
        return steps

    block = doctrine_pointer_block(target_dir)
    for agent, present in agents.items():
        if not present:
            continue
        filename = AGENT_FILES[agent]
        path = target_dir / filename
        existing = read_exact(path) if path.is_file() else ""

        if MARKER_START not in existing and DOCTRINE_HEADING in existing:
            # A hand-written section with the same heading and no markers: appending the marked
            # block would duplicate the rule in one file, so leave the file alone.
            steps.append(Step(filename, "ok", "has a '## harnessing doctrine' section without markers; not touched"))
            continue

        if MARKER_START not in existing:
            inherited = inherits_block(target_dir, filename)
            if inherited is not None:
                steps.append(Step(filename, "ok",
                                   f"doctrine block inherited from {inherited}"))
                continue

        new_content, changed = replace_or_append_block(existing, block)
        refused = refusal(filename, path) if changed and path.is_symlink() else None
        if refused:
            steps.append(refused)
            continue

        if not changed:
            steps.append(Step(filename, "ok", "doctrine block already current"))
            continue

        if check:
            reason = "would create" if not path.is_file() else "would update"
            steps.append(Step(filename, "missing", f"{reason} doctrine block at {path}"))
            continue

        saved = ""
        start, end = existing.find(MARKER_START), existing.find(MARKER_END)
        if start != -1 and end > start:
            old = existing[start:end + len(MARKER_END)].encode("utf-8")
            saved = f"; the block it replaced is saved at {backup(path, filename, old)}"
        write_file(path, new_content.encode("utf-8"))
        steps.append(Step(filename, "written" if not existing else "updated",
                           f"doctrine block at {path}{saved}"))
    return steps


def _is_junction(path: Path) -> bool:
    """Path.is_junction() is 3.12+, and this installer declares no minimum version."""
    try:
        return path.is_junction()
    except AttributeError:
        # Before 3.12: a reparse point that is not a symlink. Missing it would treat the
        # junction as a folder and delete the source through it.
        try:
            attributes = getattr(os.lstat(path), "st_file_attributes", 0)
        except OSError:
            return False
        return bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)) and not path.is_symlink()


def _link_target(dest: Path) -> str:
    try:
        target = os.readlink(dest)
    except OSError:
        return "unreadable target"
    return target[4:] if target.startswith("\\\\?\\") else target


def _survey_copy(dest: Path, src: Path) -> tuple[list[Path], list[Path]] | None:
    """(published files, edited files) of an installed copy, or None when the folder is
    not provably the module's: it holds something the module never shipped, or nothing in
    it is a published version. An empty folder has nothing to lose.
    """
    module = src.parent.parent
    prefix = f"skills/{src.name}/"
    names = {f.name for f in src.glob("*.md")} | {k[len(prefix):] for _, k in shipped_files(module)
                                                  if k.startswith(prefix)}
    ours, edited = [], []
    for f in sorted(dest.iterdir()):
        if f.is_symlink() or _is_junction(f) or not f.is_file() or f.name not in names:
            return None
        (ours if is_published(f.read_bytes(), module, src / f.name) else edited).append(f)
    if edited and not ours:
        return None
    return ours, edited


def _skill_state(dest: Path, src: Path) -> tuple[str, str]:
    """Classify what is currently at `dest`, without changing anything.

    Returns (state, detail) where state is one of: absent, linked, linked_elsewhere (to
    this skill in another buistack clone), dangling, copied_current, copied_stale,
    copied_edited, obstructed
    """
    if dest.is_symlink() or _is_junction(dest):
        target = _link_target(dest)
        if not dest.exists():  # follows the link/junction; False means the target is gone
            ours = target.replace("\\", "/").rstrip("/").endswith(
                f"{src.parent.parent.name}/skills/{src.name}")
            return ("dangling" if ours else "obstructed"), target
        if src.is_dir() and os.path.samefile(dest, src):
            return "linked", ""
        other = dest.resolve()
        if (other.name, other.parent.name) == (src.name, "skills") and source_root(other):
            return "linked_elsewhere", target
        return "obstructed", target

    if dest.is_dir():
        # The skills folder is itself a link to the source: the same files, not a copy.
        if src.is_dir() and os.path.samefile(dest, src):
            return "linked", ""
        survey = _survey_copy(dest, src)
        if survey is None:
            return "obstructed", ""
        if survey[1]:
            return "copied_edited", ""
        same = all(
            (dest / f.name).is_file()
            and digest((dest / f.name).read_bytes()) == digest(f.read_bytes())
            for f in src.glob("*.md")
        )
        return ("copied_current" if same else "copied_stale"), ""

    if dest.exists():
        return "obstructed", ""

    return "absent", ""


def _remove_installed_skill(dest: Path, first: list[Path] | None = None) -> None:
    """Remove whatever this installer put at `dest`: a link as a link, a copy file by
    file and never recursively, so nothing is reached through a link. `first` goes
    before the rest, so that a removal cut short leaves a folder still recognized.
    Callers have already verified `dest` is theirs to remove.
    """
    if dest.is_symlink():
        # Windows requires RemoveDirectory (rmdir), not DeleteFile (unlink), for
        # any directory reparse point, including a directory symlink.
        dest.rmdir() if os.name == "nt" else dest.unlink()
    elif _is_junction(dest):
        dest.rmdir()
    elif dest.is_dir():
        first = first or []
        for f in first + [f for f in dest.iterdir() if f not in first]:
            f.unlink()
        dest.rmdir()
    elif dest.is_file():
        raise RuntimeError(f"refusing to remove {dest}: it is a file, not a link, "
                            f"junction, or directory this installer owns")


def _make_link(src: Path, dest: Path) -> str:
    """A symlink, or on Windows without that privilege a directory junction. No shell, so
    no character in either path can be misread. Raises OSError when neither works.
    """
    try:
        os.symlink(src, dest, target_is_directory=True)
        return "symlink"
    except OSError as e:
        if os.name != "nt":
            raise
        existed = os.path.lexists(dest)
        try:
            from _winapi import CreateJunction   # private to CPython, in every Windows build
            CreateJunction(str(src), str(dest))
        except (ImportError, OSError) as second:
            if not existed:
                with contextlib.suppress(OSError):
                    dest.rmdir()
            raise OSError(f"symlink failed ({e}); junction failed ({second})") from None
        return "junction"


def _link_skill(src: Path, dest: Path) -> tuple[str, str]:
    """A link, or a plain copy where no link can be made rather than no skill at all.
    Returns (method, note); the note says why it is a copy.
    """
    try:
        return _make_link(src, dest), ""
    except OSError as e:
        note = str(e)
    dest.mkdir()   # fails on anything that is there
    for f in src.glob("*.md"):
        shutil.copyfile(f, dest / f.name)
    return "copy", note


def _can_link(src: Path, beside: Path) -> bool:
    """Tried next to the destination, so that a current copy is only removed for a link."""
    with tempfile.TemporaryDirectory(dir=beside, prefix=".probe-") as scratch:
        link = Path(scratch) / "link"
        try:
            _make_link(src, link)
        except OSError:
            return False
        _remove_installed_skill(link)   # before the scratch folder is deleted
    return True


def _install_one_skill(name: str, src: Path, dest: Path, check: bool, adopt: bool = False) -> Step:
    """`adopt` takes over a link into another clone: asked for by running the installer,
    never by the session-start repair, which would move links back and forth.
    """
    # Classify what's at `dest` before asking whether `src` exists: a dangling
    # link and an already-good link are dest-only facts, true whether or not
    # this run's source is present.
    state, extra = _skill_state(dest, src)

    if state == "linked" or (state == "linked_elsewhere" and not adopt):
        return Step(name, "ok", f"linked and resolving at {dest}")

    if not src.is_dir():
        # Verify the source before removing anything: no source means no basis to touch
        # what is already there. A stale skill beats no skill.
        return Step(name, "missing", f"{src} not found in this clone"
                    + ("" if state == "absent" else f"; leaving {dest} as it is")
                    + (f", linked but dangling (target: {extra})" if state == "dangling" else ""))

    if state == "obstructed":
        return Step(name, "missing",
                     f"obstructed: {dest} is not a link or a copy this installer can recognize "
                     f"as its own -- not touching it. Move it away and run again")

    action = {
        "absent": f"would link {dest} -> {src}",
        "linked_elsewhere": f"linked to another clone ({extra}); would relink to {src}",
        "dangling": f"linked but dangling (target: {extra}); would relink {dest} -> {src}",
        "copied_current": f"copied and current at {dest}; would replace with a link to {src}",
        "copied_stale": f"copied and stale at {dest}; would replace with a current link to {src}",
        "copied_edited": f"copied and stale at {dest}, edited since; would back it up and "
                         f"replace it with a link to {src}",
    }[state]

    if state == "copied_current" and not _can_link(src, dest.parent):
        return Step(name, "ok", f"copied and current at {dest} (this machine cannot link)")

    if check:
        return Step(name, "missing", action)

    saved = f"; it was linked to {extra}" if state == "linked_elsewhere" else ""
    edited: list[Path] = []
    if state == "copied_edited":
        edited = _survey_copy(dest, src)[1]
        where = [backup(f, f"skills/{name}/{f.name}") for f in edited]
        saved = f"; your edited copy is saved in {where[0].parent}"
    if state != "absent":
        _remove_installed_skill(dest, edited)

    dest.parent.mkdir(parents=True, exist_ok=True)
    method, note = _link_skill(src, dest)
    status = "written" if state == "absent" else "updated"
    if method == "copy":
        return Step(name, status, f"copied to {dest} (linking failed -- {note}){saved}")
    return Step(name, status, f"linked ({method}) {dest} -> {src}{saved}")


def install_skills(check: bool, adopt: bool = False, module_skills: Path | None = None) -> list[Step]:
    """harnessing's skills, plus those of a module that requires it (`module_skills`)."""
    steps: list[Step] = []
    claude_skills_dir = Path.home() / ".claude" / "skills"
    if not (Path.home() / ".claude").is_dir():
        steps.append(Step("skills", "skipped", "no ~/.claude on this machine"))
        return steps

    refused = refusal("skills", claude_skills_dir)
    if refused:
        return [refused]

    sources = [SKILLS_DIR / name for name in SKILL_NAMES]
    if module_skills is not None:
        theirs = sorted(p for p in module_skills.resolve().glob("*") if p.is_dir())
        if not theirs:
            steps.append(Step("skills", "missing", f"no skill folders under {module_skills}"))
        sources = theirs + sources

    with contextlib.nullcontext(True) if check else install_lock() as held:
        if not held:
            return [Step("skills", "missing", busy_message())]
        for src in sources:
            try:
                steps.append(_install_one_skill(src.name, src, claude_skills_dir / src.name, check, adopt))
            except Exception as e:
                steps.append(failed(src.name, e))
    return steps


def install_role_agents(check: bool) -> list[Step]:
    """Copy each role definition into ~/.claude/agents/, skipping one already
    identical and leaving alone one it cannot recognize. A copy rather than a link: these are single files, and a junction,
    the Windows fallback, links directories only.
    """
    steps: list[Step] = []
    claude_dir = Path.home() / ".claude"
    if not claude_dir.is_dir():
        steps.append(Step("role agents", "skipped", "no ~/.claude on this machine"))
        return steps

    dest_dir = claude_dir / "agents"
    refused = refusal("role agents", dest_dir)
    if refused:
        return [refused]
    for name in ROLE_AGENT_NAMES:
        try:
            steps.append(_install_one_agent(name, dest_dir / f"{name}.md", check))
        except Exception as e:
            steps.append(failed(f"agent {name}", e))
    return steps


def _install_one_agent(name: str, dest: Path, check: bool) -> Step:
    label = f"agent {name}"
    src = AGENTS_DIR / f"{name}.md"

    if not src.is_file():
        return Step(label, "missing", f"{src} not found")
    if dest.is_symlink():   # writing would go through it, to wherever it leads
        if dest.exists() and os.path.samefile(dest, src):
            return Step(label, "ok", f"current at {dest}, a link to {src}")
        return Step(label, "missing", f"obstructed: {dest} is a link, leaving it alone")
    if dest.exists() and not dest.is_file():
        return Step(label, "missing", f"{dest} exists and is not a file, leaving it alone")

    wanted = src.read_bytes()
    if dest.is_file() and digest(dest.read_bytes()) == digest(wanted):
        return Step(label, "ok", f"current at {dest}")
    if dest.is_file() and not is_published(dest.read_bytes(), HERE, src):
        return Step(label, "missing",
                     f"obstructed: {dest} is not a version harnessing published (yours, or "
                     f"edited) -- leaving it alone. Move it away and run again")

    status = "updated" if dest.is_file() else "written"
    if check:
        return Step(label, "missing", f"would {'update' if status == 'updated' else 'write'} {dest}")

    write_file(dest, wanted.decode("utf-8").replace("\r\n", "\n").replace("\n", os.linesep).encode("utf-8"))
    return Step(label, status, f"copied {src.name} to {dest}")


def dead_paths(command: str, names: set[str]) -> list[str]:
    """The absolute paths in a registered command that end in one of `names` and lead to no
    file. A path that cannot be resolved from here (relative, or with a variable this
    process does not have) is not called dead.
    """
    dead = []
    for quoted, single, bare in re.findall(r'"([^"]*)"|\'([^\']*)\'|(\S+)', command):
        text = os.path.expandvars(os.path.expanduser(quoted or single or bare))
        path = Path(text)
        if re.search(r"[$%]", text) or not path.is_absolute():
            continue
        if path.name in names and not os.path.isfile(path):
            dead.append(str(path))
    return dead


_SKIP = re.compile(r"[ \t\r\n,]*")
_COLON = re.compile(r"[ \t\r\n]*:[ \t\r\n]*")


def _members(text: str, path: tuple) -> tuple[int, list[tuple], int]:
    """Where the object or array at `path` sits in JSON `text`: its opening bracket, its
    members as (key or index, start, value start, end), and its closing bracket.
    settings.json is edited through these, so every byte that is not ours stays as it was.
    """
    opening = _SKIP.match(text).end()
    for wanted in path:
        opening = {m[0]: m[2] for m in _scan(text, opening)[0]}[wanted]
    members, closing = _scan(text, opening)
    return opening, members, closing


def _scan(text: str, opening: int) -> tuple[list[tuple], int]:
    decoder = json.JSONDecoder()
    closing = "}" if text[opening] == "{" else "]"
    members: list[tuple] = []
    i = opening + 1
    while True:
        i = _SKIP.match(text, i).end()
        if text[i] == closing:
            return members, i
        start, key = i, len(members)
        if closing == "}":
            key, i = decoder.raw_decode(text, i)
            i = _COLON.match(text, i).end()
        end = decoder.raw_decode(text, i)[1]
        members.append((key, start, i, end))
        i = end


def _set(text: str, path: tuple, value: str) -> str:
    _, members, _ = _members(text, path[:-1])
    _, _, start, end = {m[0]: m for m in members}[path[-1]]
    return text[:start] + json.dumps(value, ensure_ascii=False) + text[end:]


def _delete(text: str, path: tuple) -> str:
    """Remove one element of an array, with the comma that goes with it."""
    opening, members, closing = _members(text, path[:-1])
    i = path[-1]
    if len(members) == 1:
        return text[:opening + 1] + text[closing:]
    if i == 0:
        return text[:members[0][1]] + text[members[1][1]:]
    return text[:members[i - 1][3]] + text[members[i][3]:]


def _add(text: str, path: tuple, value, key: str | None = None) -> str:
    """Append to the array or object at `path`, indented the way the file is."""
    opening, members, closing = _members(text, path)
    nl = newline_of(text)
    indented = re.search(r"\n([ \t]+)\S", text)
    unit = indented.group(1) if indented else "  "
    line = text[text.rfind("\n", 0, opening) + 1:opening]
    base = line[:len(line) - len(line.lstrip(" \t"))]
    body = json.dumps(value, indent=unit, ensure_ascii=False).replace("\n", nl + base + unit)
    if key is not None:
        body = f"{json.dumps(key)}: {body}"
    if members:
        end = members[-1][3]
        return text[:end] + f",{nl}{base}{unit}{body}" + text[end:]
    return text[:opening + 1] + f"{nl}{base}{unit}{body}{nl}{base}" + text[closing:]


def _our_commands(settings, hd: HookDef) -> list[tuple]:
    """(block, position, command) of every registration of this hook: a command of exactly
    the shape this installer writes, wherever its paths lead. One that only mentions the
    script is somebody else's.
    """
    hooks = settings.get("hooks", {}) if isinstance(settings, dict) else None
    blocks = hooks.get(hd.event, []) if isinstance(hooks, dict) else None
    if not isinstance(blocks, list):
        raise ValueError("settings.json does not have the shape Claude Code reads "
                         f"(an object whose hooks.{hd.event} is a list); not touching it")
    doctrine = ' "[^"]*/condensed\\.md"' if hd.prereq is not None else ""
    shape = re.compile(rf'(python3?|py) "[^"]*/{re.escape(hd.installed_name)}"{doctrine}')
    return [(i, j, h["command"])
            for i, block in enumerate(blocks) if isinstance(block, dict) and isinstance(block.get("hooks"), list)
            for j, h in enumerate(block["hooks"])
            if isinstance(h, dict) and isinstance(h.get("command"), str) and shape.fullmatch(h["command"])]


def _same_paths(one: str, other: str) -> bool:
    """Whether two commands run the same files."""
    a, b = re.findall(r'"([^"]*)"', one), re.findall(r'"([^"]*)"', other)
    return len(a) == len(b) and all(
        x == y or (os.path.exists(x) and os.path.exists(y) and os.path.samefile(x, y))
        for x, y in zip(a, b))


def _register_one(text: str, hd: HookDef, dst: Path, adopt: bool) -> str:
    """`text` with this hook registered once and working. `adopt` also points a
    registration of another clone at this one.
    """
    names = {hd.installed_name} | ({hd.prereq.name} if hd.prereq is not None else set())
    canonical = hd.build_command(dst)
    found = _our_commands(json.loads(text), hd)
    live = [f for f in found if not dead_paths(f[2], names)]
    if found:
        keeper = next((f for f in live if _same_paths(f[2], canonical)), (live or found)[0])
        block, position, command = keeper
        if keeper not in live or (adopt and not _same_paths(command, canonical)):
            command = command.split(" ", 1)[0] + " " + canonical.split(" ", 1)[1]
            text = _set(text, ("hooks", hd.event, block, "hooks", position, "command"), command)
        # Other dead registrations go, last first so the positions still hold.
        for block, position, _ in reversed([f for f in found if f != keeper and f not in live]):
            alone = len(json.loads(text)["hooks"][hd.event][block]["hooks"]) == 1
            where = (block,) if alone else (block, "hooks", position)
            text = _delete(text, ("hooks", hd.event, *where))
        return text
    entry: dict = {"hooks": [{"type": "command", "command": canonical}]}
    if hd.matcher is not None:
        entry["matcher"] = hd.matcher
    settings = json.loads(text)
    if "hooks" not in settings:
        return _add(text, (), {hd.event: [entry]}, "hooks")
    if hd.event not in settings["hooks"]:
        return _add(text, ("hooks",), [entry], hd.event)
    return _add(text, ("hooks", hd.event), entry)


def install_hook(check: bool, adopt: bool = False) -> list[Step]:
    with contextlib.nullcontext(True) if check else install_lock() as held:
        if not held:
            return [Step("hooks", "missing", busy_message())]
        try:
            return _register_hooks(check, adopt)
        except Exception as e:
            return [failed("hooks", e)]


def _register_hooks(check: bool, adopt: bool) -> list[Step]:
    """Register every hook in HOOK_DEFS. One settings.json read and (at most) one
    write for the whole operation, so two hooks landing in the same run never
    clobber each other's edit.
    """
    steps: list[Step] = []
    claude_dir = Path.home() / ".claude"
    if not claude_dir.is_dir():
        steps.append(Step("hooks", "skipped", "no ~/.claude on this machine"))
        return steps

    settings_path = claude_dir / "settings.json"
    original = "{}" + os.linesep
    if settings_path.is_file():
        try:
            original = read_exact(settings_path)
            json.loads(original)
        except ValueError:
            steps.append(Step("hooks", "missing",
                               f"{settings_path} is not valid JSON, not touching it"))
            return steps

    hooks_dir = claude_dir / "hooks"
    refused = refusal("hooks", hooks_dir) or refusal("hooks", settings_path)
    if refused:
        return [refused]
    text = original

    for hd in HOOK_DEFS:
        label = f"{hd.event} hook"

        if not hd.src.is_file():
            steps.append(Step(label, "missing", f"{hd.src} not found"))
            continue
        if hd.prereq is not None and not hd.prereq.is_file():
            steps.append(Step(label, "missing",
                               f"{hd.prereq} does not exist, nothing to inject"))
            continue

        dst = hooks_dir / hd.installed_name
        existed_before = dst.is_file()
        script_current = existed_before and digest(dst.read_bytes()) == digest(hd.src.read_bytes())
        if not script_current and (dst.is_symlink() or (dst.exists() and not (
                existed_before and is_published(dst.read_bytes(), HERE, hd.src)))):
            steps.append(Step(label, "missing",
                               f"obstructed: {dst} is not a version harnessing published (yours, or "
                               f"edited) -- leaving it and its registration alone. Move it away and run again"))
            continue

        names = {hd.installed_name} | ({hd.prereq.name} if hd.prereq is not None else set())
        dead = [p for f in _our_commands(json.loads(text), hd) for p in dead_paths(f[2], names)]
        updated = _register_one(text, hd, dst, adopt)
        if script_current and updated == text:
            steps.append(Step(label, "ok", f"registered and current at {dst}"))
            continue

        if check:
            why = f", its command points at {', '.join(dead)}, which does not exist" if dead else ""
            steps.append(Step(label, "missing", f"would install/register the {hd.event} hook{why}"))
            continue

        if not script_current:
            write_file(dst, hd.src.read_bytes())
        detail = f"installed at {dst}" + ("" if updated == text else f", registered in {settings_path}")
        text = updated
        steps.append(Step(label, "updated" if existed_before else "written", detail))

    if text != original:
        json.loads(text)   # never write what cannot be read back
        if settings_path.is_file():
            saved = backup(settings_path, "settings.json")
            steps.append(Step("settings.json", "updated", f"the file from before is saved at {saved}"))
        write_file(settings_path, text.encode("utf-8"))

    return steps


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="report only, write nothing")
    parser.add_argument("--path", type=Path, default=Path.cwd(),
                         help="directory to write the doctrine pointer at (default: cwd)")
    parser.add_argument("--skip-skills", action="store_true")
    parser.add_argument("--skip-agents", action="store_true")
    parser.add_argument("--skip-doctrine", action="store_true")
    parser.add_argument("--skip-hook", action="store_true")
    parser.add_argument("--module-skills", type=Path,
                         help="also install the skill folders of a module that requires harnessing")
    args = parser.parse_args()

    # A console code page cannot show every path. Never let printing one fail the run.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")

    agents = detect_agents()
    detected = [a for a, present in agents.items() if present]
    # Claude Code's own copies of a plugin (its cache and its marketplace clone): the plugin
    # already provides these, and links into the cache die with the next update.
    if any(a == "plugins" and b in ("cache", "marketplaces") for a, b in zip(HERE.parts, HERE.parts[1:])):
        args.skip_skills = args.skip_agents = args.skip_hook = True
        print("Running from Claude Code's plugin folder: the plugin provides the skills, role agents and hooks.")
    print(f"Agents detected on this machine: {', '.join(detected) if detected else 'none'}")

    operations = []
    if not args.skip_skills:
        operations.append(("skills", lambda: install_skills(args.check, True, args.module_skills)))
    if not args.skip_agents:
        operations.append(("role agents", lambda: install_role_agents(args.check)))
    if not args.skip_doctrine:
        operations.append(("doctrine pointer",
                           lambda: install_doctrine_pointer(args.path.resolve(), agents, args.check)))
    if not args.skip_hook:
        operations.append(("hooks", lambda: install_hook(args.check, True)))
    operations.append(("doctrine record", lambda: record_doctrine(args.check)))

    all_steps: list[Step] = []
    with contextlib.nullcontext(True) if args.check else install_lock() as held:
        if not held:
            print(f"\n  [missing ] install: {busy_message()}")
            return 1
        for name, operation in operations:
            try:
                all_steps += operation()
            except Exception as e:
                all_steps.append(failed(name, e))

    print()
    for step in all_steps:
        print(step.line())

    incomplete = [s for s in all_steps if s.status in ("missing", "skipped")]
    if args.check:
        if incomplete:
            print(f"\n--check: {len(incomplete)} item(s) not installed or out of date.")
            return 1
        print("\n--check: install is complete.")
        return 0

    hard_missing = [s for s in all_steps if s.status == "missing"]
    if hard_missing:
        print(f"\n{len(hard_missing)} item(s) could not be installed. See detail above.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
