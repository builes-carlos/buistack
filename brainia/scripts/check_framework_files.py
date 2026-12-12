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
     each carries its reason, by exact path, and adding a file there is saying "an
     instance keeps its own". install.py's local-state exclusions (.env*, settings.local.json, ...) need no
     entry: those files are not tracked.

Why a separate script and not part of check_version_bump.py: that one compares two
commits and needs a base; this one needs none and runs on the working tree.

Usage: python scripts/check_framework_files.py   (from anywhere inside the clone)
"""
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent  # the brainia/ folder
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check_version_bump import parse_list  # noqa: E402  same parser the version check uses

# Exact tracked path -> why an update never delivers it. Every tracked file is in
# FRAMEWORK_FILES or here, by exact path: a new file, even under vault/, fails until
# someone classifies it. Two kinds. Starters: install.py copies them once into a new
# instance and they are the user's from then on (docs promise vault/, 06-templates/ and
# .gitignore are never touched); a change to one reaches new instances only, and
# check_version_bump.py still asks for a bump because it counts everything install.py
# ships. STARTER_FILES in brainia-update.sh names the starters an update creates when
# absent (never overwrites). Repository-only files: copied by install.py but of no use to an instance.
_STARTER = "starter: copied once into a new instance, the user's from then on"
NOT_FRAMEWORK = {
    "vault/.obsidian/app.json": _STARTER,
    "vault/.obsidian/appearance.json": _STARTER,
    "vault/.obsidian/core-plugins.json": _STARTER,
    "vault/.obsidian/graph.json": _STARTER,
    "vault/entities.md": _STARTER + " (docs: vault/entities.md never touched)",
    "vault/map.md": _STARTER + " (docs: vault/map.md never touched)",
    "vault/inbox/WELCOME-TO-BRAINIA.md": _STARTER + " (docs: vault/inbox never touched)",
    "vault/me/BRAINIA-MENTOR-CHARTER.md": _STARTER + " (docs: vault/me never touched)",
    "vault/me/mentorship/career.md": _STARTER + " (docs: vault/me never touched)",
    "vault/me/mentorship/direction.md": _STARTER + " (docs: vault/me never touched)",
    "vault/me/mentorship/finances.md": _STARTER + " (docs: vault/me never touched)",
    "vault/me/mentorship/growth.md": _STARTER + " (docs: vault/me never touched)",
    "vault/cross/.gitkeep": "keeps an empty user folder (vault/cross never touched)",
    "vault/projects/.gitkeep": "keeps an empty user folder (vault/projects never touched)",
    "vault/fronts/people/README.md": _STARTER + " (docs: vault/fronts never touched)",
    "06-templates/.gitkeep": "keeps an empty user folder (06-templates is the user's)",
    "06-templates/people-profile-template.md": _STARTER + " (docs: 06-templates never touched)",
    "06-templates/process-template.md": _STARTER + " (docs: 06-templates never touched)",
    "06-templates/context-template.md": _STARTER + " (docs: 06-templates never touched)",
    "06-templates/analysis-template.md": _STARTER + " (docs: 06-templates never touched)",
    "06-templates/project-hub-template.md": _STARTER + " (docs: 06-templates never touched)",
    "06-templates/todo-template.md": _STARTER + " (docs: 06-templates never touched)",
    "06-templates/entity-template.md": _STARTER + " (docs: 06-templates never touched)",
    ".gitignore": _STARTER + " (SETUP.md tells users to edit it)",
    "TO-DO.md": "repository-only: the author's roadmap, no instance needs it updated",
}


def starter_files(text: str) -> list[str]:
    import re
    m = re.search(r"^STARTER_FILES=\((.*?)^\)", text, re.S | re.M)
    return re.findall(r'^\s*"([^"]+)"', m.group(1), re.M) if m else []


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
        if f not in NOT_FRAMEWORK:
            bad.append(f"{f} is tracked but is neither in FRAMEWORK_FILES nor in "
                       "NOT_FRAMEWORK: an update would never deliver it")
    for p in sorted(set(NOT_FRAMEWORK) - files):
        bad.append(f"NOT_FRAMEWORK names {p}, which git does not track (stale exclusion)")
    starters = starter_files(script.read_text(encoding="utf-8"))
    if not starters:
        bad.append("STARTER_FILES not found in brainia-update.sh: new starters would never "
                   "reach an existing instance")
    for f in starters:
        if f not in NOT_FRAMEWORK:
            bad.append(f"STARTER_FILES names {f}, which is not a starter in NOT_FRAMEWORK")
        if f not in files:
            bad.append(f"STARTER_FILES names {f}, which git does not track")
    for f in sorted(files):
        if (f == "vault/entities.md" or (f.startswith("06-templates/") and f.endswith(".md"))) \
                and f not in starters:
            bad.append(f"{f} is a starter new instances get, but is not in STARTER_FILES: "
                       "an existing instance would never receive it")
    for f in sorted(listed & files):
        if f in NOT_FRAMEWORK:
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
