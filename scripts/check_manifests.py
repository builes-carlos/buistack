#!/usr/bin/env python3
"""
Fail when a plugin manifest would stop loading.

`claude plugin validate` is the real validator and CI has no Claude CLI, so this holds the
rules it applies to the fields these manifests use. It is narrower: run the real one when a
manifest gains a field.

    python scripts/check_manifests.py [repo root]
"""
import json
import re
import sys
from pathlib import Path


def problems(root: Path) -> list[str]:
    bad: list[str] = []

    def load(path: Path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
            bad.append(f"{path.relative_to(root).as_posix()}: not a JSON object")
        except (OSError, ValueError) as e:
            bad.append(f"{path.relative_to(root).as_posix()}: {e}")
        return {}

    market = load(root / ".claude-plugin" / "marketplace.json")
    entries = market.get("plugins") or []
    names = {p.get("name") for p in entries}
    if not entries:
        bad.append("marketplace.json lists no plugins")
    for entry in entries:
        folder = root / str(entry.get("source", "")).removeprefix("./")
        if not folder.is_dir():
            bad.append(f"marketplace names {entry.get('name')} at {entry.get('source')}, which is not a directory")
            continue
        manifest = load(folder / ".claude-plugin" / "plugin.json")
        where = f"{folder.name}/.claude-plugin/plugin.json"
        if not manifest:
            continue
        if manifest.get("name") != entry.get("name"):
            bad.append(f"{where}: name is {manifest.get('name')!r}, the marketplace says {entry.get('name')!r}")
        for key in ("version", "description", "repository", "homepage", "license"):
            if key in manifest and not isinstance(manifest[key], str):
                bad.append(f"{where}: {key} must be a string")
        for key, is_there in (("skills", Path.is_dir), ("agents", Path.is_file)):
            declared = manifest.get(key, [])
            for item in declared if isinstance(declared, list) else [declared]:
                if not (isinstance(item, str) and item.startswith("./") and is_there(folder / item)):
                    bad.append(f"{where}: {key} entry {item!r} is not a ./ path that exists")
        for item in manifest.get("dependencies", []):
            if item not in names:
                bad.append(f"{where}: dependencies names {item!r}, which the marketplace does not list")
        hooks = folder / "hooks" / "hooks.json"
        if hooks.is_file():
            declared = load(hooks).get("hooks")
            if not isinstance(declared, dict):
                bad.append(f"{folder.name}/hooks/hooks.json: no top-level `hooks` object")
                continue
            for command in sorted(set(re.findall(r'\$\{CLAUDE_PLUGIN_ROOT\}/([^"\\ ]+)', json.dumps(declared).replace('\\"', '"')))):
                if not (folder / command).is_file():
                    bad.append(f"{folder.name}/hooks/hooks.json runs {command}, which does not exist")
    load(root / "brainia" / "marketplace-entry.json")
    return bad


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent).resolve()
    bad = problems(root)
    print("\n".join(bad) if bad else "manifests OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
