#!/usr/bin/env python3
"""What a project pays in context before its first tool call.

The instruction chain is loaded into every session and re-read by every subagent
that starts fresh, so its size is not paid once, it is paid per agent. This
prints that bill per project, so a trim can be aimed at the file that is actually
heavy instead of the one that feels heavy.

Counts only what the harness injects on its own: the CLAUDE.md chain from the
project up to the drive root, the user-level ~/.claude/CLAUDE.md, the project's
own AGENTS.md / CONTEXT.md / CLAUDE.local.md (which the CLAUDE.md files pull in
by @import), and the auto-memory MEMORY.md keyed to the project path. It does not
count the tool, skill and MCP catalogues, which are comparable in size and are
not files anyone can edit.

  python harnessing/scripts/context_weight.py [project ...]

With no arguments, measures the current directory.

Measures named paths and never walks a tree. A project with node_modules holds
thousands of .md files, and a recursive scan to find four of them is its own kind
of waste.
"""
from __future__ import annotations

import sys
from pathlib import Path

HOME = Path.home()
# The files an agent reads before it has been told anything, in the order a
# reader would meet them.
ROOT_FILES = ("CLAUDE.md", "AGENTS.md", "CONTEXT.md", "CLAUDE.local.md")
CHARS_PER_TOKEN = 4  # rough, and enough: this is for comparing files, not billing


def size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def memory_file(project: Path) -> Path | None:
    """The auto-memory for this project, if one exists.

    Claude Code indexes it by the path of the git repository, or of the folder
    outside git. The slug here comes from `project` as given, so pass the root of
    the repository: a subfolder finds nothing. It is matched case-insensitively,
    because the same project reached through a lowercase drive letter gets a
    folder of its own, and a renamed folder orphans its memory with no warning.
    """
    slug = str(project)
    for old, new in ((":", "-"), ("\\", "-"), ("/", "-"), ("_", "-")):
        slug = slug.replace(old, new)
    base = HOME / ".claude" / "projects"
    if not base.is_dir():
        return None
    try:
        candidates = list(base.iterdir())
    except OSError:
        return None
    for candidate in candidates:
        if candidate.name.lower() == slug.lower():
            found = candidate / "memory" / "MEMORY.md"
            if found.is_file():
                return found
    return None


def chain(project: Path) -> list[tuple[str, int]]:
    rows: list[tuple[str, int]] = []

    user_level = HOME / ".claude" / "CLAUDE.md"
    if user_level.is_file():
        rows.append(("~/.claude/CLAUDE.md", size(user_level)))

    for parent in reversed(project.parents):  # outermost first
        ancestor = parent / "CLAUDE.md"
        if ancestor.is_file():
            rows.append((str(ancestor), size(ancestor)))

    for name in ROOT_FILES:
        here = project / name
        if here.is_file():
            rows.append((name, size(here)))

    memory = memory_file(project)
    if memory:
        rows.append(("MEMORY.md (auto-memory)", size(memory)))

    return rows


def report(raw: str) -> int:
    project = Path(raw).resolve()
    print(f"\n{project}")
    if not project.is_dir():
        print("  not a directory")
        return 0
    rows = chain(project)
    if not rows:
        print("  nothing injected")
        return 0
    total = sum(n for _, n in rows)
    for name, n in rows:
        print(f"  {n:>8,}  {name}")
    print(f"  {total:>8,}  TOTAL  (~{total // CHARS_PER_TOKEN:,} tokens per agent)")
    return total


def main(argv: list[str]) -> int:
    targets = argv[1:] or [str(Path.cwd())]
    grand = sum(report(t) for t in targets)
    if len(targets) > 1:
        print(f"\nsummed across {len(targets)}: {grand:,} chars "
              f"(~{grand // CHARS_PER_TOKEN:,} tokens)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
