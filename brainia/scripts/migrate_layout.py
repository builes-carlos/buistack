#!/usr/bin/env python3
"""
Move an instance made before brainia 8.0.0 to the installed layout: the notes at the root,
the framework in .framework/, no vault/ folder.

  python3 scripts/migrate_layout.py            dry run: say what would change, write nothing
  python3 scripts/migrate_layout.py --apply    do it
  ... --root <folder>                          the instance to migrate (default: this one)
  ... --allow-dirty                            rewrite notes that have uncommitted changes

What it does:
  - moves the framework's own files and area packs to .framework/; .claude/, AGENTS.md,
    CLAUDE.md and .gitignore stay at the root;
  - lifts what vault/ holds to the root and 06-templates/ to templates/, by renaming;
  - rewrites, in your notes, vault/x paths to x and the relative links whose target or own
    place moved. URLs, fenced code, other folders called vault and ordinary prose are left
    alone, and listed when they look relevant;
  - re-points the write guard in .claude/settings*.json and keeps .gitignore covering what
    it covered;
  - lists, never edits, files outside the instance that name its vault/.

It stops before writing anything when a name is used both in vault/ and at the root, or when
a link would change what it leads to. An interrupted run is finished by running it again:
what it set out to do is written first to .brainia-migrating-layout, and until that file is
gone the instance counts as not migrated. Nothing of yours is ever deleted.
A light folder (no BRAINIA-VERSION) keeps its vault/. Standard library only, Python 3.8+.
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import migrate_areas  # noqa: E402
import session_capture  # noqa: E402  (map.md is read one way only)
from fileops import (JUNK, TEMP, Stop, cause, decided_elsewhere, decode, dirty_files,  # noqa: E402
                     discard, fence, frontmatter_end, is_link, list_files, temp_path,
                     write_bytes)

FRAMEWORK = layout.FRAMEWORK
MARKER = layout.MARKER
VERSION = "BRAINIA-VERSION"
GUARD = "guard-vault-writes.py"
# Framework folders moved whole, so that a person's areas/ can take the name. Everything in
# them is a pack; anything that is not stops the run.
PACK_DIRS = ("areas", "fronts")
# Copied first and removed only after the settings point at the copy, so that no registered
# command ever names a file that is not there.
COPIED_DIRS = ("hooks", "scripts")
# Framework files no list names.
UNLISTED = ("TO-DO.md", ".brainia-update.local", "tmp/session-capture.json")
# What must be 8.0 or newer before moving: an older one would look for the brain elsewhere.
AWARE = (("hooks/" + GUARD, b"layout"), ("scripts/session_capture.py", b"layout"),
         ("scripts/area.py", b"layout"), ("scripts/validate-agent-surface.sh", b"layout"),
         ("brainia-update.sh", b"installed_path"), ("scripts/layout.py", b"def locate"),
         ("scripts/fileops.py", b"def write_bytes"))
# The vault's own names, for telling this brain's vault/x from another folder called vault.
STANDARD = ("me", "areas", "projects", "cross", "inbox", "map.md", "entities.md")
# A hook command naming the guard in the instance: $CLAUDE_PROJECT_DIR, the instance's own
# path, ./ or nothing, then hooks/. Either separator, as JSON spells a backslash.
_SEP = r"(?:/|\\\\)"
MENTION = re.compile(r"(?<![\w-])vault[/\\]|(?<![\w-])06-templates(?![\w-])")
PLAIN = re.compile(r"(?<![\w./\\~:%$@+-])(vault|06-templates)/(?=([^\s/`\"'()\[\]|,;:]*))")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _rel(root, path):
    return path.relative_to(root).as_posix()


def _fold(name):
    return name.casefold()


# --------------------------------------------------------------------------
# Where things go
# --------------------------------------------------------------------------

class Places:
    """Old place -> new place, both as lists of names under the instance root (a path that
    leaves the root keeps its leading ..)."""

    def __init__(self, root, framework_files):
        self.root = root
        self.files = set(framework_files)

    def new(self, parts):
        if not parts or parts[0] == "..":
            return parts
        if parts[0] == "vault":
            return parts[1:]
        if parts[0] == "06-templates":
            return ["templates"] + parts[1:]
        if parts[0] in PACK_DIRS or "/".join(parts) in self.files:
            return [FRAMEWORK] + parts
        return parts

    def normal(self, parts):
        """parts with . and .. applied; a way back into the instance through its own name
        is the instance."""
        out = []
        for name in parts:
            if name in ("", "."):
                continue
            if name == ".." and out and out[-1] != "..":
                out.pop()
            else:
                out.append(name)
            if len(out) == 2 and out[0] == ".." and out[1] == self.root.name:
                out = []
        return out


def _relative(target, folder):
    common = 0
    while common < min(len(target), len(folder)) and target[common] == folder[common] != "..":
        common += 1
    return [".."] * (len(folder) - common) + target[common:]


class Rewriter:
    def __init__(self, places):
        self.places = places
        self.root = places.root
        vault = self.root / "vault"
        self.known = set(STANDARD) | ({p.name for p in vault.iterdir()} if vault.is_dir() else set())
        self.known |= {n[:-3] for n in self.known if n.endswith(".md")}
        spelled = re.escape(str(self.root).replace("\\", "/")).replace("/", r"[/\\]")
        self.absolute = re.compile(rf"^({spelled}[/\\])(vault[/\\]|06-templates(?=[/\\]|$))",
                                   re.I if os.name == "nt" else 0)

    def path(self, token, folder, certain=True):
        """token as it has to read once the files moved, folder being where its file is now
        (parts under the root). certain: a link, which names a file whether or not it is
        there; anything else is only rewritten as a relative path when it leads somewhere."""
        found = self.absolute.match(token)
        if found:
            moved = "" if found.group(2).lower().startswith("vault") else "templates"
            return found.group(1) + moved + token[found.end():]
        if migrate_areas.SCHEME.match(token) or token.startswith("//"):
            return token
        cut = min([i for i in (token.find("#"), token.find("?")) if i >= 0] or [len(token)])
        body, tail = token[:cut], token[cut:]
        pieces = re.split(r"([/\\])", body)
        names = pieces[::2]
        if len(names) < 2:
            return token
        if names[0] in (".", ".."):
            return self._relative_link(token, body, names, list(folder), certain) + tail \
                if body else token
        return self._literal(token, pieces, names, list(folder), tail)

    def _relative_link(self, token, body, names, folder, certain):
        old = self.places.normal(folder + names)
        here = self.places.new(folder + ["-"])[:-1]
        target = self.places.new(old)
        if self.places.normal(here + names) == target:
            return body
        if not certain and not os.path.exists(self.root.joinpath(*folder, *names)):
            return body
        out = _relative(target, here) or ["."]
        if names[0] == "." and out[0] != "..":
            out = ["."] + out
        slash = "\\" if "\\" in body and "/" not in body else "/"
        return slash.join(out) + (slash if body.endswith(("/", "\\")) else "")

    def _literal(self, token, pieces, names, folder, tail):
        start = 1 if names[0] in ("", self.root.name) else 0
        if start >= len(names) - 1 or names[start] not in ("vault", "06-templates"):
            return token
        rest = names[start + 1]
        if names[start] == "vault" and not (rest in self.known or rest[:1] in ("<", "{", "*")):
            return token
        # A folder of that name beside the citing file is that project's own.
        if len(folder) > 1 and names[0] not in ("", self.root.name) \
                and os.path.exists(self.root.joinpath(*folder, *names)):
            return token
        if names[start] == "06-templates":
            pieces[start * 2] = "templates"
        else:
            del pieces[start * 2:start * 2 + 2]
        return "".join(pieces) + tail

    def line(self, line, folder, count):
        def sub(match, certain=True):
            whole, target = match.group(0), match.group("t")
            inner, wrap = target, ("", "")
            if inner.startswith("<") and inner.endswith(">") and "/" in inner[1:-1]:
                inner, wrap = inner[1:-1], ("<", ">")
            escaped = "\\" if inner.endswith("\\") and "|" in line else ""
            inner = inner[:-1] if escaped else inner
            new = wrap[0] + self.path(inner, folder, certain) + escaped + wrap[1]
            if new == target:
                return whole
            count[0] += 1
            start = match.start("t") - match.start(0)
            return whole[:start] + new + whole[start + len(target):]

        # Every pattern here stops at the next opening mark, so a long line stays linear.
        line = re.sub(r"\[\[(?P<t>[^\[\]|#\n]+)", sub, line)
        line = re.sub(r"\]\(\s*(?P<t><[^<>\n]*>|[^)\s]+)", sub, line)
        line = re.sub(r"^ {0,3}\[[^\]\n]+\]:[ \t]+(?P<t><[^>\n]*>|\S+)", sub, line)
        line = re.sub(r"`(?P<t>[^`\n]+)`",
                      lambda m: sub(m, False) if _is_path(m.group("t")) else m.group(0), line)
        if line.lstrip().startswith("|"):
            cells = line.split("|")
            for i in range(1, len(cells) - 1):
                cell = cells[i].strip(" \t")
                if cell and not any(c in cell for c in "`[]") and _is_path(cell):
                    new = self.path(cell, folder, False)
                    if new != cell:
                        count[0] += 1
                        cells[i] = cells[i].replace(cell, new, 1)
            line = "|".join(cells)
        return line

    def plain(self, line, count):
        """vault/<something of this vault> and 06-templates/ written in prose."""
        hits = [m for m in PLAIN.finditer(line)
                if m.group(1) == "06-templates" or m.group(2).rstrip(".") in self.known]
        if not hits:
            return line
        skip = decided_elsewhere(line)
        starts = [a for a, _ in skip]
        out, end = [], 0
        for m in hits:
            i = bisect.bisect_right(starts, m.start()) - 1
            if i >= 0 and m.start() < skip[i][1]:
                continue
            out += [line[end:m.start()], "" if m.group(1) == "vault" else "templates/"]
            end = m.end()
            count[0] += 1
        return "".join(out) + line[end:]

    def text(self, text, folder):
        """(new text, number of changes, lines that still name the old folders)."""
        lines = text.splitlines(keepends=True)
        count, mentions, out = [0], [], []
        end = frontmatter_end(lines)
        opened = None  # (the run that opened a fenced block, its blockquote depth)

        def value(match):
            token = match.group(0)
            if "/" not in token and "\\" not in token:
                return token
            new = self.path(token, folder, False)
            if new != token:
                count[0] += 1
            return new

        for number, line in enumerate(lines):
            if 0 < number < end:
                if "/" in line or "\\" in line:
                    # Each path is rewritten once: taking a ../ off twice is damage.
                    parts = re.split(r"(\[\[[^\[\]\n]*\]\]|\]\([^)\n]*\))", line)
                    line = "".join(self.line(part, folder, count) if i % 2 else
                                   re.sub(r"""[^\s\[\]{}(),'"`|]+""", value, part)
                                   for i, part in enumerate(parts))
            else:
                depth, mark, rest = fence(line)
                if opened and depth < opened[1]:
                    opened = None  # the blockquote holding the block ended
                if opened:
                    if mark and depth == opened[1] and mark.startswith(opened[0]) and not rest.strip():
                        opened = None
                elif mark and not (mark[0] == "`" and "`" in rest):
                    opened = (mark, depth)
                elif "/" in line or "\\" in line:
                    line = self.plain(self.line(line, folder, count), count)
            if MENTION.search(line):
                mentions.append((number + 1, line.strip()[:120]))
            out.append(line)
        return "".join(out), count[0], mentions

    def file(self, path):
        """(new bytes, changes, mentions) for a note, or None when it cannot be decoded."""
        read = decode(path.read_bytes())
        if read is None:
            return None
        text, encoding, bom = read
        folder = list(path.relative_to(self.root).parts[:-1])
        new, count, mentions = self.text(text, folder)
        return (bom + new.encode(encoding) if new != text else path.read_bytes()), count, mentions


