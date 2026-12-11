#!/usr/bin/env python3
"""Fail when a file the updater ships changed and BRAINIA-VERSION did not.

The update-brainia skill compares versions and stops when they match. A change to a
shipped file without a version bump never reaches an instance updated through it: the
skill reports "up to date". That happened once (the 5.4.0 context cut sat under
[Unreleased] at 5.3.0), so it is a check now, not a rule to remember.

"Shipped" means FRAMEWORK_FILES in brainia-update.sh, read from the script itself so the
two cannot drift. A file outside that list (tests, this script) needs no bump, because no
instance receives it through an update.

Usage: python scripts/check_version_bump.py <base-commit>
With no base, or the all-zeros commit a new branch push reports, it skips: there is
nothing to compare against.
"""
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent  # the brainia/ folder
VERSION = "BRAINIA-VERSION"


def shipped() -> set[str]:
    text = (HERE / "brainia-update.sh").read_text(encoding="utf-8")
    m = re.search(r"^FRAMEWORK_FILES=\((.*?)^\)", text, re.S | re.M)
    if not m:
        sys.exit("check_version_bump: FRAMEWORK_FILES not found in brainia-update.sh")
    return set(re.findall(r'^\s*"([^"]+)"', m.group(1), re.M))


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout


def main(argv: list[str]) -> int:
    base = argv[1].strip() if len(argv) > 1 else ""
    if not base or set(base) == {"0"}:
        print("version bump check: no base commit to compare against, skipped")
        return 0
    root = pathlib.Path(git("rev-parse", "--show-toplevel").strip())
    prefix = HERE.relative_to(root).as_posix()
    changed = set()
    for line in git("diff", "--name-only", base, "HEAD", "--", ".").splitlines():
        rel = line if prefix == "." else line.removeprefix(prefix + "/")
        changed.add(rel)
    hits = sorted((changed & shipped()) - {VERSION})
    if not hits:
        print("version bump check: no shipped file changed")
        return 0
    if VERSION in changed:
        print(f"version bump check: {len(hits)} shipped file(s) changed and {VERSION} moved")
        return 0
    print(f"{len(hits)} file(s) that brainia-update.sh ships changed, but {VERSION} did not.")
    print("The update-brainia skill would tell an instance it is up to date and skip them.")
    print("Bump BRAINIA-VERSION (and the manifests that carry it) and add a CHANGELOG entry.")
    for h in hits:
        print(f"  {h}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
