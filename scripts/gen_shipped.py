#!/usr/bin/env python3
"""
Writes each module's shipped.sha256: every version of every file its installer puts on a
machine. It is how an installer tells its own old copy from a person's file.

    python scripts/gen_shipped.py           # add what is missing
    python scripts/gen_shipped.py --check   # exit 1 if a current file is not listed

Run it after changing a shipped file, and commit the result with the change. Lines are
only ever added: a version that was on a machine once stays recognized.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# module -> the files it ships, relative to its folder
SHIPPED = {
    "devaing": r"skills/devaing-[^/]+/[^/.][^/]*",   # any file: earlier installers copied more than .md
    "harnessing": r"skills/[^/]+/[^/.][^/]*|agents/[^/]+\.md|hooks/(inject_doctrine|guard_agent_dispatch)\.py",
}
HEADER = ("# Every version of these files ever published, so the installer can tell its own old copy\n"
          "# from a person's file. Written by scripts/gen_shipped.py.\n")


def digest(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r", b"")).hexdigest()


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def current(module: str) -> set[tuple[str, str]]:
    base = ROOT / module
    return {(rel, digest(p.read_bytes())) for p in base.rglob("*") if p.is_file()
            for rel in [p.relative_to(base).as_posix()] if re.fullmatch(SHIPPED[module], rel)}


def history(module: str) -> set[tuple[str, str]]:
    found, seen = set(), set()
    log = git("log", "HEAD", "--format=", "--raw", "--no-abbrev", "--no-renames", "--", module)
    for line in log.decode().splitlines():
        if not line.startswith(":"):
            continue
        blob, path = line.split()[3], line.split("\t")[1]
        rel = path[len(module) + 1:]
        if set(blob) != {"0"} and (rel, blob) not in seen and re.fullmatch(SHIPPED[module], rel):
            seen.add((rel, blob))
            found.add((rel, digest(git("cat-file", "blob", blob))))
    return found


def listed(module: str) -> set[tuple[str, str]]:
    path = ROOT / module / "shipped.sha256"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    return {(line.split(" ", 1)[1], line.split(" ", 1)[0]) for line in lines
            if line and not line.startswith("#")}


def main() -> int:
    check = sys.argv[1:] == ["--check"]
    missing = 0
    for module in SHIPPED:
        have = listed(module)
        if check:
            for rel, _ in sorted(current(module) - have):
                print(f"{module}/{rel} is not in {module}/shipped.sha256: run python scripts/gen_shipped.py")
                missing += 1
            continue
        every = have | history(module) | current(module)
        text = HEADER + "".join(f"{sha} {rel}\n" for rel, sha in sorted(every))
        (ROOT / module / "shipped.sha256").write_bytes(text.encode("utf-8"))
        print(f"{module}: {len(every)} entries, {len(every - have)} added")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
