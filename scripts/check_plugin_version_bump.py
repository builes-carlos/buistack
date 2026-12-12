#!/usr/bin/env python3
"""Fail when a file a plugin ships changed and its plugin.json version did not go up.

harnessing and devaing are Claude Code plugins whose source is the whole module folder
(marketplace.json: "source": "./harnessing", "./devaing"), so "shipped" means every file
under the folder, tests and evals included, except plugin.json itself. A plugin cannot tell
an installed copy from a new one by anything but that version, and both modules changed
their shipped content once with the version left at 1.0.0. brainia has its own, stricter
check (brainia/scripts/check_version_bump.py, against BRAINIA-VERSION); this one does not
touch it.

The version has to go up numerically: touching it or lowering it fails like no change.
It compares the base commit with the working tree, including files not yet tracked, so it
also sees what is not committed yet. In CI the working tree is the commit.

Usage: python scripts/check_plugin_version_bump.py <base-commit>
With no base, or the all-zeros commit a new branch push reports, it skips. A base that is
not in the clone is an error, not a skip.
"""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULES = ("harnessing", "devaing")
MANIFEST = ".claude-plugin/plugin.json"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def parsed(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return None


def version_at_base(base, module):
    r = subprocess.run(["git", "show", f"{base}:{module}/{MANIFEST}"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        return ""
    try:
        return json.loads(r.stdout).get("version", "")
    except ValueError:
        return ""


def version_now(module):
    try:
        return json.loads((ROOT / module / MANIFEST).read_text(encoding="utf-8")).get("version", "")
    except (OSError, ValueError):
        return ""


def changed_files(base, module):
    out = set(git("diff", "--name-only", "--no-renames", base, "--", module).splitlines())
    out |= set(git("ls-files", "--others", "--exclude-standard", "--", module).splitlines())
    out.discard(f"{module}/{MANIFEST}")
    return sorted(out)


def main(argv):
    base = argv[1].strip() if len(argv) > 1 else ""
    if not base or set(base) == {"0"}:
        print("plugin version bump check: no base commit to compare against, skipped")
        return 0
    if subprocess.run(["git", "cat-file", "-e", f"{base}^{{commit}}"], cwd=ROOT, capture_output=True).returncode != 0:
        print(f"plugin version bump check: base {base} is not in this clone, so nothing can be compared.")
        return 2
    rc = 0
    for module in MODULES:
        hits = changed_files(base, module)
        if not hits:
            print(f"plugin version bump check: {module}: no shipped file changed")
            continue
        old, new = version_at_base(base, module), version_now(module)
        po, pn = parsed(old), parsed(new)
        if po and pn and pn > po:
            print(f"plugin version bump check: {module}: {len(hits)} shipped file(s) changed, version {old} -> {new}")
            continue
        rc = 1
        print(f"{module}: {len(hits)} shipped file(s) changed, but {MANIFEST} version did not go up "
              f"({old or 'none'} -> {new or 'none'}).")
        print(f"  Bump the version in {module}/{MANIFEST} (a patch bump is enough for a doc fix).")
        for h in hits[:20]:
            print(f"    {h}")
        if len(hits) > 20:
            print(f"    ... and {len(hits) - 20} more")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
