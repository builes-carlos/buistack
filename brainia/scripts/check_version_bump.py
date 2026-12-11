#!/usr/bin/env python3
"""Fail when a file a new instance receives changed and BRAINIA-VERSION did not.

BRAINIA-VERSION is how an instance knows which release it holds, and the update-brainia
skill before 5.4.1 compared only versions: on a match it reported "up to date" and
skipped every changed file. Instances still carry that skill until they update once. A
shipped change without a bump already slipped through once (the 5.4.0 context cut sat
under [Unreleased] at 5.3.0), so it is a check now, not a rule to remember.

"Shipped" means every tracked file under brainia/, because install.py copies the whole
folder to a new instance: the framework files brainia-update.sh delivers (FRAMEWORK_FILES)
and the starters (the vault skeleton, 06-templates, .gitignore, TO-DO.md, ...) that only
reach new instances. check_framework_files.py classifies every one of them. The set is the
union of the tree at the base commit and in the working tree, so deleting or moving a file
does not hide a change to it. Untracked local state (.env, settings.local.json) is never
shipped and never counted.

A rename counts by both its paths: moving a shipped file away orphans it in instances.
The version has to go up, not just be touched: a whitespace edit to BRAINIA-VERSION or a
downgrade fails like no change at all.

Usage: python scripts/check_version_bump.py <base-commit>
With no base, or the all-zeros commit a new branch push reports, it skips: there is
nothing to compare against. A base that is not in the clone is an error, not a skip.
It compares the base with the working tree, so it also sees what is not committed yet:
run it before committing. In CI the working tree is the commit, so nothing changes there.
"""
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent  # the brainia/ folder
VERSION = "BRAINIA-VERSION"


def parse_list(text: str, where: str) -> set[str]:
    m = re.search(r"^FRAMEWORK_FILES=\((.*?)^\)", text, re.S | re.M)
    if not m:
        sys.exit(f"check_version_bump: FRAMEWORK_FILES not found in brainia-update.sh ({where})")
    files = set(re.findall(r'^\s*"([^"]+)"', m.group(1), re.M))
    # An empty or tiny set would make every change look unshipped and pass in silence.
    if len(files) < 20:
        sys.exit(f"check_version_bump: parsed only {len(files)} entries from FRAMEWORK_FILES "
                 f"({where}); the list's format changed, so this check can no longer read it")
    return files


def shipped(base: str) -> set[str]:
    """Every tracked file install.py copies to a new instance, at the base commit and in
    the working tree. install.py ships the whole folder (leaving out only untracked local
    state), so a starter such as vault/me/BRAINIA-MENTOR-CHARTER.md is covered like a
    framework file even though an update never delivers it: a new instance gets it, and
    the version is how a release is told apart. The union with the base keeps a deleted
    or moved file from hiding its change. FRAMEWORK_FILES is a subset of this, kept in
    step by check_framework_files.py."""
    files = set(filter(None, git("ls-files", "-z", "--", ".").split("\0")))
    r = subprocess.run(["git", "ls-tree", "-r", "--name-only", "-z", base, "--", "."],
                       cwd=HERE, capture_output=True, text=True)
    if r.returncode == 0:
        files |= set(filter(None, r.stdout.split("\0")))
    if len(files) < 20:
        sys.exit(f"check_version_bump: only {len(files)} tracked files under brainia/; "
                 "something is wrong with git here")
    return files


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout


def version_at(ref: str) -> str:
    r = subprocess.run(["git", "show", f"{ref}:./{VERSION}"], cwd=HERE,
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def parsed(v: str):
    try:
        return tuple(int(x) for x in v.split("."))
    except ValueError:
        return None


def main(argv: list[str]) -> int:
    base = argv[1].strip() if len(argv) > 1 else ""
    if not base or set(base) == {"0"}:
        print("version bump check: no base commit to compare against, skipped")
        return 0
    if subprocess.run(["git", "cat-file", "-e", f"{base}^{{commit}}"], cwd=HERE,
                      capture_output=True).returncode != 0:
        print(f"version bump check: base {base} is not in this clone, so nothing can be "
              "compared. In CI it is fetched first; a force-push can make it unreachable.")
        return 2
    root = pathlib.Path(git("rev-parse", "--show-toplevel").strip())
    prefix = HERE.relative_to(root).as_posix()
    changed = set()
    for line in git("diff", "--name-only", "--no-renames", base, "--", ".").splitlines():
        rel = line if prefix == "." else line.removeprefix(prefix + "/")
        changed.add(rel)
    hits = sorted((changed & shipped(base)) - {VERSION})
    if not hits:
        print("version bump check: no shipped file changed")
        return 0
    old = version_at(base)
    vf = HERE / VERSION
    new = vf.read_text(encoding="utf-8").strip() if vf.exists() else ""
    po, pn = parsed(old), parsed(new)
    if po and pn and pn > po:
        print(f"version bump check: {len(hits)} shipped file(s) changed and {VERSION} went "
              f"{old} -> {new}")
        return 0
    if old != new and not (po and pn):
        print(f"version bump check: {VERSION} changed ({old!r} -> {new!r}) but is not "
              "numeric, so it cannot be checked as an increase")
        return 1
    print(f"{len(hits)} file(s) that install.py ships changed, but {VERSION} did not "
          f"go up ({old or 'none'} -> {new or 'none'}).")
    print("An instance could not tell this release from the last one, and one still on the")
    print("pre-5.4.1 update-brainia skill would report itself up to date and skip them.")
    print("Bump BRAINIA-VERSION (a patch bump is enough for a doc fix), the manifests that")
    print("carry it, and add a CHANGELOG entry.")
    for h in hits:
        print(f"  {h}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