def _is_path(text):
    """A code span or table cell that is one path, not a command or a sentence."""
    return bool(re.match(r"^(\.{1,2}[/\\]|[/\\]?([\w.<>{}*%-]+[/\\])?(vault|06-templates)[/\\])", text)
                or re.match(r"^[A-Za-z]:[/\\]|^/", text) and ("vault" in text or "06-templates" in text))


# --------------------------------------------------------------------------
# Settings and .gitignore
# --------------------------------------------------------------------------

def _guard_pattern(root):
    spelled = re.escape(root.as_posix()).replace("/", _SEP)
    prefix = rf"(?:\$\{{?CLAUDE_PROJECT_DIR\}}?{_SEP}|{spelled}{_SEP}|\.{_SEP}|(?<![\w./\\$}}-]))"
    return re.compile(rf"({prefix})hooks({_SEP}){re.escape(GUARD)}", re.I if os.name == "nt" else 0)


def _commands(data):
    """Every hook command in a settings object."""
    hooks = data.get("hooks") if isinstance(data, dict) else None
    for blocks in (hooks.values() if isinstance(hooks, dict) else ()):
        for block in blocks if isinstance(blocks, list) else ():
            for handler in (block.get("hooks") or []) if isinstance(block, dict) else ():
                if isinstance(handler, dict) and isinstance(handler.get("command"), str):
                    yield handler["command"]


