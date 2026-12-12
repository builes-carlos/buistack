#!/usr/bin/env python3
"""Compatibility shim: forwards to brainia's installer, ../install.py, with every argument.

The guard hook is now item 1 of that installer. Machines and docs that still call
`python global-hooks/install.py` keep working; `--check` passes through unchanged.
"""
import pathlib
import subprocess
import sys

installer = pathlib.Path(__file__).resolve().parent.parent / "install.py"
if not installer.is_file():
    print(f"error: {installer} is missing. Run brainia-update.sh again to restore it.",
          file=sys.stderr)
    sys.exit(1)
print("note: global-hooks/install.py now forwards to install.py", file=sys.stderr)
sys.exit(subprocess.run([sys.executable, str(installer), *sys.argv[1:]]).returncode)
