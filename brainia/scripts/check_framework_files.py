#!/usr/bin/env python3
"""Fail when FRAMEWORK_FILES and the files git tracks under brainia/ disagree.

brainia-update.sh delivers only the files named in FRAMEWORK_FILES, and
check_version_bump.py asks for a version bump only when one of those changes. A framework
file missing from the list never reaches an instance and never trips the bump; an entry
for a file that no longer exists is dead weight the updater skips in silence. Both
happened (seven work-front skills moved to fronts/work/skills/, scripts/front.py was never
added), so the list is checked against the tree.

Two failures:
  1. FRAMEWORK_FILES names a path that git does not track.
  2. A tracked file under brainia/ is neither in FRAMEWORK_FILES nor in NOT_FRAMEWORK
     below. The exclusions are the whole decision about what an update never delivers:
     each carries its reason, and adding a file there is saying "an instance keeps its
     own". install.py's local-state exclusions (.env*, settings.local.json, ...) need no
     entry: those files are not tracked.

Why a separate script and not part of check_version_bump.py: that one compares two
commits and needs a base; this one needs none and runs on the working tree.

Usage: python scripts/check_framework_files.py   (from anywhere inside the clone)
"""
import fnmatch
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent  # the brainia/ folder
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check_version_bump import parse_list  # noqa: E402  same parser the version check uses

# pattern (fnmatch, matched against the path relative to brainia/) -> why an update
# never delivers it. A tracked file that is shipped by install.py but absent from
# FRAMEWORK_FILES must be here, with a reason, or the check fails.
NOT_FRAMEWORK = {
    "vault/.obsidian/*": "starter Obsidian settings; the user's own from the first edit",
    "vault/map.md": "the user's project map (docs: never touched)",
    "vault/inbox/*": "the user's inbox; the welcome note is a starter, not updated",
    "vault/me/*": "the user's profile and mentorship; the charter is a starter the user "
                  "rewrites (docs: vault/me never touched)",
    "vault/cross/.gitkeep": "keeps an empty user folder (vault/cross never touched)",
    "vault/projects/.gitkeep": "keeps an empty user folder (vault/projects never touched)",
    "06-templates/.gitkeep": "keeps an empty user folder (06-templates is the user's)",
    "TO-DO.md": "the author's roadmap; install.py copies it but no instance needs it "
                "updated (decided here, not documented elsewhere)",
    ".github/FUNDING.yml": "upstream COG funding metadata, meaningless in an instance "
                           "(decided here, not documented elsewhere)",
}


def tracked() -> set[str]:
    out = subprocess.run(["git", "ls-files", "-z", "--", "."], cwd=HERE, check=True,
                         capture_output=True, text=True).stdout
    return {f for f in out.split("\0") if f}


def main() -> int:
    script = HERE / "brainia-update.sh"
    listed = parse_list(script.read_text(encoding="utf-8"), "working tree")
    files = tracked()
    bad = []
    for f in sorted(listed - files):
        bad.append(f"FRAMEWORK_FILES names {f}, which git does not track "
                   "(moved, renamed or never added)")
    for f in sorted(files - listed):
        if not any(fnmatch.fnmatch(f, pat) for pat in NOT_FRAMEWORK):
            bad.append(f"{f} is tracked but is neither in FRAMEWORK_FILES nor in "
                       "NOT_FRAMEWORK: an update would never deliver it")
    unused = [p for p in NOT_FRAMEWORK if not any(fnmatch.fnmatch(f, p) for f in files)]
    for p in unused:
        bad.append(f"NOT_FRAMEWORK pattern {p} matches no tracked file (stale exclusion)")
    for f in sorted(listed & files):
        if any(fnmatch.fnmatch(f, pat) for pat in NOT_FRAMEWORK):
            bad.append(f"{f} is both in FRAMEWORK_FILES and excluded by NOT_FRAMEWORK")
    if bad:
        print("framework files check failed:")
        for b in bad:
            print(f"  {b}")
        return 1
    print(f"framework files check: {len(listed)} in FRAMEWORK_FILES, "
          f"{len(files) - len(listed)} excluded, {len(files)} tracked, all accounted for")
    return 0


if __name__ == "__main__":
    sys.exit(main())
