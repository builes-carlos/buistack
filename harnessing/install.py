#!/usr/bin/env python3
"""
Idempotent installer for harnessing.

Four independent operations, each safe to re-run:

  1. Skills bootstrap: links the three harnessing skills into ~/.claude/skills/
                        so /harnessing-init, /harnessing-audit and /office-hours
                        exist as slash commands, and so the installed skill IS
                        the clone rather than a snapshot of it -- a `git pull`
                        updates the machine, nothing to fall out of date. A
                        symlink on Linux; a directory junction (`mklink /J`) on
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
import json
import os
import re
import shutil
import subprocess
import sys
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
    clone_root = HERE.resolve().parent
    in_source = resolved == clone_root and (clone_root / ".claude-plugin" / "marketplace.json").is_file()
    try:
        resolved.relative_to(HERE.resolve())
        in_source = True
    except ValueError:
        pass
    if in_source:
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

        if not changed:
            steps.append(Step(filename, "ok", "doctrine block already current"))
            continue

        if check:
            reason = "would create" if not path.is_file() else "would update"
            steps.append(Step(filename, "missing", f"{reason} doctrine block at {path}"))
            continue

        path.write_bytes(new_content.encode("utf-8"))
        steps.append(Step(filename, "written" if not existing else "updated",
                           f"doctrine block at {path}"))
    return steps


def _is_junction(path: Path) -> bool:
    """Path.is_junction() is 3.12+. Older interpreters just never see a junction,
    which degrades to treating it as a plain directory -- wrong shape, but not
    a reason to crash an installer that declares no minimum version.
    """
    try:
        return path.is_junction()
    except AttributeError:
        return False


def _skill_state(dest: Path, src: Path) -> tuple[str, str]:
    """Classify what is currently at `dest`, without changing anything.

    Returns (state, detail) where state is one of:
      absent, linked, dangling, copied_current, copied_stale, obstructed
    """
    if dest.is_symlink() or _is_junction(dest):
        if dest.exists():  # follows the link/junction; True means the target resolves
            return "linked", ""
        try:
            target = os.readlink(dest)
        except OSError:
            target = "unreadable target"
        return "dangling", target

    if dest.is_dir():
        same = all(
            (dest / f.name).is_file()
            and (dest / f.name).read_text(encoding="utf-8") == f.read_text(encoding="utf-8")
            for f in src.glob("*.md")
        )
        return ("copied_current" if same else "copied_stale"), ""

    if dest.exists():
        return "obstructed", ""

    return "absent", ""


def _remove_installed_skill(dest: Path) -> None:
    """Remove whatever this installer put at `dest`, using the operation that
    matches what it actually is. Never shutil.rmtree a symlink or junction --
    that walks through the reparse point and would delete the repo's own
    source files instead of just detaching the pointer. Callers are expected
    to have already verified `dest` is one of the shapes this function knows
    how to remove; it raises rather than guess on anything else.
    """
    if dest.is_symlink():
        # Windows requires RemoveDirectory (rmdir), not DeleteFile (unlink), for
        # any directory reparse point, including a directory symlink.
        dest.rmdir() if os.name == "nt" else dest.unlink()
    elif _is_junction(dest):
        dest.rmdir()
    elif dest.is_dir():
        shutil.rmtree(dest)
    elif dest.is_file():
        raise RuntimeError(f"refusing to remove {dest}: it is a file, not a link, "
                            f"junction, or directory this installer owns")


def _link_skill(src: Path, dest: Path) -> tuple[str, str]:
    """Try a portable symlink, then (Windows only) a directory junction via the
    `mklink /J` shell built-in -- there is no public stdlib API for a junction.
    Falls back to a plain copy if both fail, rather than leaving no skill at
    all. Returns (method, note); note is empty on a clean symlink/junction and
    otherwise explains what was tried and why it fell through.
    """
    try:
        os.symlink(src, dest, target_is_directory=True)
        return "symlink", ""
    except OSError as e:
        symlink_err = str(e)  # `e` itself is unbound once the except clause ends

    if os.name == "nt":
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(dest), str(src)],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            return "junction", ""
        junction_err = (result.stderr or result.stdout or f"mklink exited {result.returncode}").strip()
        note = f"symlink failed ({symlink_err}); junction failed ({junction_err})"
    else:
        note = f"symlink failed ({symlink_err})"

    dest.mkdir(parents=True, exist_ok=True)
    for f in src.glob("*.md"):
        shutil.copyfile(f, dest / f.name)
    return "copy", note


def _install_one_skill(name: str, src: Path, dest: Path, check: bool) -> Step:
    # Classify what's at `dest` before asking whether `src` exists: a dangling
    # link and an already-good link are dest-only facts, true whether or not
    # this run's source is present, and "linked" / "obstructed" are terminal
    # either way.
    state, extra = _skill_state(dest, src)

    if state == "linked":
        return Step(name, "ok", f"linked and resolving at {dest}")

    if state == "obstructed":
        return Step(name, "missing",
                     f"{dest} exists and is not a directory, link, or junction this "
                     f"installer owns -- not touching it")

    if not src.is_dir():
        # Verify the source before removing anything, per the rule this whole
        # branch exists for: no source means no basis to touch what's already
        # there, whatever shape it is in. A stale skill beats no skill.
        if state == "absent":
            return Step(name, "missing", f"{src} not found in this clone")
        leave_alone = {
            "dangling": f"linked but dangling (target: {extra}), and {src} is also "
                        f"missing -- leaving the broken link rather than guessing",
            "copied_current": f"{src} not found in this clone; leaving the existing copy at {dest} alone",
            "copied_stale": f"{src} not found in this clone; leaving the existing (stale) copy at {dest} alone",
        }[state]
        return Step(name, "missing", leave_alone)

    action = {
        "absent": f"would link {dest} -> {src}",
        "dangling": f"linked but dangling (target: {extra}); would relink {dest} -> {src}",
        "copied_current": f"copied and current at {dest}; would replace with a link to {src}",
        "copied_stale": f"copied and stale at {dest}; would replace with a current link to {src}",
    }[state]

    if check:
        return Step(name, "missing", action)

    if dest.exists() or dest.is_symlink() or _is_junction(dest):
        _remove_installed_skill(dest)

    dest.parent.mkdir(parents=True, exist_ok=True)
    method, note = _link_skill(src, dest)
    status = "written" if state == "absent" else "updated"
    if method == "copy":
        return Step(name, status, f"copied to {dest} (linking failed -- {note})")
    return Step(name, status, f"linked ({method}) {dest} -> {src}")


def install_skills(check: bool) -> list[Step]:
    steps: list[Step] = []
    claude_skills_dir = Path.home() / ".claude" / "skills"
    if not (Path.home() / ".claude").is_dir():
        steps.append(Step("skills", "skipped", "no ~/.claude on this machine"))
        return steps

    for name in SKILL_NAMES:
        src = SKILLS_DIR / name
        dest = claude_skills_dir / name
        steps.append(_install_one_skill(name, src, dest, check))
    return steps


def install_role_agents(check: bool) -> list[Step]:
    """Copy each role definition into ~/.claude/agents/, skipping one already
    identical. A copy rather than a link: these are single files, and _link_skill's
    Windows fallback (`mklink /J`) makes directory junctions only.
    """
    steps: list[Step] = []
    claude_dir = Path.home() / ".claude"
    if not claude_dir.is_dir():
        steps.append(Step("role agents", "skipped", "no ~/.claude on this machine"))
        return steps

    dest_dir = claude_dir / "agents"
    for name in ROLE_AGENT_NAMES:
        label = f"agent {name}"
        src = AGENTS_DIR / f"{name}.md"
        dest = dest_dir / f"{name}.md"

        if not src.is_file():
            steps.append(Step(label, "missing", f"{src} not found"))
            continue
        if dest.exists() and not dest.is_file():
            steps.append(Step(label, "missing",
                               f"{dest} exists and is not a file, leaving it alone"))
            continue

        wanted = src.read_text(encoding="utf-8")
        if dest.is_file() and dest.read_text(encoding="utf-8") == wanted:
            steps.append(Step(label, "ok", f"current at {dest}"))
            continue

        status = "updated" if dest.is_file() else "written"
        if check:
            steps.append(Step(label, "missing",
                               f"would {'update' if status == 'updated' else 'write'} {dest}"))
            continue

        dest_dir.mkdir(parents=True, exist_ok=True)
        dest.write_text(wanted, encoding="utf-8")
        steps.append(Step(label, status, f"copied {src.name} to {dest}"))
    return steps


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


def install_hook(check: bool) -> list[Step]:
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
    settings: dict = {}
    settings_newline = os.linesep
    if settings_path.is_file():
        try:
            settings_text = read_exact(settings_path)
            settings_newline = newline_of(settings_text)
            settings = json.loads(settings_text)
        except json.JSONDecodeError:
            steps.append(Step("hooks", "missing",
                               f"{settings_path} is not valid JSON, not touching it"))
            return steps

    hooks_dir = claude_dir / "hooks"
    settings_changed = False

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
        script_current = existed_before and dst.read_text(encoding="utf-8") == hd.src.read_text(encoding="utf-8")

        def is_ours(hook: dict, name: str = hd.installed_name) -> bool:
            # The whole file name: a command on a `.bak` of the script is not this hook.
            return re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])", hook.get("command", "")) is not None

        event_entries = settings.get("hooks", {}).get(hd.event, [])
        registered = [h["command"] for b in event_entries for h in b.get("hooks", []) if is_ours(h)]
        # A command whose paths are dead is registered in name only: with no condensed.md
        # the SessionStart hook injects nothing and reports no error.
        names = {hd.installed_name} | ({hd.prereq.name} if hd.prereq is not None else set())
        dead = [p for command in registered for p in dead_paths(command, names)]
        live = [command for command in registered if not dead_paths(command, names)]

        if script_current and registered and not dead:
            steps.append(Step(label, "ok", f"registered and current at {dst}"))
            continue

        if check:
            why = f", its command points at {', '.join(dead)}, which does not exist" if dead else ""
            steps.append(Step(label, "missing", f"would install/register the {hd.event} hook{why}"))
            continue

        hooks_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(hd.src, dst)

        hooks = settings.setdefault("hooks", {})
        this_event = hooks.setdefault(hd.event, [])
        # With a current script and an entry that works, only the dead entries go.
        keep = live if script_current else []
        for block in [b for b in this_event if any(is_ours(h) for h in b.get("hooks", []))]:
            # Only this hook's entries go: the block may hold someone else's too.
            block["hooks"] = [h for h in block["hooks"] if not is_ours(h) or h["command"] in keep]
            if not block["hooks"]:
                this_event.remove(block)
        if not keep:
            entry: dict = {"hooks": [{"type": "command", "command": hd.build_command(dst)}]}
            if hd.matcher is not None:
                entry["matcher"] = hd.matcher
            this_event.append(entry)
        settings_changed = True

        steps.append(Step(label, "updated" if existed_before else "written",
                           f"installed at {dst}, registered in {settings_path}"))

    if settings_changed:
        text = json.dumps(settings, indent=2) + "\n"
        settings_path.write_bytes(text.replace("\n", settings_newline).encode("utf-8"))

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
    args = parser.parse_args()

    agents = detect_agents()
    detected = [a for a, present in agents.items() if present]
    print(f"Agents detected on this machine: {', '.join(detected) if detected else 'none'}")

    all_steps: list[Step] = []
    if not args.skip_skills:
        all_steps += install_skills(args.check)
    if not args.skip_agents:
        all_steps += install_role_agents(args.check)
    if not args.skip_doctrine:
        all_steps += install_doctrine_pointer(args.path.resolve(), agents, args.check)
    if not args.skip_hook:
        all_steps += install_hook(args.check)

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