def repointed(root, path):
    """The bytes of a settings file with the guard's path moved to .framework/, everything
    else byte for byte; None when it names no guard."""
    raw = path.read_bytes()
    if GUARD.encode() not in raw:
        return None
    pattern = _guard_pattern(root)
    move = lambda m: f"{m.group(1)}{FRAMEWORK}{m.group(2)}hooks{m.group(2)}{GUARD}"
    try:
        text = raw.decode("utf-8")
        before = json.loads(text.lstrip("\ufeff"))
        new = pattern.sub(move, text)
        after = json.loads(new.lstrip("\ufeff"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise Stop(f"{_rel(root, path)} names the write guard and cannot be read ({exc}); "
                   "fix it, then run this again")
    moved = f"{FRAMEWORK}/hooks/{GUARD}"
    for command in _commands(after):
        rest = command.replace("\\", "/")
        if GUARD in rest and rest.count(moved) != rest.count(GUARD):
            raise Stop(f"{_rel(root, path)} runs the write guard in a way this cannot re-point: "
                       f"{command}\nPoint it at $CLAUDE_PROJECT_DIR/{moved} once that exists, "
                       "or remove the entry, then run this again. Nothing was moved")
    if len(list(_commands(before))) != len(list(_commands(after))):
        raise Stop(f"{_rel(root, path)} would not survive the edit; change its guard path by hand")
    return new.encode("utf-8")


def _outside_guard_users(root):
    """Settings files this cannot edit that run the guard by this instance's path."""
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    config = Path(config).expanduser() if config else Path.home() / ".claude"
    wanted = f"{root.as_posix()}/hooks/{GUARD}".casefold()
    found = []
    for folder in (config, root.parent / ".claude"):
        for name in ("settings.json", "settings.local.json"):
            try:
                text = (folder / name).read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            if wanted in re.sub(r"[\\/]+", "/", text).casefold():
                found.append(str(folder / name))
    return found


def _translated(pattern):
    """A .gitignore line as it has to read for the new places, or None when it needs none."""
    negated = "!" if pattern.startswith("!") else ""
    body = pattern[len(negated):].lstrip("/")
    if re.fullmatch(r"vault(/\*{0,2})?", body):
        raise Stop(f".gitignore ignores the whole vault ({pattern}), and after the move no one "
                   "line can say that. Decide what git should ignore, change that line, then "
                   "run this again. Nothing was moved")
    for old, new in layout.PERSONS:
        if body.startswith(old):
            return f"{negated}/{new}{body[len(old):]}"
    top = body.split("/")[0]
    if "/" in body.rstrip("/") and top in PACK_DIRS + COPIED_DIRS + ("docs", "global-hooks", "tmp"):
        return f"{negated}/{FRAMEWORK}/{body}"
    return None


def ignore_additions(raw):
    """The lines .gitignore is missing for the new layout."""
    lines = [l.rstrip("\r ") for l in raw.decode("utf-8-sig", "replace").split("\n")]
    have = set(lines)
    wanted = [_translated(l) for l in lines if l and not l.startswith("#")]
    wanted += [f"/{FRAMEWORK}/areas/.activated.json", f"/{MARKER}"]
    return [w for i, w in enumerate(wanted) if w and w not in have and w not in wanted[:i]]


def _appended(raw, lines):
    if not lines:
        return raw
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    end = b"" if not raw or raw.endswith(b"\n") else eol
    return raw + end + eol.join(l.encode("utf-8") for l in lines) + eol


def _git(root, args, names):
    """git <args> in root, fed NUL-separated names; the names it prints."""
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True,
                           input="\0".join(names).encode("utf-8", "surrogateescape"))
    except OSError as exc:
        raise Stop(f"cannot ask git what it ignores ({exc})")
    if r.returncode not in (0, 1):
        raise Stop(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return [n for n in r.stdout.decode("utf-8", "surrogateescape").split("\0") if n]


def _in_git(root):
    return any((folder / ".git").exists() for folder in (root, *root.parents))


def _ignored(root):
    """The files git ignores by a rule that does not move with them."""
    if not _in_git(root):
        return []
    names = _git(root, ["ls-files", "-z", "--others", "--ignored", "--exclude-standard"], [])
    names = [n for n in names if "__pycache__" not in n and "node_modules/" not in n
             and not n.endswith(TEMP)]
    if not names:
        return []
    # source, line, pattern, path for each; a .gitignore further down travels with its folder.
    fields = _git(root, ["check-ignore", "--no-index", "-v", "-z", "--stdin"], names)
    # A source further down is spelled from the repository's top, which may be above root.
    prefix = "".join(n.strip() for n in _git(root, ["rev-parse", "--show-prefix"], []))
    local = re.compile(r"^(vault|06-templates|areas|fronts|docs|hooks|scripts|global-hooks)/")
    return [fields[i + 3] for i in range(0, len(fields) - 3, 4) if not local.match(fields[i][len(prefix):] if fields[i].startswith(prefix)
                                      else fields[i])]


def _literal_line(name):
    return "/" + re.sub(r"([*?\[\]\\]| $)", r"\\\1", name)


# --------------------------------------------------------------------------
# Planning
# --------------------------------------------------------------------------

def _listed(root, name):
    text = (root / "brainia-update.sh").read_text(encoding="utf-8")
    block = re.search(rf"^{name}=\((.*?)^\)", text, re.M | re.S)
    return [p for e in re.findall(r'"([^"]+)"', block.group(1) if block else "") for p in e.split()]


def _framework_files(root):
    """Which files of this instance are the framework's own, outside the pack folders:
    listed by its updater, their backups, and the few no list names. A person's own file
    in docs/ or scripts/ is not among them."""
    listed = [p for p in _listed(root, "FRAMEWORK_FILES") + _listed(root, "RETIRED_FILES")
              if layout.installed_path(p).startswith(FRAMEWORK + "/")]
    if len(listed) < 10:
        raise Stop("brainia-update.sh here has no readable file list; run "
                   "`bash brainia-update.sh --force`, then this again")
    found = []
    for rel in sorted(set(listed + list(UNLISTED))):
        if rel.split("/")[0] in PACK_DIRS:
            continue
        path = root / rel
        if path.is_file() or is_link(path):
            found.append(rel)
        if path.parent.is_dir() and not is_link(path.parent):
            found += [_rel(root, b) for b in sorted(path.parent.iterdir())
                      if b.name.startswith(path.name + ".backup-") and b.is_file()]
    # The updater's copies of the root files are the framework's, though the files stay.
    found += [b.name for b in sorted(root.iterdir()) if b.is_file()
              and b.name.startswith(tuple(f"{n}.backup-" for n in layout.ROOT_FILES))]
    return found


def _is_pack(path):
    """An area pack, not a note that happens to sit beside the packs."""
    name = path.name
    if not name.endswith(".md"):
        return False
    if name.startswith("_") or name in migrate_areas.SHIPPED_PACKS:
        return True
    try:
        head = path.read_bytes()[:4000]
    except OSError:
        return False
    return re.search(rb"(?m)^(area_id|front_id)[ \t]*:", head) is not None


def _strays(folder):
    """What in a pack folder is not a pack."""
    stray = []
    for f in list_files(folder):
        parts = f.split("/")
        name = parts[-1]
        if len(parts) == 1 and (_is_pack(folder / f) or name == ".activated.json") \
                or name in JUNK or ".backup-" in name or "__pycache__" in parts \
                or len(parts) > 3 and parts[1] in ("skills", "profiles") \
                or len(parts) == 3 and parts[1] in ("skills", "profiles"):
            continue
        stray.append(f)
    return stray


def _real(path):
    return os.path.normcase(os.path.realpath(path))


def _check_links(root, places, trees):
    """Stop when moving a link, or what it leads to, would change where it leads."""
    real_root = _real(root)
    for tree in trees:
        top = root / tree
        items = [top] if is_link(top) else \
            [top / f for f in list_files(top)] if top.is_dir() else []
        for link in filter(is_link, items):
            try:
                written = os.readlink(link)
            except OSError as exc:
                raise Stop(f"{_rel(root, link)} is a link that cannot be read ({exc})")
            written = written[4:] if written.startswith("\\\\?\\") else written
            target = _real(link)
            old = os.path.relpath(target, real_root).split(os.sep) \
                if os.path.splitdrive(target)[0] == os.path.splitdrive(real_root)[0] else None
            new = places.new(old) if old else old
            if os.path.isabs(written):
                broken = new != old
            else:
                want = os.path.join(real_root, *new) if old else target
                here = places.new(_rel(root, link).split("/"))[:-1]
                got = os.path.join(real_root, *here, written)
                broken = os.path.normcase(os.path.normpath(got)) != \
                    os.path.normcase(os.path.normpath(want))
            if broken:
                raise Stop(f"{_rel(root, link)} is a link to {written} and would lead elsewhere "
                           "once moved. Replace or remove it, then run this again. Nothing was "
                           "written")


def plan(root):
    """What a run will do, as the journal it writes before doing it."""
    for tree in ("vault", "06-templates", FRAMEWORK, "docs", "global-hooks", "tmp",
                 ".claude-plugin") + PACK_DIRS + COPIED_DIRS:
        if is_link(root / tree):
            raise Stop(f"{tree}/ is a link: moving what it holds would reach outside this "
                       "folder. Replace it with the real folder, then run this again. Nothing "
                       "was written")
        if (root / tree).exists() and not (root / tree).is_dir():
            raise Stop(f"{tree} is a file where a folder was expected. Nothing was written")
    vault = root / "vault"
    if not vault.is_dir():
        raise Stop(f"{vault} is not a folder. Nothing was written")
    for name in (".git", FRAMEWORK):
        if any(_fold(p.name) == _fold(name) for p in vault.iterdir()):
            raise Stop(f"vault/{name} exists: {'vault/ is a git repository of its own' if name == '.git' else 'that name is taken'}. "
                       "Move it out of the way, then run this again. Nothing was written")

    files = _framework_files(root)
    packs = [d for d in PACK_DIRS if (root / d).is_dir()]
    for folder in packs:
        stray = _strays(root / folder)
        if stray:
            raise Stop(f"{folder}/ holds more than area packs ({', '.join(stray[:5])}): the "
                       f"framework's {folder}/ moves to {FRAMEWORK}/ and these look like notes. "
                       "Move them into vault/, then run this again. Nothing was written")
    places = Places(root, files)
    outside = _outside_guard_users(root)
    keep = [f"hooks/{GUARD}"] if outside else []
    copied = [f for f in files if f.split("/")[0] in COPIED_DIRS]
    last = [VERSION]
    framework_moves = [(d, f"{FRAMEWORK}/{d}") for d in packs]
    framework_moves += [(f, f"{FRAMEWORK}/{f}") for f in files
                        if f.split("/")[0] not in COPIED_DIRS and f not in last]
    for source, destination in framework_moves + [(f, f"{FRAMEWORK}/{f}") for f in copied + last]:
        target = root / destination
        if os.path.lexists(target) and not (source in copied and target.is_file()
                                            and target.read_bytes() == (root / source).read_bytes()):
            raise Stop(f"{destination} already exists and {source} has to go there. Move one "
                       "of the two aside, then run this again. Nothing was written")

    # What stays at the root once the framework left: a name the vault needs must be free.
    leaving = set(files) - set(keep)
    lifted = [(f"vault/{p.name}", p.name) for p in sorted(vault.iterdir())]
    if (root / "06-templates").is_dir():
        lifted.append(("06-templates", "templates"))
    taken = {}
    for entry in root.iterdir():
        taken.setdefault(_fold(entry.name), []).append(entry)
    needed = {}
    clashes = []
    for source, name in lifted:
        if _fold(name) in needed:
            clashes.append(f"{needed[_fold(name)]} and {source} would both be {name}")
        needed[_fold(name)] = source
        for entry in taken.get(_fold(name), []):
            if entry.name in packs or entry.name == "06-templates":
                continue
            if Path(source).name in JUNK:
                continue
            # A framework file of that name leaves before anything is lifted (README.md).
            if entry.name in leaving - {VERSION} and not entry.is_dir():
                continue
            if entry.is_dir() and not is_link(entry) and (root / source).is_dir() and all(
                    f"{entry.name}/{f}" in leaving or f.startswith("__pycache__/")
                    or f.endswith(".pyc") for f in list_files(entry)):
                continue
            clashes.append(f"{source} and {entry.name} at the root")
    if clashes:
        raise Stop("these names are used twice: " + "; ".join(clashes) + ". Rename or merge "
                   "one of each pair, then run this again. Nothing was written")
    _check_links(root, places, ("vault", "06-templates") + PACK_DIRS + ("docs", "global-hooks",
                                                                       ".claude"))

    ignore = root / ".gitignore"
    if is_link(ignore):
        raise Stop(".gitignore is a link; replace it with the real file, then run this again")
    ignore_additions(ignore.read_bytes() if ignore.is_file() else b"")  # may Stop
    settings = [f".claude/{n}" for n in ("settings.json", "settings.local.json")
                if (root / ".claude" / n).is_file() and repointed(root, root / ".claude" / n)]
    if settings and is_link(root / ".claude"):
        raise Stop(".claude/ is a link; re-point its guard by hand. Nothing was written")

    rewriter = Rewriter(places)
    rewrites, mentions, notes = {}, [], []
    for name in ("settings.json", "settings.local.json"):
        path = root / ".claude" / name
        if path.is_file() and re.search(rb"(?<![\w-])scripts[/\\]", path.read_bytes()):
            notes.append(f".claude/{name}: something there still names scripts/, which is now "
                         f"{FRAMEWORK}/scripts/; only the write guard is re-pointed")
    for path in _notes(root, files):
        result = rewriter.file(path)
        if result is None:
            notes.append(f"{_rel(root, path)}: not UTF-8 or UTF-16 text, left as it is")
            continue
        data, count, found = result
        if count:
            rewrites[_rel(root, path)] = [_sha(path.read_bytes()), _sha(data), count]
        mentions += [f"{_rel(root, path)}:{n}: {line}" for n, line in found]

    for entry in sorted(root.iterdir()):
        name = entry.name
        if name.startswith(".") or name in layout.ROOT_FILES or name in packs \
                or name in ("vault", "06-templates", VERSION, "tmp") or name in leaving:
            continue
        inside = list_files(entry) if entry.is_dir() and not is_link(entry) else [""]
        own = [f for f in inside if f"{name}/{f}".rstrip("/") not in leaving
               and "__pycache__" not in f]
        if own:
            notes.append(f"{name}{'/' if entry.is_dir() else ''}: not the framework's, stays "
                         f"where it is" + (f" ({', '.join(own[:3])})" if own[0] else ""))
    if outside:
        notes.append(f"{', '.join(outside)} runs hooks/{GUARD} by its full path, so that file "
                     f"is kept. Point it at {root.as_posix()}/{FRAMEWORK}/hooks/{GUARD}, then "
                     "delete it")
    return {"version": 1, "copies": copied, "keep": keep, "settings": settings,
            "rewrites": rewrites, "framework": framework_moves, "lift": lifted,
            "files": files, "notes": notes, "mentions": mentions}


def _notes(root, files):
    """The person's files whose paths this may rewrite."""
    found = []
    ours = set(_listed(root, "FRAMEWORK_FILES")) | set(_listed(root, "RETIRED_FILES"))
    for tree in ("vault", "06-templates", ".claude/skills", ".claude/agents") + PACK_DIRS:
        folder = root / tree
        if not folder.is_dir():
            continue
        for f in list_files(folder):
            path = folder / f
            if not f.lower().endswith(".md") or is_link(path) or not path.is_file():
                continue
            # A shipped file is left as released. A shipped pack that still writes into vault/
            # is not that release: a person's edit that an update kept.
            if f"{tree}/{f}" not in ours or tree in PACK_DIRS \
                    and re.search(rb"(?m)^writes_to[ \t]*:.*vault/", path.read_bytes()[:4000]):
                found.append(path)
    local = root / "CLAUDE.local.md"
    if local.is_file() and not is_link(local):
        found.append(local)
    return found


# --------------------------------------------------------------------------
# Doing it
# --------------------------------------------------------------------------

def _copy(source, destination):
    data = source.read_bytes()
    if destination.is_file() and destination.read_bytes() == data:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    write_bytes(destination, data)
    os.chmod(destination, stat.S_IMODE(os.stat(source).st_mode))


def _lift(root, source, destination, notes):
    """Rename source to destination, merging into a folder already there, never over a file."""
    if not os.path.lexists(source):
        return
    if not os.path.lexists(destination):
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.rename(source, destination)
        return
    folders = all(p.is_dir() and not is_link(p) for p in (source, destination))
    if folders:
        if not any(destination.iterdir()):
            os.rmdir(destination)
            os.rename(source, destination)
            return
        for child in sorted(source.iterdir()):
            _lift(root, child, destination / child.name, notes)
        os.rmdir(source)
        return
    same = source.name in JUNK or source.is_file() and destination.is_file() \
        and not is_link(source) and not is_link(destination) \
        and not os.path.samefile(source, destination) \
        and source.read_bytes() == destination.read_bytes()
    if not same:
        raise Stop(f"{_rel(root, source)} and {_rel(root, destination)} both exist and differ "
                   "(something wrote during the move). Merge them into "
                   f"{_rel(root, destination)}, delete the other, then run this again")
    discard(source)


def _prune(folder):
    """Remove the folder and those below it that hold nothing but caches and OS litter."""
    if not folder.is_dir() or is_link(folder):
        return
    for child in sorted(folder.iterdir()):
        if child.is_dir() and not is_link(child):
            _prune(child)
        elif child.name in JUNK or folder.name == "__pycache__" and child.suffix == ".pyc":
            discard(child)
    if not any(folder.iterdir()):
        discard(folder)


def _sweep(root):
    """Remove the temporary files an interrupted write left: each only when the file it was
    going to replace is there, or inside .framework/, where everything is a copy."""
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git" and not is_link(Path(base) / d)]
        temps = [f for f in files if f.endswith(TEMP)]
        if not temps:
            continue
        beside = {temp_path(Path(base) / f).name for f in files if not f.endswith(TEMP)}
        for name in temps:
            if name in beside or FRAMEWORK in Path(base).relative_to(root).parts:
                discard(Path(base) / name)


def _write_ignore(root, moves, ignored):
    """Append the lines the new places need, then check that nothing git ignored before would
    be visible after."""
    ignore = root / ".gitignore"
    raw = ignore.read_bytes() if ignore.is_file() else b""
    new = _appended(raw, ignore_additions(raw))
    if new != raw:
        write_bytes(ignore, new)
    info = root / ".git" / "info" / "exclude"
    if info.is_file():
        old = info.read_bytes()
        have = set(old.decode("utf-8", "replace").splitlines())
        extra = [t for t in (_translated(l) for l in sorted(have) if l and l[0] != "#")
                 if t and t not in have]
        if extra:
            write_bytes(info, _appended(old, extra))
    if not ignored:
        return
    places = Places(root, moves)
    after = sorted({"/".join(places.new(name.split("/"))) for name in ignored})
    for last in (False, True):
        seen = set(_git(root, ["check-ignore", "--no-index", "-z", "--stdin"], after))
        visible = [n for n in after if n not in seen]
        if not visible:
            return
        if last:
            raise Stop("git would start seeing these, which it ignores today: "
                       + ", ".join(visible[:10]) + ". Add them to .gitignore, then run this again")
        write_bytes(ignore, _appended(ignore.read_bytes(), [_literal_line(n) for n in visible]))


def apply(root, journal, report):
    """Do what the journal says, from wherever a previous run stopped."""
    names = {destination for source, destination in journal["lift"] if source.startswith("vault/")}

    def persons(rel):
        """True once the folder at the top of rel is the person's, lifted out of vault/: from
        then on the journal's framework paths under it say nothing about what is there."""
        top = rel.split("/")[0]
        return top in names and not os.path.lexists(root / "vault" / top) \
            and os.path.lexists(root / top)

    _sweep(root)
    for rel in journal["copies"]:
        if persons(rel):
            continue
        if (root / rel).is_file():
            _copy(root / rel, root / FRAMEWORK / rel)
        elif not (root / FRAMEWORK / rel).is_file():
            report.append(f"{rel}: gone before it could be moved")
    _write_ignore(root, journal["files"], journal.get("ignored", []))
    for rel in journal["settings"]:
        path = root / rel
        data = repointed(root, path) if path.is_file() else None
        if data is not None and data != path.read_bytes():
            write_bytes(path, data)

    # Every rewrite happens before any file moves, so a note that is no longer at its old
    # path was rewritten already, and one that is there is told apart by its content.
    rewriter = Rewriter(Places(root, journal["files"]))
    for rel, (before, after, _) in sorted(journal["rewrites"].items()):
        path = root / rel
        if persons(rel) or not path.is_file():
            continue
        have = _sha(path.read_bytes())
        if have == after:
            continue
        result = rewriter.file(path) if have == before else None
        if result is None or _sha(result[0]) != after:
            report.append(f"{rel}: changed since the run began, so its links were not rewritten; "
                          "check the ones that name vault/ or start with ../")
            continue
        write_bytes(path, result[0])

    for source, destination in journal["framework"]:
        # Once the destination exists the source name may already be the person's.
        if not os.path.lexists(root / destination) and os.path.lexists(root / source):
            (root / destination).parent.mkdir(parents=True, exist_ok=True)
            os.rename(root / source, root / destination)

    # The originals, this script first: without it the next run uses the complete copy.
    for rel in sorted(journal["copies"], key=lambda f: (f != "scripts/migrate_layout.py", f)):
        path, copy = root / rel, root / FRAMEWORK / rel
        if persons(rel) or not path.is_file() or rel in journal["keep"]:
            continue
        if not copy.is_file() or path.read_bytes() != copy.read_bytes():
            report.append(f"{rel}: differs from {FRAMEWORK}/{rel}, so both were kept")
            continue
        discard(path)
    for folder in COPIED_DIRS + ("docs", "global-hooks", ".claude-plugin"):
        if not persons(folder):
            _prune(root / folder)

    vault = root / "vault"
    for source, destination in journal["lift"]:
        if source.startswith("vault/"):
            _lift(root, root / source, root / destination, report)
    if vault.is_dir() and not is_link(vault):
        # What was written into vault/ since the plan is the person's too.
        for child in sorted(vault.iterdir()):
            _lift(root, child, root / child.name, report)
        discard(vault)
    _lift(root, root / "06-templates", root / "templates", report)

    if (root / VERSION).is_file():
        target = root / FRAMEWORK / VERSION
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(root / VERSION, target)
    discard(root / MARKER)


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------

def _outside_mentions(root):
    """Instruction files beyond this folder that name its vault/."""
    folders = [root.parent]
    vault = root / "vault" if (root / "vault" / "map.md").is_file() else root
    for project in session_capture.read_projects(vault, root.parent).values():
        folders += [Path(f) for f in project.folders]
    spelled = "|".join(re.escape(n) for n in {root.name, root.as_posix()})
    wanted = re.compile(rf"(?:{spelled})/+vault(?![\w-])", re.I)
    found, seen = [], set()
    for folder in folders:
        for name in ("AGENTS.md", "CLAUDE.md", "CLAUDE.local.md"):
            path = folder / name
            key = _real(path)
            if key in seen or folder.resolve() == root or not path.is_file():
                continue
            seen.add(key)
            try:
                lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            except OSError:
                continue
            found += [f"{path}:{n}: {line.strip()[:120]}" for n, line in enumerate(lines, 1)
                      if wanted.search(re.sub(r"\\+", "/", line))]
    return found


def _listing(title, lines, most=40):
    if lines:
        print(f"{title} ({len(lines)}):")
        for line in lines[:most]:
            print(f"  {line}")
        if len(lines) > most:
            print(f"  ... and {len(lines) - most} more")


def _describe(root, journal, applied):
    will = "" if applied else "would be "
    changes = sum(c for _, _, c in journal["rewrites"].values())
    print(f"{len(journal['copies']) + len(journal['framework'])} framework item(s) {will}moved "
          f"to {FRAMEWORK}/, {len(journal['lift'])} item(s) {will}lifted out of vault/ and "
          f"06-templates/, {len(journal['rewrites'])} note(s) {will}rewritten ({changes} change(s))")
    if not applied:
        for source, destination in journal["framework"]:
            print(f"  move     {source} -> {destination}")
        for source in journal["copies"]:
            print(f"  move     {source} -> {FRAMEWORK}/{source}")
        for source, destination in journal["lift"]:
            print(f"  lift     {source} -> {destination}")
        for rel, (_, _, count) in sorted(journal["rewrites"].items()):
            print(f"  rewrite  {rel} ({count})")
        for rel in journal["settings"]:
            print(f"  re-point the write guard in {rel}")
    _listing("left alone, for you to check", journal["notes"])
    _listing("still naming vault/ or 06-templates", journal["mentions"])


def _next_steps(root):
    framework = root / FRAMEWORK
    print("Now:\n  - reopen the folder in Obsidian: its root is the instance folder now, not vault/;\n"
          "  - restart any agent session open in this folder, so it reads the new hook path;")
    print("  - session capture and any scheduled task point at the old place: if you use them, run\n"
          f'      python "{framework / "install.py"}" --instance "{root}" --session-capture\n'
          f'    and point the task at "{framework / "scripts" / "session_capture.py"}";')
    print('  - then commit: git add -A . && git commit -m "Move the instance to the 8.0 layout"')


def run(root, do_apply=False, allow_dirty=False):
    if layout.is_source(root):
        raise Stop(f"{root} is the framework's own clone, not an instance")
    marker = root / MARKER
    if os.path.lexists(marker):
        try:
            journal = json.loads(marker.read_bytes())
            journal["copies"], journal["framework"], journal["lift"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise Stop(f"{marker} cannot be read ({exc}). It records an unfinished migration: "
                       "restore the folder from git, or ask for help before writing anything")
        print(f"brainia folder: {root}\nfinishing a migration that did not finish")
        if not do_apply:
            _describe(root, journal, applied=False)
            print("dry run: nothing was written. Run again with --apply to finish it.")
            return 0
    else:
        if not (root / VERSION).is_file():
            if (root / FRAMEWORK / VERSION).is_file():
                print("nothing to migrate")
                if os.path.lexists(root / "vault"):
                    print("note: there is a vault/ folder here; nothing reads it any more. Move "
                          "what it holds to the root and delete it")
                return 0
            raise Stop(f"{root} has no {VERSION}: it is not a full brainia instance. A light "
                       "vault keeps its vault/ folder and needs no migration")
        if not os.path.lexists(root / "vault"):
            print("nothing to migrate: there is no vault/ folder")
            return 0
        old = [name for name, sign in AWARE
               if not (root / name).is_file() or sign not in (root / name).read_bytes()]
        major = (root / VERSION).read_text(encoding="utf-8-sig").strip().split(".")[0]
        if old or not major.isdigit() or int(major) < 8:
            raise Stop("update the framework first: run `bash brainia-update.sh --force`, then "
                       f"this again ({', '.join(old) or VERSION} is older than 8.0)")
        if migrate_areas.pending(root):
            raise Stop("fronts are still waiting to become areas. Run that migration first: "
                       f"`{migrate_areas.command(False, root)}` to preview, then "
                       f"`{migrate_areas.command(True, root)}`")
        print(f"brainia folder: {root}")
        journal = plan(root)
        if not do_apply:
            _describe(root, journal, applied=False)
        dirty = [] if allow_dirty else dirty_files([root / r for r in journal["rewrites"]])
        if dirty:
            for path in dirty:
                print(f"  uncommitted: {_rel(root, path)}")
            message = ("these notes would be rewritten and have changes git does not hold. "
                       "Commit them, or pass --allow-dirty")
            if do_apply:
                raise Stop(message + ". Nothing was written")
            print("note: --apply will refuse: " + message)
        if not (root / ".git").exists():
            print("note: no git here, so there is no way back from this; copy the folder first "
                  "if you want one")
        _listing("outside this folder, yours to update", _outside_mentions(root))
        if not do_apply:
            print("dry run: nothing was written. Run again with --apply to do it.")
            return 0
        # Asked before anything changes what git ignores.
        journal["ignored"] = _ignored(root)
        write_bytes(marker, json.dumps(journal, indent=1).encode("utf-8"))

    report = []
    try:
        apply(root, journal, report)
    except OSError as exc:
        _listing("so far", report)
        raise Stop(f"stopped part way: {exc}. Nothing is lost. {cause(exc)}, then run "
                   f"`{layout.command(root, 'migrate_layout.py', '--apply')}` to finish")
    except Stop as exc:
        raise Stop(f"{exc}. To finish: `{layout.command(root, 'migrate_layout.py', '--apply')}`")
    _describe(root, journal, applied=True)
    _listing("check by hand", report)
    _listing("outside this folder, yours to update", _outside_mentions(root))
    _next_steps(root)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="migrate_layout.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    parser.add_argument("--root", help="the instance (default: the one holding this script)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="rewrite notes that have uncommitted changes")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    root = Path(args.root).expanduser() if args.root else layout.locate(__file__).root
    try:
        return run(root.resolve(), args.apply, args.allow_dirty)
    except Stop as exc:
        print(f"error: {exc}.", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}. {cause(exc)}, then run this again.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
