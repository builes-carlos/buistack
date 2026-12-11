#!/usr/bin/env python3
"""
Compatibility shim. The guard hook is now item 1 of brainia's installer, `install.py`
one folder up, which also reports each part's state (absent, current, stale,
obstructed) and supports `--check`. This file only runs it, so existing machines and
docs that call `python global-hooks/install.py` keep working.

Arguments pass through (`--check` works). No `--instance` is added: this entry point
only ever installed the hook, and still does.
"""
import subprocess
import sys
from pathlib import Path

INSTALLER = Path(__file__).resolve().parent.parent / "install.py"


def main() -> int:
    if not INSTALLER.is_file():
        # Reachable on an instance between two updates: the first run after 5.1.0
        # replaces the update script and this shim, the second one brings install.py.
        print(f"error: {INSTALLER} not found; this shim only forwards to it. If this "
              f"folder is a brainia instance, run bash brainia-update.sh once more: the first "
              f"update after 5.1.0 brings this shim, the next brings install.py.",
              file=sys.stderr)
        return 1
    print(f"note: global-hooks/install.py now forwards to {INSTALLER.name}; run that directly.")
    return subprocess.call([sys.executable, str(INSTALLER)] + sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
