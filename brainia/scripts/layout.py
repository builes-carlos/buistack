"""
Where the brain, the framework and the templates are, seen from a script's own location.

Three layouts, told apart here and nowhere else:

  source clone   brainia/ in the framework's repository: scripts/ beside the vault/ skeleton
  old instance   the same shape, with a person's notes in vault/ (brainia 7.x and before)
  installed      the notes at the instance root and the framework in .framework/

Also the one map from a path as the framework's repository spells it (the "source" path,
which is what brainia-update.sh lists) to the path it has in an installed instance.
Standard library only, Python 3.8+.
"""
import json
import os
from pathlib import Path
from typing import NamedTuple

FRAMEWORK = ".framework"
# Claude Code and the other agents read these at the root; git reads the last one there.
ROOT_DIRS = (".claude",)
ROOT_FILES = ("AGENTS.md", "CLAUDE.md", ".gitignore")
# Source folders whose content is the person's: (source prefix, installed prefix).
PERSONS = (("vault/", ""), ("06-templates/", "templates/"))
# The layout migration's journal. Its presence says a migration is under way.
MARKER = ".brainia-migrating-layout"


class Layout(NamedTuple):
    root: Path        # the instance: the folder a session is opened in
    framework: Path   # where scripts/, hooks/, docs/ and the area packs are
    vault: Path       # the person's notes
    templates: Path
    installed: bool


def installed_path(source):
    """The path an installed instance has for a source path (both with forward slashes)."""
    if source in ROOT_FILES or source.split("/")[0] in ROOT_DIRS:
        return source
    for old, new in PERSONS:
        if source.startswith(old):
            return new + source[len(old):]
    return f"{FRAMEWORK}/{source}"


def framework_of(root):
    """The folder holding the framework of the instance at root."""
    root = Path(root)
    inside = root / FRAMEWORK
    return inside if (inside / "BRAINIA-VERSION").is_file() else root


def is_source(root):
    """True for brainia/ in the framework's own repository: a marketplace beside it names it."""
    root = Path(root).resolve()
    listing = root.parent / ".claude-plugin" / "marketplace.json"
    try:
        plugins = json.loads(listing.read_text(encoding="utf-8-sig"))["plugins"]
        return any((root.parent / p["source"]).resolve() == root for p in plugins)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def exact(root, rel):
    """True when rel is there under root spelled exactly so. Windows and macOS answer yes to
    any capitals, and a file that differs from the framework's only in them is the person's."""
    folder = Path(root)
    for part in rel.split("/"):
        try:
            if part not in os.listdir(folder):
                return False
        except OSError:
            return False
        folder /= part
    return True


def pending(root):
    """True when the instance at root still has to move to the installed layout: a vault/
    beside a root BRAINIA-VERSION, or a migration that did not finish. A light folder has no
    BRAINIA-VERSION, so its vault/ stays."""
    root = Path(root)
    if os.path.lexists(root / MARKER):
        return True
    return (root / "BRAINIA-VERSION").is_file() and os.path.lexists(root / "vault") \
        and not is_source(root)


def of(root):
    """The Layout of the instance (or clone) at root."""
    root = Path(root)
    framework = framework_of(root)
    installed = framework != root
    old = (root / "vault").is_dir() and (not installed or pending(root))
    if old:
        return Layout(root, framework, root / "vault", root / "06-templates", installed)
    if installed or (root / "map.md").is_file():
        return Layout(root, framework, root, root / "templates", installed)
    return Layout(root, framework, root / "vault", root / "06-templates", installed)


def locate(script):
    """The Layout around <framework>/<folder>/<script>."""
    framework = Path(script).resolve().parent.parent
    return of(framework.parent if framework.name == FRAMEWORK else framework)


def command(root, script, *args):
    """The command that runs scripts/<script> of the instance at root, as typed from root,
    built from where the script is now. While a migration is unfinished a root scripts/ may
    already be the person's, so the copy in .framework/ is named whenever it is there."""
    root = Path(root)
    rel = f"scripts/{script}"
    inside = f"{FRAMEWORK}/{rel}"
    if (root / inside).is_file() and (os.path.lexists(root / MARKER) or not exact(root, rel)
                                      or framework_of(root) != root):
        rel = inside
    elif not (root / rel).is_file():
        rel = inside
    return " ".join(("python3", rel) + args)
