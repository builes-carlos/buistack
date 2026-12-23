#!/usr/bin/env python3
"""
Conformance harness for harnessing/install-contract.md.

The contract is a document. A document nobody checks is instruction, not
enforcement -- the same failure this whole stack was written to close off,
now aimed at itself. This runs the sequence that actually proves it, against
every module in MODULES, against a fake Claude home each time:

  1. `--check` against a fresh fake home exits non-zero: nothing is installed.
  2. The installer runs for real and installs (exits zero).
  3. `--check` now exits zero.
  4. The installer runs a second time and reports no change on every item --
     idempotence *stated*, which is what the contract requires, not merely
     achieved silently.

Root-level because it reaches across modules, not inside one of them.

Never touches the real machine: every invocation below gets its own
tempfile.mkdtemp() as HOME/USERPROFILE and its own private working directory,
cleaned up in a `finally` so a failed assertion still cleans up. Runs the
same way locally as in CI.

brainia's installer has an optional second item, `--instance <path>`, which copies
a whole folder. The entry for it passes a path inside the same private working
directory, so it exercises that item (absent, written, current, no change) without
ever pointing at a real location. A tree guard backs that up, the way GUARDED_FILES
does for harnessing: brainia's own folder is listed before and after, and any
difference is fatal (see `GUARDED_TREES` and `_tree_listing`, compared at the end of `main`).

devaing has requirements of its own, run after the four steps (`_devaing_extras`): it
installs links into the clone and the harnessing it requires; replaces a copy it can
recognize, backing up an edited one; leaves alone what a person wrote; never writes into
a clone; paths with any character work; the command devaing-work prints satisfies its
check; and without harnessing or without Python its skills are copied, never through a
link, the consequence and the command are named, and the exit is non-zero.

Every file an installer ships has to be listed in its module's shipped.sha256, or an
upgrade would take the old copy for a person's file (`scripts/gen_shipped.py --check`).

The one trap worth naming explicitly: harnessing/install.py's doctrine-pointer
operation writes into whatever directory it is given, defaulting to the
process's cwd. Called carelessly -- cwd at the repo root, no --path -- it
would write CLAUDE.md/AGENTS.md into this repository and dirty the tree, here
and in CI. Every harnessing invocation below passes `--path <private temp
dir>` explicitly and also sets the subprocess `cwd` there, never at this
repository's root or this script's own directory. As a second, permanent
line of defense, this script snapshots this repo's own CLAUDE.md and
AGENTS.md before anything runs and compares again after everything finishes
-- if either changed, that is treated as fatal regardless of every other
result, on every run, not just once by hand (see `_repo_pointer_files_untouched`).

Usage:
  python scripts/check_install_contract.py
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parent.parent

# The files harnessing/install.py's doctrine-pointer operation would write if
# ever run with a cwd it wasn't given a --path for. Snapshotted before any
# subprocess runs, compared again at the very end.
GUARDED_FILES = [REPO_ROOT / "CLAUDE.md", REPO_ROOT / "AGENTS.md"]

# Folders an installer must never write into. brainia's installer copies its own
# folder somewhere; the failure to guard against is it copying into itself, or a
# stray file landing next to its source.
# devaing and harnessing link their skill folders into the fake home, so a removal that
# went through a link would show here.
GUARDED_TREES = [REPO_ROOT / "brainia", REPO_ROOT / "devaing" / "skills", REPO_ROOT / "harnessing" / "skills"]

STATUS_RE = re.compile(r"\[\s*([a-zA-Z]+)\s*\]")


@dataclass
class Module:
    name: str
    script: Path
    interpreter: str  # "python" or "bash" -- how this module's installer is run
    # Given this run's private working directory (never the repo root),
    # returns any extra argv the installer needs. harnessing needs --path;
    # brainia gets --instance inside it; devaing needs nothing.
    extra_args: Callable[[Path], list[str]] = field(default=lambda work_dir: [])
    # Requirements the four steps do not reach. Returns failure descriptions.
    extras: Callable[["Module"], list[str]] = field(default=lambda module: [])


def _harnessing_extra_args(work_dir: Path) -> list[str]:
    # Never omit this: see the module docstring's trap paragraph.
    return ["--path", str(work_dir)]


def _brainia_extra_args(work_dir: Path) -> list[str]:
    # The instance lives inside this run's private working directory, which is
    # removed afterwards. It does not exist yet on the first run, so step 1 sees
    # it absent and step 2 creates it.
    return ["--instance", str(work_dir / "brainia-instance")]


def _brainia_capture_extra_args(work_dir: Path) -> list[str]:
    # The opt-in session capture hook: an instance of its own, plus the SessionStart
    # registration pointing at that instance's scripts/session_capture.py.
    return ["--instance", str(work_dir / "capture-instance"), "--session-capture"]


def _brainia_light_extra_args(work_dir: Path) -> list[str]:
    # Light mode (D26): a folder of its own inside the private working directory.
    return ["--instance", str(work_dir / "light-folder"), "--light"]


def _make_link(src: Path, dest: Path) -> None:
    """A directory link of the kind the installers make on this platform."""
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(dest), str(src)], check=True, capture_output=True)
    else:
        os.symlink(src, dest, target_is_directory=True)


def _is_link(path: str) -> bool:
    """A symlink or a Windows junction, on any Python."""
    attributes = getattr(os.lstat(path), "st_file_attributes", 0)
    return os.path.islink(path) or bool(attributes & 0x400)


def _drop(root: Path) -> None:
    """Delete a scratch tree: every link is removed first, as a link, so that nothing
    is ever deleted through one."""
    def unlink_links(folder: str) -> None:
        for entry in os.scandir(folder):
            if _is_link(entry.path):
                try:
                    os.unlink(entry.path)
                except OSError:
                    os.rmdir(entry.path)
            elif entry.is_dir(follow_symlinks=False):
                unlink_links(entry.path)

    unlink_links(str(root))
    shutil.rmtree(root, ignore_errors=True)


def _home(root: Path, name: str, agents: tuple[str, ...] = (".claude",)) -> tuple[Path, dict]:
    home = root / name
    home.mkdir(parents=True)
    for folder in agents:
        (home / folder).mkdir()
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    for k in ("CLAUDE_CONFIG_DIR", "BUISTACK_INSTALL_LOCKED"):
        env.pop(k, None)
    return home, env


def _stubs(root: Path, name: str, script: str, *commands: str) -> Path:
    """Commands that stand in for the real ones, first on PATH."""
    folder = root / name
    folder.mkdir()
    for command in commands:
        stub = folder / command
        stub.write_text("#!/bin/sh\n" + script + "\n", encoding="utf-8", newline="\n")
        stub.chmod(0o755)
    return folder


def _old_version(relative: str) -> bytes:
    """A version of a file that git history holds and differs from the current one."""
    now = (REPO_ROOT / relative).read_bytes().replace(b"\r", b"")
    commits = subprocess.run(["git", "log", "--format=%H", "--", relative], cwd=REPO_ROOT,
                             check=True, capture_output=True, text=True).stdout.split()
    for commit in commits:
        r = subprocess.run(["git", "show", f"{commit}:{relative}"], cwd=REPO_ROOT, capture_output=True)
        if r.returncode == 0 and r.stdout.replace(b"\r", b"") != now:
            return r.stdout
    raise RuntimeError(f"git history holds no other version of {relative}")


def _old_copy(source: Path, dest: Path) -> None:
    """What an earlier devaing left: a copied folder, one file of it since changed upstream."""
    shutil.copytree(source, dest)
    name = "body.md" if (source / "body.md").is_file() else "SKILL.md"
    (dest / name).write_bytes(_old_version(f"devaing/skills/{source.name}/{name}"))


def _devaing_extras(module: "Module") -> list[str]:
    failures: list[str] = []

    def expect(condition: bool, what: str, r: subprocess.CompletedProcess | None = None) -> None:
        if not condition:
            failures.append(f"{module.name}: {what}" + (f"\n{_describe(r)}" if r else ""))

    def run(env: dict, *args: str, script: Path = module.script) -> subprocess.CompletedProcess:
        bash = _interpreter_command("bash")
        return subprocess.run(bash + [str(script), *args], env=env, cwd=str(root), capture_output=True,
                              text=True, encoding="utf-8", errors="replace")

    def with_path(env: dict, folder: Path) -> dict:
        return dict(env, PATH=str(folder) + os.pathsep + env["PATH"])

    sources = sorted((module.script.parent / "skills").glob("devaing-*"))
    by_name = {s.name.removeprefix("devaing-"): s for s in sources}

    def installed(home: Path, source: Path) -> bool:
        dest = home / ".claude" / "skills" / source.name
        return (dest / "SKILL.md").is_file() and os.path.samefile(dest, source)

    def text(path: Path) -> str:
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    def backups(home: Path) -> dict[str, str]:
        folder = home / ".buistack" / "backups"
        return {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8", errors="replace")
                for p in folder.rglob("*") if p.is_file()}

    root = Path(tempfile.mkdtemp(prefix="conform_devaing_"))
    try:
        # A normal install brings harnessing with it, and --check covers it.
        home, env = _home(root, "with-harnessing")
        r = run(env)
        agent = home / ".claude" / "agents" / "faber.md"
        expect(r.returncode == 0 and agent.is_file()
               and (home / ".claude" / "skills" / "harnessing-init" / "SKILL.md").is_file(),
               "a normal install did not install harnessing", r)
        if agent.is_file():
            agent.unlink()
            r = run(env, "--check")
            expect(r.returncode != 0, "--check exited 0 with part of harnessing missing", r)

        # Every state an earlier install, or a person, can have left.
        home, env = _home(root, "upgrade")
        skills = home / ".claude" / "skills"
        skills.mkdir()
        current, stale, edited = by_name["bug"], by_name["director"], by_name["help"]
        dangling, own_folder, a_file = by_name["init"], by_name["phase-def"], by_name["phase-revise"]
        elsewhere, own_body = by_name["ship"], by_name["work"]
        shutil.copytree(current, skills / current.name)
        _old_copy(stale, skills / stale.name)
        shutil.copytree(edited, skills / edited.name)
        with open(skills / edited.name / "body.md", "a", encoding="utf-8") as f:
            f.write("my own edit\n")
        gone = root / "old-clone" / "devaing" / "skills" / dangling.name
        gone.mkdir(parents=True)
        _make_link(gone, skills / dangling.name)
        gone.rmdir()
        other = root / "someone-elses"
        other.mkdir()
        _make_link(other, skills / elsewhere.name)
        theirs = [skills / own_folder.name / "SKILL.md", skills / own_folder.name / "notes.md",
                  skills / a_file.name, other / "SKILL.md", skills / own_body.name / "body.md",
                  skills / "office-hours" / "SKILL.md", skills / "office-hours" / "clients.md",
                  home / ".claude" / "agents" / "janus.md"]
        for path in theirs:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("mine", encoding="utf-8")

        digest = _digest(home)
        r = run(env, "--check")
        expect(r.returncode != 0, "--check over old copies and broken links exited 0", r)
        expect(_digest(home) == digest, "--check over old copies and broken links wrote something", r)
        for source, words in ((current, "copied and current"), (stale, "copied and stale"),
                              (edited, "edited since"), (dangling, "dangling"),
                              (own_folder, "obstructed"), (a_file, "obstructed"),
                              (elsewhere, "obstructed"), (own_body, "obstructed")):
            expect(any(source.name + ":" in line and words in line for line in r.stdout.splitlines()),
                   f"--check does not report {source.name} as {words}", r)

        r = run(env)
        expect(r.returncode != 0, "an install with obstructed paths exited 0", r)
        for source in (current, stale, edited, dangling):
            expect(installed(home, source), f"{source.name} was not replaced by a link into the clone", r)
        for path in theirs:
            expect(text(path) == "mine", f"what a person wrote at {path.relative_to(root)} was not left alone", r)
        expect(os.path.samefile(skills / elsewhere.name, other), "a link to another place was replaced", r)
        kept = backups(home)
        expect(any("my own edit" in v for v in kept.values()), "an edited copy was not backed up", r)
        expect(not any(stale.name in k for k in kept), "a published old version was backed up as edited", r)

        # A skills folder that is another clone's source.
        home, env = _home(root, "into-a-clone")
        clone = root / "another-clone" / "devaing"
        shutil.copytree(module.script.parent, clone, ignore=shutil.ignore_patterns("__pycache__"))
        _make_link(clone / "skills", home / ".claude" / "skills")
        digest = _digest(clone)
        for args in (("--check",), ()):
            r = run(env, *args)
            expect(r.returncode != 0 and "skills: obstructed" in r.stdout, "a link into a clone was not refused", r)
            expect(_digest(clone) == digest, "the installer wrote inside another clone's source", r)

        # Paths a shell or a console code page could get wrong.
        home, env = _home(root, "h\u00f4me \u4e2d a&b o'brien")
        env["PYTHONIOENCODING"] = "ascii"
        clone = root / "cl\u00f4ne R&D q'q (x)"
        for folder in ("devaing", "harnessing"):
            shutil.copytree(module.script.parent.parent / folder, clone / folder, ignore=shutil.ignore_patterns("__pycache__"))
        for args in ((), ("--check",), ()):
            r = run(env, *args, script=clone / "devaing" / "install.sh")
            expect(r.returncode == 0, f"a home and clone with awkward characters: {args or 'install'} failed", r)
        expect(all(os.path.exists(home / ".claude" / "skills" / n)
                   and os.path.samefile(home / ".claude" / "skills" / n, clone / m / "skills" / n)
                   for m, n in (("devaing", current.name), ("harnessing", "office-hours"))),
               "with awkward characters in the paths the skills were not linked")

        # The command devaing-work prints leaves something its own check accepts.
        body = (module.script.parent / "skills" / "devaing-work" / "body.md").read_text(encoding="utf-8")
        check = body.split("## Requires harnessing", 1)[1].split("```bash\n", 1)[1].split("```", 1)[0]
        for label, agents, own_section in (("no agent folder", (), False),
                                           ("codex and a hand-written section", (".codex",), True)):
            home, env = _home(root, label.replace(" ", "-"), agents)
            project = home / "project"
            project.mkdir()
            written = "# mine\n\n## harnessing doctrine\n\nhand written\n"
            if own_section:
                (project / "AGENTS.md").write_text(written, encoding="utf-8", newline="\n")
            found = lambda: subprocess.run(_interpreter_command("bash") + ["-c", check], env=env, cwd=str(project),
                                           capture_output=True, text=True, encoding="utf-8", errors="replace")
            expect("not found" in found().stdout, f"{label}: the check passes before anything is installed")
            subprocess.run([sys.executable, str(REPO_ROOT / "harnessing" / "install.py"), "--path", str(project)],
                           env=env, cwd=str(project), capture_output=True)
            r = found()
            expect("harnessing" in r.stdout and "not found" not in r.stdout,
                   f"{label}: the check still fails after the printed command", r)
            if own_section:
                expect(text(project / "AGENTS.md") == written, f"{label}: the hand-written section changed")

        # Without the harnessing beside it, and without a Python.
        lone = root / "lone" / "devaing"
        shutil.copytree(module.script.parent, lone, ignore=shutil.ignore_patterns("__pycache__"))
        no_python = _stubs(root, "no-python-stubs", "exit 127", "python3", "python", "py")

        for label, script, path in (("harnessing missing", lone / "install.sh", None),
                                    ("no Python", module.script, no_python)):
            home, env = _home(root, label.replace(" ", "-"))
            if path:
                env = with_path(env, path)
            for args, wanted in (((), 1), (("--check",), 1)):
                r = run(env, *args, script=script)
                what = f"{label}, {' '.join(args) or 'install'}"
                expect(r.returncode == wanted, f"{what}: exited {r.returncode}", r)
                expect("devaing requires harnessing" in r.stdout and "install.py --skip-doctrine" in r.stdout,
                       f"{what}: does not state the consequence and the command", r)
            own = sorted((script.parent / "skills").glob("devaing-*"))
            expect(all((home / ".claude" / "skills" / s.name / "SKILL.md").is_file() for s in own),
                   f"{label}: devaing's skills were not all installed")
            expect(not (home / ".claude" / "agents").exists(), f"{label}: something of harnessing was installed")

        # Without Python, over the links another clone installed: nothing is copied through them.
        home, env = _home(root, "copy-over-links")
        run(env)
        second = root / "second-clone" / "devaing"
        shutil.copytree(module.script.parent, second, ignore=shutil.ignore_patterns("__pycache__"))
        with open(second / "skills" / current.name / "SKILL.md", "a", encoding="utf-8") as f:
            f.write("another clone\n")
        digest = _digest(module.script.parent / "skills")
        r = run(with_path(env, no_python), script=second / "install.sh")
        expect(r.returncode != 0 and "is a link to somewhere else" in r.stdout,
               "a copy install over another clone's links did not say so", r)
        expect(_digest(module.script.parent / "skills") == digest, "a copy install wrote into a clone through a link", r)
    finally:
        _drop(root)

    print(f"  devaing's own requirements: {'ok' if not failures else 'FAILED'}")
    return failures


# The declarative module list. A module joins it by one entry here, nothing else.
MODULES: list[Module] = [
    Module("harnessing", REPO_ROOT / "harnessing" / "install.py", "python", _harnessing_extra_args),
    Module("devaing", REPO_ROOT / "devaing" / "install.sh", "bash", extras=_devaing_extras),
    Module("brainia", REPO_ROOT / "brainia" / "install.py", "python", _brainia_extra_args),
    # The same installer with --session-capture: one more item (the SessionStart hook), so
    # its own run of the four-step sequence.
    Module("brainia-session-capture", REPO_ROOT / "brainia" / "install.py", "python",
           _brainia_capture_extra_args),
    # The same installer with --light: its own item set (vault skeleton, templates, AGENTS.md),
    # so it gets its own run of the four-step sequence.
    Module("brainia-light", REPO_ROOT / "brainia" / "install.py", "python",
           _brainia_light_extra_args),
]


def _interpreter_command(interpreter: str) -> list[str] | None:
    """None means unavailable on this machine -- the caller skips, not fails."""
    if interpreter == "python":
        return [sys.executable]
    if interpreter == "bash":
        bash = shutil.which("bash")
        return [bash] if bash else None
    raise ValueError(f"unknown interpreter {interpreter!r}")


def _snapshot(paths: list[Path]) -> dict[Path, bytes | None]:
    return {p: (p.read_bytes() if p.is_file() else None) for p in paths}


def _tree_listing(root: Path) -> list[str]:
    """Every path under root with its size, sorted. Bytecode counts: a compiled file
    appearing next to a source is exactly the kind of stray write this exists to see.
    """
    out = []
    for p in sorted(root.rglob("*")):
        out.append(f"{p.relative_to(root).as_posix()}:{p.stat().st_size if p.is_file() else 'dir'}")
    return out


def _digest(*roots: Path) -> str:
    """One hash over every path and byte under the roots: `--check` must leave it unchanged.
    A link, junctions included, counts as its target's name and is not followed: a folder
    replaced by a link to the same content is a change."""
    import hashlib
    h = hashlib.sha256()

    def walk(root: Path, folder: str) -> None:
        for entry in sorted(os.scandir(folder), key=lambda e: e.name):
            h.update(Path(entry.path).relative_to(root).as_posix().encode() + b"\0")
            if _is_link(entry.path):
                h.update(b"link:" + os.readlink(entry.path).encode())
            elif entry.is_dir(follow_symlinks=False):
                h.update(b"dir")
                walk(root, entry.path)
            else:
                h.update(Path(entry.path).read_bytes())

    for root in roots:
        walk(root, str(root))
    return h.hexdigest()


def _run(module: Module, args: list[str], env: dict, work_dir: Path) -> subprocess.CompletedProcess:
    interp = _interpreter_command(module.interpreter)
    cmd = interp + [str(module.script)] + args + module.extra_args(work_dir)
    return subprocess.run(cmd, env=env, cwd=str(work_dir), capture_output=True, text=True)


def _statuses_in(output: str) -> set[str]:
    return {m.group(1) for m in STATUS_RE.finditer(output)}


def _describe(r: subprocess.CompletedProcess) -> str:
    return f"    stdout:\n{r.stdout}\n    stderr:\n{r.stderr}"


def check_module(module: Module) -> list[str]:
    """Returns failure descriptions; empty means the module is fully conformant."""
    interp_cmd = _interpreter_command(module.interpreter)
    if interp_cmd is None:
        print(f"  [skipped ] {module.name}: interpreter '{module.interpreter}' not found on "
              f"this machine -- not assessed, not failed")
        return []

    if not module.script.is_file():
        return [f"{module.name}: installer script not found at {module.script}"]

    failures: list[str] = []
    fake_home = Path(tempfile.mkdtemp(prefix=f"conform_home_{module.name}_"))
    fake_work = Path(tempfile.mkdtemp(prefix=f"conform_work_{module.name}_"))
    try:
        (fake_home / ".claude").mkdir(parents=True)
        env = dict(os.environ)
        env["HOME"] = str(fake_home)
        env["USERPROFILE"] = str(fake_home)
        # brainia's installer honors CLAUDE_CONFIG_DIR: never the runner's own.
        env.pop("CLAUDE_CONFIG_DIR", None)

        # 1. --check on a fresh fake home: nothing installed, must be non-zero.
        digest = _digest(fake_home, fake_work)
        r = _run(module, ["--check"], env, fake_work)
        print(f"  [1/4] {module.name} --check (fresh): exit {r.returncode}")
        if _digest(fake_home, fake_work) != digest:
            failures.append(f"{module.name}: step 1 -- `--check` wrote something (the fake home "
                            f"or the working folder is not byte-identical afterwards).")
        if r.returncode == 0:
            failures.append(f"{module.name}: step 1 -- `--check` on a fresh install exited 0, "
                             f"expected non-zero (nothing is installed yet).\n{_describe(r)}")

        # 2. Install for real.
        r = _run(module, [], env, fake_work)
        print(f"  [2/4] {module.name} install: exit {r.returncode}")
        if r.returncode != 0:
            failures.append(f"{module.name}: step 2 -- the install run exited {r.returncode}, "
                             f"expected 0.\n{_describe(r)}")

        # 3. --check after install: must now be zero.
        digest = _digest(fake_home, fake_work)
        r = _run(module, ["--check"], env, fake_work)
        print(f"  [3/4] {module.name} --check (installed): exit {r.returncode}")
        if _digest(fake_home, fake_work) != digest:
            failures.append(f"{module.name}: step 3 -- `--check` wrote something (the fake home "
                            f"or the working folder is not byte-identical afterwards).")
        if r.returncode != 0:
            failures.append(f"{module.name}: step 3 -- `--check` after a real install exited "
                             f"{r.returncode}, expected 0.\n{_describe(r)}")

        # 4. Install again: idempotence has to be *stated*, not just true. Every
        # reported item must say "ok" -- anything else means a rerun still
        # thinks it has work to do, which is the contract's idempotence
        # requirement failing even if the end state happens to be correct.
        r = _run(module, [], env, fake_work)
        print(f"  [4/4] {module.name} second install: exit {r.returncode}")
        if r.returncode != 0:
            failures.append(f"{module.name}: step 4 -- the second install run exited "
                             f"{r.returncode}, expected 0.\n{_describe(r)}")
        else:
            seen = _statuses_in(r.stdout)
            changed = seen - {"ok"}
            if changed:
                failures.append(
                    f"{module.name}: step 4 -- a second install run reported status(es) "
                    f"{sorted(changed)} instead of only 'ok'. Idempotence is not being stated: "
                    f"a rerun still claims to have work to do.\n{_describe(r)}"
                )
    finally:
        _drop(fake_home)
        _drop(fake_work)

    return failures + module.extras(module)


def main() -> int:
    print("Conformance harness for harnessing/install-contract.md")
    print(f"Modules assessed: {', '.join(m.name for m in MODULES)}")
    print("bash-based modules assume `bash` is on PATH (Git Bash on Windows, native on "
          "Linux/macOS) -- a machine without it skips those modules rather than failing.\n")

    before = _snapshot(GUARDED_FILES)
    trees_before = {t: _tree_listing(t) for t in GUARDED_TREES}

    all_failures: list[str] = []
    for module in MODULES:
        print(f"=== {module.name} ===")
        failures = check_module(module)
        if failures:
            all_failures.extend(failures)
        else:
            print(f"  {module.name}: conforms to install-contract.md\n")

    r = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "gen_shipped.py"), "--check"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        all_failures.append(f"a shipped file is not listed:\n{r.stdout}{r.stderr}")

    after = _snapshot(GUARDED_FILES)
    if before != after:
        all_failures.append(
            "HARNESS FAULT: this repository's own CLAUDE.md/AGENTS.md changed during this run. "
            "An installer wrote into the real repo instead of a private temp directory. This "
            "is fatal on its own, regardless of every other result above."
        )

    for tree, listing in trees_before.items():
        if _tree_listing(tree) != listing:
            all_failures.append(
                f"HARNESS FAULT: {tree} changed during this run. An installer wrote into "
                f"the real repo instead of a private temp directory. This is fatal on its "
                f"own, regardless of every other result above."
            )

    if all_failures:
        print("conformance failures:")
        for f in all_failures:
            print(f"  - {f}")
        return 1

    print("all assessed modules conform to install-contract.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
