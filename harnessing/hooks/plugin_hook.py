#!/usr/bin/env python3
"""
What hooks.json runs when harnessing is installed as a plugin.

A plugin's hooks and the ones install.py writes to settings.json both fire: Claude Code does
not merge them. So this one does nothing when settings.json already registers the same hook
and the files it runs exist. When that cannot be told, it runs: a doctrine injected twice
costs less than a dispatch nobody checked.

As a plugin, the session start only injects the doctrine. Repairing links and registrations
is install.py's business, and from a plugin cache it would point them at a folder that goes
away with the next update.

Usage (as written in hooks.json):
  python plugin_hook.py SessionStart|PreToolUse
"""
import json
import os
import re
import sys
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
ROOT = HOOKS_DIR.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HOOKS_DIR))
import inject_doctrine  # noqa: E402


def registered_in_settings(event: str) -> bool:
    """True when the user's settings.json already runs install.py's hook for this event."""
    try:
        config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        settings = json.loads((config / "settings.json").read_bytes().decode("utf-8-sig"))
        install = inject_doctrine._load_install_module(ROOT)
        for hd in install.HOOK_DEFS:
            if hd.event != event:
                continue
            for i, j, command in install._our_commands(settings, hd):
                block = settings["hooks"][event][i]
                if block.get("matcher") == hd.matcher and block["hooks"][j].get("type") == "command" \
                        and all(os.path.isfile(p) for p in re.findall(r'"([^"]*)"', command)):
                    return True
    except Exception:
        pass
    return False


def main() -> int:
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    if event not in ("SessionStart", "PreToolUse") or registered_in_settings(event):
        return 0
    if event == "SessionStart":
        sys.argv = [sys.argv[0], str(ROOT / "doctrine" / "condensed.md"), "--no-repair"]
        return inject_doctrine.main()
    import guard_agent_dispatch
    return guard_agent_dispatch.main()


if __name__ == "__main__":
    sys.exit(main())
